"""Embedding model: OpenAI embeddings (small model by default)."""

from langchain_openai import OpenAIEmbeddings

from rag.config import Settings


def get_embeddings(settings: Settings) -> OpenAIEmbeddings:
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.openai_api_key,
    )
