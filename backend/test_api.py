"""HTTP layer. Needs `pip install fastapi httpx`; skipped (not failed) when they are missing."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

try:
    import pytest
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
except ImportError:  # no pytest: the import below fails and run_all.py reports SKIP
    pass
from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402

client = TestClient(main.app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_demo_endpoint():
    r = client.get("/demo/bst_missing_link")
    assert r.status_code == 200 and "def insert" in r.json()["code"]
    assert client.get("/demo/nope").status_code == 404


def test_analyze_both_demos():
    for demo_id, expected in [("bst_missing_link", "no_orphan_nodes"),
                              ("subsets_no_undo", "state_restored_after_backtrack")]:
        d = client.get("/demo/" + demo_id).json()
        r = client.post("/analyze", json={"code": d["code"], "intent": d["intent"], "demo_id": demo_id})
        body = r.json()
        assert r.status_code == 200 and body["failing_check"] == expected and body["failing_step"] is not None
        assert len(body["hints"]) == 4


def test_analyze_bad_code_still_valid_shape():
    r = client.post("/analyze", json={"code": "def (:", "intent": "x", "demo_id": None})
    assert r.status_code == 200 and len(r.json()["hints"]) == 4


def test_cors_allows_frontend_origin():
    r = client.options("/analyze", headers={"Origin": "http://localhost:5173",
                                            "Access-Control-Request-Method": "POST"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"


if __name__ == "__main__":
    import run_all
    run_all.main(["test_api"])
