"use client";

import { useRef } from "react";
import type { useDocuments } from "@/hooks/useDocuments";

const ACCEPT = ".pdf,.txt,.md,.csv";

type Props = ReturnType<typeof useDocuments>;

// Lists uploaded files and lets the user upload, index, and pick which indexed files to chat with.
// If nothing is selected, chat searches all indexed documents.
export function DocumentsPanel({ documents, selected, busy, error, lastIngest, upload, ingest, toggleSelected }: Props) {
  const fileInput = useRef<HTMLInputElement>(null);
  const indexedCount = documents.filter((d) => d.indexed).length;

  return (
    <section className="sidebar-section">
      <h2 className="sidebar-heading">Documents</h2>

      <div className="button-row">
        <button
          type="button"
          className="button button-secondary"
          onClick={() => fileInput.current?.click()}
          disabled={busy}
        >
          Upload
        </button>
        <button type="button" className="button button-secondary" onClick={ingest} disabled={busy}>
          Index
        </button>
        <input
          ref={fileInput}
          type="file"
          accept={ACCEPT}
          multiple
          hidden
          onChange={(event) => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = ""; // allow picking the same file again later
            if (files.length > 0) void upload(files);
          }}
        />
      </div>

      {documents.length === 0 ? (
        <p className="muted">No documents yet. Upload a .pdf, .txt, .md or .csv file.</p>
      ) : (
        <>
          <p className="muted">
            {selected.size > 0
              ? `Chatting with ${selected.size} selected document(s).`
              : `Chatting with all ${indexedCount} indexed document(s).`}
          </p>
          <ul className="doc-list">
            {documents.map((doc) => (
              <li key={doc.name} className="doc-item">
                <label>
                  <input
                    type="checkbox"
                    checked={selected.has(doc.name)}
                    disabled={!doc.indexed}
                    onChange={() => toggleSelected(doc.name)}
                  />
                  <span className="doc-name" title={doc.name}>
                    {doc.name}
                  </span>
                </label>
                <span className={doc.indexed ? "badge badge-ok" : "badge"}>
                  {doc.indexed ? `${doc.chunks} chunks` : "not indexed"}
                </span>
              </li>
            ))}
          </ul>
        </>
      )}

      {lastIngest && !error && (
        <p className="muted small">
          Indexed {lastIngest.files_indexed} file(s), skipped {lastIngest.files_skipped}, removed{" "}
          {lastIngest.files_removed}.
        </p>
      )}
      {error && <p className="error-text small">{error}</p>}
    </section>
  );
}
