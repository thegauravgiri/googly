"use client";

import React, { useMemo, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  AlertTriangle,
  Brain,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Download,
  ExternalLink,
  FileText,
  FileUp,
  ImagePlus,
  Layout,
  Link2,
} from "lucide-react";
import { resolveAssetUrl } from "@/lib/api";
import {
  exportArtifactAsPng,
  getCachedAssetDataUrl,
  triggerDownload,
} from "@/lib/artifact-renderer";
import type {
  ChatArtifact,
  ChatAsset,
  CitationOut,
  MessageOut,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import { BrandMark, Button, useToast } from "@/components/ui";
import { ToolCallAccordion } from "./ToolCallAccordion";

export interface MessageItemProps {
  message: MessageOut;
  modelLabel?: string;
  showSenderName?: boolean;
  isLatestAssistant?: boolean;
  isStreaming?: boolean;
  streamingStageLabel?: string | null;
  thoughtText?: string | null;
  generatedAssets?: ChatAsset[];
  onSelectCitation?: (citation: CitationOut) => void;
  onOpenKbDoc?: (docIdOrSlug: string) => void;
  onPromoteToKb?: (message: MessageOut) => void;
  onSaveToMemory?: (message: MessageOut) => void;
  onOpenArtifact?: (artifact: ChatArtifact) => void;
  onAttachAsset?: (asset: ChatAsset) => void;
  readOnlyActions?: boolean;
}

function rewriteLegacyKbCitations(
  content: string,
  citations?: CitationOut[]
): string {
  if (!content) return content;

  // 1. Replace legacy [KB-N] tokens (including any surrounding code backticks)
  //    with direct clickable Markdown links to /kb/<doc_id>.
  let out = content.replace(
    /`*\s*\[KB-(\d+)\]\s*`*/gi,
    (_match, rawIdx: string) => {
      const idx = Number(rawIdx);
      const cit =
        Number.isInteger(idx) && idx >= 1 && citations
          ? citations[idx - 1]
          : undefined;
      if (!cit) return "";
      const target =
        cit.kb_url || `/kb/${encodeURIComponent(cit.doc_id || cit.slug)}`;
      const safeTitle = (cit.title || "Document").replace(/[\[\]]/g, "");
      return `[${safeTitle}](${target})`;
    }
  );

  // 2. Unwrap any backtick-wrapped /kb/ Markdown links (including multi-link
  //    backtick spans like `[A](/kb/1), [B](/kb/2)`).
  out = out.replace(
    /`+([^`]*\[[^\]]+\]\(\/kb\/[^)\s]+\)[^`]*)`+/g,
    "$1"
  );

  // 3. Clean up any trailing/double comma left if an out-of-range [KB-N] was stripped.
  out = out.replace(/,\s*(?=[,|)\n]|$)/g, "");

  return out;
}

function getEvidenceDotColor(tag: string): string {
  if (tag === "published") return "var(--status-success)";
  if (tag === "organizer_provided") return "var(--status-info)";
  return "var(--status-warning)";
}

function extractGeneratedAssetsFromToolCalls(
  message: MessageOut
): ChatAsset[] {
  const list: ChatAsset[] = [];
  for (const tc of message.tool_calls || []) {
    if (tc.name !== "generate_image" || tc.status !== "ok") continue;
    const res = tc.result;
    if (!res || typeof res !== "object") continue;
    const obj = res as Record<string, unknown>;
    const id = String(obj.id || obj.asset_id || "").trim();
    const url = String(obj.url || (id ? `/api/v1/assets/${id}` : "")).trim();
    if (!id || !url) continue;
    list.push({
      id,
      chat_id: (obj.chat_id as string | null) ?? message.chat_id,
      owner_id: (obj.owner_id as string | null) ?? null,
      filename: String(obj.filename || `generated-${id.slice(0, 6)}.png`),
      mime_type: String(obj.mime_type || "image/png"),
      source: String(obj.source || "generated"),
      prompt:
        typeof obj.prompt === "string"
          ? obj.prompt
          : typeof tc.args?.prompt === "string"
            ? tc.args.prompt
            : null,
      width: Number(obj.width) || 1024,
      height: Number(obj.height) || 1024,
      size_bytes: Number(obj.size_bytes) || 0,
      url,
      created_at: String(obj.created_at || message.created_at),
    });
  }
  return list;
}

