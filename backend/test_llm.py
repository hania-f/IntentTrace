"""LLM layer with a faked transport: parsing, validation, retry, cache, pipeline wiring."""
import json
import os
import sys
import tempfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import llm
import pipeline
from demos import DEMOS

BST = DEMOS["bst_missing_link"]
GOOD_CHECKS = '[{"name": "no_orphan_nodes", "params": {"root_var": "root"}}]'
GOOD_HINTS = json.dumps(["h1 where", "h2 inspect", "h3 explain", "h4 fix"])


class Fake:
    """Replaces llm._call_api with scripted replies and a fresh temp cache."""
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), 0

    def __enter__(self):
        self.tmp = tempfile.mkdtemp()
        self.patches = [mock.patch.object(llm, "CACHE_PATH", os.path.join(self.tmp, "cache.json")),
                        mock.patch.object(llm, "_cache", None),
                        mock.patch.object(llm, "_call_api", side_effect=self._reply)]
        for p in self.patches:
            p.start()
        return self

    def _reply(self, system, prompt):
        self.calls += 1
        r = self.replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    def __exit__(self, *a):
        for p in self.patches:
            p.stop()


def raises(exc, fn, *a):
    try:
        fn(*a)
    except exc:
        return True
    raise AssertionError("expected %s" % exc.__name__)


def test_checks_parse_plain_and_fenced():
    with Fake("```json\n" + GOOD_CHECKS + "\n```"):
        assert llm.intent_to_checks(BST["code"], BST["intent"]) == json.loads(GOOD_CHECKS)


def test_unknown_check_retries_then_succeeds():
    with Fake('[{"name": "magic", "params": {}}]', GOOD_CHECKS) as f:
        assert llm.intent_to_checks(BST["code"], "x")[0]["name"] == "no_orphan_nodes"
        assert f.calls == 2


def test_invalid_twice_raises():
    with Fake("not json", "still not json") as f:
        raises(llm.LLMError, llm.intent_to_checks, BST["code"], "x")
        assert f.calls == 2


def test_variable_not_in_code_rejected():
    bad = '[{"name": "is_bst", "params": {"root_var": "tree_root_xyz"}}]'
    with Fake(bad, bad):
        raises(llm.LLMError, llm.intent_to_checks, BST["code"], "x")


def test_missing_params_rejected():
    with Fake('[{"name": "is_bst"}]', '[{"name": "is_bst", "params": {}}]'):
        raises(llm.LLMError, llm.intent_to_checks, BST["code"], "x")


def test_empty_list_is_valid():
    with Fake("[]"):
        assert llm.intent_to_checks(BST["code"], "make coffee") == []


def test_cache_hit_and_persistence():
    with Fake(GOOD_CHECKS) as f:
        a = llm.intent_to_checks(BST["code"], "x")
        b = llm.intent_to_checks(BST["code"], "x")  # second call served from cache
        assert a == b and f.calls == 1
        assert os.path.exists(llm.CACHE_PATH)
        llm._cache = None  # simulate server restart: reload from disk
        assert llm.intent_to_checks(BST["code"], "x") == a and f.calls == 1


def test_errors_are_not_cached():
    with Fake(llm.LLMError("boom"), GOOD_CHECKS) as f:
        raises(llm.LLMError, llm.intent_to_checks, BST["code"], "x")
        assert llm.intent_to_checks(BST["code"], "x") and f.calls == 2


def test_hints_must_be_exactly_four_without_code_blocks():
    with Fake(GOOD_HINTS) as f:
        assert llm.make_hints(BST["code"], "i", "no_orphan_nodes", 49, 17, "{}", 13) == ["h1 where", "h2 inspect", "h3 explain", "h4 fix"]
    three, fenced = json.dumps(["a", "b", "c"]), json.dumps(["a", "b", "c", "```x = 1```"])
    with Fake(three, fenced):
        raises(llm.LLMError, llm.make_hints, BST["code"], "i", "is_bst", 1, 1, "{}")


def test_no_api_key_raises_llmerror():
    with mock.patch.dict(os.environ, {}, clear=False):
        os.environ.pop("ANTHROPIC_API_KEY", None)
        raises(llm.LLMError, llm._call_api, "s", "p")  # the real transport, no key


def test_transport_against_local_mock_server():
    """Real urllib transport vs a fake Anthropic endpoint: headers, body, 400-on-temperature retry."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    seen = []

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append((self.path, self.headers["x-api-key"], self.headers["anthropic-version"], body))
            if "temperature" in body:
                out, code = {"error": {"message": "temperature is not supported"}}, 400
            else:
                out, code = {"content": [{"type": "text", "text": "[]"}]}, 200
            data = json.dumps(out).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        with mock.patch.object(llm, "API_URL", "http://127.0.0.1:%d/v1/messages" % srv.server_port), \
                mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "test-key"}):
            assert llm._call_api("sys", "hello") == "[]"
    finally:
        srv.shutdown()
    assert len(seen) == 2 and "temperature" in seen[0][3] and "temperature" not in seen[1][3]
    path, key, version, body = seen[1]
    assert path == "/v1/messages" and key == "test-key" and version == "2023-06-01"
    assert body["model"] == llm.MODEL and body["system"] == "sys" and body["messages"][0]["content"] == "hello"


def test_pipeline_uses_llm_for_non_demo():
    with Fake(GOOD_CHECKS, GOOD_HINTS):
        r = pipeline.analyze(BST["code"], BST["intent"], None)
    assert r["source"] == "llm" and r["failing_check"] == "no_orphan_nodes" and r["failing_step"] == 49
    assert r["hints"] == ["h1 where", "h2 inspect", "h3 explain", "h4 fix"]


def test_pipeline_falls_back_to_templates_when_hints_fail():
    with Fake(GOOD_CHECKS, "garbage", "garbage"):
        r = pipeline.analyze(BST["code"], BST["intent"], None)
    assert r["failing_check"] == "no_orphan_nodes" and len(r["hints"]) == 4
    assert "step 49" in r["hints"][0]


if __name__ == "__main__":
    import run_all
    run_all.main(["test_llm"])
