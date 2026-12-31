"""Connexion : mots de passe hachés (scrypt), jeton de session signé (HMAC), rôle toujours lu côté serveur."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path

SESSION_SECONDS = 30 * 60
MIN_SECRET = 32
_SCRYPT = {"n": 2**14, "r": 8, "p": 1}


@dataclass(frozen=True)
class User:
    username: str
    label: str
    role: str


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    return f"{salt.hex()}${hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT).hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, _ = stored.split("$")
    return hmac.compare_digest(hash_password(password, bytes.fromhex(salt)), stored)


def load_secret() -> bytes:
    value = os.environ.get("SESSION_SECRET", "")
    if value and len(value) < MIN_SECRET:
        raise RuntimeError(f"SESSION_SECRET doit contenir au moins {MIN_SECRET} caractères.")
    # Sans secret configuré, un secret aléatoire : les sessions ne survivent pas à un redémarrage.
    return value.encode() if value else secrets.token_bytes(32)


class Auth:
    def __init__(self, accounts_file: str | Path, secret: bytes):
        self._accounts = json.loads(Path(accounts_file).read_text(encoding="utf-8"))
        self._secret = secret
        self._dummy = hash_password(secrets.token_hex(16))

    def user(self, username: str) -> User | None:
        a = self._accounts.get(username)
        return User(username, a["label"], a["role"]) if a else None

    def login(self, username: str, password: str) -> User | None:
        # Même calcul si le compte n'existe pas : le temps de réponse ne révèle pas les identifiants valides.
        stored = self._accounts.get(username, {}).get("password_hash", self._dummy)
        ok = check_password(password, stored)
        return self.user(username) if ok else None

    def _sign(self, body: str) -> str:
        return hmac.new(self._secret, body.encode(), hashlib.sha256).hexdigest()

    def issue(self, user: User, now: float | None = None) -> str:
        # Le rôle n'est pas dans le jeton : il est relu dans les comptes à chaque requête.
        payload = {"sub": user.username, "exp": int((now or time.time()) + SESSION_SECONDS)}
        body = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
        return f"{body}.{self._sign(body)}"

    def verify(self, token: str | None) -> User | None:
        try:
            body, signature = (token or "").split(".")
            if not hmac.compare_digest(self._sign(body).encode(), signature.encode()):
                return None
            payload = json.loads(base64.urlsafe_b64decode(body))
            return self.user(payload["sub"]) if payload["exp"] > time.time() else None
        except (ValueError, KeyError):
            return None

    def pseudonym(self, value: str) -> str:
        """Empreinte non réversible sans le secret, pour journaliser une adresse IP sans la conserver."""
        return hmac.new(self._secret, b"ip:" + value.encode(), hashlib.sha256).hexdigest()[:10]
