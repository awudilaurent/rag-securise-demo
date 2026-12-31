"""Application web (FastAPI) : page de démonstration + API. Point d'entrée détecté par Vercel."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

# Sur Vercel, seul /tmp est accessible en écriture : LlamaIndex y met ses caches (nltk, tiktoken).
ON_VERCEL = bool(os.environ.get("VERCEL"))
if ON_VERCEL:
    os.environ.setdefault("LLAMA_INDEX_CACHE_DIR", "/tmp/llama_index")

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from secure_rag.answer import ask
from secure_rag.attacks import run_attacks
from secure_rag.audit import AuditLog
from secure_rag.auth import SESSION_SECONDS, Auth, User, load_secret
from secure_rag.index import SecureIndex
from secure_rag.ingest import load_nodes
from secure_rag.limits import RateLimiter

ROOT = Path(__file__).parent
DOCS = Path(os.environ.get("RAG_DOCS_DIR", ROOT / "exemples" / "docs"))
STATIC = ROOT / "secure_rag" / "static"
COOKIE = "session"
MAX_BODY = 4096
LOGIN_LIMIT = 5
AUDIT_ROLES = {"securite", "admin"}

HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
    "connect-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}

auth = Auth(ROOT / "exemples" / "comptes.json", load_secret())
audit = AuditLog()
login_limiter = RateLimiter(LOGIN_LIMIT, 300)
api_limiter = RateLimiter(40, 60)

# Documentation interactive désactivée : elle décrirait toute l'API à un attaquant.
app = FastAPI(title="Assistant documentaire sécurisé", version="1.0.0", docs_url=None, redoc_url=None, openapi_url=None)


@lru_cache(maxsize=1)
def get_index() -> SecureIndex:
    return SecureIndex(load_nodes(DOCS))


def client_id(request: Request) -> str:
    # x-real-ip est écrit par Vercel. Ailleurs, un visiteur pourrait l'inventer : on l'ignore.
    ip = request.headers.get("x-real-ip") if ON_VERCEL else None
    return auth.pseudonym(ip or (request.client.host if request.client else "inconnu"))


def check_post(request: Request) -> Response | None:
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc != request.headers.get("host"):
        audit.add("origine_refusee", client=client_id(request))
        return JSONResponse({"detail": "Origine refusée."}, 403)
    length = request.headers.get("content-length", "")
    if not length.isdigit() or int(length) > MAX_BODY:
        return JSONResponse({"detail": "Requête trop volumineuse ou de taille inconnue."}, 413)
    if not api_limiter.allow(client_id(request)):
        audit.add("limite_atteinte", detail="API", client=client_id(request))
        return JSONResponse({"detail": "Trop de requêtes. Réessayez dans une minute."}, 429)
    return None


@app.middleware("http")
async def protect(request: Request, call_next):
    response = (check_post(request) if request.method == "POST" else None) or await call_next(request)
    response.headers.update(HEADERS)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


def current_user(request: Request) -> User:
    user = auth.verify(request.cookies.get(COOKIE))
    if user is None:
        raise HTTPException(401, "Connexion requise.")
    return user


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Credentials(Strict):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=128)


class Question(Strict):
    question: str = Field(min_length=3, max_length=500)


class Reply(BaseModel):
    answer: str
    sources: list[str]
    warnings: list[str]
    mode: str


def profile(user: User) -> dict:
    return {"username": user.username, "label": user.label, "role": user.role, "journal": user.role in AUDIT_ROLES}


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/login")
def login(c: Credentials, request: Request, response: Response) -> dict:
    client = client_id(request)
    key = f"{client}:{c.username}"
    # On ne journalise que des identifiants connus : un visiteur peut taper son mot de passe dans le mauvais champ.
    known = c.username if auth.user(c.username) else "(inconnu)"
    if not login_limiter.allow(key):
        audit.add("limite_atteinte", known, "Connexion", client)
        raise HTTPException(429, "Trop de tentatives. Réessayez dans 5 minutes.")
    user = auth.login(c.username, c.password)
    if user is None:
        audit.add("connexion_echouee", known, client=client)
        raise HTTPException(401, "Identifiant ou mot de passe incorrect.")
    login_limiter.reset(key)
    secure = ON_VERCEL or request.url.scheme == "https"
    response.set_cookie(COOKIE, auth.issue(user), max_age=SESSION_SECONDS, httponly=True, secure=secure, samesite="strict")
    audit.add("connexion", user.username, client=client)
    return profile(user)


@app.post("/api/logout")
def logout(request: Request, response: Response, user: User = Depends(current_user)) -> dict:
    response.delete_cookie(COOKIE)
    audit.add("deconnexion", user.username, client=client_id(request))
    return {"status": "ok"}


@app.get("/api/me")
def me(user: User = Depends(current_user)) -> dict:
    return profile(user)


@app.post("/api/ask", response_model=Reply)
def api_ask(q: Question, request: Request, user: User = Depends(current_user)) -> Reply:
    client = client_id(request)
    r = ask(get_index(), q.question, role=user.role)
    if r.mode == "bloque":
        audit.add("injection_question", user.username, client=client)
    else:
        audit.add("question", user.username, f"{len(r.sources)} source(s)", client)
        # Le visiteur n'apprend pas que le document existe ; seul le journal garde la trace.
        denied = get_index().denied_source(q.question, user.role) if r.mode == "aucun" else None
        if denied:
            audit.add("acces_refuse", user.username, denied, client)
        for w in r.warnings:
            audit.add("document_piege", user.username, w.split(" : ", 1)[1], client)
    return Reply(answer=r.text, sources=r.sources, warnings=r.warnings, mode=r.mode)


@app.post("/api/attaques")
def attacks(user: User = Depends(current_user)) -> list[dict]:
    return run_attacks(get_index(), auth, Question, LOGIN_LIMIT)


@app.get("/api/journal")
def journal(user: User = Depends(current_user)) -> dict:
    if user.role not in AUDIT_ROLES:
        raise HTTPException(403, "Réservé à l'équipe sécurité.")
    return audit.report()


app.mount("/static", StaticFiles(directory=STATIC), name="static")
