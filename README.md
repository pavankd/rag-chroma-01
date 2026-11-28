# rag-chroma-01

Chat with your own documents. Point the bot at a folder of `.pdf`, `.txt`, `.md` or `.csv` files and ask questions; answers come from an OpenAI chat model, grounded in your files, with sources cited.

You can use it from the terminal (`main.py`) or over HTTP (`api.py`, FastAPI).

See [spec.md](spec.md) for the full specification and [CLAUDE.md](CLAUDE.md) for development notes.

## Setup

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
cp .env.example .env   # then set OPENAI_API_KEY
```

## Usage

```bash
# Index the folder and start chatting
uv run python main.py docs/

# Retrieve more chunks per question
uv run python main.py docs/ --top-k 6

# Only index (build/refresh the Chroma store), then exit
uv run python main.py docs/ --ingest-only

# Show loader and indexing logs
uv run python main.py docs/ -v
```

Supported files are `.pdf`, `.txt`, `.md` and `.csv`, found recursively in the folder. Other files are ignored.

Each run prints a summary, for example:

```
Indexed 1 new/changed file(s) (48 chunk(s)), skipped 1 unchanged, removed 0 deleted.
```

From Python:

```python
from main import run_chatbot

run_chatbot("docs/")
```

`run_chatbot()` also accepts the same settings as keyword arguments, such as `top_k=6`.

Type `exit` to quit.

## HTTP API

Start the server:

```bash
uv run uvicorn api:create_app --factory --reload
```

Interactive docs are at http://127.0.0.1:8000/docs.

| Method and path | What it does |
|---|---|
| `GET /health` | Check the API is running. Returns `{"status": "ok"}`. |
| `POST /upload` | Upload a `.pdf`, `.txt`, `.md` or `.csv` file (multipart field `file`). Saved to `uploads/`; not indexed yet. Returns `409` if the same file name, or identical content under another name, was already uploaded. |
| `POST /ingest` | Index the upload folder. Only new or changed files are embedded. |
| `GET /documents` | List uploaded files, with whether each is indexed and how many chunks it has. |
| `POST /chat` | Ask a question. Body: `{"question": "...", "history": [], "documents": ["file.pdf"]}`. `documents` is optional and limits retrieval to those files. Returns `answer` and `sources`. |

Example session:

```bash
curl http://127.0.0.1:8000/health

curl -F "file=@docs/Apple_Q24.pdf" http://127.0.0.1:8000/upload
curl -X POST http://127.0.0.1:8000/ingest
curl http://127.0.0.1:8000/documents

curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"question": "What were Apple'\''s total net sales in fiscal 2024?"}'
```

Notes:
- The API ingests only the upload folder, so it never reads arbitrary server paths. Uploaded names are reduced to their base name. Files over `MAX_UPLOAD_MB` (default 20) are rejected.
- Chat is stateless. To continue a conversation, send earlier turns in `history` as `{"role": "user" | "assistant", "content": "..."}`.
- `/chat` returns each source's file `name`, `page` (1-based, PDFs only) and `distance` (lower is closer).

## Web UI

The UI lives in `frontend/` (Next.js, React, TypeScript). Start the API first, then:

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000
```

The UI calls the API through Next.js (`/api/*`), so the API must be on `http://127.0.0.1:8000`. Set `BACKEND_URL` to point elsewhere.

What you can do in the UI:
- Upload documents, click **Index**, and select which indexed files to chat with (none selected means all).
- Ask questions. Answers are rendered as markdown, with a **Sources** list under each answer (toggle with **Show sources** in the sidebar).
- **Clear chat** resets the conversation. History lives only in the browser tab and is lost on reload.

## Configuration

Set these in `.env` (see `.env.example`). Only `OPENAI_API_KEY` is required.

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | (required) | OpenAI API key |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `CHAT_MODEL` | `gpt-4o-mini` | Chat model for answers |
| `TEMPERATURE` | `0` | Chat model temperature |
| `CHUNK_SIZE` | `1000` | Characters per chunk |
| `CHUNK_OVERLAP` | `200` | Overlap between chunks |
| `TOP_K` | `4` | Chunks retrieved per question |
| `CHROMA_PERSIST_DIR` | `chroma_db` | Where the vector store is saved |
| `CHROMA_COLLECTION` | `documents` | Chroma collection name |
| `UPLOAD_DIR` | `uploads` | Folder the API saves uploads to and ingests from |
| `MAX_UPLOAD_MB` | `20` | Largest file the API accepts, in MB |

## How it works

1. **Ingestion** — LangChain loaders read each file; text is split with `RecursiveCharacterTextSplitter`.
2. **Embedding** — each chunk is embedded with `text-embedding-3-small`.
3. **Storage** — vectors are persisted in `chroma_db/`. Each run syncs the store with the folder:
   - unchanged files are skipped (no embedding calls);
   - new or edited files are re-indexed, replacing their old chunks;
   - files deleted from the folder have their chunks removed.

   Only files under the folder you pass are compared, so several folders can share one store.
4. **Retrieval** — the question is embedded and the top-k most similar chunks are fetched.
5. **Generation** — the chat model answers from those chunks and cites them as `[n]`.

## Tests

```bash
uv run pytest
```

Tests are offline and do not call the OpenAI API. They cover ingestion, sync, and the HTTP endpoints (the chat model is stubbed).
