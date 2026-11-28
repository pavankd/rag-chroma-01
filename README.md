# rag-chroma-01

Chat with your own documents. Point the bot at a folder of `.pdf`, `.txt`, `.md` or `.csv` files and ask questions; answers come from an OpenAI chat model, grounded in your files, with sources cited.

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

Tests are offline and do not call the OpenAI API.
