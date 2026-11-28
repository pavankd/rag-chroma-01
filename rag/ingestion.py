"""Ingestion: load files from a folder with LangChain document loaders, then split with
RecursiveCharacterTextSplitter."""

import hashlib
import logging
from pathlib import Path

from langchain_community.document_loaders import (
    CSVLoader,
    DirectoryLoader,
    PyPDFLoader,
    TextLoader,
)
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from rag.config import Settings

logger = logging.getLogger(__name__)
# pypdf emits noisy font-parsing warnings for many real-world PDFs; they are harmless here.
logging.getLogger("pypdf").setLevel(logging.ERROR)

SUPPORTED_EXTENSIONS = frozenset({".pdf", ".txt", ".md", ".csv"})

# DirectoryLoader takes a single loader class per call, so each file family gets its own
# DirectoryLoader. Globs cover upper-case extensions too (Path.glob is case-sensitive on Linux).
LOADER_SPECS = [
    # (glob patterns, loader class, loader kwargs)
    (
        ["**/*.pdf", "**/*.PDF"],
        PyPDFLoader,  # one document per page
        None,
    ),
    (
        ["**/*.txt", "**/*.TXT", "**/*.md", "**/*.MD"],
        TextLoader,
        {"encoding": "utf-8", "autodetect_encoding": True},
    ),
    (
        ["**/*.csv", "**/*.CSV"],
        CSVLoader,  # one document per row
        {"encoding": "utf-8"},
    ),
]


def file_sha256(path: Path) -> str:
    """Content hash of a file, used to detect whether it changed since it was indexed."""
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def load_documents(folder: str | Path) -> list[Document]:
    """Load every supported file under `folder` (recursively) with LangChain DirectoryLoaders.

    Files that fail to parse are logged and skipped; the rest of the folder is still ingested.
    """
    root = Path(folder)
    if not root.is_dir():
        raise FileNotFoundError(f"Documents folder not found: {root}")

    documents: list[Document] = []
    for globs, loader_cls, loader_kwargs in LOADER_SPECS:
        loader = DirectoryLoader(
            str(root),
            glob=globs,
            recursive=True,
            loader_cls=loader_cls,
            loader_kwargs=loader_kwargs,
            silent_errors=True,  # log-and-skip unreadable files
            show_progress=False,
        )
        documents.extend(loader.load())

    hashes: dict[str, str] = {}
    for doc in documents:
        source = Path(doc.metadata.get("source", ""))
        key = str(source)
        if key not in hashes:
            hashes[key] = file_sha256(source)
        doc.metadata["source"] = key
        doc.metadata["file_type"] = source.suffix.lower().lstrip(".")
        doc.metadata["file_hash"] = hashes[key]

    logger.info("Loaded %d document(s) from %s", len(documents), root)
    return documents


def split_documents(documents: list[Document], settings: Settings) -> list[Document]:
    """Split documents into chunks with RecursiveCharacterTextSplitter."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )
    return splitter.split_documents(documents)
