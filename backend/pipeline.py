"""The /analyze flow (Step 4), kept free of FastAPI imports so it is easy to test.

  1. trace the code            4. earliest failing check wins
  2. intent -> checks          5. 4 hints (LLM, with template fallback)
  3. run the checks            6. always return the contract's response shape
"""
import copy
import json
import logging
import os

import checks as ck
import fallback
import llm
from tracer import run_and_trace

log = logging.getLogger("intenttrace")


def _response(trace, checks, failure, hints, source):
    if len(hints) != 4:  # contract: exactly 4 hints
        hints = (list(hints) + fallback.intent_failed_hints())[:4]
    return {
        "trace": trace,
        "checks": [{"name": c["name"], "params": c["params"]} for c in checks],
        "failing_step": failure["failing_step"] if failure else None,
        "failing_check": failure["name"] if failure else None,
        "offending_nodes": failure["offending_nodes"] if failure else [],
        "hints": hints,
        "source": source,
    }


def internal_error_response(message="Internal error"):
    trace = {"steps": [], "truncated": False, "error": message}
    return _response(trace, [], None, fallback.error_hints(message), "fallback")


def _state_summary(step, offending):
    d = {"function": step["func"], "event": step["event"], "locals": step["locals"],
         "offending_nodes": [n for n in step["nodes"] if n["id"] in offending]}
    return json.dumps(d)[:2000]


def analyze(code, intent, demo_id=None):
    trace = run_and_trace(code)
    if not trace["steps"]:  # nothing ran (syntax error, timeout, crash): no point asking the LLM
        return _response(trace, [], None, fallback.error_hints(trace["error"] or "the code did not run"), "fallback")

    checks, checks_src = [], "fallback"
    if demo_id in fallback.DEMO_CHECKS:  # demos never need the LLM
        checks = copy.deepcopy(fallback.DEMO_CHECKS[demo_id])
    elif intent.strip():
        try:
            checks, checks_src = llm.intent_to_checks(code, intent), "llm"
        except llm.LLMError as e:
            log.warning("intent_to_checks failed: %s", e)

    failure = ck.run_checks(trace, checks) or ck.runtime_error_failure(trace)
    if failure is None:
        hints = fallback.all_good_hints(len(checks), trace["truncated"]) if checks else fallback.intent_failed_hints()
        return _response(trace, checks, None, hints, "llm" if checks_src == "llm" else "fallback")

    step = trace["steps"][failure["failing_step"]]
    if failure["name"] == "no_runtime_error":
        hints = fallback.error_hints(trace["error"], step["step"], step["line"])
        return _response(trace, checks, failure, hints, "fallback")

    offending = failure["offending_nodes"]
    ctx = {"step": step["step"], "line": step["line"], "culprit_line": failure["culprit_line"],
           "labels": [n["label"] for n in step["nodes"] if n["id"] in offending]}
    hints, hints_src = None, "fallback"
    if demo_id is None or os.getenv("DEMO_LLM_HINTS") == "1":  # demos: prewritten hints unless opted in
        try:
            hints = llm.make_hints(code, intent, failure["name"], step["step"], step["line"],
                                   _state_summary(step, offending), failure["culprit_line"])
            hints_src = "llm"
        except llm.LLMError as e:
            log.warning("make_hints failed: %s", e)
    if hints is None:
        hints = fallback.hints_for(demo_id, failure["name"], failure["params"], ctx)
    source = "llm" if "llm" in (checks_src, hints_src) else "fallback"
    return _response(trace, checks, failure, hints, source)
