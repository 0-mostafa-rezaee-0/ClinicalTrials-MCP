"""Small web app: one page where you type a question and see the agent's answer and every tool call.

The agent reaches the tools through an MCP client session (in-process), the same protocol an
external client uses.

Run:
    uvicorn trials_mcp.web:app --reload        # then open http://127.0.0.1:8000
"""

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import __version__
from .agent import in_memory_agent
from .server import client

STATIC = Path(__file__).with_name("static")

app = FastAPI(title="ClinicalTrials MCP agent", version=__version__)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=300)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "mode": "offline sample data" if client().offline else "live ClinicalTrials.gov API"}


@app.post("/api/ask")
async def ask(req: AskRequest) -> dict:
    try:
        async with in_memory_agent() as agent:
            return (await agent.ask(req.question)).to_dict()
    except Exception as exc:  # keep the page usable when the registry is down
        raise HTTPException(status_code=502, detail=f"Agent failed: {exc}") from exc


@app.get("/api/ask")
async def ask_get(question: str = Query(min_length=3, max_length=300)) -> dict:
    """Same as POST, so a question can be shared as a link: /api/ask?question=asthma+trials+in+Ohio"""
    return await ask(AskRequest(question=question))


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC / "index.html")
