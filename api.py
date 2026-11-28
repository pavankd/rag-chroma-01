"""HTTP API over the RAG pipeline.

Run:
    uv run uvicorn api:create_app --factory --reload

Interactive docs are served at http://127.0.0.1:8000/docs.

Endpoints:
    GET  /health     liveness check
    POST /upload     save a .pdf/.txt/.md/.csv file into the upload folder
    POST /ingest     index (sync) the upload folder into the vector store
    GET  /documents  list uploaded files and whether they are indexed
    POST /chat       ask a question; returns the answer with its sources
"""

import hashlib
import logging
import threading
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, HTTPException, UploadFile, status
from langchain_core.embeddings import Embeddings
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from pydantic import BaseModel, Field

from rag.config import Settings
from rag.ingestion import SUPPORTED_EXTENSIONS, file_sha256
from rag.pipeline import RAGPipeline

logger = logging.getLogger(__name__)


# --- Request and response models ------------------------------------------------------


class HealthResponse(BaseModel):
    status: str = "ok"


class UploadResponse(BaseModel):
    name: str
    size_bytes: int


class IngestResponse(BaseModel):
    files_indexed: int
    files_skipped: int
    files_removed: int
    chunks_added: int


class DocumentOut(BaseModel):
    name: str
    size_bytes: int
    indexed: bool
    chunks: int


class DocumentsResponse(BaseModel):
    documents: list[DocumentOut]


class ChatTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    # Prior turns, sent back by the client. The API keeps no conversation state.
    history: list[ChatTurn] = Field(default_factory=list, max_length=20)
    # File names (as listed by GET /documents) to restrict retrieval to. Omit or send [] to search all.
    documents: list[str] | None = None


class SourceOut(BaseModel):
    name: str
    source: str
    page: int | None = Field(None, description="1-based page number, for PDFs")
    distance: float = Field(description="Chroma L2 distance; lower means a closer match")


class ChatResponse(BaseModel):
    answer: str
    sources: list[SourceOut]


# --- App factory ----------------------------------------------------------------------


def create_app(settings: Settings | None = None, embeddings: Embeddings | None = None) -> FastAPI:
    """Build the FastAPI app. `embeddings` can be overridden (e.g. in tests)."""
    settings = settings or Settings.from_env()
    upload_dir = Path(settings.upload_dir).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    max_upload_bytes = settings.max_upload_mb * 1024 * 1024

    pipeline = RAGPipeline(settings, embeddings=embeddings)
    # Serialises writes to the upload folder and ingestion, so an ingest never reads a half-written file.
    store_lock = threading.Lock()

    app = FastAPI(
        title="rag-chroma-01",
        version="0.1.0",
        description="Upload documents, index them, and chat with them.",
    )

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    @app.post("/upload", status_code=status.HTTP_201_CREATED, response_model=UploadResponse)
    def upload(file: UploadFile = File(...)) -> UploadResponse:
        # Keep only the bare file name so a client cannot write outside the upload folder.
        name = Path(file.filename or "").name
        if not name or Path(name).suffix.lower() not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                f"Unsupported file type. Allowed: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
            )

        data = file.file.read(max_upload_bytes + 1)
        if len(data) > max_upload_bytes:
            raise HTTPException(
                status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                f"File is larger than {settings.max_upload_mb} MB",
            )
        if not data:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty")

        digest = hashlib.sha256(data).hexdigest()
        with store_lock:
            # A duplicate is the same file name, or identical bytes under another name.
            target = upload_dir / name
            if target.exists():
                raise HTTPException(status.HTTP_409_CONFLICT, f"Document already uploaded: {name}")
            for existing in upload_dir.iterdir():
                if existing.is_file() and file_sha256(existing) == digest:
                    raise HTTPException(
                        status.HTTP_409_CONFLICT,
                        f"Document already uploaded: {existing.name} (same content as {name})",
                    )
            target.write_bytes(data)
        logger.info("Uploaded %s (%d bytes)", name, len(data))
        return UploadResponse(name=name, size_bytes=len(data))

    @app.post("/ingest", response_model=IngestResponse)
    def ingest() -> IngestResponse:
        with store_lock:
            report = pipeline.ingest(upload_dir)
        return IngestResponse(
            files_indexed=report.files_indexed,
            files_skipped=report.files_skipped,
            files_removed=report.files_removed,
            chunks_added=report.chunks_added,
        )

    @app.get("/documents", response_model=DocumentsResponse)
    def documents() -> DocumentsResponse:
        with store_lock:
            indexed = pipeline.indexed_sources()

        items = []
        for path in sorted(upload_dir.iterdir()):
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            chunks = indexed.get(str(path), 0)
            items.append(
                DocumentOut(
                    name=path.name,
                    size_bytes=path.stat().st_size,
                    indexed=chunks > 0,
                    chunks=chunks,
                )
            )
        return DocumentsResponse(documents=items)

    @app.post("/chat", response_model=ChatResponse)
    def chat(body: ChatRequest) -> ChatResponse:
        history: list[BaseMessage] = [
            HumanMessage(turn.content) if turn.role == "user" else AIMessage(turn.content)
            for turn in body.history
        ]
        sources = None
        if body.documents:
            names = set(body.documents)
            if any(Path(name).name != name for name in names):
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Document names must be bare file names")
            sources = [str(upload_dir / name) for name in names]
        answer = pipeline.ask(body.question, history=history, sources=sources)

        sources = [
            SourceOut(
                name=Path(str(doc.metadata.get("source", "unknown"))).name,
                source=str(doc.metadata.get("source", "unknown")),
                page=doc.metadata["page"] + 1 if doc.metadata.get("page") is not None else None,
                distance=score,
            )
            for doc, score in answer.sources
        ]
        return ChatResponse(answer=answer.text, sources=sources)

    return app
