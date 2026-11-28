"""Chroma vector store, persisted to disk."""

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from rag.config import Settings


def get_vectorstore(settings: Settings, embeddings: Embeddings) -> Chroma:
    return Chroma(
        collection_name=settings.collection_name,
        embedding_function=embeddings,
        persist_directory=settings.chroma_persist_dir,
    )
