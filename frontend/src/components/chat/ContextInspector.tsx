"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  Download,
  ExternalLink,
  Globe,
  ImagePlus,
  Lock,
  Pin,
  Share2,
  Users,
  X,
} from "lucide-react";
import { resolveAssetUrl } from "@/lib/api";
import {
  getCachedAssetDataUrl,
  triggerDownload,
} from "@/lib/artifact-renderer";
import type {
  ChatArtifact,
  ChatAsset,
  ChatDetailOut,
  CitationOut,
  MemoryOut,
  SkillOut,
} from "@/lib/types";
import { cn, getInitials, getRoleMeta } from "@/lib/utils";
import { Button, EvidenceBadge, Tabs } from "@/components/ui";

const EVIDENCE_ORDER: Record<string, number> = {
  published: 0,
  organizer_provided: 1,
  draft: 2,
};

function formatCategoryLabel(category: string): string {
  const spaced = category.replace(/_/g, " ").trim();
  return spaced ? spaced.charAt(0).toUpperCase() + spaced.slice(1) : "";
}

export interface ContextInspectorProps {
  open: boolean;
  onClose: () => void;
  chat: ChatDetailOut | null;
  citations: CitationOut[];
  highlightedDocId?: string | null;
  activeSkills: SkillOut[];
  memories: MemoryOut[];
  assets?: ChatAsset[];
  artifacts?: ChatArtifact[];
  activeArtifactId?: string | null;
  onAttachAsset?: (asset: ChatAsset) => void;
  onOpenArtifact?: (artifact: ChatArtifact) => void;
  onOpenKbDoc?: (docIdOrSlug: string) => void;
  onOpenShare?: () => void;
  canManageShare?: boolean;
}

