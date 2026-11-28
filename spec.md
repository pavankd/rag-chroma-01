# Spec: Document Chat RAG Bot

## 1. Goal

A command-line chatbot that answers questions about a user-supplied folder of documents using retrieval-augmented generation (RAG). The user runs one command with a folder path and then chats.

## 2. Scope

In scope:
- Ingest `.pdf`, `.txt`, `.md`, `.csv` files, recursively, from a folder.
- Chunk, embed with OpenAI, and store in a persistent local Chroma vector store.
- Retrieve top-k chunks per question.
- Generate answers with an OpenAI chat model, grounded in the retrieved chunks, with source citations.
- Callable from the CLI (`main.py`) and from Python (`run_chatbot()`).
- HTTP API (FastAPI) to upload files, index them, list them, check health and chat.
- Web UI (Next.js + TypeScript) for chatting, managing documents and viewing sources.

Out of scope (for now):
- Web UI, authentication, multi-user support.
- Ingesting arbitrary server folders through the API (the API only ingests its upload folder; see FR-7).
- Other file types (docx, html, xlsx, images/OCR).
- Streaming responses, re-ranking, hybrid (keyword + vector) search, query rewriting.
- Manual deletion or editing of individual chunks through the UI or API (ingestion syncs whole files; see FR-3).

## 3. Functional requirements

### FR-1 Ingestion
- Input: a folder path. Must exist and be a directory; otherwise fail with a clear error.
- Load recursively using LangChain `DirectoryLoader`. Since `DirectoryLoader` accepts one loader class per call, one loader is created per file family, each with its own glob patterns:
  - `**/*.pdf` → `PyPDFLoader` (one document per page, `page` metadata).
  - `**/*.txt`, `**/*.md` → `TextLoader` (UTF-8, encoding auto-detect fallback).
  - `**/*.csv` → `CSVLoader` (one document per row).
- Globs include upper-case extensions (e.g. `*.PDF`), because path matching is case-sensitive on Linux. Other file types are not matched and are ignored.
- Every document gets metadata `source` (file path) and `file_type` (lower-case extension without the dot).
- A file that fails to parse is logged as a warning and skipped (`silent_errors=True`); ingestion continues.
- Chunking: `RecursiveCharacterTextSplitter` with `chunk_size` (default 1000) and `chunk_overlap` (default 200), in characters.

### FR-2 Embedding
- OpenAI embeddings, default model `text-embedding-3-small` (`EMBEDDING_MODEL`).

### FR-3 Vector store
- Chroma via `langchain-chroma`, persisted to `CHROMA_PERSIST_DIR` (default `chroma_db/`), collection `CHROMA_COLLECTION` (default `documents`).
- Chunk IDs are a SHA-256 of source, page, chunk index and content.
- Every chunk stores its source file's content hash in `file_hash` metadata (SHA-256 of the whole file).
- Ingestion syncs the store with the folder, per file:
  - **Unchanged** (indexed `file_hash` equals current hash): skipped, not re-embedded.
  - **New or changed** (hash differs or no entry): old chunks for that `source` are deleted, then the file is chunked, embedded and stored.
  - **Removed** (indexed under the folder but no longer loaded, including files that fail to parse): all its chunks are deleted.
- Only files under the ingested folder are compared or removed, so several folders can share one collection.
- Chunks written before `file_hash` existed have no hash, so their files are re-indexed once on the next run.
- `ingest()` returns a report: files indexed, skipped, removed, and chunks added.

### FR-4 Retrieval
- For each question, return the top-k most similar chunks with their scores. `k` defaults to 4 (`TOP_K`, or `--top-k` on the CLI).
- Lower score = closer match (Chroma L2 distance).

### FR-5 Generation
- OpenAI chat model, default `gpt-4o-mini` (`CHAT_MODEL`), temperature `TEMPERATURE` (default 0).
- System prompt instructs the model to answer only from the provided context, say so when the answer is absent, and cite sources as `[n]`.
- Retrieved chunks are passed as numbered context blocks labelled with the source file name.
- The last 5 question/answer turns are included as chat history in the prompt.

