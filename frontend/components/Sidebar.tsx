import { DocumentsPanel } from "@/components/DocumentsPanel";
import type { useDocuments } from "@/hooks/useDocuments";

type Props = {
  backendOnline: boolean | null; // null while the health check is pending
  messageCount: number;
  showSources: boolean;
  onToggleSources: () => void;
  onClearChat: () => void;
  documents: ReturnType<typeof useDocuments>;
};

// Left sidebar: session controls, session info, and the document library.
export function Sidebar({
  backendOnline,
  messageCount,
  showSources,
  onToggleSources,
  onClearChat,
  documents,
}: Props) {
  const backendLabel = backendOnline === null ? "Checking..." : backendOnline ? "Online" : "Offline";

  return (
    <aside className="sidebar">
      <section className="sidebar-section">
        <h2 className="sidebar-heading">Chat</h2>
        <label className="toggle">
          <input type="checkbox" checked={showSources} onChange={onToggleSources} />
          <span>Show sources</span>
        </label>
        <button type="button" className="button button-secondary" onClick={onClearChat} disabled={messageCount === 0}>
          Clear chat
        </button>
      </section>

      <section className="sidebar-section">
        <h2 className="sidebar-heading">Session</h2>
        <dl className="info-list">
          <dt>Backend</dt>
          <dd>{backendLabel}</dd>
          <dt>Messages</dt>
          <dd>{messageCount}</dd>
          <dt>Session ID</dt>
          <dd className="muted">Coming soon</dd>
        </dl>
      </section>

      <DocumentsPanel {...documents} />
    </aside>
  );
}
