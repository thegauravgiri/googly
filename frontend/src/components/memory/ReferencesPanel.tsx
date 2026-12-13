"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowUpRight,
  Bookmark,
  Copy,
  ExternalLink,
  FileText,
  FolderOpen,
  Image as ImageIcon,
  Link2,
  MessageSquarePlus,
  Pencil,
  Plus,
  Search,
  StickyNote,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import type { EvidenceTag, RefType, ReferenceOut } from "@/lib/types";
import { formatRelativeTime } from "@/lib/utils";
import {
  Button,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  StatusDot,
  Textarea,
  useToast,
} from "@/components/ui";
import { useWorkspaceShell } from "@/components/layout";

const REF_TYPE_META: Record<
  RefType,
  { label: string; icon: React.ComponentType<{ className?: string }> }
> = {
  url: { label: "Web URL", icon: Link2 },
  google_doc: { label: "Google Doc", icon: FileText },
  drive: { label: "Google Drive", icon: FolderOpen },
  note: { label: "Note", icon: StickyNote },
  asset: { label: "Asset", icon: ImageIcon },
};

const KB_CATEGORIES = [
  "Event Operations",
  "Event Overview",
  "Speakers & Curriculum",
  "Submissions & Judging",
  "Team & Partners",
  "State & Decisions",
  "Deliverables & Runbooks",
];

function isSafeHttpUrl(url: string | null | undefined): boolean {
  if (!url) return false;
  return /^https?:\/\//i.test(url.trim());
}

function detectRefType(input: string): RefType {
  const trimmed = input.trim();
  if (/^https?:\/\//i.test(trimmed)) {
    if (trimmed.includes("docs.google.com/document")) return "google_doc";
    if (trimmed.includes("drive.google.com")) return "drive";
    if (/\.(png|jpg|jpeg|webp|svg|pdf)(\?|$)/i.test(trimmed)) return "asset";
    return "url";
  }
  return "note";
}

function deriveTitleFromInput(input: string): string {
  const trimmed = input.trim();
  if (/^https?:\/\//i.test(trimmed)) {
    try {
      const u = new URL(trimmed);
      const pathPart = u.pathname
        .replace(/\/+$/, "")
        .split("/")
        .filter(Boolean)
        .pop();
      return pathPart
        ? `${u.hostname} — ${decodeURIComponent(pathPart)}`
        : u.hostname;
    } catch {
      return trimmed.slice(0, 80);
    }
  }
  return trimmed.slice(0, 72) + (trimmed.length > 72 ? "…" : "");
}

