"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import {
  Check,
  CheckCircle2,
  ChevronLeft,
  Clock,
  CloudDownload,
  CloudUpload,
  Columns2,
  ExternalLink,
  Eye,
  FileText,
  History,
  Loader2,
  Pencil,
  Plus,
  RotateCcw,
  Save,
  Search,
  Sparkles,
  Trash2,
  X,
  XCircle,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import type {
  EvidenceTag,
  GoogleDocItemOut,
  GoogleStatusOut,
  KbDocOut,
  KbRevisionOut,
} from "@/lib/types";
import { cn, formatRelativeTime, slugify } from "@/lib/utils";
import {
  Button,
  EmptyState,
  EvidenceBadge,
  Input,
  Modal,
  Select,
  Skeleton,
  StatusDot,
  Tabs,
  Textarea,
  useToast,
} from "@/components/ui";
import { useWorkspaceShell } from "@/components/layout";

const KB_CATEGORIES = [
  "Governance & Routing",
  "Event Overview",
  "Event Operations",
  "Speakers & Curriculum",
  "Submissions & Judging",
  "Team & Partners",
  "State & Decisions",
  "Deliverables & Runbooks",
];

type EditorViewMode = "edit" | "split" | "preview";

interface DiffLine {
  type: "same" | "add" | "remove";
  text: string;
}

function computeSimpleLineDiff(before: string, after: string): DiffLine[] {
  const aLines = before.split("\n");
  const bLines = after.split("\n");
  const result: DiffLine[] = [];
  let i = 0;
  let j = 0;

  while (i < aLines.length || j < bLines.length) {
    if (i < aLines.length && j < bLines.length && aLines[i] === bLines[j]) {
      result.push({ type: "same", text: aLines[i] });
      i++;
      j++;
      continue;
    }

    let matchedA = -1;
    let matchedB = -1;
    for (let look = 1; look <= 6; look++) {
      if (
        i + look < aLines.length &&
        j < bLines.length &&
        aLines[i + look] === bLines[j]
      ) {
        matchedA = i + look;
        break;
      }
      if (
        j + look < bLines.length &&
        i < aLines.length &&
        aLines[i] === bLines[j + look]
      ) {
        matchedB = j + look;
        break;
      }
    }

    if (matchedA !== -1) {
      while (i < matchedA) {
        result.push({ type: "remove", text: aLines[i] });
        i++;
      }
    } else if (matchedB !== -1) {
      while (j < matchedB) {
        result.push({ type: "add", text: bLines[j] });
        j++;
      }
    } else {
      if (i < aLines.length) {
        result.push({ type: "remove", text: aLines[i] });
        i++;
      }
      if (j < bLines.length) {
        result.push({ type: "add", text: bLines[j] });
        j++;
      }
    }
  }
  return result;
}

function getEvidenceDotClass(tag: EvidenceTag | string): string {
  if (tag === "published") return "bg-[var(--status-success)]";
  if (tag === "organizer_provided") return "bg-[var(--status-info)]";
  return "bg-[var(--status-warning)]";
}

