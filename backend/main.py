"""Step 4: FastAPI app. Run:  uvicorn main:app --port 8000"""
import logging
import os
from typing import Literal, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import pipeline
from demos import DEMOS

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("intenttrace")

app = FastAPI(title="IntentTrace")
origins = [
    o.strip().rstrip("/")
    for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


class AnalyzeRequest(BaseModel):
    code: str = Field(max_length=20000)
    intent: str = Field(max_length=1000)
    demo_id: Optional[Literal["bst_missing_link", "subsets_no_undo"]] = None


@app.get("/health")
def health():
    return {"status": "ok", "llm_configured": bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("LLM_BASE_URL"))}


@app.get("/demo/{demo_id}")
def get_demo(demo_id: str):
    if demo_id not in DEMOS:
        raise HTTPException(status_code=404, detail="unknown demo")
    return {"demo_id": demo_id, **DEMOS[demo_id]}


# Plain `def` (not async): tracing blocks for up to a few seconds, so FastAPI
# runs it in a worker thread instead of freezing the event loop.
@app.post("/analyze")
def analyze(req: AnalyzeRequest):
    try:
        return pipeline.analyze(req.code, req.intent, req.demo_id)
    except Exception:
        log.exception("analyze crashed")
        return pipeline.internal_error_response("Internal error while analyzing your code")


if __name__ == "__main__":  # `python main.py`; the guard also keeps tracer's spawn safe
    import uvicorn
    uvicorn.run("main:app", port=8000)
