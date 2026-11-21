"""Application web (FastAPI) : page de démonstration + API. Point d'entrée détecté par Vercel."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

# Sur Vercel, seul /tmp est accessible en écriture : LlamaIndex y met ses caches (nltk, tiktoken).
if os.environ.get("VERCEL"):
    os.environ.setdefault("LLAMA_INDEX_CACHE_DIR", "/tmp/llama_index")

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from secure_rag.answer import ask
from secure_rag.index import SecureIndex
from secure_rag.ingest import load_nodes

ROOT = Path(__file__).parent
DOCS = Path(os.environ.get("RAG_DOCS_DIR", ROOT / "exemples" / "docs"))
ROLES = ["public", "technique", "rh", "admin", "invite"]

app = FastAPI(title="Assistant RAG sécurisé", version="0.2.0")


@lru_cache(maxsize=1)
def get_index() -> SecureIndex:
    return SecureIndex(load_nodes(DOCS))


class Question(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    role: str = Field(default="public")


class Reply(BaseModel):
    answer: str
    sources: list[str]
    warnings: list[str]
    mode: str


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return (ROOT / "secure_rag" / "static" / "index.html").read_text(encoding="utf-8")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "extraits": len(get_index().nodes), "llm": bool(os.environ.get("ANTHROPIC_API_KEY"))}


@app.post("/api/ask", response_model=Reply)
def api_ask(q: Question) -> Reply:
    if q.role not in ROLES:
        raise HTTPException(status_code=400, detail=f"Rôle inconnu. Rôles possibles : {', '.join(ROLES)}")
    r = ask(get_index(), q.question, role=q.role)
    return Reply(answer=r.text, sources=r.sources, warnings=r.warnings, mode=r.mode)
