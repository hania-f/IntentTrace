"""Step 2: deterministic checks (no LLM).

Every check is (trace, params) -> {"passed", "failing_step", "offending_nodes", "culprit_line"}
and returns the FIRST failing step. `culprit_line` is an extra, best-effort hint
for the hint writer (the line where the problem originates); it is not part of the API.
"""
import logging
import re

log = logging.getLogger("intenttrace.checks")
_MISSING = object()


# ---- helpers ---------------------------------------------------------------
def _result(step=None, nodes=None, culprit=None):
    return {"passed": step is None, "failing_step": step,
            "offending_nodes": nodes or [], "culprit_line": culprit}


def _ref(v):
    return v["ref"] if isinstance(v, dict) and "ref" in v else None


def _walk(trace):
    """Yield (step, module_vars). module_vars = locals at the latest depth-1 step,
    so a module-level variable stays visible while a function is running."""
    mv = {}
    for s in trace["steps"]:
        if s["depth"] == 1:
            mv = s["locals"]
        yield s, mv


def _resolve(step, name, mv):
    return mv[name] if name in mv else step["locals"].get(name)


def _unreachable(step, rid):
    """created_ids (same node type as the root) not reachable from rid via edges."""
    nodes = {n["id"]: n for n in step["nodes"]}
    adj = {}
    for e in step["edges"]:
        adj.setdefault(e["from"], []).append(e["to"])
    reach, todo = set(), [rid] if rid else []
    while todo:
        i = todo.pop()
        if i not in reach:
            reach.add(i)
            todo.extend(adj.get(i, []))
    rtype = nodes[rid]["type"] if rid in nodes else None
    return [i for i in step["created_ids"] if i not in reach
            and (rtype is None or nodes.get(i, {}).get("type", rtype) == rtype)]


def _caller_line(steps, return_idx):
    """Line in the caller that made the call which ends at steps[return_idx]."""
    d = steps[return_idx]["depth"]
    call = next((i for i in range(return_idx - 1, -1, -1)
                 if steps[i]["event"] == "call" and steps[i]["depth"] == d), None)
    if call is None:
        return None
    for i in range(call - 1, -1, -1):
        if steps[i]["depth"] == d - 1:
            return steps[i]["line"]
    return None


def _orphan_culprit(steps, node_id):
    """Call site (in the caller of the creating function) where the node got dropped."""
    c = next((s["step"] for s in steps if node_id in s["created_ids"]), None)
    if c is None:
        return None
    creator_depth = steps[c]["depth"] - 1
    for s in steps[c + 1:]:
        if s["event"] == "return" and s["depth"] == creator_depth:
            return _caller_line(steps, s["step"])
    return None


# ---- checks ----------------------------------------------------------------
def _bst_violation(step, rid):
    nodes = {n["id"]: n for n in step["nodes"]}
    kids = {}
    for e in step["edges"]:
        if e["label"] in ("left", "right"):
            kids.setdefault(e["from"], {})[e["label"]] = e["to"]
    order, seen = [], set()

    def inorder(i):
        if i in seen or i not in nodes:
            return
        seen.add(i)
        k = kids.get(i, {})
        inorder(k.get("left"))
        order.append(i)
        inorder(k.get("right"))

    inorder(rid)
    try:
        for a, b in zip(order, order[1:]):
            if not nodes[a]["fields"]["val"] < nodes[b]["fields"]["val"]:
                return [a, b]
    except (KeyError, TypeError):
        return []  # no comparable "val" field: cannot judge
    return []


def is_bst(trace, params):
    name = params["root_var"]
    for s, mv in _walk(trace):
        rid = _ref(_resolve(s, name, mv))
        if rid:
            bad = _bst_violation(s, rid)
            if bad:
                return _result(s["step"], bad)
    return _result()


def no_orphan_nodes(trace, params):
    name = params["root_var"]
    steps = trace["steps"]
    armed = returned = False  # armed: root_var has pointed at a node at module level
    for s in steps:
        if s["depth"] == 1:
            rid = _ref(s["locals"].get(name))
            armed = armed or bool(rid)
            if armed and returned:
                bad = _unreachable(s, rid)
                if bad:
                    return _result(s["step"], bad, _orphan_culprit(steps, bad[0]))
            returned = False
        elif s["event"] == "return" and s["depth"] == 2:
            returned = True  # a function just returned to module level
    return _result()


def _first_change_line(steps, call_step, ret_step, var, before):
    for j in range(call_step + 1, ret_step + 1):
        v = steps[j]["locals"].get(var, _MISSING)
        if v is not _MISSING and v != before:
            return steps[j - 1]["line"]
    return None


def state_restored_after_backtrack(trace, params):
    var = params["var_name"]
    steps = trace["steps"]
    stack, recursive = [], set()
    for s in steps:  # pass 1: which functions call themselves?
        if s["event"] == "call":
            if s["func"] in stack:
                recursive.add(s["func"])
            stack.append(s["func"])
        elif s["event"] == "return" and stack:
            stack.pop()
    stack = []
    for s in steps:  # pass 2: compare var at call vs at matching return
        if s["event"] == "call":
            stack.append((s["step"], s["func"], s["locals"].get(var, _MISSING)))
        elif s["event"] == "return" and stack:
            call_step, func, before = stack.pop()
            now = s["locals"].get(var, _MISSING)
            if func in recursive and before is not _MISSING and now is not _MISSING and now != before:
                return _result(s["step"], [], _first_change_line(steps, call_step, s["step"], var, before))
    return _result()