export function KnowledgeBaseWorkspace({
  initialDocId,
}: {
  initialDocId?: string;
}) {
  const { user } = useAuth();
  const { activeSpace, activeSpaceId } = useSpace();
  const { refreshWorkspaceMeta } = useWorkspaceShell();
  const toast = useToast();
  const router = useRouter();
  const isAdmin = Boolean(user?.is_admin);

  // List & filter state
  const [docs, setDocs] = useState<KbDocOut[]>([]);
  const [pendingDocs, setPendingDocs] = useState<KbDocOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [evidenceFilter, setEvidenceFilter] = useState<EvidenceTag | "all">(
    "all"
  );
  const [categoryFilter, setCategoryFilter] = useState<string>("all");
  const [spaceScopeFilter, setSpaceScopeFilter] = useState<
    "event_chapter" | "event" | "chapter"
  >("event_chapter");
  const [listMode, setListMode] = useState<"library" | "pending">("library");
  const [searchResults, setSearchResults] = useState<KbDocOut[] | null>(null);
  const [searchMode, setSearchMode] = useState<"hybrid" | "lexical" | null>(
    null
  );
  const [searching, setSearching] = useState(false);
  const [searchRefreshTick, setSearchRefreshTick] = useState(0);
  const [reindexing, setReindexing] = useState(false);

  // Active document editor state
  const [selectedId, setSelectedId] = useState<string | null>(
    initialDocId || null
  );
  const [activeDoc, setActiveDoc] = useState<KbDocOut | null>(null);
  const [loadingDoc, setLoadingDoc] = useState(false);

  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Event Operations");
  const [evidenceTag, setEvidenceTag] = useState<EvidenceTag>("draft");
  const [contentMd, setContentMd] = useState("");
  const [tags, setTags] = useState<string[]>([]);
  const [tagDraft, setTagDraft] = useState("");
  const [changeNote, setChangeNote] = useState("");
  const [viewMode, setViewMode] = useState<EditorViewMode>("preview");
  const [mobileListOpen, setMobileListOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);

  // Modals & Drawers
  const [newModalOpen, setNewModalOpen] = useState(false);
  const [revisionsOpen, setRevisionsOpen] = useState(false);
  const [revisions, setRevisions] = useState<KbRevisionOut[]>([]);
  const [loadingRevisions, setLoadingRevisions] = useState(false);
  const [selectedRevision, setSelectedRevision] =
    useState<KbRevisionOut | null>(null);

  const [reviewDrawerOpen, setReviewDrawerOpen] = useState(false);
  const [reviewActionLoading, setReviewActionLoading] = useState<string | null>(
    null
  );
  const [rejectTarget, setRejectTarget] = useState<KbDocOut | null>(null);
  const [rejectNote, setRejectNote] = useState("");

  // Google Docs Import / Export
  const [googleImportOpen, setGoogleImportOpen] = useState(false);
  const [importingLink, setImportingLink] = useState(false);
  const [googleStatus, setGoogleStatus] = useState<GoogleStatusOut | null>(
    null
  );
  const [googleDocs, setGoogleDocs] = useState<GoogleDocItemOut[]>([]);
  const [googleSearch, setGoogleSearch] = useState("");
  const isGoogleLink = /docs\.google\.com\/(document|spreadsheets|presentation)\/d\//.test(
    googleSearch
  );
  const [loadingGoogle, setLoadingGoogle] = useState(false);
  const [importingFileId, setImportingFileId] = useState<string | null>(null);
  const [importCategory, setImportCategory] = useState("Event Operations");
  const [importEvidence, setImportEvidence] =
    useState<EvidenceTag>("organizer_provided");
  const [exportingDoc, setExportingDoc] = useState(false);
  const [exportedLink, setExportedLink] = useState<{
    name: string;
    url: string;
  } | null>(null);

  // New Doc Modal fields
  const [newTitle, setNewTitle] = useState("");
  const [newSlug, setNewSlug] = useState("");
  const [newCategory, setNewCategory] = useState("Event Operations");
  const [newEvidence, setNewEvidence] = useState<EvidenceTag>(
    isAdmin ? "organizer_provided" : "draft"
  );
  const [newTags, setNewTags] = useState("");
  const [newScope, setNewScope] = useState<"event" | "chapter">("event");
  const [newContent, setNewContent] = useState("# New Document\n\n");
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    setSpaceScopeFilter("event_chapter");
  }, [activeSpaceId]);

  const loadDocuments = useCallback(async () => {
    const querySpaceId =
      activeSpaceId === "chapter" || spaceScopeFilter === "chapter"
        ? "chapter"
        : activeSpaceId;
    const queryIncludeChapter =
      activeSpaceId === "chapter" || spaceScopeFilter !== "event";

    try {
      const [allRes, pendRes] = await Promise.all([
        api.kb.list({
          status: "all",
          space_id: querySpaceId,
          include_chapter: queryIncludeChapter,
        }),
        api.kb.list({
          status: "pending_review",
          space_id: querySpaceId,
          include_chapter: queryIncludeChapter,
        }),
      ]);
      const nonArchived = (allRes.items || []).filter(
        (d) => d.status !== "archived"
      );
      setDocs(nonArchived);
      setPendingDocs(pendRes.items || []);
    } catch (err) {
      toast.error(
        "Failed to load documents",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [toast, activeSpaceId, spaceScopeFilter]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (!trimmed) {
      setSearchResults(null);
      setSearchMode(null);
      setSearching(false);
      return;
    }

    let cancelled = false;
    setSearching(true);
    const timer = window.setTimeout(async () => {
      const querySpaceId =
        activeSpaceId === "chapter" || spaceScopeFilter === "chapter"
          ? "chapter"
          : activeSpaceId;
      const queryIncludeChapter =
        activeSpaceId === "chapter" || spaceScopeFilter !== "event";

      try {
        const res = await api.kb.list({
          q: trimmed,
          status: listMode === "pending" ? "pending_review" : "all",
          space_id: querySpaceId,
          include_chapter: queryIncludeChapter,
          evidence_tag: evidenceFilter !== "all" ? evidenceFilter : undefined,
          category: categoryFilter !== "all" ? categoryFilter : undefined,
        });
        if (cancelled) return;
        const items =
          listMode === "pending"
            ? res.items || []
            : (res.items || []).filter((d) => d.status !== "archived");
        setSearchResults(items);
        setSearchMode(res.search_mode ?? "lexical");
      } catch {
        if (cancelled) return;
        setSearchResults(null);
        setSearchMode("lexical");
      } finally {
        if (!cancelled) setSearching(false);
      }
    }, 220);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [
    searchQuery,
    listMode,
    activeSpaceId,
    spaceScopeFilter,
    evidenceFilter,
    categoryFilter,
    searchRefreshTick,
  ]);

  const hydrateEditor = useCallback((doc: KbDocOut) => {
    setActiveDoc(doc);
    setSelectedId(doc.id);
    setTitle(doc.draft_title ?? doc.title);
    setCategory(doc.category);
    setEvidenceTag(doc.evidence_tag);
    setContentMd(doc.draft_content_md ?? doc.content_md);
    setTags(doc.tags || []);
    setTagDraft("");
    setChangeNote("");
    setExportedLink(null);
  }, []);

  const selectDoc = useCallback(
    async (idOrSlug: string) => {
      setMobileListOpen(false);
      setLoadingDoc(true);
      try {
        const fresh = await api.kb.get(idOrSlug);
        hydrateEditor(fresh);
      } catch {
        const fallback = docs.find(
          (d) => d.id === idOrSlug || d.slug === idOrSlug
        );
        if (fallback) hydrateEditor(fallback);
      } finally {
        setLoadingDoc(false);
      }
    },
    [docs, hydrateEditor]
  );

  useEffect(() => {
    if (loading) return;
    if (
      initialDocId &&
      (!activeDoc ||
        (activeDoc.id !== initialDocId && activeDoc.slug !== initialDocId))
    ) {
      void selectDoc(initialDocId);
      return;
    }
    if (!initialDocId) {
      const stillVisible =
        activeDoc &&
        (docs.some((d) => d.id === activeDoc.id) ||
          pendingDocs.some((d) => d.id === activeDoc.id));
      if (!stillVisible) {
        if (docs.length > 0) {
          hydrateEditor(docs[0]);
        } else if (activeDoc) {
          setActiveDoc(null);
          setSelectedId(null);
        }
      }
    } else if (!activeDoc && docs.length > 0) {
      hydrateEditor(docs[0]);
    }
  }, [
    loading,
    initialDocId,
    docs,
    pendingDocs,
    activeDoc,
    selectDoc,
    hydrateEditor,
  ]);

  const categories = useMemo(() => {
    const set = new Set<string>(KB_CATEGORIES);
    docs.forEach((d) => {
      if (d.category) set.add(d.category);
    });
    return Array.from(set);
  }, [docs]);

  const filteredDocs = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (q && searchResults !== null) {
      return searchResults;
    }
    const source = listMode === "pending" ? pendingDocs : docs;
    return source.filter((doc) => {
      if (evidenceFilter !== "all" && doc.evidence_tag !== evidenceFilter) {
        return false;
      }
      if (categoryFilter !== "all" && doc.category !== categoryFilter) {
        return false;
      }
      if (!q) return true;
      return (
        doc.title.toLowerCase().includes(q) ||
        doc.slug.toLowerCase().includes(q) ||
        doc.category.toLowerCase().includes(q) ||
        doc.content_md.toLowerCase().includes(q) ||
        (doc.tags || []).some((t) => t.toLowerCase().includes(q))
      );
    });
  }, [
    docs,
    pendingDocs,
    listMode,
    searchQuery,
    searchResults,
    evidenceFilter,
    categoryFilter,
  ]);

  const hasUnindexedDocs = useMemo(
    () =>
      docs.some((d) => d.has_embedding === false) ||
      pendingDocs.some((d) => d.has_embedding === false),
    [docs, pendingDocs]
  );

  const handleReindexEmbeddings = async () => {
    if (!isAdmin || reindexing) return;
    setReindexing(true);
    try {
      const spaceParam =
        activeSpaceId === "chapter" || spaceScopeFilter === "chapter"
          ? "chapter"
          : spaceScopeFilter === "event"
            ? activeSpaceId
            : undefined;
      const res = await api.kb.reindexEmbeddings(
        spaceParam ? { space_id: spaceParam } : {}
      );
      if (res.indexed > 0) {
        const unit = res.indexed === 1 ? "doc" : "docs";
        toast.success(
          `Indexed ${res.indexed} ${unit} with ${res.model}`,
          res.failed > 0 ? `${res.failed} failed` : undefined
        );
        await loadDocuments();
        setSearchRefreshTick((n) => n + 1);
      } else if (res.failed > 0 || res.skipped === 0) {
        toast.warning(
          "Configure a Gemini API key in Settings to enable semantic search"
        );
      } else {
        toast.info(`All ${res.skipped} docs already indexed`, res.model);
        await loadDocuments();
        setSearchRefreshTick((n) => n + 1);
      }
    } catch (err) {
      toast.error(
        "Failed to index documents",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setReindexing(false);
    }
  };

  const isDirty = useMemo(() => {
    if (!activeDoc) return false;
    return (
      title !== (activeDoc.draft_title ?? activeDoc.title) ||
      category !== activeDoc.category ||
      evidenceTag !== activeDoc.evidence_tag ||
      contentMd !== (activeDoc.draft_content_md ?? activeDoc.content_md) ||
      JSON.stringify(tags) !== JSON.stringify(activeDoc.tags || [])
    );
  }, [activeDoc, title, category, evidenceTag, contentMd, tags]);

  const handleSave = useCallback(async () => {
    if (!activeDoc || saving) return;
    setSaving(true);
    try {
      const updated = await api.kb.update(activeDoc.id, {
        title: title.trim() || activeDoc.title,
        category,
        evidence_tag: evidenceTag,
        content_md: contentMd,
        tags,
        change_note: changeNote.trim() || "Updated document",
      });
      hydrateEditor(updated);
      await loadDocuments();
      await refreshWorkspaceMeta();
      if (updated.has_draft) {
        toast.info("Saved as draft", "The published version stays live until it is published.");
      } else {
        toast.success("Saved", `v${updated.version}`);
      }
    } catch (err) {
      toast.error(
        "Failed to save document",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSaving(false);
    }
  }, [
    activeDoc,
    saving,
    title,
    category,
    evidenceTag,
    contentMd,
    tags,
    changeNote,
    hydrateEditor,
    loadDocuments,
    refreshWorkspaceMeta,
    isAdmin,
    toast,
  ]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (
        (e.metaKey || e.ctrlKey) &&
        e.key === "Enter" &&
        activeDoc &&
        isDirty
      ) {
        e.preventDefault();
        void handleSave();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeDoc, isDirty, handleSave]);

  const handleAddTag = () => {
    const clean = tagDraft.trim().toLowerCase().replace(/^#/, "");
    if (!clean || tags.includes(clean)) {
      setTagDraft("");
      return;
    }
    setTags((prev) => [...prev, clean]);
    setTagDraft("");
  };

  const handleCreateDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setCreating(true);
    try {
      const parsedTags = newTags
        .split(",")
        .map((t) => t.trim().toLowerCase())
        .filter(Boolean);
      const created = await api.kb.create({
        title: newTitle.trim(),
        slug: newSlug.trim() || slugify(newTitle),
        category: newCategory,
        evidence_tag: isAdmin ? newEvidence : "draft",
        status: isAdmin ? "published" : "pending_review",
        content_md: newContent,
        tags: parsedTags,
        event_space_id:
          newScope === "event" && activeSpace ? activeSpace.id : null,
        change_note: "Created document",
      });
      setNewModalOpen(false);
      setNewTitle("");
      setNewSlug("");
      setNewTags("");
      setNewContent("# New Document\n\n");
      await loadDocuments();
      await refreshWorkspaceMeta();
      hydrateEditor(created);
      toast.success(
        isAdmin ? "Document created" : "Submitted for review",
        created.title
      );
    } catch (err) {
      toast.error(
        "Could not create document",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteDoc = async () => {
    if (!activeDoc || !isAdmin) return;
    if (!window.confirm(`Delete "${activeDoc.title}" permanently?`)) return;
    setDeleting(true);
    try {
      await api.kb.delete(activeDoc.id);
      toast.success("Document deleted", activeDoc.title);
      setActiveDoc(null);
      setSelectedId(null);
      await loadDocuments();
      await refreshWorkspaceMeta();
    } catch (err) {
      toast.error(
        "Could not delete document",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setDeleting(false);
    }
  };

  const openRevisions = async () => {
    if (!activeDoc) return;
    setRevisionsOpen(true);
    setLoadingRevisions(true);
    setSelectedRevision(null);
    try {
      const res = await api.kb.revisions(activeDoc.id);
      const items = (res.items || []).sort((a, b) => b.version - a.version);
      setRevisions(items);
      if (items.length > 0) setSelectedRevision(items[0]);
    } catch (err) {
      toast.error(
        "Failed to load history",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoadingRevisions(false);
    }
  };

  const handleRestoreRevision = (rev: KbRevisionOut) => {
    setContentMd(rev.content_md);
    setChangeNote(`Restored v${rev.version}`);
    setRevisionsOpen(false);
    toast.info(`Loaded v${rev.version}`, "Save to apply.");
  };

  const handleApproveDoc = async (doc: KbDocOut, targetTag: EvidenceTag) => {
    setReviewActionLoading(doc.id);
    try {
      const updated = await api.kb.approve(doc.id, {
        evidence_tag: targetTag,
        change_note: `Approved by ${user?.full_name || "Admin"}`,
      });
      await loadDocuments();
      await refreshWorkspaceMeta();
      if (activeDoc?.id === doc.id) {
        hydrateEditor(updated);
      }
      toast.success("Approved", doc.title);
    } catch (err) {
      toast.error(
        "Approval failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setReviewActionLoading(null);
    }
  };

  const handleDiscardDraft = async (doc: KbDocOut) => {
    setReviewActionLoading(doc.id);
    try {
      const updated = await api.kb.reject(doc.id, "Discarded draft changes");
      await loadDocuments();
      await refreshWorkspaceMeta();
      hydrateEditor(updated);
      toast.success("Draft discarded", "The published version is unchanged.");
    } catch (err) {
      toast.error("Failed", err instanceof ApiError ? err.detail : undefined);
    } finally {
      setReviewActionLoading(null);
    }
  };

  const handleConfirmReject = async () => {
    if (!rejectTarget) return;
    setReviewActionLoading(rejectTarget.id);
    try {
      await api.kb.reject(
        rejectTarget.id,
        rejectNote.trim() || "Needs verification"
      );
      toast.warning("Rejected", rejectTarget.title);
      setRejectTarget(null);
      setRejectNote("");
      await loadDocuments();
      await refreshWorkspaceMeta();
    } catch (err) {
      toast.error(
        "Reject failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setReviewActionLoading(null);
    }
  };

  const openGoogleImport = async () => {
    setGoogleImportOpen(true);
    setLoadingGoogle(true);
    try {
      const status = await api.google.status();
      setGoogleStatus(status);
      if (status.connected) {
        const list = await api.google.listDocs({
          q: googleSearch || undefined,
          page_size: 20,
        });
        setGoogleDocs(list.items || []);
      }
    } catch (err) {
      toast.error(
        "Could not check Google Drive",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoadingGoogle(false);
    }
  };

  useEffect(() => {
    if (!googleImportOpen || isGoogleLink) return;
    const t = setTimeout(() => void handleSearchGoogleDocs(), 350);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [googleSearch, googleImportOpen, isGoogleLink]);

  const handleSearchGoogleDocs = async () => {
    setLoadingGoogle(true);
    try {
      const list = await api.google.listDocs({
        q: googleSearch || undefined,
        page_size: 20,
      });
      setGoogleDocs(list.items || []);
    } catch (err) {
      toast.error(
        "Drive search failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoadingGoogle(false);
    }
  };

  const handleImportLink = async () => {
    if (!googleSearch.trim()) return;
    setImportingLink(true);
    try {
      const imported = await api.google.importLink({
        url: googleSearch.trim(),
        tags: [],
        event_space_id: activeSpace?.id ?? null,
      });
      setGoogleSearch("");
      setGoogleImportOpen(false);
      await loadDocuments();
      await refreshWorkspaceMeta();
      hydrateEditor(imported);
      toast.success("Imported", imported.title);
    } catch (err) {
      toast.error(
        "Import failed",
        err instanceof ApiError
          ? err.detail
          : "Check the link and that the file is shared with the Googly account."
      );
    } finally {
      setImportingLink(false);
    }
  };

  const handleImportGoogleDoc = async (file: GoogleDocItemOut) => {
    setImportingFileId(file.file_id);
    try {
      const imported = await api.google.importDoc(file.file_id, {
        category: importCategory,
        evidence_tag: isAdmin ? importEvidence : "draft",
        tags: ["google-doc"],
        event_space_id: activeSpace?.id ?? null,
      });
      setGoogleImportOpen(false);
      await loadDocuments();
      await refreshWorkspaceMeta();
      hydrateEditor(imported);
      toast.success("Imported", imported.title);
    } catch (err) {
      toast.error(
        "Import failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setImportingFileId(null);
    }
  };

  const handleExportGoogleDoc = async () => {
    if (!activeDoc) return;
    setExportingDoc(true);
    try {
      const res = await api.google.exportDoc({
        kb_doc_id: activeDoc.id,
        title: title || activeDoc.title,
        content_md: contentMd,
      });
      setExportedLink({ name: res.name, url: res.web_view_link });
      toast.success("Exported to Google Docs", res.name);
      await loadDocuments();
    } catch (err) {
      const detail =
        err instanceof ApiError
          ? err.detail
          : "Connect Google Workspace in Integrations first.";
      toast.error("Export failed", detail);
    } finally {
      setExportingDoc(false);
    }
  };

  const revisionDiff = useMemo(() => {
    if (!selectedRevision) return [];
    return computeSimpleLineDiff(
      selectedRevision.content_md || "",
      contentMd || ""
    );
  }, [selectedRevision, contentMd]);

  return (
    <div className="flex h-full min-h-0 flex-col bg-[var(--bg-canvas)]">
      {/* Unified 56px Single-Line Header */}
      <header className="flex h-14 shrink-0 items-center justify-between gap-3 border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-6">
        <h1 className="text-[18px] font-semibold tracking-[-0.02em] text-[var(--ink-primary)]">
          Knowledge
        </h1>

        <div className="flex items-center gap-2">
          {isAdmin && hasUnindexedDocs && (
            <Button
              variant="ghost"
              size="sm"
              loading={reindexing}
              onClick={() => void handleReindexEmbeddings()}
              title="Generate semantic embeddings for unindexed documents"
            >
              {!reindexing && <Sparkles className="h-3.5 w-3.5" />}
              <span>Index semantic</span>
            </Button>
          )}
          {pendingDocs.length > 0 && (
            <Button
              variant="outline"
              size="sm"
              onClick={() => setReviewDrawerOpen(true)}
            >
              <span className="h-1.5 w-1.5 rounded-full bg-[var(--status-warning)]" />
              <span>Review</span>
              <span className="tabular-nums text-[var(--ink-muted)]">
                {pendingDocs.length}
              </span>
            </Button>
          )}
          <Button variant="outline" size="sm" onClick={openGoogleImport}>
            <CloudDownload className="h-3.5 w-3.5" />
            Import
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setNewScope(activeSpace ? "event" : "chapter");
              setNewModalOpen(true);
            }}
          >
            <Plus className="h-3.5 w-3.5" />
            New doc
          </Button>
        </div>
      </header>

      {/* Main Split Workspace */}
      <div className="flex min-h-0 flex-1 overflow-hidden">
        {/* Left Document Rail (268px, hidden on <md when a doc is selected) */}
        <aside
          className={cn(
            "shrink-0 flex-col border-r border-[var(--border-hairline)] bg-[var(--bg-sidebar)]",
            activeDoc && !mobileListOpen
              ? "hidden md:flex md:w-[268px]"
              : "flex w-full md:w-[268px]"
          )}
        >
          <div className="space-y-2 border-b border-[var(--border-hairline)] p-3">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search docs..."
                className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] hover:border-[var(--border-strong)] focus:border-[var(--accent)]"
              />
            </div>

            {activeSpace && (
              <select
                value={spaceScopeFilter}
                onChange={(e) =>
                  setSpaceScopeFilter(
                    e.target.value as "event_chapter" | "event" | "chapter"
                  )
                }
                aria-label="Filter by scope"
                className="h-7 w-full rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[11.5px] text-[var(--ink-secondary)] cursor-pointer"
              >
                <option value="event_chapter">Event + Chapter</option>
                <option value="event">This event</option>
                <option value="chapter">Chapter-wide</option>
              </select>
            )}

            

            {pendingDocs.length > 0 && (
              <Tabs
                variant="segmented"
                value={listMode}
                onChange={(v) => setListMode(v as "library" | "pending")}
                className="w-full"
                items={[
                  { id: "library", label: "Library", badge: docs.length },
                  { id: "pending", label: "Pending", badge: pendingDocs.length },
                ]}
              />
            )}

            {searchQuery.trim().length > 0 && (
              <p className="px-0.5 text-[11.5px] tabular-nums text-[var(--ink-muted)]">
                {searching && searchMode === null
                  ? "Searching..."
                  : `${filteredDocs.length} ${
                      filteredDocs.length === 1 ? "result" : "results"
                    } · ${searchMode === "hybrid" ? "Hybrid" : "Keyword"}`}
              </p>
            )}
          </div>

          <div className="flex-1 overflow-y-auto divide-y divide-[var(--border-hairline)]">
            {loading ? (
              <div className="p-3 space-y-2">
                {Array.from({ length: 7 }).map((_, i) => (
                  <Skeleton key={i} className="h-12 w-full" />
                ))}
              </div>
            ) : filteredDocs.length === 0 ? (
              <p className="px-4 py-10 text-center text-[12.5px] text-[var(--ink-muted)]">
                No documents match.
              </p>
            ) : (
              filteredDocs.map((doc) => {
                const isSelected = selectedId === doc.id;
                return (
                  <button
                    key={doc.id}
                    type="button"
                    onClick={() => void selectDoc(doc.id)}
                    className={cn(
                      "w-full px-3.5 py-2.5 text-left transition-colors cursor-pointer",
                      isSelected
                        ? "bg-[var(--bg-hover)]"
                        : "hover:bg-[var(--bg-hover)]/60"
                    )}
                  >
                    <div className="flex items-center gap-2">
                      
                      <span
                        className={cn(
                          "truncate text-[13px]",
                          isSelected
                            ? "font-medium text-[var(--ink-primary)]"
                            : "text-[var(--ink-primary)]"
                        )}
                      >
                        {doc.title}
                      </span>
                    </div>
                    <div className="mt-1 flex items-center justify-between gap-2 pl-3.5 text-[11.5px] text-[var(--ink-muted)]">
                      <span>{doc.status === "pending_review" ? "Draft" : doc.has_draft ? "Edited" : ""}</span>
                      <span className="flex items-center gap-2 shrink-0">
                        {activeSpace && !doc.event_space_id && (
                          <span className="text-[11px] text-[var(--ink-muted)]">
                            Chapter
                          </span>
                        )}
                        <span className="tabular-nums">
                          {formatRelativeTime(doc.updated_at)}
                        </span>
                      </span>
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </aside>

        {/* Right Editor / Preview Stage */}
        <section
          className={cn(
            "min-w-0 flex-1 flex-col overflow-hidden bg-[var(--bg-canvas)]",
            activeDoc && !mobileListOpen ? "flex" : "hidden md:flex"
          )}
        >
          {!activeDoc ? (
            <div className="flex flex-1 items-center justify-center p-8">
              <EmptyState
                icon={<FileText className="h-5 w-5" />}
                title="Select a document"
                action={
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setNewModalOpen(true)}
                  >
                    <Plus className="h-3.5 w-3.5" />
                    New doc
                  </Button>
                }
              />
            </div>
          ) : loadingDoc ? (
            <div className="p-6 space-y-4">
              <Skeleton className="h-8 w-2/3" />
              <Skeleton className="h-6 w-full" />
              <Skeleton className="h-[360px] w-full" />
            </div>
          ) : (
            <>
              {/* Clean 1-Line Editor Header */}
              <div className="flex shrink-0 flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] px-5 py-2.5">
                <div className="flex min-w-0 flex-1 items-center gap-2">
                  <Button
                    variant="ghost"
                    size="xs"
                    className="md:hidden shrink-0 -ml-1.5"
                    onClick={() => setMobileListOpen(true)}
                    aria-label="Back to documents"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    <span>Docs</span>
                  </Button>
                  <input
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="min-w-0 flex-1 bg-transparent text-[16px] font-semibold tracking-[-0.015em] text-[var(--ink-primary)] focus:outline-none focus:shadow-none"
                    placeholder="Untitled"
                  />
                  {activeDoc.has_draft ? (
                    <StatusDot tone="warning" label="Unpublished changes" />
                  ) : activeDoc.status === "pending_review" ? (
                    <StatusDot tone="warning" label="Draft" />
                  ) : (
                    <StatusDot tone="success" label="Published" />
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  <Tabs
                    variant="segmented"
                    value={viewMode}
                    onChange={(v) => setViewMode(v as EditorViewMode)}
                    items={[
                      {
                        id: "edit",
                        label: "Edit",
                        icon: <Pencil className="h-3 w-3" />,
                      },
                      {
                        id: "split",
                        label: "Split",
                        icon: <Columns2 className="h-3 w-3" />,
                      },
                      {
                        id: "preview",
                        label: "Preview",
                        icon: <Eye className="h-3 w-3" />,
                      },
                    ]}
                  />

                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={openRevisions}
                    title="Revision history"
                  >
                    <History className="h-3.5 w-3.5" />
                    <span className="hidden xl:inline">History</span>
                  </Button>

                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={handleExportGoogleDoc}
                    loading={exportingDoc}
                    title="Export to Google Docs"
                  >
                    <CloudUpload className="h-3.5 w-3.5" />
                    <span className="hidden xl:inline">Export</span>
                  </Button>

                  {isAdmin && (activeDoc.status === "pending_review" || activeDoc.has_draft) && (
                    <Button
                      variant="secondary"
                      size="xs"
                      loading={reviewActionLoading === activeDoc.id}
                      onClick={() => void handleApproveDoc(activeDoc, "published")}
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Publish
                    </Button>
                  )}
                  {isAdmin && activeDoc.has_draft && (
                    <Button
                      variant="ghost"
                      size="xs"
                      loading={reviewActionLoading === activeDoc.id}
                      onClick={() => void handleDiscardDraft(activeDoc)}
                    >
                      Discard changes
                    </Button>
                  )}

                  <Button
                    variant="primary"
                    size="xs"
                    loading={saving}
                    disabled={!isDirty}
                    onClick={() => void handleSave()}
                  >
                    <Save className="h-3.5 w-3.5" />
                    Save draft
                  </Button>

                  {isAdmin && (
                    <Button
                      variant="ghost"
                      size="icon"
                      className="h-7 w-7 text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                      onClick={handleDeleteDoc}
                      loading={deleting}
                      title="Delete document"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  )}
                </div>
              </div>

              {/* Compact Inline Properties Row */}
              <div className="flex shrink-0 flex-wrap items-center gap-3 border-b border-[var(--border-hairline)] px-5 py-2 text-[12px] text-[var(--ink-secondary)]">
                <div className="flex flex-wrap items-center gap-1.5">
                  {tags.map((t) => (
                    <span
                      key={t}
                      className="inline-flex items-center gap-1 rounded-[5px] bg-[var(--bg-hover)] px-1.5 py-0.5 font-mono text-[11px] text-[var(--ink-secondary)]"
                    >
                      #{t}
                      <button
                        type="button"
                        onClick={() =>
                          setTags((prev) => prev.filter((item) => item !== t))
                        }
                        className="text-[var(--ink-muted)] hover:text-[var(--status-danger)] cursor-pointer"
                        aria-label={`Remove tag ${t}`}
                      >
                        <X className="h-2.5 w-2.5" />
                      </button>
                    </span>
                  ))}
                  <input
                    value={tagDraft}
                    onChange={(e) => setTagDraft(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" || e.key === ",") {
                        e.preventDefault();
                        handleAddTag();
                      }
                    }}
                    placeholder="+ tag"
                    className="h-5 w-16 bg-transparent font-mono text-[11px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:w-28 focus:outline-none focus:shadow-none transition-all"
                  />
                </div>

                <div className="ml-auto flex items-center gap-3">
                  {activeDoc.google_doc_id && (
                    <a
                      href={`https://docs.google.com/document/d/${activeDoc.google_doc_id}/edit`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[12px] text-[var(--accent)] hover:underline"
                    >
                      <span>Google Doc</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                  {exportedLink && (
                    <a
                      href={exportedLink.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[12px] text-[var(--accent)] hover:underline"
                    >
                      <span>Open export</span>
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  )}
                  {isDirty ? (
                    <input
                      value={changeNote}
                      onChange={(e) => setChangeNote(e.target.value)}
                      placeholder="Revision note..."
                      className="h-6 w-44 rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[11.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                    />
                  ) : (
                    <span className="font-mono text-[11px] tabular-nums text-[var(--ink-muted)]">
                      v{activeDoc.version} ·{" "}
                      {formatRelativeTime(activeDoc.updated_at)}
                    </span>
                  )}
                </div>
              </div>

              {/* Clean Split / Tabbed Editor & Preview */}
              <div
                className={cn(
                  "grid min-h-0 flex-1 overflow-hidden",
                  viewMode === "split"
                    ? "grid-cols-1 xl:grid-cols-2"
                    : "grid-cols-1"
                )}
              >
                {(viewMode === "edit" || viewMode === "split") && (
                  <textarea
                    value={contentMd}
                    onChange={(e) => setContentMd(e.target.value)}
                    spellCheck={false}
                    className={cn(
                      "min-h-0 flex-1 resize-none bg-[var(--bg-canvas)] p-6 font-mono text-[13px] leading-relaxed text-[var(--ink-primary)] focus:outline-none focus:shadow-none",
                      viewMode === "split" &&
                        "border-b xl:border-b-0 xl:border-r border-[var(--border-hairline)]"
                    )}
                    placeholder="Write Markdown..."
                  />
                )}

                {(viewMode === "preview" || viewMode === "split") && (
                  <div className="min-h-0 flex-1 overflow-y-auto px-7 py-6">
                    <article className="googly-prose max-w-[68ch]">
                      <ReactMarkdown remarkPlugins={[remarkGfm]}>
                        {contentMd || "*Empty document*"}
                      </ReactMarkdown>
                    </article>
                  </div>
                )}
              </div>
            </>
          )}
        </section>
      </div>

      {/* New Document Modal */}
      <Modal
        open={newModalOpen}
        onClose={() => setNewModalOpen(false)}
        title="New document"
        description={isAdmin ? undefined : "Submitted for admin review."}
        size="lg"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setNewModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={creating}
              onClick={handleCreateDoc}
            >
              {isAdmin ? "Create" : "Submit"}
            </Button>
          </>
        }
      >
        <form onSubmit={handleCreateDoc} className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Input
              label="Title"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="Document title"
              required
            />
            <Input
              label="Slug (optional)"
              value={newSlug}
              onChange={(e) => setNewSlug(e.target.value)}
              placeholder={slugify(newTitle) || "document-slug"}
              className="font-mono"
            />
          </div>

          

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <Select
              label="Scope"
              value={activeSpace ? newScope : "chapter"}
              onChange={(e) =>
                setNewScope(e.target.value as "event" | "chapter")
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
              value={newTags}
              onChange={(e) => setNewTags(e.target.value)}
              placeholder="comma-separated"
            />
          </div>

          <Textarea
            label="Content"
            value={newContent}
            onChange={(e) => setNewContent(e.target.value)}
            rows={8}
            className="font-mono text-[12.5px]"
          />
        </form>
      </Modal>

      {/* Revision History Modal */}
      <Modal
        open={revisionsOpen}
        onClose={() => setRevisionsOpen(false)}
        title={`History — ${activeDoc?.title || ""}`}
        size="xl"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setRevisionsOpen(false)}
            >
              Close
            </Button>
            {selectedRevision && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => handleRestoreRevision(selectedRevision)}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Restore v{selectedRevision.version}
              </Button>
            )}
          </>
        }
      >
        {loadingRevisions ? (
          <div className="space-y-3">
            <Skeleton className="h-12 w-full" />
            <Skeleton className="h-44 w-full" />
          </div>
        ) : revisions.length === 0 ? (
          <EmptyState
            icon={<Clock className="h-5 w-5" />}
            title="No revisions yet"
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 min-h-[340px]">
            <div className="divide-y divide-[var(--border-hairline)] border-r border-[var(--border-hairline)] pr-3 max-h-[400px] overflow-y-auto">
              {revisions.map((rev) => {
                const selected = selectedRevision?.id === rev.id;
                return (
                  <button
                    key={rev.id}
                    type="button"
                    onClick={() => setSelectedRevision(rev)}
                    className={cn(
                      "w-full px-2.5 py-2.5 text-left transition-colors cursor-pointer",
                      selected
                        ? "bg-[var(--bg-hover)]"
                        : "hover:bg-[var(--bg-hover)]/50"
                    )}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-mono text-[12px] font-medium text-[var(--ink-primary)]">
                        v{rev.version}
                      </span>
                      <span className="text-[11px] tabular-nums text-[var(--ink-muted)]">
                        {formatRelativeTime(rev.created_at)}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[12px] text-[var(--ink-secondary)] line-clamp-2">
                      {rev.change_note || "Edit"}
                    </p>
                    {rev.edited_by_name && (
                      <p className="mt-0.5 text-[11px] text-[var(--ink-muted)]">
                        {rev.edited_by_name}
                      </p>
                    )}
                  </button>
                );
              })}
            </div>

            <div className="md:col-span-2 flex flex-col min-h-0">
              {selectedRevision && (
                <>
                  <div className="mb-2 text-[12px] font-medium text-[var(--ink-secondary)]">
                    v{selectedRevision.version} vs current
                  </div>
                  <div className="flex-1 overflow-auto rounded-[8px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] p-3 font-mono text-[11.5px] leading-5 max-h-[360px]">
                    {revisionDiff.map((line, idx) => (
                      <div
                        key={idx}
                        className={cn(
                          "whitespace-pre-wrap px-2 py-0.5",
                          line.type === "add" &&
                            "bg-[var(--status-success)]/12 text-[var(--status-success)]",
                          line.type === "remove" &&
                            "bg-[var(--danger-tint)] text-[var(--status-danger)]",
                          line.type === "same" && "text-[var(--ink-secondary)]"
                        )}
                      >
                        <span className="inline-block w-4 select-none opacity-65">
                          {line.type === "add"
                            ? "+"
                            : line.type === "remove"
                              ? "-"
                              : " "}
                        </span>
                        {line.text || " "}
                      </div>
                    ))}
                  </div>
                </>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Pending Review Queue Modal */}
      <Modal
        open={reviewDrawerOpen}
        onClose={() => setReviewDrawerOpen(false)}
        title={`Pending review (${pendingDocs.length})`}
        size="xl"
      >
        {pendingDocs.length === 0 ? (
          <EmptyState
            icon={<Check className="h-5 w-5 text-[var(--status-success)]" />}
            title="All caught up"
          />
        ) : (
          <div className="divide-y divide-[var(--border-hairline)]">
            {pendingDocs.map((doc) => (
              <div key={doc.id} className="py-4 first:pt-0 last:pb-0">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <h3 className="text-[14px] font-medium text-[var(--ink-primary)]">
                        {doc.title}
                      </h3>
                      <span className="text-[12px] text-[var(--ink-muted)]">
                        {doc.status === "pending_review" ? "New draft" : "Edited"}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[12px] tabular-nums text-[var(--ink-muted)]">
                      Updated {formatRelativeTime(doc.updated_at)}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5">
                    <Button
                      size="xs"
                      variant="ghost"
                      onClick={() => {
                        setReviewDrawerOpen(false);
                        void selectDoc(doc.id);
                      }}
                    >
                      Open
                    </Button>
                    {isAdmin && (
                      <>
                        <Button
                          size="xs"
                          variant="primary"
                          loading={reviewActionLoading === doc.id}
                          onClick={() => void handleApproveDoc(doc, "published")}
                        >
                          Publish
                        </Button>
                        <Button
                          size="xs"
                          variant="danger"
                          onClick={() => {
                            setRejectTarget(doc);
                            setRejectNote("");
                          }}
                        >
                          <XCircle className="h-3.5 w-3.5" />
                          Reject
                        </Button>
                      </>
                    )}
                  </div>
                </div>

                <pre className="mt-3 max-h-[140px] overflow-y-auto rounded-[7px] bg-[var(--bg-hover)] p-3 font-mono text-[11.5px] leading-relaxed text-[var(--ink-secondary)] whitespace-pre-wrap">
                  {doc.content_md.slice(0, 600)}
                  {doc.content_md.length > 600 ? "\n..." : ""}
                </pre>
              </div>
            ))}
          </div>
        )}
      </Modal>

      {/* Reject Reason Modal */}
      <Modal
        open={Boolean(rejectTarget)}
        onClose={() => setRejectTarget(null)}
        title={`Reject "${rejectTarget?.title || ""}"`}
        size="sm"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setRejectTarget(null)}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              loading={Boolean(
                rejectTarget && reviewActionLoading === rejectTarget.id
              )}
              onClick={handleConfirmReject}
            >
              Reject
            </Button>
          </>
        }
      >
        <Textarea
          label="Note"
          value={rejectNote}
          onChange={(e) => setRejectNote(e.target.value)}
          placeholder="What needs verification..."
          rows={3}
        />
      </Modal>

      {/* Google Doc Import Modal */}
      <Modal
        open={googleImportOpen}
        onClose={() => setGoogleImportOpen(false)}
        title="Import from Google"
        size="lg"
      >
        {loadingGoogle ? (
          <div className="flex items-center justify-center py-12 gap-2 text-[13px] text-[var(--ink-secondary)]">
            <Loader2 className="h-4 w-4 animate-spin text-[var(--ink-muted)]" />
            <span>Loading Google Docs...</span>
          </div>
        ) : !googleStatus?.connected ? (
          <EmptyState
            icon={<CloudDownload className="h-5 w-5" />}
            title={
              googleStatus?.oauth_configured
                ? "Connect Google Workspace"
                : "Google OAuth not configured"
            }
            action={
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  setGoogleImportOpen(false);
                  router.push(
                    googleStatus?.oauth_configured
                      ? "/integrations?tab=google"
                      : "/settings?tab=ai-auth"
                  );
                }}
              >
                {googleStatus?.oauth_configured
                  ? "Open Integrations"
                  : "Open Settings"}
              </Button>
            }
          />
        ) : (
          <div className="space-y-4">
            

            <Input
              value={googleSearch}
              onChange={(e) => setGoogleSearch(e.target.value)}
              onKeyDown={(e) => {
                if (e.key !== "Enter") return;
                if (isGoogleLink) void handleImportLink();
                else void handleSearchGoogleDocs();
              }}
              placeholder="Search shared files or paste a Google link"
              leftIcon={<Search className="h-3.5 w-3.5" />}
              autoFocus
            />

            {isGoogleLink ? (
              <div className="flex items-center justify-between gap-3 rounded-[7px] border border-[var(--border-hairline)] px-3 py-2.5">
                <div className="min-w-0">
                  <p className="text-[13px] font-medium text-[var(--ink-primary)]">
                    Import from link
                  </p>
                  <p className="truncate text-[11.5px] text-[var(--ink-muted)]">
                    {googleSearch.trim()}
                  </p>
                </div>
                <Button
                  variant="primary"
                  size="sm"
                  loading={importingLink}
                  onClick={() => void handleImportLink()}
                >
                  Import
                </Button>
              </div>
            ) : null}

            <div
              className={`max-h-[300px] overflow-y-auto divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)] ${isGoogleLink ? "hidden" : ""}`}
            >
              {googleDocs.length === 0 ? (
                <p className="py-8 text-center text-[13px] text-[var(--ink-muted)]">
                  No matching Google Docs.
                </p>
              ) : (
                googleDocs.map((doc) => (
                  <div
                    key={doc.file_id}
                    className="flex items-center justify-between gap-3 py-2.5"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <FileText className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                        <span className="truncate text-[13px] font-medium text-[var(--ink-primary)]">
                          {doc.name}
                        </span>
                        {doc.linked_kb_id && (
                          <StatusDot tone="success" label="In KB" />
                        )}
                      </div>
                      <p className="mt-0.5 pl-6 text-[11.5px] tabular-nums text-[var(--ink-muted)]">
                        Modified {formatRelativeTime(doc.modified_time)}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5 shrink-0">
                      {doc.linked_kb_id && (
                        <Link
                          href={`/kb/${doc.linked_kb_id}`}
                          onClick={() => setGoogleImportOpen(false)}
                          className="text-[12px] text-[var(--accent)] hover:underline mr-1"
                        >
                          Open
                        </Link>
                      )}
                      <Button
                        size="xs"
                        variant="secondary"
                        loading={importingFileId === doc.file_id}
                        onClick={() => void handleImportGoogleDoc(doc)}
                      >
                        {doc.linked_kb_id ? "Sync" : "Import"}
                      </Button>
                    </div>
                  </div>
                ))
              )}
            </div>
            <p className="text-[11.5px] text-[var(--ink-muted)]">
              Only files shared with{" "}
              {googleStatus?.google_email || "the Googly workspace service account"}{" "}
              appear here. Paste a link to import any shared file directly.
            </p>
          </div>
        )}
      </Modal>
    </div>
  );
}
