"""Recherche BM25 (LlamaIndex) filtrée par rôle : chaque rôle a son propre index, construit
uniquement avec les extraits qu'il a le droit de lire. Un document interdit ne peut donc jamais remonter."""

from __future__ import annotations

import pickle
from dataclasses import dataclass
from pathlib import Path

from llama_index.core.schema import BaseNode
from llama_index.retrievers.bm25 import BM25Retriever


@dataclass
class Hit:
    node: BaseNode
    score: float


class SecureIndex:
    def __init__(self, nodes: list[BaseNode]):
        if not nodes:
            raise ValueError("Aucun document à indexer.")
        self.nodes = nodes
        self._retrievers: dict[tuple[str, int], BM25Retriever | None] = {}

    def allowed_nodes(self, role: str) -> list[BaseNode]:
        return [n for n in self.nodes if role == "admin" or role in n.metadata["roles"]]

    def _retriever(self, role: str, k: int) -> BM25Retriever | None:
        key = (role, k)
        if key not in self._retrievers:
            nodes = self.allowed_nodes(role)
            self._retrievers[key] = (
                BM25Retriever.from_defaults(nodes=nodes, similarity_top_k=min(k, len(nodes)), language="french")
                if nodes else None
            )
        return self._retrievers[key]

    def search(self, query: str, role: str, k: int = 4, min_score: float = 0.01) -> list[Hit]:
        retriever = self._retriever(role, k)
        if retriever is None:
            return []
        return [Hit(r.node, float(r.score or 0)) for r in retriever.retrieve(query) if (r.score or 0) >= min_score]

    def save(self, path: str | Path) -> None:
        with open(path, "wb") as f:
            pickle.dump(self.nodes, f)

    @classmethod
    def load(cls, path: str | Path) -> "SecureIndex":
        # Ne charger que des index que vous avez produits vous-même (pickle).
        with open(path, "rb") as f:
            return cls(pickle.load(f))
