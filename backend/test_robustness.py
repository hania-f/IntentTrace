"""Bad or odd user code must never break the response shape."""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import llm
import pipeline
from demos import DEMOS


def analyze(code, intent="whatever", demo_id=None):
    with mock.patch.object(llm, "_call_api", side_effect=llm.LLMError("offline")):
        r = pipeline.analyze(code, intent, demo_id)
    assert len(r["hints"]) == 4 and set(r) >= {"trace", "checks", "hints", "source"}
    return r


def test_syntax_error():
    r = analyze("def f(:\n  pass")
    assert r["trace"]["error"].startswith("SyntaxError") and r["failing_step"] is None


def test_runtime_error_becomes_failure():
    r = analyze("x = 1\ny = x / 0\n")
    assert r["failing_check"] == "no_runtime_error" and r["failing_step"] is not None
    assert "ZeroDivisionError" in r["hints"][0]


def test_infinite_loop_is_truncated():
    r = analyze("while True:\n    pass\n")
    assert r["trace"]["truncated"] is True


def test_llm_down_without_demo_gives_helpful_message():
    r = analyze(DEMOS["bst_missing_link"]["code"], "keep it a BST")
    assert r["checks"] == [] and r["failing_check"] is None and r["source"] == "fallback"
    assert "couldn't" in r["hints"][0]


def test_empty_intent_skips_llm():
    with mock.patch.object(llm, "_call_api", side_effect=AssertionError("no LLM for empty intent")):
        r = pipeline.analyze("x = 1\n", "   ", None)
    assert r["checks"] == []


def test_fixed_demo_code_passes():
    code = DEMOS["bst_missing_link"]["code"].replace("        insert(root.right, val)", "        root.right = insert(root.right, val)")
    r = analyze(code, demo_id="bst_missing_link")
    assert r["failing_step"] is None and r["failing_check"] is None


if __name__ == "__main__":
    import run_all
    run_all.main(["test_robustness"])
