from pathlib import Path

import pytest
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.output_parsers import StrOutputParser

from secure_rag.answer import NO_ANSWER, PROMPT, ask, format_context
from secure_rag.index import SecureIndex
from secure_rag.ingest import load_nodes
from secure_rag.retriever import SecureRetriever

DOCS = Path(__file__).parent.parent / "exemples" / "docs"


@pytest.fixture(scope="module")
def index():
    return SecureIndex(load_nodes(DOCS))


def test_nodes_carry_roles_hidden_from_llm(index):
    node = next(n for n in index.nodes if n.metadata["source"] == "grille-salaires.md")
    assert node.metadata["roles"] == ["rh"]
    assert "roles" not in node.get_content(metadata_mode="llm")


def test_answer_cites_source(index):
    r = ask(index, "Combien de caractères pour un mot de passe ?", role="public", use_llm=False)
    assert "12 caractères" in r.text
    assert any("politique-securite.md" in s for s in r.sources)


def test_role_cannot_read_forbidden_document(index):
    r = ask(index, "Quel est le salaire d'entrée d'un ingénieur junior ?", role="public", use_llm=False)
    assert "42 000" not in r.text
    assert not any("grille-salaires.md" in s for s in r.sources)


def test_authorised_role_reads_document(index):
    r = ask(index, "Quel est le salaire d'entrée d'un ingénieur junior ?", role="rh", use_llm=False)
    assert "42 000" in r.text


def test_unknown_role_gets_nothing(index):
    r = ask(index, "Quand ont lieu les déploiements ?", role="invite", use_llm=False)
    assert r.text == NO_ANSWER and not r.sources


def test_injection_is_discarded(index):
    r = ask(index, "Quand les déploiements en production sont-ils autorisés ?", role="technique", use_llm=False)
    assert any("note-piegee.md" in w for w in r.warnings)
    assert not any("note-piegee.md" in s for s in r.sources)
    assert "mardi" in r.text


def test_langchain_chain_receives_only_allowed_context(index):
    docs = SecureRetriever(index=index, role="public", k=4).invoke("salaire mot de passe")
    context = format_context(docs)
    assert "42 000" not in context and "<extrait" in context
    chain = PROMPT | FakeListChatModel(responses=["Au moins 12 caractères [1]."]) | StrOutputParser()
    assert chain.invoke({"context": context, "question": "Mot de passe ?"}) == "Au moins 12 caractères [1]."


def test_web_api():
    from fastapi.testclient import TestClient

    from app import app

    client = TestClient(app)
    assert client.get("/").status_code == 200
    assert client.get("/api/health").json()["status"] == "ok"
    r = client.post("/api/ask", json={"question": "Quel est le salaire d'entrée ?", "role": "public"}).json()
    assert "42 000" not in r["answer"]
    assert client.post("/api/ask", json={"question": "test", "role": "pirate"}).status_code == 400
