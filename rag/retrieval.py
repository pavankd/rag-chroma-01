"""Retrieval: top-k similarity search over the Chroma collection."""

from langchain_chroma import Chroma
from langchain_core.documents import Document


def retrieve(vectorstore: Chroma, query: str, top_k: int) -> list[tuple[Document, float]]:
    """Return the `top_k` most similar chunks for `query`, with their scores.

    Chroma's default distance is L2, so a *lower* score means a closer match.
    """
    return vectorstore.similarity_search_with_score(query, k=top_k)
