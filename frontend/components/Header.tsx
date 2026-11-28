import type { Status } from "@/hooks/useChat";

const STATUS_LABEL: Record<Status, string> = {
  idle: "Idle",
  thinking: "Thinking...",
  error: "Error",
};

// Header with the app title and a status pill that reflects the current chat request.
export function Header({ status }: { status: Status }) {
  return (
    <header className="header">
      <h1 className="header-title">RAG Assistant</h1>
      <span className={`status status-${status}`} role="status" aria-live="polite">
        <span className="status-dot" aria-hidden="true" />
        {STATUS_LABEL[status]}
      </span>
    </header>
  );
}