def no_stale_reference(trace, params):
    """Heuristic (stretch): a module-level variable still points at a node that used
    to be linked into the structure but has no incoming edge any more."""
    name = params["var_name"]
    had_parent, returned = set(), False
    for s in trace["steps"]:
        incoming = {e["to"] for e in s["edges"]}
        if s["depth"] == 1:
            rid = _ref(s["locals"].get(name))
            if returned and rid and rid in had_parent and rid not in incoming:
                return _result(s["step"], [rid])
            returned = False
        elif s["event"] == "return" and s["depth"] == 2:
            returned = True
        had_parent |= incoming
    return _result()


def _final_value(trace, name):
    """(step, value) of the last module-level snapshot where `name` exists, else None."""
    found = None
    for s in trace["steps"]:
        if s["depth"] == 1 and name in s["locals"]:
            found = (s["step"], s["locals"][name])
    return found


def variable_equals(trace, params):
    """At the end of the program, module-level variable var_name must equal `expected`."""
    name, want = params["var_name"], params["expected"]
    if not trace["steps"]:
        return _result()
    f = _final_value(trace, name)
    if f is None:
        return _result(trace["steps"][-1]["step"])  # never assigned
    return _result() if f[1] == want else _result(f[0])


def list_is_sorted(trace, params):
    """At the end of the program, the list in var_name must be sorted ascending."""
    name = params["var_name"]
    f = _final_value(trace, name) if trace["steps"] else None
    if f is None:
        return _result(trace["steps"][-1]["step"]) if trace["steps"] else _result()
    v = f[1]
    try:
        ok = isinstance(v, list) and all(a <= b for a, b in zip(v, v[1:]))
    except TypeError:
        ok = False
    return _result() if ok else _result(f[0])


# ---- registry --------------------------------------------------------------
CHECKS = {
    "is_bst": is_bst,
    "no_orphan_nodes": no_orphan_nodes,
    "state_restored_after_backtrack": state_restored_after_backtrack,
    "no_stale_reference": no_stale_reference,
    "variable_equals": variable_equals,
    "list_is_sorted": list_is_sorted,
}
CHECK_PARAMS = {
    "is_bst": ["root_var"],
    "no_orphan_nodes": ["root_var"],
    "state_restored_after_backtrack": ["var_name"],
    "no_stale_reference": ["var_name"],
    "variable_equals": ["var_name"],
    "list_is_sorted": ["var_name"],
}
CHECK_JSON_PARAMS = {"variable_equals": ["expected"]}  # any JSON value (string, number, bool, null, list)
CHECK_DESCRIPTIONS = {
    "is_bst": "The tree hanging off the root variable is always a valid binary search tree "
              "(in-order values strictly increasing). Params: {\"root_var\": name of the variable holding the root node}.",
    "no_orphan_nodes": "Every node created by the program stays reachable from the root variable "
                       "once a function call returns to module level (nothing is created and then lost). "
                       "Params: {\"root_var\": name of the module-level variable holding the root/head node}.",
    "state_restored_after_backtrack": "A variable (usually a list like path/current) has the same value after a recursive "
                                      "call returns as before it was made (choices are undone when backtracking). "
                                      "Params: {\"var_name\": name of the variable that must be restored}.",
    "no_stale_reference": "A module-level variable never keeps pointing at a node that was removed from the structure. "
                          "Params: {\"var_name\": name of the variable}.",
    "variable_equals": "A module-level variable ends the program holding a specific value (use for simple intents like "
                       "'x should be 5' or 'name is hania'). Params: {\"var_name\": variable name, "
                       "\"expected\": the exact JSON value it must hold, e.g. \"hania\", 5, true, [1,2,3]}.",
    "list_is_sorted": "A list variable ends the program sorted in ascending order (use for sorting algorithms). "
                      "Params: {\"var_name\": name of the list variable}.",
}


def validate_checks(checks, code=None):
    """Return a cleaned list of {"name","params"} or raise ValueError."""
    if not isinstance(checks, list):
        raise ValueError("checks must be a JSON array")
    out = []
    for c in checks:
        if not isinstance(c, dict) or c.get("name") not in CHECKS:
            raise ValueError("unknown check: %r" % (c.get("name") if isinstance(c, dict) else c))
        params = c.get("params")
        if not isinstance(params, dict):
            raise ValueError("check %s lacks params" % c["name"])
        for p in CHECK_PARAMS[c["name"]]:
            v = params.get(p)
            if not isinstance(v, str) or not v:
                raise ValueError("check %s needs string param %r" % (c["name"], p))
            if code is not None and not re.search(r"\b%s\b" % re.escape(v), code):
                raise ValueError("variable %r does not appear in the code" % v)
        clean = {p: params[p] for p in CHECK_PARAMS[c["name"]]}
        for p in CHECK_JSON_PARAMS.get(c["name"], []):
            if p not in params or not isinstance(params[p], (str, int, float, bool, list, type(None))):
                raise ValueError("check %s needs JSON param %r" % (c["name"], p))
            clean[p] = params[p]
        out.append({"name": c["name"], "params": clean})
    return out


def run_checks(trace, checks):
    """Run every check; return the earliest failure (dict incl. "name") or None."""
    best = None
    for c in checks:
        try:
            r = CHECKS[c["name"]](trace, c["params"])
        except Exception:
            log.exception("check %s crashed; treating as passed", c["name"])
            continue
        if not r["passed"] and (best is None or r["failing_step"] < best["failing_step"]):
            best = dict(r, name=c["name"], params=c["params"])
    return best


def runtime_error_failure(trace):
    """Pseudo-check: the user's code crashed. Fails at the last exception step."""
    if not trace.get("error") or not trace["steps"]:
        return None
    exc = [s["step"] for s in trace["steps"] if s["event"] == "exception"]
    step = exc[-1] if exc else trace["steps"][-1]["step"]
    return {"passed": False, "failing_step": step, "offending_nodes": [],
            "culprit_line": None, "name": "no_runtime_error"}