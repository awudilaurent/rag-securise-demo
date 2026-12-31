"""Journal de sécurité : événements en mémoire pour le tableau de bord, et en JSON sur la sortie standard.

Le texte des questions et les adresses IP en clair ne sont jamais enregistrés."""

from __future__ import annotations

import json
from collections import Counter, deque
from datetime import datetime, timezone

LEVELS = {
    "connexion": "info",
    "deconnexion": "info",
    "question": "info",
    "connexion_echouee": "alerte",
    "acces_refuse": "alerte",
    "document_piege": "alerte",
    "injection_question": "critique",
    "limite_atteinte": "critique",
    "origine_refusee": "critique",
}


class AuditLog:
    def __init__(self, size: int = 500):
        self._events: deque[dict] = deque(maxlen=size)

    def add(self, kind: str, user: str = "", detail: str = "", client: str = "") -> None:
        event = {
            "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "type": kind, "niveau": LEVELS[kind], "utilisateur": user, "detail": detail, "client": client,
        }
        self._events.append(event)
        print(json.dumps({"audit": event}, ensure_ascii=True), flush=True)

    def report(self, limit: int = 50) -> dict:
        events = list(self._events)
        return {
            "total": len(events),
            "par_type": dict(Counter(e["type"] for e in events)),
            "par_niveau": dict(Counter(e["niveau"] for e in events)),
            "evenements": events[::-1][:limit],
        }

    def clear(self) -> None:
        self._events.clear()
