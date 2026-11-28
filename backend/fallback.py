"""Step 3: everything that works with no LLM.

ctx passed to the hint functions: {"step", "line", "culprit_line", "labels", "error"}
  step/line   = failing trace step and the line executing at it
  culprit_line = line where the problem originates (best effort, may be None)
  labels      = labels of the offending nodes (may be empty)
"""

DEMO_CHECKS = {
    "bst_missing_link": [
        {"name": "no_orphan_nodes", "params": {"root_var": "root"}},
        {"name": "is_bst", "params": {"root_var": "root"}},
    ],
    "subsets_no_undo": [
        {"name": "state_restored_after_backtrack", "params": {"var_name": "path"}},
    ],
}

# Which failing check the prewritten demo hints are written for.
DEMO_EXPECTED = {"bst_missing_link": "no_orphan_nodes",
                 "subsets_no_undo": "state_restored_after_backtrack"}

DEMO_HINTS = {
    "bst_missing_link": [
        "Something goes wrong around step {step}, near line {line}. Compare the tree you expect with the tree the trace shows at that step.",
        "Inspect the pointer `root.right` and the recursive call on line {culprit}. Step through the trace and watch whether the newest node ever gets an incoming edge.",
        "The call on line {culprit} creates a node and returns it, but its return value is thrown away, so nothing stores it in `root.right`. The new node {labels}is never reachable from `root`, even though the left branch handles this correctly.",
        "Assign the result of the recursive call back to the pointer: use `root.right = insert(root.right, val)`, mirroring what the left branch already does.",
    ],
    "subsets_no_undo": [
        "Something goes wrong around step {step}, near line {line}. The state after a recursive call isn't what the backtracking pattern expects.",
        "Inspect the variable `path` when the recursive call starts and when it returns. Look at line {culprit}, where it first changes.",
        "`path.append(...)` on line {culprit} adds a choice before recursing, but nothing removes it afterwards. When the call returns, `path` still contains that choice, so every later branch starts from a polluted path and the subsets come out wrong.",
        "After the first recursive call returns, undo the choice: call `path.pop()` before exploring the second branch (the \"skip this element\" call).",
    ],
}

# Generic per-check templates, used when there is no LLM and no demo hints.
TEMPLATES = {
    "is_bst": [
        "Something goes wrong around step {step}, near line {line}. The tree's ordering is broken by that point.",
        "Inspect the nodes labelled {labels_or_tree} and compare each one with its left and right children at step {step}.",
        "At step {step} a node ended up on the wrong side of an ancestor, so an in-order walk of the tree is no longer sorted. That usually means a comparison or a left/right assignment is the wrong way round.",
        "Check the comparison that decides between going left and going right, and make sure smaller values go left and larger values go right everywhere in the code.",
    ],
    "no_orphan_nodes": [
        "Something goes wrong around step {step}, near line {line}. A node you created isn't part of your structure.",
        "Inspect the code around line {culprit}: follow the node that gets created and check which pointer is supposed to store it.",
        "A node {labels}was created but no pointer from the root leads to it, so it is lost. This typically happens when a function returns a new node and the caller doesn't assign it anywhere.",
        "Make sure every place that creates or returns a node stores it, for example by assigning the call's result to the parent's pointer.",
    ],
    "state_restored_after_backtrack": [
        "Something goes wrong around step {step}, near line {line}. The state after a recursive call isn't what it was before.",
        "Inspect the variable `{var}` when each recursive call starts and when it returns. Look at line {culprit}, where it first changes.",
        "`{var}` is changed on line {culprit} before recursing and never changed back, so the choice leaks into every later branch of the search.",
        "Undo each change to `{var}` after the recursive call that depends on it (for a list, remove the item you added), so it is restored before the next branch.",
    ],
    "variable_equals": [
        "Something is off at the end of the run (step {step}, near line {line}): `{var}` doesn't hold the value you intended.",
        "Look at every line that assigns to `{var}`, and at the value it holds when the program finishes.",
        "`{var}` ends up with a different value than your intent says, or it is never assigned at all (check spelling and which line sets it last).",
        "Make the last assignment to `{var}` produce exactly the value you intended, and check for typos in the name or the value.",
    ],
    "list_is_sorted": [
        "Something goes wrong around step {step}, near line {line}: the list `{var}` is not sorted when the program ends.",
        "Watch `{var}` in the Variables panel while the sorting loops run and see where elements stop being swapped or moved correctly.",
        "The loops or comparisons that should put `{var}` in order finish without fully sorting it, often an off-by-one in a loop range or a comparison pointing the wrong way.",
        "Check the loop bounds and the comparison direction, and make sure every pass covers all elements that can still be out of place.",
    ],
    "no_stale_reference": [
        "Something goes wrong around step {step}, near line {line}. A variable points at something that is no longer in your structure.",
        "Inspect the variable `{var}` and compare it with the nodes the structure currently contains.",
        "`{var}` still references a node that was unlinked from the structure, so using it later touches a node that is no longer part of the data.",
        "After removing a node, reassign or clear `{var}` so it doesn't keep pointing at the removed node.",
    ],
}


def _fmt(text, ctx, var=""):
    labels = ctx.get("labels") or []
    return text.format(
        step=ctx["step"], line=ctx["line"],
        culprit=ctx.get("culprit_line") or ctx["line"],
        labels=("(%s) " % ", ".join(map(str, labels))) if labels else "",
        labels_or_tree=", ".join(map(str, labels)) if labels else "around the failing step",
        var=var)


def hints_for(demo_id, check_name, params, ctx):
    """4 hints from the prewritten demo set, else from the generic template."""
    if demo_id in DEMO_HINTS and DEMO_EXPECTED[demo_id] == check_name:
        texts = DEMO_HINTS[demo_id]
    else:
        texts = TEMPLATES.get(check_name) or TEMPLATES["no_orphan_nodes"]
    var = next(iter((params or {}).values()), "")
    return [_fmt(t, ctx, var) for t in texts]


def error_hints(error, step=None, line=None):
    where = " (around step %d, line %d)" % (step, line) if step is not None and line else ""
    return [
        "Your code stopped with an error before it could finish%s: %s" % (where, error),
        "Look at the line number in the error and at the variables used on that line.",
        "Python raised this because the operation on that line isn't valid for the values the variables hold at that point (for example None, a wrong type, or an index out of range).",
        "Fix the error first, then analyze again: once the code runs to the end we can check it against your intent.",
    ]


def all_good_hints(n_checks, truncated=False):
    note = " The trace was cut off before the program finished, so later steps were not checked." if truncated else ""
    return [
        "None of the %d check(s) failed in the trace.%s" % (n_checks, note),
        "If the behavior still looks wrong to you, describe what you expect more precisely (name the variables or structure involved).",
        "It's also possible the bug is in something these checks don't cover; try adding a second sentence to your intent about it.",
        "Re-run with a more specific intent and we'll look for that instead.",
    ]


def intent_failed_hints():
    return [
        "We couldn't turn your description into checks we can run.",
        "Try naming the data structure or variable that should behave a certain way (for example: \"the tree root `root` should always stay a valid binary search tree\").",
        "Say what must stay true while the code runs, not just what the function is called.",
        "Edit the intent to be more specific and analyze again. If you're trying the demos, pick one from the demo menu.",
    ]