function GeneratedAssetCard({
  asset,
  onAttach,
}: {
  asset: ChatAsset;
  onAttach?: (asset: ChatAsset) => void;
}) {
  const toast = useToast();
  const [copiedUrl, setCopiedUrl] = useState(false);
  const [downloading, setDownloading] = useState(false);

  const handleDownload = async () => {
    setDownloading(true);
    try {
      const dataUrl = await getCachedAssetDataUrl(asset.id);
      const name = asset.filename.endsWith(".png")
        ? asset.filename
        : `${asset.filename.replace(/\.[^.]+$/, "")}.png`;
      triggerDownload(dataUrl, name);
    } catch {
      triggerDownload(resolveAssetUrl(asset.url), asset.filename);
    } finally {
      setDownloading(false);
    }
  };

  const handleCopyUrl = async () => {
    try {
      await navigator.clipboard.writeText(asset.url);
      setCopiedUrl(true);
      toast.success("URL copied");
      window.setTimeout(() => setCopiedUrl(false), 1800);
    } catch {
      toast.error("Could not copy URL");
    }
  };

  return (
    <div className="overflow-hidden rounded-[10px] border border-[var(--border-hairline)] bg-[var(--bg-canvas)]">
      <div className="relative flex items-center justify-center bg-[var(--bg-sidebar)] p-2">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={resolveAssetUrl(asset.url)}
          alt={asset.prompt || asset.filename}
          className="max-h-[260px] w-full rounded-[6px] object-contain"
        />
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-[var(--border-hairline)] px-3 py-2">
        <div className="min-w-0">
          <div className="truncate text-[12.5px] font-medium text-[var(--ink-primary)]">
            {asset.filename}
          </div>
          <div className="text-[11.5px] tabular-nums text-[var(--ink-muted)]">
            {asset.width}×{asset.height}
          </div>
        </div>

        <div className="flex items-center gap-1 shrink-0">
          <Button
            variant="ghost"
            size="xs"
            loading={downloading}
            onClick={() => void handleDownload()}
          >
            <Download className="h-3.5 w-3.5" />
            PNG
          </Button>
          {onAttach && (
            <Button
              variant="ghost"
              size="xs"
              onClick={() => onAttach(asset)}
            >
              <ImagePlus className="h-3.5 w-3.5" />
              Use in prompt
            </Button>
          )}
          <Button
            variant="ghost"
            size="xs"
            onClick={() => void handleCopyUrl()}
            title="Copy asset URL"
          >
            {copiedUrl ? (
              <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
            ) : (
              <Link2 className="h-3.5 w-3.5" />
            )}
          </Button>
        </div>
      </div>
    </div>
  );
}

