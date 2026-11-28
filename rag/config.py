"""Central configuration, loaded from environment variables (and a local .env file)."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    embedding_model: str = "text-embedding-3-small"
    chat_model: str = "gpt-4o-mini"
    temperature: float = 0.0
    chunk_size: int = 1000
    chunk_overlap: int = 200
    top_k: int = 4
    chroma_persist_dir: str = "chroma_db"
    collection_name: str = "documents"
    upload_dir: str = "uploads"
    max_upload_mb: int = 20

    @classmethod
    def from_env(cls, **overrides) -> "Settings":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set. Add it to .env or the environment.")

        values = {
            "openai_api_key": api_key,
            "embedding_model": os.getenv("EMBEDDING_MODEL", cls.embedding_model),
            "chat_model": os.getenv("CHAT_MODEL", cls.chat_model),
            "temperature": float(os.getenv("TEMPERATURE", cls.temperature)),
            "chunk_size": int(os.getenv("CHUNK_SIZE", cls.chunk_size)),
            "chunk_overlap": int(os.getenv("CHUNK_OVERLAP", cls.chunk_overlap)),
            "top_k": int(os.getenv("TOP_K", cls.top_k)),
            "chroma_persist_dir": os.getenv("CHROMA_PERSIST_DIR", cls.chroma_persist_dir),
            "collection_name": os.getenv("CHROMA_COLLECTION", cls.collection_name),
            "upload_dir": os.getenv("UPLOAD_DIR", cls.upload_dir),
            "max_upload_mb": int(os.getenv("MAX_UPLOAD_MB", cls.max_upload_mb)),
        }
        values.update({k: v for k, v in overrides.items() if v is not None})
        return cls(**values)
