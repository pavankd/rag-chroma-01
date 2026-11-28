// Typed client for the RAG backend. All paths go through the Next.js /api proxy (see next.config.ts).

import type {
  ChatRequest,
  ChatResponse,
  DocumentsResponse,
  HealthResponse,
  IngestResponse,
  UploadResponse,
} from "./types";

const BASE_PATH = "/api";

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

// Sends a request and returns parsed JSON. Turns network failures and HTTP errors into
// ApiError with a readable message. FastAPI puts errors in `detail`, as a string or a list.
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${BASE_PATH}${path}`, init);
  } catch {
    throw new ApiError("Cannot reach the server. Is the API running on port 8000?", 0);
  }

  if (!response.ok) {
    let message = response.statusText || `Request failed (${response.status})`;
    try {
      const body = (await response.json()) as { detail?: unknown };
      if (typeof body.detail === "string") {
        message = body.detail;
      } else if (Array.isArray(body.detail) && body.detail.length > 0) {
        message = "Invalid request. Check the input and try again.";
      }
    } catch {
      // Body was not JSON; keep the status text.
    }
    throw new ApiError(message, response.status);
  }

  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),

  documents: () => request<DocumentsResponse>("/documents"),

  // Multipart upload. Do not set Content-Type by hand: the browser adds the boundary.
  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<UploadResponse>("/upload", { method: "POST", body: form });
  },

  ingest: () => request<IngestResponse>("/ingest", { method: "POST" }),

  chat: (body: ChatRequest) =>
    request<ChatResponse>("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};
