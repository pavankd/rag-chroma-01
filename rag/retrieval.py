"""Retrieval: top-k similarity search over the Chroma collection."""

from langchain_chroma import Chroma
from langchain_core.documents import Document


def retrieve(
    vectorstore: Chroma,
    query: str,
    top_k: int,
    sources: list[str] | None = None,
) -> list[tuple[Document, float]]:
    """Return the `top_k` most similar chunks for `query`, with their scores.

    If `sources` is given, only chunks whose `source` metadata is in that list are searched.

    Chroma's default distance is L2, so a *lower* score means a closer match.
    """
    where = {"source": {"$in": sources}} if sources else None
    return vectorstore.similarity_search_with_score(query, k=top_k, filter=where)