### FR-6 Interface
- CLI: `uv run python main.py <docs_folder> [--top-k N] [--ingest-only] [-v]`.
  - Prints index summary, then a prompt loop. Each answer is followed by a list of sources with file, page (for PDFs) and distance.
  - `exit`, `quit`, `q`, Ctrl-C or Ctrl-D end the session.
- Python: `from main import run_chatbot; run_chatbot("docs/", top_k=6)`.

### FR-8 Web UI
- Next.js (App Router) + React + TypeScript app in `frontend/`. Run with `npm run dev` (or `npm run build && npm start`) on port 3000, with the API running on port 8000.
- The browser calls only the Next.js server. Requests to `/api/*` are proxied to the API (`BACKEND_URL`, default `http://127.0.0.1:8000`), so no CORS setup is needed.
- Layout: a header with the title "RAG Assistant" and a status pill (Idle / Thinking... / Error); a scrollable chat with user and AI bubbles, markdown-rendered answers and a "Thinking..." indicator; an input box (Enter sends, Shift+Enter adds a line; disabled while a request is active); and a sidebar.
- Sidebar: "Show sources" toggle, "Clear chat", session info (backend health, message count, session ID placeholder), and the Documents panel.
- Documents panel: upload one or more files (`/upload`), index (`/ingest`), and list uploads with their indexed status and chunk count (`/documents`). Indexed files can be selected to limit chat; with none selected, chat searches all of them.
- Chat: sends the last 20 turns as `history` and the selected files as `documents`. Answers show a "Sources" list below them, numbered to match the `[n]` citations. A failed request shows an error message in the chat and sets the status to Error. Only one request can be in flight at a time.
- Chat history is kept in memory for the page session only (no persistence).

### FR-7 HTTP API
- Served by FastAPI from `api.py`: `uv run uvicorn api:create_app --factory --reload`. Interactive docs at `/docs`.
- The app is built by `create_app()`, so importing it does not require `OPENAI_API_KEY`.
- Endpoints:

| Method and path | Purpose | Request | Response |
|---|---|---|---|
| `GET /health` | Check the API is running | — | `200 {"status": "ok"}` |
| `POST /upload` | Save a document into the upload folder | multipart `file` | `201 {"name", "size_bytes"}`; `409` if already uploaded |
| `POST /ingest` | Index the upload folder (same sync rules as FR-3) | — | `200` with `files_indexed`, `files_skipped`, `files_removed`, `chunks_added` |
| `GET /documents` | List uploaded files and whether they are indexed | — | `200 {"documents": [{"name", "size_bytes", "indexed", "chunks"}]}` |
| `POST /chat` | Answer a question from the indexed documents | `{"question", "history"?, "documents"?}` | `200 {"answer", "sources": [{"name", "source", "page", "distance"}]}` |

- Upload rules: only `.pdf`, `.txt`, `.md`, `.csv` (case-insensitive) are accepted, otherwise `415`. The name is reduced to its base name, so a client cannot write outside the upload folder. Files larger than `MAX_UPLOAD_MB` get `413`, empty files get `400`. A document is a duplicate if a file with the same name exists, or if identical bytes were uploaded under another name; both return `409 {"detail": "Document already uploaded: ..."}` and nothing is saved. Uploading does not index the file; call `/ingest` for that.
- Ingest scope: `/ingest` syncs only `UPLOAD_DIR`. It takes no path from the client.
- Chat: stateless on the server. The client sends prior turns as `history` (`role` `user` or `assistant`, at most 20). `documents` is an optional list of bare file names; when given, retrieval only searches chunks from those files (unknown names match nothing; names with a path get `422`). Omit it or send nothing to search all indexed documents. `question` is 1 to 2000 characters. `page` is 1-based for PDFs, `null` otherwise. `distance` follows the FR-4 rule (lower is closer).
- Writes to the upload folder and ingestion run under one lock, so an ingest never reads a half-written file.

## 4. Configuration

All settings come from environment variables or `.env`. Required: `OPENAI_API_KEY`. Optional overrides are listed in `.env.example`.

