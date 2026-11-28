"""Offline tests for incremental ingestion (skip unchanged, re-index changed, drop deleted).

Uses a fake embedding model and a temporary Chroma directory, so no OpenAI calls are made.
"""

import pytest
from langchain_core.embeddings.fake import FakeEmbeddings

from rag.config import Settings
from rag.pipeline import RAGPipeline


@pytest.fixture
def make_pipeline(tmp_path):
    def _make():
        settings = Settings(
            openai_api_key="test-key",
            chroma_persist_dir=str(tmp_path / "db"),
            chunk_size=200,
            chunk_overlap=20,
        )
        return RAGPipeline(settings, embeddings=FakeEmbeddings(size=8))

    return _make


@pytest.fixture
def docs(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "a.txt").write_text("Alpha document about refunds.", encoding="utf-8")
    (folder / "b.md").write_text("# Beta\n\nBeta document about shipping.", encoding="utf-8")
    return folder


def _sources(pipeline):
    return {m["source"] for m in pipeline.vectorstore.get(include=["metadatas"])["metadatas"]}


def test_second_ingest_skips_unchanged_files(make_pipeline, docs):
    pipeline = make_pipeline()
    first = pipeline.ingest(docs)
    assert first.files_indexed == 2 and first.files_skipped == 0

    count_before = len(pipeline.vectorstore.get()["ids"])
    second = pipeline.ingest(docs)
    assert second.files_indexed == 0
    assert second.files_skipped == 2
    assert len(pipeline.vectorstore.get()["ids"]) == count_before


def test_changed_file_is_reindexed_and_old_chunks_removed(make_pipeline, docs):
    pipeline = make_pipeline()
    pipeline.ingest(docs)

    (docs / "a.txt").write_text("Alpha document, now about exchanges.", encoding="utf-8")
    report = pipeline.ingest(docs)

    assert report.files_indexed == 1
    assert report.files_skipped == 1
    texts = pipeline.vectorstore.get(where={"source": str(docs / "a.txt")})["documents"]
    assert texts == ["Alpha document, now about exchanges."]


def test_deleted_file_chunks_are_removed(make_pipeline, docs):
    pipeline = make_pipeline()
    pipeline.ingest(docs)

    (docs / "b.md").unlink()
    report = pipeline.ingest(docs)

    assert report.files_removed == 1
    assert _sources(pipeline) == {str(docs / "a.txt")}


def test_ingest_only_touches_files_under_its_folder(make_pipeline, tmp_path, docs):
    other = tmp_path / "other"
    other.mkdir()
    (other / "c.txt").write_text("Gamma from another folder.", encoding="utf-8")

    pipeline = make_pipeline()
    pipeline.ingest(docs)
    pipeline.ingest(other)

    (docs / "b.md").unlink()
    pipeline.ingest(docs)

    assert _sources(pipeline) == {str(docs / "a.txt"), str(other / "c.txt")}
