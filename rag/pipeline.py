"""High-level pipeline tying ingestion, retrieval and generation together."""

import hashlib
import logging
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage

from rag.config import Settings
from rag.embedding import get_embeddings
from rag.generation import Generator
from rag.ingestion import load_documents, split_documents
from rag.retrieval import retrieve
from rag.vectorstore import get_vectorstore

logger = logging.getLogger(__name__)

MAX_HISTORY_TURNS = 5


@dataclass
class Answer:
    text: str
    sources: list[tuple[Document, float]] = field(default_factory=list)


@dataclass
class IngestReport:
    files_indexed: int = 0  # new or changed files that were embedded
    files_skipped: int = 0  # unchanged since last ingest, not re-embedded
    files_removed: int = 0  # indexed earlier, no longer in the folder; chunks deleted
    chunks_added: int = 0


def _chunk_id(chunk: Document, index: int) -> str:
    """Deterministic ID so the same chunk always maps to the same store entry."""
    raw = f"{chunk.metadata.get('source')}|{chunk.metadata.get('page', '')}|{index}|{chunk.page_content}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _is_under(path: str, root: Path) -> bool:
    return root in Path(path).resolve().parents


class RAGPipeline:
    def __init__(self, settings: Settings | None = None, embeddings: Embeddings | None = None):
        self.settings = settings or Settings.from_env()
        self.embeddings = embeddings or get_embeddings(self.settings)
        self.vectorstore = get_vectorstore(self.settings, self.embeddings)
        self.generator = Generator(self.settings)
        self.history: list[BaseMessage] = []

    def ingest(self, folder: str | Path) -> IngestReport:
        """Sync the store with `folder`: index new/changed files, skip unchanged ones,
        and remove chunks of files that are no longer there.

        Only files under `folder` are compared, so other folders indexed into the same
        store are left untouched.
        """
        root = Path(folder).resolve()
        documents = load_documents(folder)
        if not documents:
            logger.warning("No supported documents found in %s", folder)

        by_source: dict[str, list[Document]] = defaultdict(list)
        for doc in documents:
            by_source[doc.metadata["source"]].append(doc)

        indexed = self._indexed_files(root)  # {source: file_hash}; hash is None for legacy chunks
        report = IngestReport()

        for source in indexed.keys() - by_source.keys():
            self._delete_source(source)
            report.files_removed += 1
            logger.info("Removed chunks for deleted file %s", source)

        for source, docs in by_source.items():
            if indexed.get(source) == docs[0].metadata["file_hash"]:
                report.files_skipped += 1
                continue

            if source in indexed:  # changed file: drop its old chunks first
                self._delete_source(source)

            chunks = split_documents(docs, self.settings)
            if chunks:
                ids = [_chunk_id(chunk, i) for i, chunk in enumerate(chunks)]
                self.vectorstore.add_documents(chunks, ids=ids)
            report.files_indexed += 1
            report.chunks_added += len(chunks)
            logger.info("Indexed %s (%d chunk(s))", source, len(chunks))

        return report

    def _indexed_files(self, root: Path) -> dict[str, str | None]:
        data = self.vectorstore.get(include=["metadatas"])
        files: dict[str, str | None] = {}
        for meta in data["metadatas"]:
            source = meta.get("source")
            if source and _is_under(source, root):
                files[source] = meta.get("file_hash")
        return files

    def _delete_source(self, source: str) -> None:
        ids = self.vectorstore.get(where={"source": source})["ids"]
        if ids:
            self.vectorstore.delete(ids=ids)

    def indexed_sources(self) -> dict[str, int]:
        """Map each indexed source file to its number of chunks."""
        metadatas = self.vectorstore.get(include=["metadatas"])["metadatas"]
        counts = Counter(meta.get("source") for meta in metadatas)
        return {source: n for source, n in counts.items() if source}

    def ask(
        self,
        question: str,
        history: list[BaseMessage] | None = None,
        sources: list[str] | None = None,
    ) -> Answer:
        """Answer `question` from the store.

        With `history=None` the pipeline's own chat history is used and updated (CLI use).
        Passing an explicit list answers statelessly: the list is used as-is and nothing is
        stored (API use, where each client keeps its own conversation).

        `sources` limits retrieval to those source paths; None searches everything.
        """
        stateful = history is None
        turns = self.history if stateful else history

        results = retrieve(self.vectorstore, question, self.settings.top_k, sources)
        docs = [doc for doc, _ in results]
        text = self.generator.answer(question, docs, history=turns)

        if stateful:
            self.history.extend([HumanMessage(question), AIMessage(text)])
            self.history = self.history[-2 * MAX_HISTORY_TURNS :]
        return Answer(text=text, sources=results)
