"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  Check,
  Code2,
  Copy,
  Download,
  Eye,
  FileCode2,
  Loader2,
  X,
} from "lucide-react";
import {
  buildSandboxedArtifactSrcDoc,
  downloadArtifactHtml,
  exportArtifactAsPng,
  inlineArtifactAssets,
} from "@/lib/artifact-renderer";
import type { ChatArtifact } from "@/lib/types";
import { cn } from "@/lib/utils";
import { Button, useToast } from "@/components/ui";

export interface ArtifactCanvasProps {
  artifact: ChatArtifact | null;
  artifacts: ChatArtifact[];
  onSelectArtifact: (artifact: ChatArtifact) => void;
  onClose: () => void;
}

export function ArtifactCanvas({
  artifact,
  artifacts,
  onSelectArtifact,
  onClose,
}: ArtifactCanvasProps) {
  const toast = useToast();
  const stageRef = useRef<HTMLDivElement>(null);
  const iframeRef = useRef<HTMLIFrameElement>(null);

  const [mode, setMode] = useState<"preview" | "code">("preview");
  const [srcDoc, setSrcDoc] = useState<string>("");
  const [preparing, setPreparing] = useState(false);
  const [exportingPng, setExportingPng] = useState(false);
  const [copied, setCopied] = useState(false);
  const [containerSize, setContainerSize] = useState({
    width: 640,
    height: 640,
  });

  useEffect(() => {
    const el = stageRef.current;
    if (!el) return;

    const update = () => {
      const rect = el.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        setContainerSize({ width: rect.width, height: rect.height });
      }
    };
    update();

    const observer = new ResizeObserver(() => update());
    observer.observe(el);
    return () => observer.disconnect();
  }, [artifact?.id, mode]);

  useEffect(() => {
    if (!artifact) {
      setSrcDoc("");
      return;
    }

    let cancelled = false;
    setPreparing(true);

    inlineArtifactAssets(artifact.html_code)
      .then((inlined) => {
        if (cancelled) return;
        const doc = buildSandboxedArtifactSrcDoc(
          inlined,
          artifact.width,
          artifact.height
        );
        setSrcDoc(doc);
      })
      .catch(() => {
        if (cancelled) return;
        setSrcDoc(
          buildSandboxedArtifactSrcDoc(
            artifact.html_code,
            artifact.width,
            artifact.height
          )
        );
      })
      .finally(() => {
        if (!cancelled) setPreparing(false);
      });

    return () => {
      cancelled = true;
    };
  }, [artifact]);

  const sortedVersions = useMemo(
    () =>
      [...artifacts].sort(
        (a, b) =>
          (a.version || 0) - (b.version || 0) ||
          a.created_at.localeCompare(b.created_at)
      ),
    [artifacts]
  );

  if (!artifact) return null;

  const padding = 40;
  const availW = Math.max(180, containerSize.width - padding);
  const availH = Math.max(180, containerSize.height - padding);
  const scale = Math.min(availW / artifact.width, availH / artifact.height, 1);
  const scaledW = Math.round(artifact.width * scale);
  const scaledH = Math.round(artifact.height * scale);

  const handleExportPng = async () => {
    setExportingPng(true);
    try {
      await exportArtifactAsPng(
        artifact,
        mode === "preview" ? iframeRef.current : null
      );
      toast.success(
        "PNG exported",
        `${artifact.title} (${artifact.width}×${artifact.height})`
      );
    } catch (err) {
      toast.error(
        "Could not export PNG",
        err instanceof Error ? err.message : "Capture failed"
      );
    } finally {
      setExportingPng(false);
    }
  };

  const handleDownloadHtml = async () => {
    try {
      await downloadArtifactHtml(artifact);
      toast.success("HTML downloaded");
    } catch {
      toast.error("Could not download HTML");
    }
  };

  const handleCopyHtml = async () => {
    try {
      await navigator.clipboard.writeText(artifact.html_code);
      setCopied(true);
      toast.success("HTML copied");
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      toast.error("Could not copy HTML");
    }
  };

  return (
    <>
      <div
        className="fixed inset-0 z-30 bg-black/35 lg:hidden"
        onClick={onClose}
      />

      <section
        aria-label="Artifact Canvas"
        className="fixed inset-y-0 right-0 z-40 flex w-full max-w-[96vw] flex-col border-l border-[var(--border-hairline)] bg-[var(--bg-sidebar)] shadow-[var(--shadow-modal)] lg:static lg:z-auto lg:w-[48%] lg:min-w-[440px] lg:max-w-[780px] lg:shrink-0 lg:shadow-none"
      >
        {/* Single Minimal 48px Chrome Bar */}
        <div className="flex h-12 shrink-0 items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3.5">
          <div className="flex min-w-0 items-center gap-2">
            <h2 className="truncate text-[13.5px] font-semibold tracking-[-0.01em] text-[var(--ink-primary)]">
              {artifact.title}
            </h2>
            <span className="hidden xl:inline shrink-0 font-mono text-[11.5px] tabular-nums text-[var(--ink-muted)]">
              {artifact.width}×{artifact.height}
            </span>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            {/* Version Selector (only when >1 version) */}
            {sortedVersions.length > 1 && (
              <select
                value={artifact.id}
                onChange={(e) => {
                  const found = sortedVersions.find(
                    (v) => v.id === e.target.value
                  );
                  if (found) onSelectArtifact(found);
                }}
                aria-label="Artifact version"
                className="h-7 rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-1.5 font-mono text-[11.5px] text-[var(--ink-primary)] cursor-pointer"
              >
                {sortedVersions.map((ver) => (
                  <option key={ver.id} value={ver.id}>
                    v{ver.version}
                  </option>
                ))}
              </select>
            )}

            {/* Preview / Code Segmented Switch */}
            <div className="inline-flex items-center rounded-[7px] bg-[var(--bg-hover)] p-0.5">
              <button
                type="button"
                onClick={() => setMode("preview")}
                className={cn(
                  "inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11.5px] font-medium transition-colors cursor-pointer",
                  mode === "preview"
                    ? "bg-[var(--bg-surface)] text-[var(--ink-primary)]"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                )}
              >
                <Eye className="h-3 w-3" />
                <span className="hidden sm:inline">Preview</span>
              </button>
              <button
                type="button"
                onClick={() => setMode("code")}
                className={cn(
                  "inline-flex items-center gap-1 rounded-[5px] px-2 py-0.5 text-[11.5px] font-medium transition-colors cursor-pointer",
                  mode === "code"
                    ? "bg-[var(--bg-surface)] text-[var(--ink-primary)]"
                    : "text-[var(--ink-muted)] hover:text-[var(--ink-primary)]"
                )}
              >
                <Code2 className="h-3 w-3" />
                <span className="hidden sm:inline">Code</span>
              </button>
            </div>

            <Button
              variant="primary"
              size="xs"
              loading={exportingPng}
              disabled={preparing}
              onClick={() => void handleExportPng()}
              title="Export PNG"
            >
              <Download className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Export PNG</span>
            </Button>

            <button
              type="button"
              onClick={() => void handleDownloadHtml()}
              title="Download HTML"
              aria-label="Download HTML"
              className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <FileCode2 className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              onClick={() => void handleCopyHtml()}
              title="Copy HTML"
              aria-label="Copy HTML"
              className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              {copied ? (
                <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
            </button>

            <button
              type="button"
              onClick={onClose}
              aria-label="Close canvas"
              className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>

        {/* Stage */}
        {mode === "preview" ? (
          <div
            ref={stageRef}
            className="bg-workbench-dots relative flex flex-1 items-center justify-center overflow-hidden p-5"
          >
            {preparing ? (
              <div className="flex items-center gap-2 text-[12.5px] text-[var(--ink-secondary)]">
                <Loader2 className="h-4 w-4 animate-spin text-[var(--ink-muted)]" />
                <span>Rendering preview…</span>
              </div>
            ) : (
              <div
                className="relative overflow-hidden rounded-[6px] border border-[var(--border-hairline)] bg-white shadow-[0_12px_36px_rgba(0,0,0,0.14)]"
                style={{
                  width: `${scaledW}px`,
                  height: `${scaledH}px`,
                }}
              >
                <iframe
                  ref={iframeRef}
                  key={`${artifact.id}-${artifact.version}`}
                  title={artifact.title}
                  sandbox="allow-scripts"
                  srcDoc={srcDoc}
                  style={{
                    width: `${artifact.width}px`,
                    height: `${artifact.height}px`,
                    transform: `scale(${scale})`,
                    transformOrigin: "top left",
                    border: "0",
                    display: "block",
                  }}
                />
              </div>
            )}

            <span className="pointer-events-none absolute bottom-3 right-3 font-mono text-[11px] tabular-nums text-[var(--ink-muted)]">
              {Math.round(scale * 100)}%
            </span>
          </div>
        ) : (
          <div className="flex-1 overflow-auto bg-[#0e1014] p-4 font-mono text-[12px] leading-relaxed text-[#e6edf3]">
            <pre className="whitespace-pre-wrap break-words">
              <code>{artifact.html_code}</code>
            </pre>
          </div>
        )}
      </section>
    </>
  );
}
