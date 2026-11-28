"""Step 1: run user code in a subprocess and record a step-by-step trace.

Trace format matches the API contract. Notes:
  * `step` is 0-based and equals the index in trace["steps"].
  * `depth` = number of user frames on the stack (module level == 1).
  * SHOW_ORPHANS: also include nodes that were created but are no longer
    reachable from any variable, so the UI can highlight a floating node.
"""
import builtins
import contextlib
import io
import math
import multiprocessing
import queue
import sys
import time
import types

PRIMS = (int, float, str, bool, type(None))
USER_FILE = "<user>"
MAX_WALK_DEPTH = 20
SHOW_ORPHANS = True
CO_OPTIMIZED = 0x1
_SKIP_FUNCS = {"<listcomp>", "<dictcomp>", "<setcomp>", "<genexpr>"}
_NOT_VARS = (types.FunctionType, types.BuiltinFunctionType, types.MethodType,
             types.ModuleType, type)


class _Stop(BaseException):
    """Raised from the trace hook to stop at max_steps (BaseException so user
    `except Exception` can't swallow it)."""


def _traced(frame):
    c = frame.f_code
    if c.co_filename != USER_FILE or c.co_name in _SKIP_FUNCS:
        return False
    if c.co_name != "<module>" and not (c.co_flags & CO_OPTIMIZED):
        return False  # class body: noise
    return True


class Tracer:
    def __init__(self, max_steps, user_module="__main__"):
        self.max_steps = max_steps
        self.mod = user_module
        self.steps = []
        self.truncated = False
        self.ids = {}            # id(obj) -> "n<k>"
        self.keep = []           # keep objects alive so id() is never reused
        self.created = []        # cumulative ids of objects whose __init__ returned
        self.created_objs = []

    # ---- identity / classification -------------------------------------
    def nid(self, o):
        k = id(o)
        if k not in self.ids:
            self.ids[k] = "n%d" % (len(self.ids) + 1)
            self.keep.append(o)
        return self.ids[k]

    def is_user(self, o):
        return (type(o).__module__ == self.mod and hasattr(o, "__dict__")
                and not isinstance(o, _NOT_VARS))

    # ---- value snapshots -----------------------------------------------
    def val(self, o, d=0):
        if isinstance(o, float) and not math.isfinite(o):
            return str(o)
        if isinstance(o, str):
            return o[:200]
        if isinstance(o, PRIMS):
            return o
        if self.is_user(o):
            return {"ref": self.nid(o)}
        if d < 4:
            if isinstance(o, (list, tuple)):
                return [self.val(x, d + 1) for x in o[:50]]
            if isinstance(o, (set, frozenset)):
                return sorted((self.val(x, d + 1) for x in list(o)[:50]), key=repr)
            if isinstance(o, dict):
                return {str(k): self.val(v, d + 1) for k, v in list(o.items())[:50]}
        return "<%s>" % type(o).__name__

    def locals_of(self, frame):
        out = {}
        for k, v in dict(frame.f_locals).items():
            if k.startswith("__") or isinstance(v, _NOT_VARS):
                continue
            out[k] = self.val(v)
        return out

    # ---- graph snapshot --------------------------------------------------
    def objs_in(self, v, d=0):
        if self.is_user(v):
            yield v
        elif d < 3 and isinstance(v, (list, tuple, set, frozenset)):
            for x in list(v)[:50]:
                yield from self.objs_in(x, d + 1)
        elif d < 3 and isinstance(v, dict):
            for x in list(v.values())[:50]:
                yield from self.objs_in(x, d + 1)

    def graph(self, frame):
        roots, f = [], frame
        while f:                              # ALL frames in the stack
            if _traced(f):
                for k, v in dict(f.f_locals).items():
                    if not k.startswith("__"):
                        roots.extend(self.objs_in(v))
            f = f.f_back
        if SHOW_ORPHANS:
            roots.extend(self.created_objs)

        nodes, edges, seen = [], [], set()

        def walk(o, d):
            nid = self.nid(o)
            if nid in seen:
                return
            seen.add(nid)
            fields = {}
            entry = {"id": nid, "type": type(o).__name__, "label": "", "fields": fields}
            nodes.append(entry)
            for k, v in list(vars(o).items()):
                if k.startswith("__"):
                    continue
                if self.is_user(v):
                    if d < MAX_WALK_DEPTH:
                        edges.append({"from": nid, "to": self.nid(v), "label": k})
                        walk(v, d + 1)
                elif isinstance(v, (list, tuple)) and any(self.is_user(x) for x in v):
                    for x in v:
                        if self.is_user(x) and d < MAX_WALK_DEPTH:
                            edges.append({"from": nid, "to": self.nid(x), "label": k})
                            walk(x, d + 1)
                else:
                    fields[k] = self.val(v)
            entry["label"] = str(fields["val"]) if "val" in fields else type(o).__name__

        for o in roots:
            walk(o, 0)
        nodes.sort(key=lambda n: int(n["id"][1:]))
        return nodes, edges

    # ---- trace hooks -------------------------------------------------------
    def mark_created(self, frame):
        c = frame.f_code
        if not c.co_argcount:
            return
        obj = frame.f_locals.get(c.co_varnames[0])
        if obj is not None and self.is_user(obj):
            nid = self.nid(obj)
            if nid not in self.created:
                self.created.append(nid)
                self.created_objs.append(obj)

    def record(self, frame, event):
        if len(self.steps) >= self.max_steps:
            self.truncated = True
            raise _Stop()
        if event == "return" and frame.f_code.co_name == "__init__":
            self.mark_created(frame)
        nodes, edges = self.graph(frame)
        depth, f = 0, frame
        while f:
            depth += _traced(f)
            f = f.f_back
        self.steps.append({
            "step": len(self.steps), "line": frame.f_lineno or 1, "event": event,
            "func": frame.f_code.co_name, "depth": depth,
            "locals": self.locals_of(frame), "nodes": nodes, "edges": edges,
            "created_ids": list(self.created),
        })

    def global_trace(self, frame, event, arg):
        if not _traced(frame):
            return None
        self.record(frame, "call")
        return self.local_trace

    def local_trace(self, frame, event, arg):
        if event in ("line", "return", "exception"):
            self.record(frame, event)
        return self.local_trace


