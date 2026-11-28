// Types mirror the FastAPI models in ../api.py. Keep them in sync when the API changes.

export type HealthResponse = { status: string };

export type UploadResponse = { name: string; size_bytes: number };

export type IngestResponse = {
  files_indexed: number;
  files_skipped: number;
  files_removed: number;
  chunks_added: number;
};

export type DocumentOut = {
  name: string;
  size_bytes: number;
  indexed: boolean;
  chunks: number;
};

export type DocumentsResponse = { documents: DocumentOut[] };

export type ChatTurn = { role: "user" | "assistant"; content: string };

export type ChatRequest = {
  question: string;
  history?: ChatTurn[];
  // File names to restrict retrieval to. Omit to search every indexed document.
  documents?: string[];
};

export type SourceOut = {
  name: string;
  source: string;
  page: number | null; // 1-based, PDFs only
  distance: number; // Chroma L2 distance: lower means a closer match
};

export type ChatResponse = { answer: string; sources: SourceOut[] };
