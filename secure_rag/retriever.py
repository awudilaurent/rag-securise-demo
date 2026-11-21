"""Retriever LangChain sécurisé : contrôle d'accès par rôle + exclusion des extraits suspects."""

from __future__ import annotations

from langchain_core.callbacks import CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from pydantic import ConfigDict, Field

from .guard import looks_like_injection
from .index import SecureIndex
from .ingest import cite


class SecureRetriever(BaseRetriever):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    index: SecureIndex
    role: str
    k: int = 4
    rejected: list[str] = Field(default_factory=list)

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        docs = []
        for hit in self.index.search(query, role=self.role, k=self.k):
            text = hit.node.get_content()
            if looks_like_injection(text):
                self.rejected.append(cite(hit.node))
                continue
            docs.append(Document(page_content=text, metadata={"source": cite(hit.node), "score": hit.score}))
        return docs
