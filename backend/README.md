# IntentTrace backend

Paste Python + a sentence of intent -> we trace the run, turn the intent into executable
checks, find the first failing trace step, and return 4 progressively revealing hints.
The trace is the source of truth; the LLM only maps intent -> checks and phrases hints.

## Run
```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...      # optional: demos work without it
uvicorn main:app --port 8000             # CORS allows http://localhost:5173
```

## Endpoints
- `GET /health`
- `GET /demo/{bst_missing_link|subsets_no_undo}` -> `{demo_id, code, intent}`
- `POST /analyze` `{code, intent, demo_id|null}` -> trace, checks, failing_step, failing_check,
  offending_nodes, hints (always 4), source (`llm` | `fallback`)

```bash
curl -s localhost:8000/demo/bst_missing_link | python -c "import sys,json; d=json.load(sys.stdin); d['demo_id']='bst_missing_link'; print(json.dumps(d))" \
  | curl -s -X POST localhost:8000/analyze -H 'content-type: application/json' -d @- | python -m json.tool | head -40
```

## Files
| file | job |
|---|---|
| `tracer.py` | run code in a subprocess, record per-step locals + node/edge graph |
| `checks.py` | deterministic checks (`is_bst`, `no_orphan_nodes`, `state_restored_after_backtrack`, `no_stale_reference`) |
| `fallback.py` | demo checks + prewritten hints, generic hint templates, error messages |
| `llm.py` | Claude calls (intent->checks, hints), validation, 1 retry, `cache.json` |
| `pipeline.py` | the whole /analyze flow (no FastAPI import, so it's easy to test) |
| `main.py` | FastAPI wiring |

## Behaviour worth knowing
- `step` is 0-based and equals the index into `trace.steps`.
- With `demo_id` set, checks AND hints are hardcoded: no LLM, no network, instant.
  Set `DEMO_LLM_HINTS=1` to have Claude write the demo hints instead (cached after first call).
- Crashing user code is reported as `failing_check: "no_runtime_error"` at the exception step.
- Nodes that were created but are no longer reachable stay in `trace.steps[].nodes` (floating,
  no incoming edge) so the UI can highlight `offending_nodes`. Switch off: `SHOW_ORPHANS` in `tracer.py`.
- Env: `INTENTTRACE_MODEL` (default `claude-sonnet-5-5`), `INTENTTRACE_CACHE` (cache path).
- User code runs via `exec` in a child process with a timeout. It is NOT sandboxed: don't expose publicly.

## Tests
```bash
python tests/run_all.py      # no pytest needed (HTTP tests are skipped without fastapi/httpx)
pytest tests                 # full suite
```
