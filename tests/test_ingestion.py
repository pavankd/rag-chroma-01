"""Offline tests for file discovery, loading and chunking (no OpenAI calls)."""

from pathlib import Path

import pytest

from rag.config import Settings
from rag.ingestion import load_documents, split_documents


@pytest.fixture
def docs_dir(tmp_path):
    (tmp_path / "notes.txt").write_text("Plain text notes about refunds.", encoding="utf-8")
    (tmp_path / "guide.md").write_text("# Guide\n\nMarkdown body text.", encoding="utf-8")
    (tmp_path / "data.csv").write_text("name,city\nAsha,Pune\nRavi,Delhi\n", encoding="utf-8")
    (tmp_path / "ignored.docx").write_bytes(b"not supported")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "nested.txt").write_text("Nested file.", encoding="utf-8")
    return tmp_path


def test_load_documents_loads_supported_types_recursively_and_skips_others(docs_dir):
    docs = load_documents(docs_dir)
    sources = {Path(d.metadata["source"]).name for d in docs}
    assert sources == {"data.csv", "guide.md", "nested.txt", "notes.txt"}  # ignored.docx skipped
    assert {d.metadata["file_type"] for d in docs} == {"txt", "md", "csv"}


def test_load_documents_csv_is_one_document_per_row(docs_dir):
    csv_docs = [d for d in load_documents(docs_dir) if d.metadata["file_type"] == "csv"]
    assert len(csv_docs) == 2
    assert "Asha" in csv_docs[0].page_content


def test_load_documents_missing_folder_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_documents(tmp_path / "does-not-exist")


def test_split_documents_respects_chunk_size(tmp_path):
    (tmp_path / "long.txt").write_text(("word " * 500).strip(), encoding="utf-8")
    settings = Settings(openai_api_key="test", chunk_size=200, chunk_overlap=20)
    chunks = split_documents(load_documents(tmp_path), settings)
    assert len(chunks) > 1
    assert all(len(c.page_content) <= 200 for c in chunks)
