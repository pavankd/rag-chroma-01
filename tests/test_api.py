"""Offline tests for the HTTP API.

Uses fake embeddings, a temporary Chroma directory and a stubbed chat model, so no
OpenAI calls are made.
"""

import pytest
from fastapi.testclient import TestClient
from langchain_core.embeddings.fake import FakeEmbeddings

from api import create_app
from rag.config import Settings
from rag.generation import Generator


@pytest.fixture
def seen_history(monkeypatch):
    """Replace the chat model with a stub that records the history it was given."""
    calls = []

    def fake_answer(self, question, docs, history=None):
        calls.append(list(history or []))
        return f"stub answer to: {question}"

    monkeypatch.setattr(Generator, "answer", fake_answer)
    return calls


@pytest.fixture
def settings(tmp_path):
    return Settings(
        openai_api_key="test-key",
        chroma_persist_dir=str(tmp_path / "db"),
        upload_dir=str(tmp_path / "uploads"),
        chunk_size=200,
        chunk_overlap=20,
        max_upload_mb=1,
    )


@pytest.fixture
def client(settings, seen_history):
    app = create_app(settings, embeddings=FakeEmbeddings(size=8))
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_upload_then_documents_then_ingest(client):
    data = b"Refunds are processed within 14 days."
    response = client.post("/upload", files={"file": ("refunds.txt", data, "text/plain")})
    assert response.status_code == 201
    assert response.json() == {"name": "refunds.txt", "size_bytes": len(data)}

    listing = client.get("/documents").json()["documents"]
    assert [d["name"] for d in listing] == ["refunds.txt"]
    assert listing[0]["indexed"] is False and listing[0]["chunks"] == 0

    report = client.post("/ingest").json()
    assert report["files_indexed"] == 1 and report["chunks_added"] >= 1

    listing = client.get("/documents").json()["documents"]
    assert listing[0]["indexed"] is True and listing[0]["chunks"] >= 1

    second = client.post("/ingest").json()
    assert second["files_indexed"] == 0 and second["files_skipped"] == 1


def test_upload_rejects_same_file_name_twice(client):
    first = client.post("/upload", files={"file": ("policy.txt", b"Policy v1", "text/plain")})
    assert first.status_code == 201

    again = client.post("/upload", files={"file": ("policy.txt", b"Policy v2", "text/plain")})
    assert again.status_code == 409
    assert again.json()["detail"] == "Document already uploaded: policy.txt"


def test_upload_rejects_identical_content_under_another_name(client):
    client.post("/upload", files={"file": ("policy.txt", b"Same bytes", "text/plain")})

    copy = client.post("/upload", files={"file": ("copy.txt", b"Same bytes", "text/plain")})
    assert copy.status_code == 409
    assert "already uploaded" in copy.json()["detail"]
    assert [d["name"] for d in client.get("/documents").json()["documents"]] == ["policy.txt"]


def test_upload_rejects_unsupported_extension(client):
    response = client.post("/upload", files={"file": ("virus.exe", b"MZ", "application/octet-stream")})
    assert response.status_code == 415


def test_upload_rejects_oversized_file(client):
    too_big = b"x" * (1024 * 1024 + 1)
    response = client.post("/upload", files={"file": ("big.txt", too_big, "text/plain")})
    assert response.status_code == 413


def test_upload_rejects_empty_file(client):
    response = client.post("/upload", files={"file": ("empty.txt", b"", "text/plain")})
    assert response.status_code == 400


def test_upload_strips_path_components(client):
    response = client.post("/upload", files={"file": ("../../escape.txt", b"hello", "text/plain")})
    assert response.status_code == 201
    assert response.json()["name"] == "escape.txt"
    assert [d["name"] for d in client.get("/documents").json()["documents"]] == ["escape.txt"]


def test_chat_returns_answer_and_sources(client):
    client.post("/upload", files={"file": ("refunds.txt", b"Refunds take 14 days.", "text/plain")})
    client.post("/ingest")

    response = client.post("/chat", json={"question": "How long do refunds take?"})
    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "stub answer to: How long do refunds take?"
    assert body["sources"][0]["name"] == "refunds.txt"
    assert body["sources"][0]["page"] is None


def test_chat_passes_client_history_and_keeps_no_state(client, seen_history):
    payload = {
        "question": "And for exchanges?",
        "history": [
            {"role": "user", "content": "How long do refunds take?"},
            {"role": "assistant", "content": "14 days."},
        ],
    }
    client.post("/chat", json=payload)
    client.post("/chat", json={"question": "Second question"})

    first_history, second_history = seen_history
    assert [m.content for m in first_history] == ["How long do refunds take?", "14 days."]
    assert second_history == []


def test_chat_rejects_empty_question(client):
    response = client.post("/chat", json={"question": ""})
    assert response.status_code == 422


def test_chat_can_be_limited_to_selected_documents(client, seen_history):
    client.post("/upload", files={"file": ("refunds.txt", b"Refunds take 14 days.", "text/plain")})
    client.post("/upload", files={"file": ("shipping.txt", b"Shipping takes 3 days.", "text/plain")})
    client.post("/ingest")

    response = client.post("/chat", json={"question": "How long?", "documents": ["shipping.txt"]})
    assert response.status_code == 200
    assert {s["name"] for s in response.json()["sources"]} == {"shipping.txt"}


def test_chat_rejects_document_names_with_paths(client):
    response = client.post("/chat", json={"question": "How long?", "documents": ["../secret.txt"]})
    assert response.status_code == 422
