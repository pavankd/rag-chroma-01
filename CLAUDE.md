# CLAUDE.md

Guidance for Claude Code when working in this repository. See [spec.md](spec.md) for the full requirements.

## What this project is

A terminal RAG chatbot. Point it at a folder of `.pdf`, `.txt`, `.md`, `.csv` files; it indexes them into a local Chroma store and answers questions with OpenAI, citing sources.

## Layout

- `main.py` — CLI entry point and `run_chatbot(docs_path, ...)` for programmatic use. Only place that does terminal I/O.
- `rag/config.py` — `Settings` dataclass, built from env vars via `Settings.from_env()`.
- `rag/ingestion.py` — LangChain `DirectoryLoader` (one per file family), `RecursiveCharacterTextSplitter`.
- `rag/embedding.py` — OpenAI embeddings factory.
- `rag/vectorstore.py` — Chroma (`langchain-chroma`) factory, persisted to `CHROMA_PERSIST_DIR`.
- `rag/retrieval.py` — top-k similarity search (`similarity_search_with_score`).
- `rag/generation.py` — prompt + OpenAI chat model; formats context with `[n]` source labels.
- `rag/pipeline.py` — `RAGPipeline`: `ingest(folder)` and `ask(question)`; keeps short chat history.
- `tests/` — offline tests only (no network). `pytest` config lives in `pyproject.toml`.
- `docs/` — sample PDFs (Apple Q24, Nike 10-K). Not required by code.

## Commands

- Install / sync deps: `uv sync`
- Run chatbot: `uv run python main.py docs/`
- Index only: `uv run python main.py docs/ --ingest-only`
- Tests: `uv run pytest`
- Add a dependency: `uv add <package>` (never hand-edit `uv.lock`)

## Conventions

- Python 3.14, managed by uv. Use `from __future__` annotations only if needed; the codebase uses `X | None` and `list[...]` style.
- Configuration comes from env / `.env` through `Settings`. Do not read `os.environ` directly in other modules.
- Keep LangChain imports to the specific module that owns the concern (e.g., `langchain_openai` only in `embedding.py` / `generation.py`). Swapping a provider should touch one file.
- Ingestion is incremental: each file's SHA-256 is stored as `file_hash` on its chunks. Unchanged files are skipped; changed files have their chunks deleted and re-indexed; deleted files are pruned. Only files under the ingested folder are touched. Preserve this when changing ingestion or pipeline code.
- Chunk IDs are content-hashed (`rag/pipeline.py`). Keep the `file_hash` metadata key and the `source` metadata key in sync with `rag/pipeline.py`; the sync logic depends on both.
- Logging via `logging`, not `print`, except for user-facing output in `main.py`.
- Keep `chroma_db/` and `.env` out of git (already in `.gitignore`).

## Models (defaults; override via `.env`)

- Embeddings: `text-embedding-3-small` (smallest OpenAI embedding model).
- Chat: `gpt-4o-mini` (`CHAT_MODEL`). Verify the name is still served before relying on it; OpenAI model names change.

## Gotchas

- Chroma's default distance is L2: **lower score = more similar**. Don't invert the ordering.
- `langchain-community` (used for loaders) is being sunset upstream and prints a DeprecationWarning. Loader code is isolated in `rag/ingestion.py` so it can be migrated.
- `pypdf` font warnings are suppressed in `rag/ingestion.py` on purpose.
- Chat history is only used for generation; retrieval uses the raw question, so vague follow-ups ("and in 2023?") retrieve poorly. Query rewriting is a known future improvement.
- Real API calls cost money. Prefer the offline tests while iterating.
