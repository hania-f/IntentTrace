"""Quality bar: both demo bugs are found at the right step, deterministically, with NO LLM call."""
import os
import sys
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import llm
import pipeline
from demos import DEMOS

NO_LLM = mock.patch.object(llm, "_call_api", side_effect=AssertionError("LLM must not be called for demos"))


def run_demo(demo_id):
    with NO_LLM:
        return pipeline.analyze(DEMOS[demo_id]["code"], DEMOS[demo_id]["intent"], demo_id)


def check_contract(r):
    assert set(r) == {"trace", "checks", "failing_step", "failing_check", "offending_nodes", "hints", "source"}
    assert len(r["hints"]) == 4 and all(isinstance(h, str) and h for h in r["hints"])
    assert set(r["trace"]) == {"steps", "truncated", "error"}


def test_bst_missing_link():
    r = run_demo("bst_missing_link")
    check_contract(r)
    assert r["failing_step"] is not None
    assert r["failing_check"] == "no_orphan_nodes"
    assert r["failing_step"] == 49 and r["offending_nodes"] == ["n3"]
    assert r["source"] == "fallback"
    assert "step 49" in r["hints"][0]
    assert "13" in r["hints"][1] and "root.right = insert(root.right, val)" in r["hints"][3]
    assert [c["name"] for c in r["checks"]] == ["no_orphan_nodes", "is_bst"]


def test_subsets_no_undo():
    r = run_demo("subsets_no_undo")
    check_contract(r)
    assert r["failing_step"] is not None
    assert r["failing_check"] == "state_restored_after_backtrack"
    assert r["failing_step"] == 27 and r["offending_nodes"] == []
    assert "step 27" in r["hints"][0] and "line 9" in r["hints"][2] and "path.pop()" in r["hints"][3]


def test_demos_are_deterministic():
    for demo_id in DEMOS:
        a, b = run_demo(demo_id), run_demo(demo_id)
        assert a == b


if __name__ == "__main__":
    import run_all
    run_all.main(["test_demos"])