| Variable | Default |
|---|---|
| `OPENAI_API_KEY` | (required) |
| `EMBEDDING_MODEL` | `text-embedding-3-small` |
| `CHAT_MODEL` | `gpt-4o-mini` |
| `TEMPERATURE` | `0` |
| `CHUNK_SIZE` | `1000` |
| `CHUNK_OVERLAP` | `200` |
| `TOP_K` | `4` |
| `CHROMA_PERSIST_DIR` | `chroma_db` |
| `CHROMA_COLLECTION` | `documents` |
| `UPLOAD_DIR` | `uploads` |
| `MAX_UPLOAD_MB` | `20` |

## 5. Non-functional requirements

- Runs on Python 3.14 with dependencies managed by uv.
- No secrets in source or git. `.env` and `chroma_db/` are git-ignored.
- Unit tests for ingestion run offline and must pass with `uv run pytest`.
- Provider-specific code is confined to `rag/embedding.py`, `rag/generation.py`, and the loaders in `rag/ingestion.py`.

## 6. Module map

| Module | Responsibility |
|---|---|
| `rag/config.py` | `Settings`, env loading |
| `rag/ingestion.py` | `DirectoryLoader`-based loading per file family, splitting |
| `rag/embedding.py` | embeddings factory |
| `rag/vectorstore.py` | Chroma factory |
| `rag/retrieval.py` | top-k search |
| `rag/generation.py` | prompt, chat model, answer |
| `rag/pipeline.py` | `RAGPipeline` orchestration, history |
| `main.py` | CLI and `run_chatbot()` |
| `api.py` | FastAPI app: health, upload, ingest, documents, chat |
| `frontend/` | Next.js web UI (chat, documents, sources) |

## 7. Acceptance criteria

1. `uv run python main.py docs/` indexes the sample PDFs and reports a non-zero chunk count.
2. Asking "What was Apple's total net sales in fiscal 2024?" returns an answer containing the figure from `Apple_Q24.pdf`, with that file listed as a source.
3. Running ingestion twice on the same folder leaves the chunk count unchanged and the second run embeds no files (all reported as skipped).
3a. After editing a file, re-ingesting replaces only that file's chunks. After deleting a file, re-ingesting removes its chunks.
4. A folder containing only unsupported files reports zero chunks and does not crash.
5. A missing folder path fails with a clear "not found" message.
6. `uv run pytest` passes without network access.
7. `GET /health` returns `{"status": "ok"}`. Uploading a `.txt` file, then `/documents` shows it as not indexed, `/ingest` indexes it, and `/documents` shows it as indexed.
8. `POST /chat` with a question returns an answer and at least one source naming the uploaded file.

## 8. Revision history

| Date | Change |
|---|---|
| 2026-11-28 | Initial spec: ingestion, embedding, Chroma, top-k retrieval, OpenAI generation, CLI and `run_chatbot()`. |
| 2026-11-28 | FR-1 now loads files with LangChain `DirectoryLoader` (one per file family) instead of manual per-file loading. Behaviour is unchanged: same file types, metadata and skip-on-error handling. |
| 2026-11-28 | FR-3 adds incremental sync: files are hashed, unchanged files are skipped, changed files are re-indexed, and deleted files are pruned. `ingest()` returns an `IngestReport`. |
| 2026-11-28 | Adds FR-8 web UI (Next.js in `frontend/`). `/chat` takes optional `documents` to limit retrieval to selected files. |
| 2026-11-28 | Adds FR-7 HTTP API (FastAPI): `/health`, `/upload`, `/ingest`, `/documents`, `/chat`. Adds `UPLOAD_DIR` and `MAX_UPLOAD_MB`. `RAGPipeline.ask()` takes optional `history` for stateless use. |

## 9. Open questions / future work

- Query rewriting for follow-up questions.
- Parsing is still done for every file on each run (only embedding is skipped). Skipping parsing too would need a file-level check before loading.
- Migration off `langchain-community` loaders once standalone packages cover them.
- Evaluation set for retrieval quality (hit rate at k).
