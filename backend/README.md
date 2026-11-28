<div align="center">

# 🔍 IntentTrace

### Debug against what you *meant*, not just what you wrote.

An intent-aware Python debugger for students. Describe what your code should do in one sentence, and IntentTrace pinpoints the exact execution step where your code diverges from that intent, then coaches you toward the fix with four progressively revealing hints, instead of just giving you an answer without forcing you to think through AI chatbots.

**CYE 2026 · Innovation Sprint Hackathon · Track: EdTech**

[Live demo](#-links) · [Demo video](#-links) · [Pitch deck](#-links) · [How it differs](#-how-is-this-different-from-visualization-tools) · [Run locally](#-run-locally) · [Deployment guide](DEPLOYMENT.md)

</div>

---

## 🔗 Links

| | |
|---|---|
| 🌐 **Live app** | https://intent-trace-two.vercel.app/ |
| 🎬 **Demo video (≤ 2 min)** | https://youtu.be/hdWj_ky9Er8 |
| 📊 **Pitch deck** | [`docs/IntentTrace-Pitch.pdf`](docs/IntentTrace-Pitch.pdf) |
| ⚙️ **API health check** | https://intent-trace.onrender.com/health |

> The free-tier backend sleeps when idle, so the first request after a pause can take up to ~50 seconds to wake it. Open the live app once before testing.

---

## 🎯 The problem

Beginners rarely get stuck on syntax errors; the interpreter explains those. They get stuck on **logic bugs**: code that runs without crashing and silently produces the wrong result. A binary search tree that quietly loses a node, a backtracking function that leaks state between branches, a sort that stops one element early.

Today's options both fail learners:

- **Print statements and step debuggers** show *what happened*, but the student has to already know *what to look for*. A debugger can't tell you the tree stopped being a valid BST at step 14.
- **Asking an AI chatbot** often hands over the corrected code. The bug disappears, but so does the learning, and the answer can be a confident guess because the model never actually ran the program.

## 💡 Our solution

IntentTrace combines **real execution traces** with **natural-language intent**:

1. The student pastes Python code and describes, in plain English, what it should do.
2. We **actually run the code** and record every step: line, call depth, local variables, and the object graph of nodes and pointers.
3. An LLM translates the intent into **executable checks** (for example, "the tree is always a valid BST"). The LLM never decides what went wrong; it only maps words to checks.
4. Deterministic code evaluates those checks against the trace and finds the **earliest step where they fail**. The trace is the source of truth, so the diagnosis can't be hallucinated.
5. The UI jumps to that step and reveals **four hints, one at a time**: *Where → What to look at → Explanation → Suggested fix.* The student has to reach the fix themselves.

> **Design principle:** the LLM interprets and phrases; it never judges. Every diagnosis is backed by evidence from an execution the student can scrub through.

## ✨ Features

- **Intent-to-check translation:** one sentence of intent becomes machine-verifiable checks.
- **Step-by-step execution trace:** scrub forward and backward through every line of your program.
- **Divergence detection:** jumps straight to the first step where behavior violates intent and highlights the offending nodes.
- **Three synchronized views:** *Structure* (trees and linked lists as a live graph), *Variables* (lists, numbers, dicts for any code), and *Call tree* (recursion).
- **Progressive hints:** four levels that preserve the learning moment; the fix is the last thing revealed, behind a confirmation.
- **Reliable by design:** demos run with no network or API key; if the LLM is unavailable, template hints take over; every validated LLM response is cached for instant, deterministic repeat runs.
- **Runtime errors handled:** exceptions are reported at the exact step and line where they occur.
- **Built-in examples:** two verified demo bugs plus three custom-code examples (bubble sort off-by-one, linked list losing a node, sum skipping the first item).

## 🆚 How is this different from visualization tools?

Many tools show you what your code *did*. IntentTrace tells you where it stopped doing what you *meant*.

| | Code visualizers (e.g. Python Tutor) | Algorithm animators (e.g. VisuAlgo) | IDE debuggers (e.g. VS Code) | **IntentTrace** |
|---|:---:|:---:|:---:|:---:|
| Runs **your own** code | ✅ | ❌ preset algorithms | ✅ | ✅ |
| Knows **what you meant** | ❌ | ❌ | ❌ | ✅ |
| **Finds the failing step** for you | ❌ | ❌ | ❌ | ✅ |
| Teaches with **progressive hints** | ❌ | ❌ | ❌ | ✅ |

*Comparison reflects each tool's core, default behavior. With those tools the student still has to spot the bug alone; IntentTrace adds intent to the trace so the bug is located for them, and then coaches instead of giving the answer.*

## 🏗️ How it works

```mermaid
flowchart LR
    A["Student code<br/>+ intent sentence"] --> B["Tracer<br/>isolated subprocess,<br/>5 s timeout, 300-step cap"]
    A --> C["LLM: intent → checks<br/>(validated + cached)"]
    B --> D["Trace<br/>per-step locals +<br/>node/edge graph"]
    C --> E["Deterministic<br/>check engine"]
    D --> E
    E -->|"earliest failing step"| F["Hint writer<br/>LLM, or template fallback"]
    F --> G["React UI<br/>trace scrubber + graph<br/>+ 4 progressive hints"]
    D --> G
```

| Check | What it verifies |
|---|---|
| `is_bst` | The tree under a root variable is a valid BST at every step |
| `no_orphan_nodes` | Nodes that were created are never lost from the structure |
| `state_restored_after_backtrack` | A variable (e.g. `path`) is restored after a recursive call returns |
| `no_stale_reference` | A variable doesn't keep pointing at a removed node |
| `variable_equals` | A variable ends the program with the intended value |
| `list_is_sorted` | A list is sorted when the program finishes |
| *(runtime error)* | Any uncaught exception, reported at its exact step and line |

## 🎬 Quick demo walkthrough

1. Open the app. The **"BST missing link"** demo is preloaded: a binary search tree insert where the `else` branch forgets to assign the recursive result.
2. Click **Run**. The diagnosis banner says *"Divergence found at step N"*; the offending node floats, unattached, in the graph.
3. Click **Jump to step** and scrub the timeline to watch the node get created and then lost.
4. Reveal hints one at a time. Hint 1 says *where*, hint 4 gives the fix.
5. Try **"Subsets no undo"** (a backtracking bug) or switch the middle panel to **Variables** / **Call tree**.
6. Paste your own code, describe its intent, and run it. This path uses the LLM and needs an API key on the server.

## 🧰 Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite 5, Tailwind CSS 3, Monaco Editor, Cytoscape.js + dagre |
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic |
| Execution tracing | Python `sys.settrace` inside an isolated `multiprocessing` (spawn) subprocess |
| AI | Anthropic Claude API (default) or any OpenAI-compatible endpoint (e.g. Google Gemini) |
| Hosting | Render (API) + Vercel (frontend) |

## 🚀 Run locally

**Prerequisites:** Python 3.11+ and Node.js 18+.

### Windows, one click

```bat
start-all.bat
```

This creates the Python virtual environment, installs dependencies, starts the backend on port 8000 and the frontend on port 5173, and opens the browser.

### macOS / Linux / manual (two terminals)

**Terminal 1: backend**

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# optional, only needed for custom code; the demos work without it:
export ANTHROPIC_API_KEY=your-key
uvicorn main:app --port 8000
```

**Terminal 2: frontend**

```bash
cd frontend
npm install
npm run dev                        # http://localhost:5173
```

Verify the API at <http://localhost:8000/health>. `llm_configured: true` means custom code will be analyzed by the LLM.

### Configuration

All configuration is through environment variables. See [`.env.example`](.env.example).

| Variable | Purpose | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | Enables LLM features with Claude | *(unset: demos + fallback only)* |
| `INTENTTRACE_MODEL` | Claude model name | `claude-sonnet-5-5` |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | Use an OpenAI-compatible provider (e.g. Gemini) instead of Claude | *(unset)* |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `DEMO_LLM_HINTS` | Set to `1` to have the LLM write hints for the demos | off |
| `VITE_API_BASE` *(frontend, build-time)* | Backend URL | `http://localhost:8000` |
| `VITE_USE_MOCK` *(frontend)* | `true` runs the UI on canned data with no backend | `false` |

## 🔌 API

| Endpoint | Description |
|---|---|
| `GET /health` | Status and whether an LLM is configured |
| `GET /demo/{bst_missing_link \| subsets_no_undo}` | Returns the demo's `code` and `intent` |
| `POST /analyze` | Body `{code, intent, demo_id}`. Returns `trace`, `checks`, `failing_step`, `failing_check`, `offending_nodes`, exactly 4 `hints`, and `source` (`llm` or `fallback`) |

Interactive docs are served at `/docs` (FastAPI's built-in Swagger UI).

## 🧪 Tests

```bash
cd backend
python run_all.py        # 27 tests, no pytest required
```

> Run `run_all.py` rather than bare `pytest`. `test_key.py` and `test_models.py` are manual helpers that call a live LLM provider.

## ☁️ Deployment

The API runs on **Render** and the frontend on **Vercel**. Step-by-step instructions are in [**DEPLOYMENT.md**](DEPLOYMENT.md).

## 🤖 AI tools, APIs and libraries used (disclosure)

### AI tools and external APIs

| Tool / API | Used for |
|---|---|
| **Anthropic Claude API** | Runtime: translating intent into checks and writing hints for custom code |
| **Google Gemini API** *(optional, OpenAI-compatible endpoint)* | Runtime alternative to Claude, selectable through environment variables |
| **Claude (Anthropic)** as an AI coding assistant | Development support during the build; all code was reviewed and integrated by the team |
| **Google Fonts** (Sora, JetBrains Mono) | UI typography (SIL Open Font License) |
| **jsDelivr CDN** | Monaco Editor loads its editor assets from this CDN at runtime (default behavior of `@monaco-editor/react`) |
| **cdnjs** | Cytoscape.js for the lightweight standalone page `backend/index.html` |

### Backend libraries (`backend/requirements.txt`)

| Library | License | Purpose |
|---|---|---|
| FastAPI | MIT | HTTP API |
| Uvicorn | BSD-3 | ASGI server |
| Pydantic | MIT | Request validation |
| pytest, httpx | MIT / BSD-3 | Testing only |

The tracer, check engine, pipeline and LLM client use only the **Python standard library** (`sys.settrace`, `multiprocessing`, `urllib`, `json`, `hashlib`).

### Frontend libraries (`frontend/package.json`)

| Library | License | Purpose |
|---|---|---|
| React / React DOM | MIT | UI framework |
| Vite + `@vitejs/plugin-react` | MIT | Build tooling |
| Tailwind CSS, PostCSS, Autoprefixer | MIT | Styling |
| `@monaco-editor/react` (Monaco) | MIT | Code editor |
| Cytoscape.js, `cytoscape-dagre` | MIT | Graph rendering and layout |

##  Originality statement

IntentTrace was designed and built by our team during the hackathon build window (Nov 17-28, 2026). The tracer, check engine, intent-to-check pipeline, hint system and UI are original work. The commit history reflects the actual development timeline. All third-party services, libraries and AI tools are disclosed above.

## 👥 Team

| Member | Role | Main contributions |
|---|---|---|
| **Zainab Waqas Khan** ([@github-handle](https://github.com/Zainabwaqas100)) | Backend & AI | Execution tracer, check engine, LLM pipeline, FastAPI, tests |
| **Hania Farooq** ([@github-handle](https://github.com/hania-f)) | Frontend & UX | React UI, graph/variable/call-tree views, hint experience, deployment, docs |

## ⚠️ Security notes and known limitations

- **Code execution.** IntentTrace runs user-submitted Python to trace it. Execution happens in a separate subprocess with a 5-second timeout, a 300-step cap, a stripped environment (server API keys are not visible to the traced code), and input size limits, and the container runs as a non-root user. It is **not a full sandbox**. For a production service, run each trace in a locked-down container or microVM with no network access.
- **Scope.** Deep object-graph visualization targets trees and linked lists; other code falls back to the Variables and Call-tree views.
- **LLM dependence.** Custom-code intent mapping needs an LLM key. Without one, the app still traces and reports runtime errors, and the demos work fully offline.

## 🗺️ Roadmap

- Sandboxed execution (gVisor/Firecracker) for a safe public service
- More data-structure visualizations (graphs, heaps, hash tables) and more intent checks
- Support for JavaScript and Java
- Instructor mode: assignment-level intents and class-wide insight into common misconceptions
- Urdu-language hints for learners across Pakistan

## 📄 License

Released under the MIT License. See [`LICENSE`](LICENSE).