export function ContextInspector({
  open,
  onClose,
  chat,
  citations,
  highlightedDocId,
  activeSkills,
  memories,
  assets = [],
  artifacts = [],
  activeArtifactId,
  onAttachAsset,
  onOpenArtifact,
  onOpenKbDoc,
  onOpenShare,
  canManageShare = false,
}: ContextInspectorProps) {
  const [tab, setTab] = useState<"citations" | "media" | "context" | "team">(
    "citations"
  );

  const sortedCitations = useMemo(() => {
    const map = new Map<string, CitationOut>();
    for (const c of citations) {
      const key = c.doc_id || c.slug;
      if (!map.has(key)) {
        map.set(key, c);
      }
    }
    return Array.from(map.values()).sort(
      (a, b) =>
        (EVIDENCE_ORDER[a.evidence_tag] ?? 2) -
        (EVIDENCE_ORDER[b.evidence_tag] ?? 2)
    );
  }, [citations]);

  const globalMemories = useMemo(
    () => memories.filter((m) => m.scope === "global"),
    [memories]
  );
  const personalMemories = useMemo(
    () => memories.filter((m) => m.scope === "user"),
    [memories]
  );

  const sortedArtifacts = useMemo(
    () => [...artifacts].sort((a, b) => (b.version || 0) - (a.version || 0)),
    [artifacts]
  );

  const handleDownloadAsset = async (asset: ChatAsset) => {
    try {
      const dataUrl = await getCachedAssetDataUrl(asset.id);
      triggerDownload(dataUrl, asset.filename);
    } catch {
      triggerDownload(resolveAssetUrl(asset.url), asset.filename);
    }
  };

  if (!open) return null;

  return (
    <>
      <div
        className="fixed inset-0 z-30 bg-black/30 xl:hidden"
        onClick={onClose}
      />
      <aside
        aria-label="Context"
        className="fixed inset-y-0 right-0 z-40 flex w-[320px] max-w-[92vw] shrink-0 flex-col border-l border-[var(--border-hairline)] bg-[var(--bg-sidebar)] shadow-[var(--shadow-modal)] xl:static xl:z-auto xl:shadow-none"
      >
        {/* Header */}
        <div className="flex h-12 shrink-0 items-center justify-between border-b border-[var(--border-hairline)] px-4">
          <span className="text-[13.5px] font-semibold text-[var(--ink-primary)]">
            Context
          </span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close context"
            className="flex h-7 w-7 items-center justify-center rounded-[7px] text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Tabs */}
        <div className="shrink-0 px-4 bg-[var(--bg-sidebar)]">
          <Tabs
            value={tab}
            onChange={(v) =>
              setTab(v as "citations" | "media" | "context" | "team")
            }
            items={[
              {
                id: "citations",
                label: "Sources",
                badge:
                  sortedCitations.length > 0
                    ? sortedCitations.length
                    : undefined,
              },
              {
                id: "media",
                label: "Media",
                badge:
                  assets.length + artifacts.length > 0
                    ? assets.length + artifacts.length
                    : undefined,
              },
              {
                id: "context",
                label: "Skills",
                badge:
                  activeSkills.length > 0 ? activeSkills.length : undefined,
              },
              {
                id: "team",
                label: "Access",
              },
            ]}
          />
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-4 py-4 space-y-5">
          {tab === "citations" && (
            <>
              {sortedCitations.length === 0 ? (
                <p className="py-10 text-center text-[12.5px] text-[var(--ink-muted)]">
                  Sources cited in this chat appear here.
                </p>
              ) : (
                <div className="divide-y divide-[var(--border-hairline)]">
                  {sortedCitations.map((cit) => {
                    const isHighlighted =
                      highlightedDocId &&
                      (highlightedDocId === cit.doc_id ||
                        highlightedDocId === cit.slug);
                    return (
                      <div
                        key={cit.doc_id || cit.slug}
                        className={cn(
                          "py-3 first:pt-0",
                          isHighlighted &&
                            "-mx-2 rounded-[7px] bg-[var(--bg-hover)] px-2"
                        )}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span />
                          {cit.score !== undefined && (
                            <span className="font-mono text-[11px] tabular-nums text-[var(--ink-muted)]">
                              {cit.score <= 1
                                ? `${Math.round(cit.score * 100)}%`
                                : cit.score.toFixed(1)}
                            </span>
                          )}
                        </div>
                        <Link
                          href={`/kb/${cit.doc_id || cit.slug}`}
                          onClick={(e) => {
                            if (
                              onOpenKbDoc &&
                              !e.metaKey &&
                              !e.ctrlKey &&
                              !e.shiftKey &&
                              !e.altKey
                            ) {
                              e.preventDefault();
                              onOpenKbDoc(cit.doc_id || cit.slug);
                            }
                          }}
                          className="mt-1.5 flex items-center justify-between gap-1 text-[13px] font-medium text-[var(--ink-primary)] hover:text-[var(--accent)]"
                        >
                          <span className="truncate">{cit.title}</span>
                          <ArrowUpRight className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                        </Link>
                        {cit.source_url && (
                          <a
                            href={cit.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="mt-1 inline-flex items-center gap-1 text-[11.5px] text-[var(--accent)] hover:underline"
                          >
                            <span>Open original document</span>
                            <ArrowUpRight className="h-3 w-3" />
                          </a>
                        )}
                        {cit.excerpt && (
                          <p className="mt-1 line-clamp-3 text-[12px] leading-relaxed text-[var(--ink-secondary)]">
                            {cit.excerpt}
                          </p>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </>
          )}

          {tab === "media" && (
            <div className="space-y-5">
              {/* Artifacts */}
              <div className="space-y-2">
                <div className="text-[12px] font-medium text-[var(--ink-muted)]">
                  Artifacts
                </div>
                {sortedArtifacts.length === 0 ? (
                  <p className="text-[12.5px] text-[var(--ink-muted)]">
                    No artifacts yet.
                  </p>
                ) : (
                  <div className="divide-y divide-[var(--border-hairline)]">
                    {sortedArtifacts.map((art) => {
                      const isActive = activeArtifactId === art.id;
                      return (
                        <button
                          key={art.id}
                          type="button"
                          onClick={() => onOpenArtifact?.(art)}
                          className={cn(
                            "flex w-full items-center justify-between gap-2 py-2.5 text-left transition-colors cursor-pointer",
                            isActive
                              ? "text-[var(--ink-primary)] font-medium"
                              : "text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                          )}
                        >
                          <div className="min-w-0">
                            <div className="truncate text-[13px] text-[var(--ink-primary)]">
                              {art.title}
                            </div>
                            <div className="font-mono text-[11px] tabular-nums text-[var(--ink-muted)]">
                              v{art.version} · {art.width}×{art.height}
                            </div>
                          </div>
                          <ExternalLink className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Images */}
              <div className="space-y-2">
                <div className="text-[12px] font-medium text-[var(--ink-muted)]">
                  Images
                </div>
                {assets.length === 0 ? (
                  <p className="text-[12.5px] text-[var(--ink-muted)]">
                    No images yet.
                  </p>
                ) : (
                  <div className="grid grid-cols-2 gap-2">
                    {assets.map((asset) => (
                      <div
                        key={asset.id}
                        className="group relative overflow-hidden rounded-[8px] border border-[var(--border-hairline)] bg-[var(--bg-canvas)]"
                      >
                        <div className="relative aspect-square w-full bg-[var(--bg-hover)]">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img
                            src={resolveAssetUrl(asset.url)}
                            alt={asset.filename}
                            className="h-full w-full object-cover"
                          />
                        </div>
                        <div className="flex items-center justify-between gap-1 px-2 py-1.5">
                          <span
                            className="truncate text-[11px] text-[var(--ink-secondary)]"
                            title={asset.filename}
                          >
                            {asset.filename}
                          </span>
                          <div className="flex items-center gap-0.5 shrink-0">
                            {onAttachAsset && (
                              <button
                                type="button"
                                onClick={() => onAttachAsset(asset)}
                                title="Use in prompt"
                                className="flex h-6 w-6 items-center justify-center rounded text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                              >
                                <ImagePlus className="h-3 w-3" />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => void handleDownloadAsset(asset)}
                              title="Download"
                              className="flex h-6 w-6 items-center justify-center rounded text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                            >
                              <Download className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === "context" && (
            <div className="space-y-5">
              {/* Active Skills */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[12px] font-medium text-[var(--ink-muted)]">
                    Active skills
                  </span>
                  <Link
                    href="/skills"
                    className="text-[12px] text-[var(--accent)] hover:underline"
                  >
                    Manage
                  </Link>
                </div>
                {activeSkills.length === 0 ? (
                  <p className="text-[12.5px] text-[var(--ink-muted)]">
                    No active skills.
                  </p>
                ) : (
                  <div className="divide-y divide-[var(--border-hairline)]">
                    {activeSkills.map((skill) => (
                      <div key={skill.id} className="py-2 first:pt-0">
                        <div className="flex items-center gap-2">
                          <span className="truncate text-[13px] font-medium text-[var(--ink-primary)]">
                            {skill.name}
                          </span>
                          <span className="font-mono text-[11px] text-[var(--ink-muted)]">
                            /{skill.slug}
                          </span>
                        </div>
                        {skill.description && (
                          <p className="mt-0.5 line-clamp-2 text-[12px] text-[var(--ink-secondary)]">
                            {skill.description}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Personal Memory */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-[12px] font-medium text-[var(--ink-muted)]">
                    Personal memory
                  </span>
                  <Link
                    href="/memory?tab=memory"
                    className="text-[12px] text-[var(--accent)] hover:underline"
                  >
                    Edit
                  </Link>
                </div>
                {personalMemories.length === 0 ? (
                  <p className="text-[12.5px] text-[var(--ink-muted)]">
                    No personal memories.
                  </p>
                ) : (
                  <div className="divide-y divide-[var(--border-hairline)]">
                    {personalMemories.slice(0, 6).map((mem) => (
                      <div
                        key={mem.id}
                        className="flex items-start gap-2 py-2 first:pt-0 text-[12.5px] text-[var(--ink-secondary)]"
                      >
                        {mem.pinned && (
                          <Pin className="mt-0.5 h-3 w-3 shrink-0 text-[var(--accent)]" />
                        )}
                        <span className="leading-snug">{mem.content}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Workspace Guardrails */}
              {globalMemories.length > 0 && (
                <div className="space-y-2">
                  <div className="text-[12px] font-medium text-[var(--ink-muted)]">
                    Workspace memory
                  </div>
                  <div className="divide-y divide-[var(--border-hairline)]">
                    {globalMemories.slice(0, 8).map((mem) => (
                      <div
                        key={mem.id}
                        className="py-2 first:pt-0 text-[12.5px] text-[var(--ink-secondary)]"
                      >
                        <p className="leading-snug">{mem.content}</p>
                        <span className="mt-0.5 inline-block text-[11px] text-[var(--ink-muted)]">
                          {formatCategoryLabel(mem.category)}
                          {mem.pinned ? " · Pinned" : ""}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {tab === "team" && (
            <div className="space-y-5">
              <div className="space-y-2.5">
                <div className="flex items-center gap-2 text-[13px] font-medium text-[var(--ink-primary)]">
                  {!chat || chat.share_mode === "private" ? (
                    <>
                      <Lock className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
                      <span>Private chat</span>
                    </>
                  ) : chat.share_mode === "link_view" ? (
                    <>
                      <Globe className="h-3.5 w-3.5 text-[var(--status-success)]" />
                      <span>Link view</span>
                    </>
                  ) : (
                    <>
                      <Users className="h-3.5 w-3.5 text-[var(--ink-secondary)]" />
                      <span>
                        {chat.share_mode === "workspace_collab"
                          ? "Workspace collaborate"
                          : "Workspace view"}
                      </span>
                    </>
                  )}
                </div>
                {canManageShare && onOpenShare && (
                  <Button
                    variant="outline"
                    size="xs"
                    className="w-full"
                    onClick={onOpenShare}
                  >
                    <Share2 className="h-3.5 w-3.5" />
                    Manage access
                  </Button>
                )}
              </div>

              {chat && (
                <div className="space-y-2">
                  <div className="text-[12px] font-medium text-[var(--ink-muted)]">
                    Participants
                  </div>
                  <div className="divide-y divide-[var(--border-hairline)]">
                    <div className="flex items-center justify-between gap-2 py-2.5 first:pt-0">
                      <div className="flex items-center gap-2.5 min-w-0">
                        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--bg-active)] text-[11px] font-medium text-[var(--ink-primary)]">
                          {getInitials(chat.owner_name || "Owner")}
                        </span>
                        <div className="min-w-0">
                          <div className="truncate text-[13px] font-medium text-[var(--ink-primary)]">
                            {chat.owner_name || "Owner"}
                          </div>
                          <div className="text-[11.5px] text-[var(--ink-muted)]">
                            Owner
                          </div>
                        </div>
                      </div>
                      <span className="text-[12px] text-[var(--ink-muted)]">
                        Edit
                      </span>
                    </div>

                    {chat.collaborators?.map((collab) => (
                      <div
                        key={collab.id}
                        className="flex items-center justify-between gap-2 py-2.5"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--bg-active)] text-[11px] font-medium text-[var(--ink-primary)]">
                            {getInitials(collab.full_name)}
                          </span>
                          <div className="min-w-0">
                            <div className="truncate text-[13px] font-medium text-[var(--ink-primary)]">
                              {collab.full_name}
                            </div>
                            <div className="text-[11.5px] text-[var(--ink-muted)]">
                              {getRoleMeta(collab.community_role).shortLabel}
                            </div>
                          </div>
                        </div>
                        <span className="text-[12px] text-[var(--ink-muted)]">
                          {collab.permission === "edit" ? "Edit" : "View"}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </aside>
    </>
  );
}
