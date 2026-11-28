"use client";

// Scrollable chat history. Renders user and AI bubbles, markdown for AI answers, the
// "Thinking..." indicator while a request is active, and the sources list under each answer.

import { useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import type { Message, Status } from "@/hooks/useChat";
import type { SourceOut } from "@/lib/types";

type Props = {
  messages: Message[];
  status: Status;
  showSources: boolean;
};

export function MessageList({ messages, status, showSources }: Props) {
  const bottomRef = useRef<HTMLDivElement>(null);

  // Keep the newest message in view. Runs when a message arrives or the thinking indicator changes.
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, status]);

  if (messages.length === 0) {
    return (
      <div className="empty-state">
        <h2>Ask about your documents</h2>
        <p className="muted">
          Upload files in the sidebar, click Index, then ask a question. Answers cite the sources they came from.
        </p>
      </div>
    );
  }

  return (
    <div className="message-list">
      {messages.map((message) => (
        <MessageBubble key={message.id} message={message} showSources={showSources} />
      ))}
      {status === "thinking" && (
        <div className="message message-assistant">
          <div className="bubble thinking" aria-label="Thinking">
            <span className="dot" />
            <span className="dot" />
            <span className="dot" />
            <span className="thinking-text">Thinking...</span>
          </div>
        </div>
      )}
      <div ref={bottomRef} />
    </div>
  );
}

function MessageBubble({ message, showSources }: { message: Message; showSources: boolean }) {
  if (message.role === "user") {
    return (
      <div className="message message-user">
        <div className="bubble">{message.content}</div>
      </div>
    );
  }

  return (
    <div className="message message-assistant">
      <div className={message.isError ? "bubble bubble-error" : "bubble"}>
        {/* react-markdown escapes raw HTML by default, so backend text cannot inject markup. */}
        <div className="markdown">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
        </div>
      </div>
      {showSources && message.sources && message.sources.length > 0 && <Sources sources={message.sources} />}
    </div>
  );
}

// The backend numbers context blocks [1]..[n] in the same order as `sources`, so the list
// index plus one matches the [n] citations in the answer text.
function Sources({ sources }: { sources: SourceOut[] }) {
  return (
    <details className="sources">
      <summary>
        Sources ({sources.length})
      </summary>
      <ol>
        {sources.map((source, i) => (
          <li key={`${source.source}-${i}`}>
            <span className="citation">[{i + 1}]</span>{" "}
            <span className="source-name">{source.name}</span>
            {source.page !== null && <span className="muted"> · page {source.page}</span>}
            <span className="muted"> · distance {source.distance.toFixed(3)}</span>
          </li>
        ))}
      </ol>
    </details>
  );
}
