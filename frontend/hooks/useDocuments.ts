"use client";

// Document library: lists uploaded files, uploads new ones, triggers indexing, and tracks
// which indexed files the user has selected for chat.

import { useCallback, useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { DocumentOut, IngestResponse } from "@/lib/types";

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentOut[]>([]);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastIngest, setLastIngest] = useState<IngestResponse | null>(null);

  const refresh = useCallback(async () => {
    try {
      const response = await api.documents();
      setDocuments(response.documents);
      // Drop selections for files that no longer exist, and only keep indexed files selected.
      setSelected((prev) => {
        const valid = new Set(response.documents.filter((d) => d.indexed).map((d) => d.name));
        return new Set([...prev].filter((name) => valid.has(name)));
      });
      setError(null);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not load documents.");
    }
  }, []);

  // Load the list once on mount. The state updates happen in promise callbacks, not
  // synchronously in the effect body.
  useEffect(() => {
    api
      .documents()
      .then((response) => {
        setDocuments(response.documents);
        setError(null);
      })
      .catch((err: unknown) => {
        setError(err instanceof ApiError ? err.message : "Could not load documents.");
      });
  }, []);

  // Uploads run one after another so one failure does not hide the others.
  const upload = useCallback(
    async (files: File[]) => {
      setBusy(true);
      const failures: string[] = [];
      for (const file of files) {
        try {
          await api.upload(file);
        } catch (err) {
          failures.push(`${file.name}: ${err instanceof ApiError ? err.message : "upload failed"}`);
        }
      }
      await refresh();
      setError(failures.length > 0 ? failures.join(" ") : null);
      setBusy(false);
    },
    [refresh],
  );

  const ingest = useCallback(async () => {
    setBusy(true);
    try {
      setLastIngest(await api.ingest());
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Indexing failed.");
    } finally {
      setBusy(false);
    }
  }, [refresh]);

  const toggleSelected = useCallback((name: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  }, []);

  const getSelected = useCallback(() => [...selected], [selected]);

  return { documents, selected, busy, error, lastIngest, upload, ingest, toggleSelected, getSelected };
}
