"use client";

// Chat state for the session: message history, request status, and the send flow.
// History lives in memory only. It is lost on page reload (persistence is a planned extra).

import { useCallback, useRef, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { ChatTurn, SourceOut } from "@/lib/types";

export type Status = "idle" | "thinking" | "error";

export type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: SourceOut[];
  isError?: boolean;
};

// The backend accepts at most 20 history turns (see ChatRequest in api.py).
const MAX_HISTORY_TURNS = 20;

let nextId = 0;
const newId = () => `m${++nextId}`;

export function useChat(getSelectedDocuments: () => string[]) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [status, setStatus] = useState<Status>("idle");

  // A ref, not state: it changes synchronously, so a double-click cannot start two requests.
  const inFlight = useRef(false);
  // Bumped by clearChat(). A reply that arrives after a clear belongs to the old session and is dropped.
  const sessionVersion = useRef(0);

  const send = useCallback(
    async (question: string) => {
      const text = question.trim();
      if (!text || inFlight.current) return;

      inFlight.current = true;
      const version = sessionVersion.current;

      // Build history from the messages that exist before this question. Error bubbles are not sent back.
      const history: ChatTurn[] = messages
        .filter((m) => !m.isError)
        .map((m) => ({ role: m.role, content: m.content }))
        .slice(-MAX_HISTORY_TURNS);

      setMessages((prev) => [...prev, { id: newId(), role: "user", content: text }]);
      setStatus("thinking");

      const documents = getSelectedDocuments();
      try {
        const response = await api.chat({
          question: text,
          history,
          // Empty means "search everything", so omit the field rather than sending [].
          ...(documents.length > 0 ? { documents } : {}),
        });
        if (version !== sessionVersion.current) return;
        setMessages((prev) => [
          ...prev,
          { id: newId(), role: "assistant", content: response.answer, sources: response.sources },
        ]);
        setStatus("idle");
      } catch (error) {
        if (version !== sessionVersion.current) return;
        const message = error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
        setMessages((prev) => [...prev, { id: newId(), role: "assistant", content: message, isError: true }]);
        setStatus("error");
      } finally {
        inFlight.current = false;
      }
    },
    [messages, getSelectedDocuments],
  );

  const clearChat = useCallback(() => {
    sessionVersion.current += 1;
    setMessages([]);
    setStatus("idle");
  }, []);

  return { messages, status, send, clearChat };
}
