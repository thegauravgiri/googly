"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  AlertCircle,
  ExternalLink,
  FileText,
  RotateCw,
  X,
} from "lucide-react";
import { api } from "@/lib/api";
import type { KbDocOut } from "@/lib/types";
import { Button } from "@/components/ui";

interface KbDocumentViewerProps {
  docIdOrSlug: string | null;
  onClose: () => void;
}

function isExternalHttpUrl(value: string | null | undefined): value is string {
  if (!value) return false;
  const trimmed = value.trim();
  return trimmed.startsWith("http://") || trimmed.startsWith("https://");
}

export function KbDocumentViewer({ docIdOrSlug, onClose }: KbDocumentViewerProps) {
  const [doc, setDoc] = useState<KbDocOut | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadDoc = useCallback(async (idOrSlug: string) => {
    setLoading(true);
    setError(null);
    try {
      const fetched = await api.kb.get(idOrSlug);
      setDoc(fetched);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not load document."
      );
      setDoc(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!docIdOrSlug) {
      setDoc(null);
      setError(null);
      return;
    }
    void loadDoc(docIdOrSlug);
  }, [docIdOrSlug, loadDoc]);

  if (!docIdOrSlug) return null;

  const originalUrl = isExternalHttpUrl(doc?.source_path)
    ? doc.source_path.trim()
    : null;
  const kbHref = doc ? `/kb/${doc.id}` : `/kb/${encodeURIComponent(docIdOrSlug)}`;

  return (
    <>
      <div
        className="fixed inset-0 z-30 bg-black/35 lg:hidden"
        onClick={onClose}
      />

      <section
        aria-label="Document Viewer"
        className="fixed inset-y-0 right-0 z-40 flex w-full max-w-[96vw] flex-col border-l border-[var(--border-hairline)] bg-[var(--bg-canvas)] shadow-[var(--shadow-modal)] lg:static lg:z-auto lg:w-[46%] lg:min-w-[420px] lg:max-w-[720px] lg:shrink-0 lg:shadow-none"
      >
        <div className="flex h-12 shrink-0 items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-sidebar)] px-3.5">
          <div className="flex min-w-0 items-center gap-2">
            <FileText className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
            <h2 className="truncate text-[13.5px] font-semibold tracking-[-0.01em] text-[var(--ink-primary)]">
              {doc?.title || (loading ? "Loading document..." : "Document")}
            </h2>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {originalUrl && (
              <a
                href={originalUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex h-7 items-center gap-1 rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[12px] font-medium text-[var(--ink-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)]"
                title="Open original Google Doc or source URL"
              >
                <span>Original</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
            <Link
              href={kbHref}
              className="inline-flex h-7 items-center gap-1 rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[12px] font-medium text-[var(--ink-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)]"
              title="Open in full Knowledge Base view"
            >
              <span>Open page</span>
              <ExternalLink className="h-3 w-3" />
            </Link>
            <button
              type="button"
              onClick={onClose}
              aria-label="Close document viewer"
              className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-5">
          {loading ? (
            <div className="space-y-3 animate-pulse">
              <div className="h-5 w-2/3 rounded bg-[var(--bg-hover)]" />
              <div className="h-3.5 w-1/3 rounded bg-[var(--bg-hover)]" />
              <div className="mt-4 space-y-2">
                <div className="h-3.5 w-full rounded bg-[var(--bg-hover)]" />
                <div className="h-3.5 w-11/12 rounded bg-[var(--bg-hover)]" />
                <div className="h-3.5 w-4/5 rounded bg-[var(--bg-hover)]" />
              </div>
            </div>
          ) : error ? (
            <div className="flex flex-col items-start gap-3 rounded-[8px] border border-[var(--danger-border)] bg-[var(--danger-tint)] p-4 text-[13px] text-[var(--status-danger)]">
              <div className="flex items-center gap-2 font-medium">
                <AlertCircle className="h-4 w-4 shrink-0" />
                <span>Could not load document</span>
              </div>
              <p className="text-[12.5px] opacity-90">{error}</p>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void loadDoc(docIdOrSlug)}
                className="gap-1.5"
              >
                <RotateCw className="h-3.5 w-3.5" />
                Retry
              </Button>
            </div>
          ) : doc ? (
            <article className="space-y-4">
              <header className="border-b border-[var(--border-hairline)] pb-3">
                <h1 className="text-[18px] font-semibold tracking-[-0.015em] text-[var(--ink-primary)]">
                  {doc.title}
                </h1>
                <div className="mt-2 flex flex-wrap items-center gap-2 text-[11.5px] text-[var(--ink-muted)]">
                  <span className="rounded-[5px] bg-[var(--bg-hover)] px-2 py-0.5 font-medium text-[var(--ink-secondary)]">
                    {doc.status === "published" ? "Published" : "Draft"}
                  </span>
                  <span>v{doc.version}</span>
                  {doc.tags?.map((tag) => (
                    <span
                      key={tag}
                      className="rounded-[5px] border border-[var(--border-hairline)] px-1.5 py-0.5"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </header>

              <div className="googly-prose text-[13.5px] leading-relaxed">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={{
                    a: ({ href, children, ...props }) => (
                      <a
                        href={href}
                        target="_blank"
                        rel="noopener noreferrer"
                        {...props}
                      >
                        {children}
                      </a>
                    ),
                  }}
                >
                  {doc.content_md || "_This document has no published content yet._"}
                </ReactMarkdown>
              </div>
            </article>
          ) : null}
        </div>
      </section>
    </>
  );
}
