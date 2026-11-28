"use client";

import { useEffect, useState } from "react";
import { Composer } from "@/components/Composer";
import { Header } from "@/components/Header";
import { MessageList } from "@/components/MessageList";
import { Sidebar } from "@/components/Sidebar";
import { useChat } from "@/hooks/useChat";
import { useDocuments } from "@/hooks/useDocuments";
import { api } from "@/lib/api";

// Page layout: header on top, sidebar on the left, chat in the centre.
export default function Home() {
  const documents = useDocuments();
  const { messages, status, send, clearChat } = useChat(documents.getSelected);
  const [showSources, setShowSources] = useState(true);
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null);

  // One health check on load, shown in the sidebar's session info.
  useEffect(() => {
    api
      .health()
      .then(() => setBackendOnline(true))
      .catch(() => setBackendOnline(false));
  }, []);

  return (
    <div className="app">
      <Sidebar
        backendOnline={backendOnline}
        messageCount={messages.length}
        showSources={showSources}
        onToggleSources={() => setShowSources((value) => !value)}
        onClearChat={clearChat}
        documents={documents}
      />
      <main className="main">
        <Header status={status} />
        <div className="chat-area">
          <MessageList messages={messages} status={status} showSources={showSources} />
        </div>
        <div className="composer-wrap">
          <Composer disabled={status === "thinking"} onSend={send} />
        </div>
      </main>
    </div>
  );
}