# ---- subprocess side ------------------------------------------------------
def _error_text(e):
    line = getattr(e, "lineno", None) if isinstance(e, SyntaxError) else None
    tb = e.__traceback__
    while tb:
        if tb.tb_frame.f_code.co_filename == USER_FILE:
            line = tb.tb_lineno
        tb = tb.tb_next
    if isinstance(e, SyntaxError):  # str(e) already contains the line
        return "SyntaxError: %s" % e.msg + (" (line %d)" % line if line else "")
    return "%s: %s%s" % (type(e).__name__, e, " (line %d)" % line if line else "")


def _worker(code, max_steps, q):
    result = {"steps": [], "truncated": False, "error": None}
    t = Tracer(max_steps)
    g = {"__name__": "__main__", "__builtins__": builtins}
    sys.stdin = io.StringIO("")
    try:
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            try:
                compiled = compile(code, USER_FILE, "exec")
                sys.settrace(t.global_trace)
                try:
                    exec(compiled, g)
                finally:
                    sys.settrace(None)
            except _Stop:
                pass
            except BaseException as e:  # user code errors, SystemExit, ...
                result["error"] = _error_text(e)
    except BaseException as e:  # tracer bug: still return a valid shape
        result["error"] = "Tracer failure: %s: %s" % (type(e).__name__, e)
    result["steps"], result["truncated"] = t.steps, t.truncated
    q.put(result)


# ---- public API -------------------------------------------------------------
def _fail(msg):
    return {"steps": [], "truncated": False, "error": msg}


def run_and_trace(code, max_steps=300, timeout=5):
    """Always returns {"steps", "truncated", "error"}; never raises."""
    try:
        ctx = multiprocessing.get_context("spawn")
        q = ctx.Queue()
        p = ctx.Process(target=_worker, args=(code, max_steps, q), daemon=True)
        p.start()
        deadline, result = time.monotonic() + timeout, None
        while result is None:
            try:
                result = q.get(timeout=0.1)
            except queue.Empty:
                if time.monotonic() > deadline:
                    result = _fail("Timed out after %ss (infinite loop?)" % timeout)
                elif not p.is_alive():
                    try:
                        result = q.get(timeout=0.3)
                    except queue.Empty:
                        result = _fail("Code crashed the runner process")
        if p.is_alive():
            p.terminate()
        p.join(1)
        return result
    except Exception as e:
        return _fail("Tracer failure: %s: %s" % (type(e).__name__, e))


if __name__ == "__main__":
    import json
    from demos import DEMOS

    for demo_id, demo in DEMOS.items():
        t = run_and_trace(demo["code"])
        if "--json" in sys.argv:
            print(json.dumps(t, indent=2))
            continue
        print("== %s: %d steps, truncated=%s, error=%s"
              % (demo_id, len(t["steps"]), t["truncated"], t["error"]))
        for s in t["steps"]:
            print("%3d L%-2d %-9s d%d %-10s %s nodes=%d created=%s" % (
                s["step"], s["line"], s["event"], s["depth"], s["func"],
                json.dumps(s["locals"]), len(s["nodes"]), s["created_ids"]))
        last = t["steps"][-1]
        print("-- final nodes:", [(n["id"], n["label"]) for n in last["nodes"]])
        print("-- final edges:", [(e["from"], e["label"], e["to"]) for e in last["edges"]])