export function ReferencesPanel() {
  const { user } = useAuth();
  const { activeSpace, activeSpaceId } = useSpace();
  const { refreshWorkspaceMeta } = useWorkspaceShell();
  const router = useRouter();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [items, setItems] = useState<ReferenceOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState<RefType | "all">("all");
  const [tagFilter, setTagFilter] = useState<string>("all");

  // Quick-add bar
  const [quickInput, setQuickInput] = useState("");
  const [quickTags, setQuickTags] = useState("");
  const [quickAdding, setQuickAdding] = useState(false);

  // Add / Edit Modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editingRef, setEditingRef] = useState<ReferenceOut | null>(null);
  const [formTitle, setFormTitle] = useState("");
  const [formUrl, setFormUrl] = useState("");
  const [formType, setFormType] = useState<RefType>("url");
  const [formSummary, setFormSummary] = useState("");
  const [formSnippet, setFormSnippet] = useState("");
  const [formTags, setFormTags] = useState("");
  const [formScope, setFormScope] = useState<"event" | "chapter">("event");
  const [savingForm, setSavingForm] = useState(false);

  // Promote to KB Modal
  const [promoteTarget, setPromoteTarget] = useState<ReferenceOut | null>(null);
  const [promoteTitle, setPromoteTitle] = useState("");
  const [promoteCategory, setPromoteCategory] = useState("Event Operations");
  const [promoteEvidence, setPromoteEvidence] = useState<EvidenceTag>(
    isAdmin ? "organizer_provided" : "draft"
  );
  const [promoting, setPromoting] = useState(false);

  const loadReferences = useCallback(async () => {
    try {
      const res = await api.references.list({
        space_id: activeSpaceId,
        include_chapter: true,
      });
      setItems(res.items || []);
    } catch (err) {
      toast.error(
        "Failed to load references",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [toast, activeSpaceId]);

  useEffect(() => {
    void loadReferences();
  }, [loadReferences]);

  const allTags = useMemo(() => {
    const counts = new Map<string, number>();
    items.forEach((item) => {
      (item.tags || []).forEach((t) =>
        counts.set(t, (counts.get(t) || 0) + 1)
      );
    });
    return Array.from(counts.entries())
      .sort((a, b) => b[1] - a[1])
      .slice(0, 14)
      .map(([tag]) => tag);
  }, [items]);

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (typeFilter !== "all" && item.ref_type !== typeFilter) return false;
      if (tagFilter !== "all" && !(item.tags || []).includes(tagFilter))
        return false;
      if (!q) return true;
      return (
        item.title.toLowerCase().includes(q) ||
        (item.url || "").toLowerCase().includes(q) ||
        item.summary.toLowerCase().includes(q) ||
        item.content_snippet.toLowerCase().includes(q) ||
        (item.tags || []).some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [items, searchQuery, typeFilter, tagFilter]);

  const handleQuickAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    const raw = quickInput.trim();
    if (!raw || quickAdding) return;
    setQuickAdding(true);
    try {
      const detected = detectRefType(raw);
      const isUrl = detected !== "note";
      const parsedTags = quickTags
        .split(",")
        .map((t) => t.trim().toLowerCase())
        .filter(Boolean);

      const created = await api.references.create({
        title: deriveTitleFromInput(raw),
        url: isUrl ? raw : null,
        ref_type: detected,
        summary: "",
        content_snippet: isUrl ? "" : raw,
        tags: parsedTags,
        event_space_id: activeSpace?.id ?? null,
      });
      setItems((prev) => [created, ...prev]);
      setQuickInput("");
      setQuickTags("");
      toast.success("Reference saved", created.title);
    } catch (err) {
      toast.error(
        "Failed to save reference",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setQuickAdding(false);
    }
  };

  const openCreateModal = () => {
    setEditingRef(null);
    setFormTitle("");
    setFormUrl("");
    setFormType("url");
    setFormSummary("");
    setFormSnippet("");
    setFormTags("");
    setFormScope(activeSpace ? "event" : "chapter");
    setModalOpen(true);
  };

  const openEditModal = (ref: ReferenceOut) => {
    setEditingRef(ref);
    setFormTitle(ref.title);
    setFormUrl(ref.url || "");
    setFormType(ref.ref_type);
    setFormSummary(ref.summary);
    setFormSnippet(ref.content_snippet);
    setFormTags((ref.tags || []).join(", "));
    setFormScope(ref.event_space_id ? "event" : "chapter");
    setModalOpen(true);
  };

  const handleSaveForm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formTitle.trim()) return;
    setSavingForm(true);
    try {
      const parsedTags = formTags
        .split(",")
        .map((t) => t.trim().toLowerCase())
        .filter(Boolean);
      const payload = {
        title: formTitle.trim(),
        url: formUrl.trim() || null,
        ref_type: formType,
        summary: formSummary.trim(),
        content_snippet: formSnippet.trim(),
        tags: parsedTags,
        event_space_id:
          formScope === "event" && activeSpace ? activeSpace.id : null,
      };
      if (editingRef) {
        const updated = await api.references.update(editingRef.id, payload);
        setItems((prev) =>
          prev.map((r) => (r.id === updated.id ? updated : r))
        );
        toast.success("Reference updated");
      } else {
        const created = await api.references.create(payload);
        setItems((prev) => [created, ...prev]);
        toast.success("Reference added");
      }
      setModalOpen(false);
    } catch (err) {
      toast.error(
        "Could not save reference",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingForm(false);
    }
  };

  const handleDelete = async (ref: ReferenceOut) => {
    if (!window.confirm(`Delete "${ref.title}"?`)) return;
    try {
      await api.references.delete(ref.id);
      setItems((prev) => prev.filter((r) => r.id !== ref.id));
      toast.success("Reference deleted");
    } catch (err) {
      toast.error(
        "Delete failed",
        err instanceof ApiError ? err.detail : undefined
      );
    }
  };

  const openPromoteModal = (ref: ReferenceOut) => {
    setPromoteTarget(ref);
    setPromoteTitle(ref.title);
    setPromoteCategory("Event Operations");
    setPromoteEvidence(isAdmin ? "organizer_provided" : "draft");
  };

  const handlePromoteToKb = async () => {
    if (!promoteTarget) return;
    setPromoting(true);
    try {
      const res = await api.references.promote(promoteTarget.id, {
        title: promoteTitle.trim() || promoteTarget.title,
        category: promoteCategory,
        evidence_tag: isAdmin ? promoteEvidence : "draft",
        event_space_id:
          promoteTarget.event_space_id ?? activeSpace?.id ?? null,
      });
      setItems((prev) =>
        prev.map((r) => (r.id === res.reference.id ? res.reference : r))
      );
      setPromoteTarget(null);
      await refreshWorkspaceMeta();
      toast.toast({
        type: "success",
        title: "Saved to Knowledge",
        description: res.kb_document.title,
        actionLabel: "Open in KB",
        onAction: () => router.push(`/kb/${res.kb_document.id}`),
      });
    } catch (err) {
      toast.error(
        "Could not save to KB",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setPromoting(false);
    }
  };

  const handleCopyUrl = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      toast.success("Copied");
    } catch {
      toast.error("Clipboard unavailable");
    }
  };

  return (
    <div className="space-y-5">
      {/* 1-Line Quick Capture */}
      <form onSubmit={handleQuickAdd} className="flex flex-wrap items-center gap-2">
        <input
          value={quickInput}
          onChange={(e) => setQuickInput(e.target.value)}
          placeholder="Paste a URL or note..."
          className="h-9 min-w-[240px] flex-1 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[13px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] hover:border-[var(--border-strong)] focus:border-[var(--accent)]"
        />
        <input
          value={quickTags}
          onChange={(e) => setQuickTags(e.target.value)}
          placeholder="Tags"
          className="h-9 w-full sm:w-36 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] hover:border-[var(--border-strong)] focus:border-[var(--accent)]"
        />
        <Button
          type="submit"
          variant="primary"
          size="md"
          loading={quickAdding}
          disabled={!quickInput.trim()}
        >
          <Plus className="h-3.5 w-3.5" />
          Add
        </Button>
        <Button variant="outline" size="md" onClick={openCreateModal}>
          Full form
        </Button>
      </form>

      {/* Compact Inline Filter Row */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value as RefType | "all")}
            aria-label="Filter by type"
            className="h-8 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--ink-secondary)] cursor-pointer"
          >
            <option value="all">All types ({items.length})</option>
            {(Object.keys(REF_TYPE_META) as RefType[]).map((rt) => (
              <option key={rt} value={rt}>
                {REF_TYPE_META[rt].label}
              </option>
            ))}
          </select>

          {allTags.length > 0 && (
            <select
              value={tagFilter}
              onChange={(e) => setTagFilter(e.target.value)}
              aria-label="Filter by tag"
              className="h-8 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--ink-secondary)] cursor-pointer"
            >
              <option value="all">All tags</option>
              {allTags.map((t) => (
                <option key={t} value={t}>
                  #{t}
                </option>
              ))}
            </select>
          )}
        </div>

        <div className="relative w-52">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
          <input
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search references..."
            className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] hover:border-[var(--border-strong)] focus:border-[var(--accent)]"
          />
        </div>
      </div>

      {/* Hairline List */}
      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : filteredItems.length === 0 ? (
        <EmptyState
          icon={<Bookmark className="h-5 w-5" />}
          title="No references found"
          action={
            <Button variant="primary" size="sm" onClick={openCreateModal}>
              <Plus className="h-3.5 w-3.5" />
              New reference
            </Button>
          }
        />
      ) : (
        <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
          {filteredItems.map((ref) => {
            const meta = REF_TYPE_META[ref.ref_type] || REF_TYPE_META.url;
            const Icon = meta.icon;
            return (
              <div
                key={ref.id}
                className="group flex flex-col sm:flex-row sm:items-center justify-between gap-3 py-3.5"
              >
                <div className="flex items-start gap-3 min-w-0 flex-1">
                  <Icon className="mt-0.5 h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2.5">
                      {isSafeHttpUrl(ref.url) ? (
                        <a
                          href={ref.url!}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-[14px] font-medium text-[var(--ink-primary)] hover:text-[var(--accent)] min-w-0"
                        >
                          <span className="truncate">{ref.title}</span>
                          <ExternalLink className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                        </a>
                      ) : (
                        <span className="truncate text-[14px] font-medium text-[var(--ink-primary)]">
                          {ref.title}
                        </span>
                      )}
                      {ref.promoted_kb_id && (
                        <Link
                          href={`/kb/${ref.promoted_kb_id}`}
                          className="hover:underline"
                        >
                          <StatusDot tone="success" label="In KB" />
                        </Link>
                      )}
                    </div>

                    {(ref.summary || ref.content_snippet || ref.url) && (
                      <p className="mt-0.5 truncate text-[12.5px] text-[var(--ink-secondary)]">
                        {ref.summary || ref.content_snippet || ref.url}
                      </p>
                    )}

                    <div className="mt-1 flex flex-wrap items-center gap-3 text-[12px] text-[var(--ink-muted)]">
                      {activeSpace && !ref.event_space_id && (
                        <span>Chapter</span>
                      )}
                      {(ref.tags || []).map((tag) => (
                        <button
                          key={tag}
                          type="button"
                          onClick={() => setTagFilter(tag)}
                          className="font-mono text-[11.5px] hover:text-[var(--ink-primary)] cursor-pointer"
                        >
                          #{tag}
                        </button>
                      ))}
                      <span className="tabular-nums">
                        {formatRelativeTime(ref.created_at)}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Hover-revealed & Primary Actions */}
                <div className="flex items-center gap-1 shrink-0">
                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={() =>
                      router.push(
                        `/chat?prompt=${encodeURIComponent(
                          `Summarize and check this reference: ${ref.title}${ref.url ? ` (${ref.url})` : ""}`
                        )}`
                      )
                    }
                    title="Discuss in chat"
                  >
                    <MessageSquarePlus className="h-3.5 w-3.5" />
                    Chat
                  </Button>
                  {!ref.promoted_kb_id ? (
                    <Button
                      variant="ghost"
                      size="xs"
                      onClick={() => openPromoteModal(ref)}
                    >
                      <ArrowUpRight className="h-3.5 w-3.5" />
                      Save to KB
                    </Button>
                  ) : (
                    <Link
                      href={`/kb/${ref.promoted_kb_id}`}
                      className="inline-flex h-7 items-center px-2 text-[12px] font-medium text-[var(--accent)] hover:underline"
                    >
                      Open KB
                    </Link>
                  )}
                  <div className="flex items-center gap-0.5 sm:opacity-0 sm:group-hover:opacity-100 focus-within:opacity-100 transition-opacity">
                    {ref.url && (
                      <button
                        type="button"
                        onClick={() => void handleCopyUrl(ref.url!)}
                        title="Copy URL"
                        className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => openEditModal(ref)}
                      title="Edit"
                      className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDelete(ref)}
                      title="Delete"
                      className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--danger-tint)] hover:text-[var(--status-danger)] cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Create / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingRef ? "Edit reference" : "New reference"}
        size="md"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={savingForm}
              onClick={handleSaveForm}
            >
              {editingRef ? "Save" : "Add"}
            </Button>
          </>
        }
      >
        <form onSubmit={handleSaveForm} className="space-y-3.5">
          <Input
            label="Title"
            value={formTitle}
            onChange={(e) => setFormTitle(e.target.value)}
            placeholder="Reference title"
            required
          />
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <Input
                label="URL"
                value={formUrl}
                onChange={(e) => {
                  setFormUrl(e.target.value);
                  if (!editingRef && e.target.value.startsWith("http")) {
                    setFormType(detectRefType(e.target.value));
                  }
                }}
                placeholder="https://..."
              />
            </div>
            <Select
              label="Type"
              value={formType}
              onChange={(e) => setFormType(e.target.value as RefType)}
              options={[
                { value: "url", label: "Web URL" },
                { value: "google_doc", label: "Google Doc" },
                { value: "drive", label: "Google Drive" },
                { value: "note", label: "Note" },
                { value: "asset", label: "Asset" },
              ]}
            />
          </div>
          <Input
            label="Summary"
            value={formSummary}
            onChange={(e) => setFormSummary(e.target.value)}
            placeholder="Brief note"
          />
          <Textarea
            label="Excerpt"
            value={formSnippet}
            onChange={(e) => setFormSnippet(e.target.value)}
            placeholder="Key facts or excerpt..."
            rows={4}
          />
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Select
              label="Scope"
              value={activeSpace ? formScope : "chapter"}
              onChange={(e) =>
                setFormScope(e.target.value as "event" | "chapter")
              }
              disabled={!activeSpace}
              options={
                activeSpace
                  ? [
                      { value: "event", label: activeSpace.name },
                      { value: "chapter", label: "Chapter-wide" },
                    ]
                  : [{ value: "chapter", label: "Chapter-wide" }]
              }
            />
            <Input
              label="Tags"
              value={formTags}
              onChange={(e) => setFormTags(e.target.value)}
              placeholder="comma-separated"
            />
          </div>
        </form>
      </Modal>

      {/* Promote to KB Modal */}
      <Modal
        open={Boolean(promoteTarget)}
        onClose={() => setPromoteTarget(null)}
        title="Save to Knowledge"
        description={isAdmin ? undefined : "Submitted for admin review."}
        size="sm"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setPromoteTarget(null)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={promoting}
              onClick={handlePromoteToKb}
            >
              Save to KB
            </Button>
          </>
        }
      >
        <div className="space-y-3.5">
          <Input
            label="Title"
            value={promoteTitle}
            onChange={(e) => setPromoteTitle(e.target.value)}
          />
          </div>
      </Modal>
    </div>
  );
}
