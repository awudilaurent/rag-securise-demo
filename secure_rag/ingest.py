"""Ingestion avec LlamaIndex : lecture des documents, rôles autorisés en métadonnées, découpage en extraits."""

from __future__ import annotations

import json
from pathlib import Path

from llama_index.core import SimpleDirectoryReader
from llama_index.core.node_parser import SentenceSplitter
from llama_index.core.schema import BaseNode

SUPPORTED = [".pdf", ".txt", ".md"]
# Métadonnées internes, jamais envoyées au LLM.
PRIVATE_KEYS = ["roles", "file_path", "file_name", "file_type", "file_size", "creation_date", "last_modified_date"]


def load_acl(docs_dir: Path) -> dict[str, list[str]]:
    """Lit acl.json : {"fichier.pdf": ["role1", "role2"], "*": ["public"]}."""
    path = docs_dir / "acl.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def roles_for(name: str, acl: dict[str, list[str]]) -> list[str]:
    # Un document sans règle n'est visible que par "admin" : refus par défaut.
    return list(acl.get(name, acl.get("*", ["admin"])))


def load_nodes(docs_dir: str | Path, chunk_size: int = 256, chunk_overlap: int = 32) -> list[BaseNode]:
    docs_dir = Path(docs_dir).resolve()
    acl = load_acl(docs_dir)

    def metadata(file_path: str) -> dict:
        name = Path(file_path).resolve().relative_to(docs_dir).as_posix()
        return {"source": name, "roles": roles_for(name, acl)}

    reader = SimpleDirectoryReader(
        input_dir=str(docs_dir), required_exts=SUPPORTED, recursive=True, file_metadata=metadata
    )
    documents = reader.load_data()
    for doc in documents:
        doc.excluded_llm_metadata_keys = PRIVATE_KEYS
        doc.excluded_embed_metadata_keys = PRIVATE_KEYS
    return SentenceSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap).get_nodes_from_documents(documents)


def cite(node: BaseNode) -> str:
    return f"{node.metadata['source']}, p. {node.metadata.get('page_label', 1)}"