function ArtifactSummaryCard({
  artifact,
  onOpen,
}: {
  artifact: ChatArtifact;
  onOpen?: (artifact: ChatArtifact) => void;
}) {
  const toast = useToast();
  const [exporting, setExporting] = useState(false);

  const handleExport = async () => {
    setExporting(true);
    try {
      await exportArtifactAsPng(artifact);
      toast.success(
        "PNG exported",
        `${artifact.title} (${artifact.width}×${artifact.height})`
      );
    } catch (err) {
      toast.error(
        "Export failed",
        err instanceof Error ? err.message : "Could not render PNG"
      );
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-[9px] border border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3.5 py-2.5 transition-colors hover:border-[var(--border-strong)]">
      <div className="flex min-w-0 items-center gap-2.5">
        <Layout className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
        <div className="min-w-0">
          <div className="truncate text-[13.5px] font-medium text-[var(--ink-primary)]">
            {artifact.title}
          </div>
          <div className="font-mono text-[11.5px] tabular-nums text-[var(--ink-muted)]">
            v{artifact.version || 1} · {artifact.width}×{artifact.height}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-1.5 shrink-0">
        {onOpen && (
          <Button
            variant="secondary"
            size="xs"
            onClick={() => onOpen(artifact)}
          >
            <ExternalLink className="h-3 w-3" />
            Open
          </Button>
        )}
        <Button
          variant="ghost"
          size="xs"
          loading={exporting}
          onClick={() => void handleExport()}
        >
          <Download className="h-3 w-3" />
          PNG
        </Button>
      </div>
    </div>
  );
}

export function MessageItem({
  message,
  showSenderName = false,
  isLatestAssistant = false,
  isStreaming = false,
  streamingStageLabel,
  thoughtText,
  generatedAssets,
  onSelectCitation,
  onOpenKbDoc,
  onPromoteToKb,
  onSaveToMemory,
  onOpenArtifact,
  onAttachAsset,
  readOnlyActions = false,
}: MessageItemProps) {
  const [copied, setCopied] = useState(false);
  const [showThought, setShowThought] = useState(false);

  const renderedContent = useMemo(
    () => rewriteLegacyKbCitations(message.content || "", message.citations),
    [message.content, message.citations]
  );

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(message.content || "");
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Ignore clipboard failures
    }
  };

  const allGeneratedAssets = useMemo(() => {
    const map = new Map<string, ChatAsset>();
    for (const a of extractGeneratedAssetsFromToolCalls(message)) {
      map.set(a.id, a);
    }
    for (const a of generatedAssets || []) {
      map.set(a.id, a);
    }
    return Array.from(map.values());
  }, [message, generatedAssets]);

  const messageArtifacts = useMemo(() => {
    const map = new Map<string, ChatArtifact>();
    for (const art of message.artifacts || []) {
      const key = art.id || art.artifact_id || `${art.title}-${art.version}`;
      map.set(key, { ...art, id: art.id || art.artifact_id || key });
    }
    return Array.from(map.values());
  }, [message.artifacts]);

  if (message.role === "user") {
    const attachments = message.attachments || [];
    return (
      <div className="flex justify-end">
        <div className="max-w-[82%] sm:max-w-[74%] flex flex-col items-end gap-1.5">
          {showSenderName && message.sender_name && (
            <span className="px-1 text-[11.5px] text-[var(--ink-muted)]">
              {message.sender_name}
            </span>
          )}

          {attachments.length > 0 && (
            <div className="flex flex-wrap justify-end gap-2">
              {attachments.map((att) => (
                <a
                  key={att.id}
                  href={resolveAssetUrl(att.url)}
                  target="_blank"
                  rel="noopener noreferrer"
                  title={att.filename}
                  className="overflow-hidden rounded-[8px] border border-[var(--border-hairline)] bg-[var(--bg-hover)]"
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={resolveAssetUrl(att.url)}
                    alt={att.filename}
                    className="h-24 w-24 object-cover block"
                  />
                </a>
              ))}
            </div>
          )}

          <div className="rounded-[14px] bg-[var(--bg-hover)] px-4 py-2.5 text-[14px] leading-relaxed text-[var(--ink-primary)] whitespace-pre-wrap">
            {message.content}
          </div>
        </div>
      </div>
    );
  }

  // Retrieval only ever uses published knowledge, so no draft-source warning is needed.
  const hasDraftCitation = false;

  return (
    <div className="group flex items-start gap-3">
      {/* Bare BrandMark */}
      <div className="mt-1 shrink-0">
        <BrandMark size="sm" />
      </div>

      <div className="min-w-0 flex-1">
        {/* Live Streaming Stage */}
        {isStreaming && streamingStageLabel && !message.content && (
          <div className="mb-2 flex items-center gap-2 text-[13px] text-[var(--ink-secondary)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--ink-muted)] animate-pulse" />
            <span>{streamingStageLabel}</span>
          </div>
        )}

        {/* Tool Calls */}
        {message.tool_calls && message.tool_calls.length > 0 && (
          <ToolCallAccordion
            toolCalls={message.tool_calls}
            defaultExpanded={false}
          />
        )}

        {/* Collapsible Reasoning Trace */}
        {thoughtText && (
          <div className="mb-2.5">
            <button
              type="button"
              onClick={() => setShowThought((prev) => !prev)}
              className="inline-flex items-center gap-1 py-0.5 text-[12px] text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              {showThought ? (
                <ChevronDown className="h-3.5 w-3.5" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" />
              )}
              <span>Reasoning</span>
            </button>
            {showThought && (
              <div className="mt-1 ml-1.5 border-l border-[var(--border-hairline)] pl-3 text-[12.5px] leading-relaxed text-[var(--ink-secondary)] whitespace-pre-wrap">
                {thoughtText}
              </div>
            )}
          </div>
        )}

        {/* Assistant Markdown Prose */}
        {renderedContent ? (
          <div className="googly-prose">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                a: ({ href, children, ...props }) => {
                  const rawHref = (href || "").trim();
                  const kbMatch = rawHref.match(/^\/kb\/([^/?#]+)/);
                  if (kbMatch && onOpenKbDoc) {
                    const docIdOrSlug = decodeURIComponent(kbMatch[1]);
                    return (
                      <a
                        href={rawHref}
                        onClick={(e) => {
                          if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) {
                            return;
                          }
                          e.preventDefault();
                          onOpenKbDoc(docIdOrSlug);
                        }}
                        className="inline-flex items-center gap-1 rounded-[5px] bg-[var(--bg-hover)] px-1.5 py-0.5 text-[12.5px] font-medium text-[var(--ink-primary)] no-underline transition-colors hover:bg-[var(--bg-active)] align-baseline"
                        title="View document"
                        {...props}
                      >
                        <FileText className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                        <span>{children}</span>
                      </a>
                    );
                  }
                  return (
                    <a
                      href={href}
                      target="_blank"
                      rel="noopener noreferrer"
                      {...props}
                    >
                      {children}
                    </a>
                  );
                },
              }}
            >
              {renderedContent}
            </ReactMarkdown>
            {isStreaming && (
              <span className="ml-0.5 inline-block h-3.5 w-1.5 align-middle bg-[var(--ink-muted)] animate-pulse rounded-[1px]" />
            )}
          </div>
        ) : isStreaming && !streamingStageLabel ? (
          <div className="flex items-center gap-2 py-1 text-[13px] text-[var(--ink-muted)]">
            <span className="h-1.5 w-1.5 rounded-full bg-[var(--ink-muted)] animate-pulse" />
            <span>Thinking...</span>
          </div>
        ) : null}

        {/* Generated Images */}
        {allGeneratedAssets.length > 0 && (
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            {allGeneratedAssets.map((asset) => (
              <GeneratedAssetCard
                key={asset.id}
                asset={asset}
                onAttach={!readOnlyActions ? onAttachAsset : undefined}
              />
            ))}
          </div>
        )}

        {/* Artifact Summary Rows */}
        {messageArtifacts.length > 0 && (
          <div className="mt-3 space-y-2">
            {messageArtifacts.map((artifact) => (
              <ArtifactSummaryCard
                key={artifact.id}
                artifact={artifact}
                onOpen={onOpenArtifact}
              />
            ))}
          </div>
        )}

        {/* Direct Document Citations */}
        {message.citations && message.citations.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-1.5">
            {message.citations.map((cit, i) => {
              const target = cit.doc_id || cit.slug;
              return (
                <div
                  key={`${target}-${i}`}
                  className="inline-flex items-center rounded-[6px] bg-[var(--bg-hover)] text-[12px] text-[var(--ink-secondary)]"
                >
                  <button
                    type="button"
                    onClick={() => {
                      if (onOpenKbDoc && target) {
                        onOpenKbDoc(target);
                      } else {
                        onSelectCitation?.(cit);
                      }
                    }}
                    className="inline-flex items-center gap-1.5 rounded-[6px] px-2 py-0.5 transition-colors hover:bg-[var(--bg-active)] hover:text-[var(--ink-primary)] cursor-pointer"
                    title={`View ${cit.title}`}
                  >
                    <FileText className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                    <span className="max-w-[220px] truncate">{cit.title}</span>
                  </button>
                  {cit.source_url && (
                    <a
                      href={cit.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center border-l border-[var(--border-hairline)] px-1.5 py-0.5 text-[var(--ink-muted)] transition-colors hover:text-[var(--ink-primary)]"
                      title="Open original Google Doc or source link"
                    >
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                </div>
              );
            })}
          </div>
        )}

        {/* Quiet Draft Notice */}
        {hasDraftCitation && !isStreaming && (
          <div className="mt-2 flex items-center gap-1.5 text-[12px] text-[var(--status-warning)]">
            <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            <span>Includes draft sources — verify before publishing.</span>
          </div>
        )}

        {/* Quiet Borderless Message Actions */}
        {!isStreaming && message.content && (
          <div
            className={cn(
              "mt-2 flex flex-wrap items-center gap-1 transition-opacity duration-150",
              isLatestAssistant
                ? "opacity-100"
                : "opacity-100 sm:opacity-0 sm:group-hover:opacity-100 focus-within:opacity-100"
            )}
          >
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-[6px] px-2 py-1 text-[12px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
                  <span>Copied</span>
                </>
              ) : (
                <>
                  <Copy className="h-3.5 w-3.5" />
                  <span>Copy</span>
                </>
              )}
            </button>
            {!readOnlyActions && onPromoteToKb && (
              <button
                type="button"
                onClick={() => onPromoteToKb(message)}
                className="inline-flex items-center gap-1.5 rounded-[6px] px-2 py-1 text-[12px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
              >
                <FileUp className="h-3.5 w-3.5" />
                <span>Save to KB</span>
              </button>
            )}
            {!readOnlyActions && onSaveToMemory && (
              <button
                type="button"
                onClick={() => onSaveToMemory(message)}
                className="inline-flex items-center gap-1.5 rounded-[6px] px-2 py-1 text-[12px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
              >
                <Brain className="h-3.5 w-3.5" />
                <span>Remember</span>
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
