"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertTriangle,
  BookmarkPlus,
  ChevronDown,
  ChevronRight,
  CloudDownload,
  ExternalLink,
  Eye,
  FilePlus2,
  FileText,
  Link2,
  Plus,
  Presentation,
  RefreshCw,
  Search,
  Settings,
  Sheet,
  Trash2,
  Unplug,
} from "lucide-react";
import { api, API_BASE_URL, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import type {
  EvidenceTag,
  GoogleDocItemOut,
  GooglePresentationReadOut,
  GoogleSheetReadOut,
  GoogleSlideSpec,
  GoogleStatusOut,
} from "@/lib/types";
import { cn, formatRelativeTime } from "@/lib/utils";
import {
  Button,
  EmptyState,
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
  "Event Operations",
  "Event Overview",
  "Speakers & Curriculum",
  "Submissions & Judging",
  "Team & Partners",
  "State & Decisions",
  "Deliverables & Runbooks",
];

type WorkspaceSubTab = "docs" | "sheets" | "slides";
type ImportKind = "doc" | "sheet" | "slides";

interface ImportTargetState {
  kind: ImportKind;
  item: GoogleDocItemOut;
  rangeA1?: string;
}

export function GoogleDriveTab() {
  const { user, refreshUser } = useAuth();
  const { activeSpace } = useSpace();
  const { refreshWorkspaceMeta } = useWorkspaceShell();
  const router = useRouter();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [status, setStatus] = useState<GoogleStatusOut | null>(null);
  const [loadingStatus, setLoadingStatus] = useState(true);
  const [connecting, setConnecting] = useState(false);
  const [disconnecting, setDisconnecting] = useState(false);
  const [includeVertex, setIncludeVertex] = useState(false);
  const [showAdvancedConnect, setShowAdvancedConnect] = useState(false);
  const [showSetupGuide, setShowSetupGuide] = useState(false);

  const [subTab, setSubTab] = useState<WorkspaceSubTab>("docs");

  // Docs
  const [docs, setDocs] = useState<GoogleDocItemOut[]>([]);
  const [loadingDocs, setLoadingDocs] = useState(false);
  const [docsQuery, setDocsQuery] = useState("");
  const [syncingAllDocs, setSyncingAllDocs] = useState(false);
  const [savingRefId, setSavingRefId] = useState<string | null>(null);

  // Sheets
  const [sheets, setSheets] = useState<GoogleDocItemOut[]>([]);
  const [loadingSheets, setLoadingSheets] = useState(false);
  const [sheetsLoaded, setSheetsLoaded] = useState(false);
  const [sheetsQuery, setSheetsQuery] = useState("");

  // Slides
  const [slides, setSlides] = useState<GoogleDocItemOut[]>([]);
  const [loadingSlides, setLoadingSlides] = useState(false);
  const [slidesLoaded, setSlidesLoaded] = useState(false);
  const [slidesQuery, setSlidesQuery] = useState("");

  // Import to KB modal
  const [importTarget, setImportTarget] = useState<ImportTargetState | null>(
    null
  );
  const [importCategory, setImportCategory] = useState("Event Operations");
  const [importEvidence, setImportEvidence] =
    useState<EvidenceTag>(isAdmin ? "organizer_provided" : "draft");
  const [importRangeA1, setImportRangeA1] = useState("");
  const [importing, setImporting] = useState(false);

  // Create Doc modal
  const [newDocOpen, setNewDocOpen] = useState(false);
  const [newDocTitle, setNewDocTitle] = useState("");
  const [newDocContent, setNewDocContent] = useState("");
  const [creatingDoc, setCreatingDoc] = useState(false);

  // Sheet Preview modal
  const [sheetPreview, setSheetPreview] = useState<GoogleSheetReadOut | null>(
    null
  );
  const [sheetPreviewMeta, setSheetPreviewMeta] =
    useState<GoogleDocItemOut | null>(null);
  const [loadingSheetPreview, setLoadingSheetPreview] = useState(false);
  const [sheetPreviewRange, setSheetPreviewRange] = useState("");

  // Create Sheet modal
  const [newSheetOpen, setNewSheetOpen] = useState(false);
  const [newSheetTitle, setNewSheetTitle] = useState("");
  const [newSheetTab, setNewSheetTab] = useState("Sheet1");
  const [newSheetHeaders, setNewSheetHeaders] = useState(
    "Name, Role, Status, Notes"
  );
  const [newSheetRowsText, setNewSheetRowsText] = useState("");
  const [creatingSheet, setCreatingSheet] = useState(false);

  // Slides Preview modal
  const [slidesPreview, setSlidesPreview] =
    useState<GooglePresentationReadOut | null>(null);
  const [slidesPreviewMeta, setSlidesPreviewMeta] =
    useState<GoogleDocItemOut | null>(null);
  const [loadingSlidesPreview, setLoadingSlidesPreview] = useState(false);

  // Create Presentation modal
  const [newPresOpen, setNewPresOpen] = useState(false);
  const [newPresTitle, setNewPresTitle] = useState("");
  const [newPresSlides, setNewPresSlides] = useState<GoogleSlideSpec[]>([
    {
      title: "Welcome & Overview",
      body: "Key goals and agenda items",
      notes: "",
    },
  ]);
  const [creatingPres, setCreatingPres] = useState(false);

  const scopeInfo = useMemo(() => {
    const raw = (status?.scopes || []).map((s) => s.toLowerCase());
    const hasSheets = raw.some((s) => s.includes("spreadsheets"));
    const hasSlides = raw.some((s) => s.includes("presentations"));
    return {
      missingWorkspaceScopes:
        Boolean(status?.connected) && (!hasSheets || !hasSlides),
    };
  }, [status]);

  const fetchDocs = useCallback(
    async (query?: string) => {
      setLoadingDocs(true);
      try {
        const res = await api.google.listDocs({
          q: query?.trim() || undefined,
          page_size: 25,
        });
        setDocs(res.items || []);
      } catch (err) {
        toast.error(
          "Could not list Docs",
          err instanceof ApiError ? err.detail : undefined
        );
      } finally {
        setLoadingDocs(false);
      }
    },
    [toast]
  );

  const fetchSheets = useCallback(
    async (query?: string) => {
      setLoadingSheets(true);
      try {
        const res = await api.google.listSheets({
          q: query?.trim() || undefined,
          page_size: 25,
        });
        setSheets(res.items || []);
        setSheetsLoaded(true);
      } catch (err) {
        toast.error(
          "Could not list Sheets",
          err instanceof ApiError ? err.detail : undefined
        );
      } finally {
        setLoadingSheets(false);
      }
    },
    [toast]
  );

  const fetchSlides = useCallback(
    async (query?: string) => {
      setLoadingSlides(true);
      try {
        const res = await api.google.listSlides({
          q: query?.trim() || undefined,
          page_size: 25,
        });
        setSlides(res.items || []);
        setSlidesLoaded(true);
      } catch (err) {
        toast.error(
          "Could not list Slides",
          err instanceof ApiError ? err.detail : undefined
        );
      } finally {
        setLoadingSlides(false);
      }
    },
    [toast]
  );

  const loadStatus = useCallback(async () => {
    setLoadingStatus(true);
    try {
      const s = await api.google.status();
      setStatus(s);
      if (s.connected) {
        await fetchDocs();
      }
    } catch (err) {
      toast.error(
        "Failed to check Google status",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoadingStatus(false);
    }
  }, [fetchDocs, toast]);

  useEffect(() => {
    void loadStatus();
  }, [loadStatus]);

  useEffect(() => {
    if (!status?.connected) return;
    if (subTab === "sheets" && !sheetsLoaded && !loadingSheets) {
      void fetchSheets(sheetsQuery);
    } else if (subTab === "slides" && !slidesLoaded && !loadingSlides) {
      void fetchSlides(slidesQuery);
    }
  }, [
    status?.connected,
    subTab,
    sheetsLoaded,
    loadingSheets,
    slidesLoaded,
    loadingSlides,
    fetchSheets,
    fetchSlides,
    sheetsQuery,
    slidesQuery,
  ]);

  const handleConnect = async () => {
    setConnecting(true);
    try {
      const res = await api.google.authorize({
        include_vertex_scope: includeVertex,
        force_consent: true,
      });
      if (res.authorize_url) {
        window.location.href = res.authorize_url;
      }
    } catch (err) {
      toast.error(
        "OAuth failed",
        err instanceof ApiError ? err.detail : undefined
      );
      setConnecting(false);
    }
  };

  const handleDisconnect = async () => {
    if (!window.confirm("Disconnect your Google Workspace account?")) return;
    setDisconnecting(true);
    try {
      await api.google.disconnect();
      setDocs([]);
      setSheets([]);
      setSlides([]);
      setSheetsLoaded(false);
      setSlidesLoaded(false);
      await refreshUser();
      await loadStatus();
      toast.success("Disconnected");
    } catch (err) {
      toast.error(
        "Disconnect failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setDisconnecting(false);
    }
  };

  const handleRefreshCurrent = () => {
    if (subTab === "docs") {
      void fetchDocs(docsQuery);
    } else if (subTab === "sheets") {
      void fetchSheets(sheetsQuery);
    } else {
      void fetchSlides(slidesQuery);
    }
  };

  const handleSyncAllLinkedDocs = async () => {
    setSyncingAllDocs(true);
    try {
      const res = await api.google.syncAllLinkedDocs();
      await fetchDocs(docsQuery);
      await refreshWorkspaceMeta();
      toast.success(
        `Synced ${res.checked} linked doc(s)`,
        `${res.updated.length} updated, ${res.unchanged.length} unchanged`
      );
    } catch (err) {
      toast.error(
        "Sync failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSyncingAllDocs(false);
    }
  };

  const openImportModal = (
    kind: ImportKind,
    item: GoogleDocItemOut,
    rangeA1?: string
  ) => {
    setImportTarget({ kind, item, rangeA1 });
    setImportCategory("Event Operations");
    setImportEvidence(isAdmin ? "organizer_provided" : "draft");
    setImportRangeA1(rangeA1 || "");
  };

  const handleImportToKb = async () => {
    if (!importTarget) return;
    setImporting(true);
    try {
      const evidence = isAdmin ? importEvidence : "draft";
      let kbDoc;
      if (importTarget.kind === "doc") {
        kbDoc = await api.google.importDoc(importTarget.item.file_id, {
          category: importCategory,
          evidence_tag: evidence,
          tags: ["google-doc"],
          event_space_id: activeSpace?.id ?? null,
        });
        await fetchDocs(docsQuery);
      } else if (importTarget.kind === "sheet") {
        kbDoc = await api.google.importSheetToKb(importTarget.item.file_id, {
          range_a1: importRangeA1.trim() || undefined,
          category: importCategory,
          evidence_tag: evidence,
          tags: ["google-sheet"],
          event_space_id: activeSpace?.id ?? null,
        });
        await fetchSheets(sheetsQuery);
      } else {
        kbDoc = await api.google.importPresentationToKb(
          importTarget.item.file_id,
          {
            category: importCategory,
            evidence_tag: evidence,
            tags: ["google-slides"],
            event_space_id: activeSpace?.id ?? null,
          }
        );
        await fetchSlides(slidesQuery);
      }
      setImportTarget(null);
      await refreshWorkspaceMeta();
      toast.toast({
        type: "success",
        title: "Imported to Knowledge",
        description: kbDoc.title,
        actionLabel: "Open in KB",
        onAction: () => router.push(`/kb/${kbDoc.id}`),
      });
    } catch (err) {
      toast.error(
        "Import failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setImporting(false);
    }
  };

  const handleImportToReferences = async (doc: GoogleDocItemOut) => {
    setSavingRefId(doc.file_id);
    try {
      await api.references.create({
        title: doc.name,
        url: doc.web_view_link,
        ref_type: "google_doc",
        summary: "",
        tags: ["google-doc"],
        event_space_id: activeSpace?.id ?? null,
      });
      toast.toast({
        type: "success",
        title: "Saved to References",
        description: doc.name,
        actionLabel: "Open References",
        onAction: () => router.push("/memory?tab=references"),
      });
    } catch (err) {
      toast.error(
        "Could not save reference",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingRefId(null);
    }
  };

  const handleCreateDoc = async () => {
    if (!newDocTitle.trim()) {
      toast.error("Title is required");
      return;
    }
    setCreatingDoc(true);
    try {
      const created = await api.google.exportDoc({
        title: newDocTitle.trim(),
        content_md: newDocContent,
      });
      setNewDocOpen(false);
      setNewDocTitle("");
      setNewDocContent("");
      await fetchDocs(docsQuery);
      toast.toast({
        type: "success",
        title: "Created Google Doc",
        description: created.name,
        actionLabel: "Open",
        onAction: () => {
          if (created.web_view_link) {
            window.open(created.web_view_link, "_blank", "noopener,noreferrer");
          }
        },
      });
    } catch (err) {
      toast.error(
        "Could not create doc",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setCreatingDoc(false);
    }
  };

  const handleOpenSheetPreview = async (
    item: GoogleDocItemOut,
    rangeA1?: string
  ) => {
    setSheetPreviewMeta(item);
    setLoadingSheetPreview(true);
    if (!rangeA1) {
      setSheetPreview(null);
      setSheetPreviewRange("");
    }
    try {
      const data = await api.google.readSheet(item.file_id, rangeA1);
      setSheetPreview(data);
      setSheetPreviewRange(data.range || rangeA1 || "");
    } catch (err) {
      toast.error(
        "Could not read sheet",
        err instanceof ApiError ? err.detail : undefined
      );
      if (!rangeA1) setSheetPreviewMeta(null);
    } finally {
      setLoadingSheetPreview(false);
    }
  };

  const handleCreateSheet = async () => {
    if (!newSheetTitle.trim()) {
      toast.error("Title is required");
      return;
    }
    setCreatingSheet(true);
    try {
      const headers = newSheetHeaders
        .split(",")
        .map((h) => h.trim())
        .filter(Boolean);
      const rows = newSheetRowsText
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => line.split(",").map((cell) => cell.trim()));

      const created = await api.google.createSheet({
        title: newSheetTitle.trim(),
        sheet_title: newSheetTab.trim() || "Sheet1",
        headers: headers.length > 0 ? headers : undefined,
        rows: rows.length > 0 ? rows : undefined,
      });
      setNewSheetOpen(false);
      setNewSheetTitle("");
      setNewSheetTab("Sheet1");
      setNewSheetHeaders("Name, Role, Status, Notes");
      setNewSheetRowsText("");
      await fetchSheets(sheetsQuery);
      toast.toast({
        type: "success",
        title: "Created Google Sheet",
        description: created.title,
        actionLabel: "Open",
        onAction: () => {
          if (created.web_view_link) {
            window.open(created.web_view_link, "_blank", "noopener,noreferrer");
          }
        },
      });
    } catch (err) {
      toast.error(
        "Could not create sheet",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setCreatingSheet(false);
    }
  };

  const handleOpenSlidesPreview = async (item: GoogleDocItemOut) => {
    setSlidesPreviewMeta(item);
    setSlidesPreview(null);
    setLoadingSlidesPreview(true);
    try {
      const data = await api.google.readPresentation(item.file_id);
      setSlidesPreview(data);
    } catch (err) {
      toast.error(
        "Could not read presentation",
        err instanceof ApiError ? err.detail : undefined
      );
      setSlidesPreviewMeta(null);
    } finally {
      setLoadingSlidesPreview(false);
    }
  };

  const handleCreatePresentation = async () => {
    if (!newPresTitle.trim()) {
      toast.error("Title is required");
      return;
    }
    setCreatingPres(true);
    try {
      const filteredSlides = newPresSlides.filter(
        (s) =>
          s.title.trim() || (s.body || "").trim() || (s.notes || "").trim()
      );
      const created = await api.google.createPresentation({
        title: newPresTitle.trim(),
        slides: filteredSlides.length > 0 ? filteredSlides : undefined,
      });
      setNewPresOpen(false);
      setNewPresTitle("");
      setNewPresSlides([
        {
          title: "Welcome & Overview",
          body: "Key goals and agenda items",
          notes: "",
        },
      ]);
      await fetchSlides(slidesQuery);
      toast.toast({
        type: "success",
        title: "Created presentation",
        description: created.title,
        actionLabel: "Open",
        onAction: () => {
          if (created.web_view_link) {
            window.open(created.web_view_link, "_blank", "noopener,noreferrer");
          }
        },
      });
    } catch (err) {
      toast.error(
        "Could not create presentation",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setCreatingPres(false);
    }
  };

  if (loadingStatus) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-14 w-full" />
        <Skeleton className="h-48 w-full" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Quiet 1-Row Connection Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-4">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
            Google Workspace
          </h2>
          {status?.connected ? (
            <StatusDot
              tone="success"
              label={`Connected · ${status.google_email || "Google account"}`}
            />
          ) : status?.oauth_configured ? (
            <StatusDot tone="neutral" label="Not connected" />
          ) : (
            <StatusDot tone="warning" label="OAuth not configured" />
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {status?.connected ? (
            <>
              <Button
                variant="ghost"
                size="xs"
                onClick={handleRefreshCurrent}
                loading={loadingDocs || loadingSheets || loadingSlides}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Refresh
              </Button>
              <Button
                variant="outline"
                size="xs"
                onClick={handleConnect}
                loading={connecting}
              >
                Reconnect
              </Button>
              <Button
                variant="ghost"
                size="xs"
                className="text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                onClick={handleDisconnect}
                loading={disconnecting}
              >
                <Unplug className="h-3.5 w-3.5" />
                Disconnect
              </Button>
            </>
          ) : status?.oauth_configured ? (
            <Button
              variant="primary"
              size="sm"
              onClick={handleConnect}
              loading={connecting}
            >
              <Link2 className="h-3.5 w-3.5" />
              Connect Google
            </Button>
          ) : (
            <Link href="/settings?tab=ai-auth">
              <Button variant="primary" size="sm">
                <Settings className="h-3.5 w-3.5" />
                Configure in Settings
              </Button>
            </Link>
          )}
        </div>
      </div>

      {/* Collapsible Advanced Option when Disconnected */}
      {!status?.connected && status?.oauth_configured && (
        <div>
          <button
            type="button"
            onClick={() => setShowAdvancedConnect((p) => !p)}
            className="inline-flex items-center gap-1 text-[12.5px] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
          >
            {showAdvancedConnect ? (
              <ChevronDown className="h-3.5 w-3.5" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5" />
            )}
            <span>Advanced options</span>
          </button>
          {showAdvancedConnect && (
            <label className="mt-2 flex items-center gap-2 text-[12.5px] text-[var(--ink-secondary)] cursor-pointer">
              <input
                type="checkbox"
                checked={includeVertex}
                onChange={(e) => setIncludeVertex(e.target.checked)}
                className="accent-[var(--accent)]"
              />
              <span>Include Vertex AI (cloud-platform) scope</span>
            </label>
          )}
        </div>
      )}

      {/* Missing Sheets/Slides Scopes Notice */}
      {scopeInfo.missingWorkspaceScopes && (
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] px-4 py-2.5 text-[12.5px]">
          <span className="flex items-center gap-2 text-[var(--ink-secondary)]">
            <AlertTriangle className="h-3.5 w-3.5 text-[var(--status-warning)]" />
            Reconnect to enable Sheets and Slides access.
          </span>
          <Button
            variant="secondary"
            size="xs"
            onClick={handleConnect}
            loading={connecting}
          >
            Reconnect
          </Button>
        </div>
      )}

      {/* Collapsible OAuth Setup Instructions */}
      {!status?.oauth_configured && (
        <div>
          <button
            type="button"
            onClick={() => setShowSetupGuide((p) => !p)}
            className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
          >
            {showSetupGuide ? (
              <ChevronDown className="h-3.5 w-3.5" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5" />
            )}
            <span>Setup instructions</span>
          </button>
          {showSetupGuide && (
            <ol className="mt-3 ml-5 list-decimal space-y-1.5 text-[13px] text-[var(--ink-secondary)]">
              <li>
                Enable Drive, Docs, Sheets, and Slides APIs in Google Cloud
                Console and create an OAuth 2.0 Web Client.
              </li>
              <li>
                Add redirect URI{" "}
                <code className="rounded bg-[var(--bg-hover)] px-1.5 py-0.5 font-mono text-[12px] text-[var(--ink-primary)] break-all">
                  {`${API_BASE_URL}/api/v1/integrations/google/callback`}
                </code>
              </li>
              <li>
                Save your Client ID and Secret in{" "}
                <Link
                  href="/settings?tab=ai-auth"
                  className="text-[var(--accent)] hover:underline"
                >
                  AI &amp; Keys settings
                </Link>
                .
              </li>
            </ol>
          )}
        </div>
      )}

      {/* Workspace File Browser */}
      {status?.connected && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <Tabs
              variant="segmented"
              value={subTab}
              onChange={(next) => setSubTab(next as WorkspaceSubTab)}
              items={[
                {
                  id: "docs",
                  label: "Docs",
                  badge: docs.length,
                },
                {
                  id: "sheets",
                  label: "Sheets",
                  badge: sheetsLoaded ? sheets.length : undefined,
                },
                {
                  id: "slides",
                  label: "Slides",
                  badge: slidesLoaded ? slides.length : undefined,
                },
              ]}
            />

            {subTab === "docs" && (
              <div className="flex flex-wrap items-center gap-2">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void fetchDocs(docsQuery);
                  }}
                  className="relative w-48"
                >
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
                  <input
                    value={docsQuery}
                    onChange={(e) => setDocsQuery(e.target.value)}
                    placeholder="Search Docs..."
                    className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                  />
                </form>
                <Button
                  variant="outline"
                  size="xs"
                  loading={syncingAllDocs}
                  onClick={() => void handleSyncAllLinkedDocs()}
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Sync linked
                </Button>
                <Button
                  variant="primary"
                  size="xs"
                  onClick={() => setNewDocOpen(true)}
                >
                  <FilePlus2 className="h-3.5 w-3.5" />
                  New doc
                </Button>
              </div>
            )}

            {subTab === "sheets" && (
              <div className="flex flex-wrap items-center gap-2">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void fetchSheets(sheetsQuery);
                  }}
                  className="relative w-48"
                >
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
                  <input
                    value={sheetsQuery}
                    onChange={(e) => setSheetsQuery(e.target.value)}
                    placeholder="Search Sheets..."
                    className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                  />
                </form>
                <Button
                  variant="primary"
                  size="xs"
                  onClick={() => setNewSheetOpen(true)}
                >
                  <Plus className="h-3.5 w-3.5" />
                  New sheet
                </Button>
              </div>
            )}

            {subTab === "slides" && (
              <div className="flex flex-wrap items-center gap-2">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void fetchSlides(slidesQuery);
                  }}
                  className="relative w-48"
                >
                  <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
                  <input
                    value={slidesQuery}
                    onChange={(e) => setSlidesQuery(e.target.value)}
                    placeholder="Search Slides..."
                    className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
                  />
                </form>
                <Button
                  variant="primary"
                  size="xs"
                  onClick={() => setNewPresOpen(true)}
                >
                  <Plus className="h-3.5 w-3.5" />
                  New deck
                </Button>
              </div>
            )}
          </div>

          {/* DOCS LIST */}
          {subTab === "docs" &&
            (loadingDocs ? (
              <div className="space-y-2.5">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-12 w-full" />
                ))}
              </div>
            ) : docs.length === 0 ? (
              <EmptyState
                icon={<FileText className="h-5 w-5" />}
                title="No Google Docs found"
                action={
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setNewDocOpen(true)}
                  >
                    New doc
                  </Button>
                }
              />
            ) : (
              <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
                {docs.map((doc) => (
                  <div
                    key={doc.file_id}
                    className="group flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div className="flex items-center gap-3 min-w-0 flex-1">
                      <FileText className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2.5">
                          <a
                            href={doc.web_view_link}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 truncate text-[13.5px] font-medium text-[var(--ink-primary)] hover:text-[var(--accent)]"
                          >
                            <span className="truncate">{doc.name}</span>
                            <ExternalLink className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                          </a>
                          {doc.linked_kb_id && (
                            <Link
                              href={`/kb/${doc.linked_kb_id}`}
                              className="hover:underline"
                            >
                              <StatusDot tone="success" label="In KB" />
                            </Link>
                          )}
                        </div>
                        <p className="text-[12px] tabular-nums text-[var(--ink-muted)]">
                          Modified {formatRelativeTime(doc.modified_time)}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <button
                        type="button"
                        disabled={savingRefId === doc.file_id}
                        onClick={() => void handleImportToReferences(doc)}
                        title="Save to References"
                        className="sm:opacity-0 sm:group-hover:opacity-100 focus:opacity-100 flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] transition-opacity cursor-pointer"
                      >
                        <BookmarkPlus className="h-3.5 w-3.5" />
                      </button>
                      <Button
                        variant="secondary"
                        size="xs"
                        onClick={() => openImportModal("doc", doc)}
                      >
                        <CloudDownload className="h-3.5 w-3.5" />
                        {doc.linked_kb_id ? "Sync" : "Import"}
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ))}

          {/* SHEETS LIST */}
          {subTab === "sheets" &&
            (loadingSheets ? (
              <div className="space-y-2.5">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-12 w-full" />
                ))}
              </div>
            ) : sheets.length === 0 ? (
              <EmptyState
                icon={<Sheet className="h-5 w-5" />}
                title="No Google Sheets found"
                action={
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setNewSheetOpen(true)}
                  >
                    New sheet
                  </Button>
                }
              />
            ) : (
              <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
                {sheets.map((sheet) => (
                  <div
                    key={sheet.file_id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div className="flex items-center gap-3 min-w-0 flex-1">
                      <Sheet className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2.5">
                          <a
                            href={sheet.web_view_link}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 truncate text-[13.5px] font-medium text-[var(--ink-primary)] hover:text-[var(--accent)]"
                          >
                            <span className="truncate">{sheet.name}</span>
                            <ExternalLink className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                          </a>
                          {sheet.linked_kb_id && (
                            <Link
                              href={`/kb/${sheet.linked_kb_id}`}
                              className="hover:underline"
                            >
                              <StatusDot tone="success" label="In KB" />
                            </Link>
                          )}
                        </div>
                        <p className="text-[12px] tabular-nums text-[var(--ink-muted)]">
                          Modified {formatRelativeTime(sheet.modified_time)}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <Button
                        variant="ghost"
                        size="xs"
                        onClick={() => void handleOpenSheetPreview(sheet)}
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Preview
                      </Button>
                      <Button
                        variant="secondary"
                        size="xs"
                        onClick={() => openImportModal("sheet", sheet)}
                      >
                        <CloudDownload className="h-3.5 w-3.5" />
                        {sheet.linked_kb_id ? "Sync" : "Import"}
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ))}

          {/* SLIDES LIST */}
          {subTab === "slides" &&
            (loadingSlides ? (
              <div className="space-y-2.5">
                {Array.from({ length: 4 }).map((_, i) => (
                  <Skeleton key={i} className="h-12 w-full" />
                ))}
              </div>
            ) : slides.length === 0 ? (
              <EmptyState
                icon={<Presentation className="h-5 w-5" />}
                title="No Google Slides found"
                action={
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={() => setNewPresOpen(true)}
                  >
                    New deck
                  </Button>
                }
              />
            ) : (
              <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
                {slides.map((deck) => (
                  <div
                    key={deck.file_id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div className="flex items-center gap-3 min-w-0 flex-1">
                      <Presentation className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2.5">
                          <a
                            href={deck.web_view_link}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 truncate text-[13.5px] font-medium text-[var(--ink-primary)] hover:text-[var(--accent)]"
                          >
                            <span className="truncate">{deck.name}</span>
                            <ExternalLink className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                          </a>
                          {deck.linked_kb_id && (
                            <Link
                              href={`/kb/${deck.linked_kb_id}`}
                              className="hover:underline"
                            >
                              <StatusDot tone="success" label="In KB" />
                            </Link>
                          )}
                        </div>
                        <p className="text-[12px] tabular-nums text-[var(--ink-muted)]">
                          Modified {formatRelativeTime(deck.modified_time)}
                        </p>
                      </div>
                    </div>

                    <div className="flex items-center gap-1.5 shrink-0">
                      <Button
                        variant="ghost"
                        size="xs"
                        onClick={() => void handleOpenSlidesPreview(deck)}
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Preview
                      </Button>
                      <Button
                        variant="secondary"
                        size="xs"
                        onClick={() => openImportModal("slides", deck)}
                      >
                        <CloudDownload className="h-3.5 w-3.5" />
                        {deck.linked_kb_id ? "Sync" : "Import"}
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            ))}
        </div>
      )}

      {/* Import to KB Modal */}
      <Modal
        open={Boolean(importTarget)}
        onClose={() => setImportTarget(null)}
        title={`Import "${importTarget?.item.name || ""}"`}
        size="sm"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setImportTarget(null)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={importing}
              onClick={handleImportToKb}
            >
              {importTarget?.item.linked_kb_id ? "Sync" : "Import"}
            </Button>
          </>
        }
      >
        <div className="space-y-3.5">
          {importTarget?.kind === "sheet" && (
            <Input
              label="A1 range (optional)"
              value={importRangeA1}
              onChange={(e) => setImportRangeA1(e.target.value)}
              placeholder="Sheet1!A1:F50"
            />
          )}
          </div>
      </Modal>

      {/* New Google Doc Modal */}
      <Modal
        open={newDocOpen}
        onClose={() => setNewDocOpen(false)}
        title="New Google Doc"
        size="md"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setNewDocOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={creatingDoc}
              onClick={handleCreateDoc}
            >
              Create
            </Button>
          </>
        }
      >
        <div className="space-y-3.5">
          <Input
            label="Title"
            value={newDocTitle}
            onChange={(e) => setNewDocTitle(e.target.value)}
            placeholder="Document title"
          />
          <Textarea
            label="Content"
            value={newDocContent}
            onChange={(e) => setNewDocContent(e.target.value)}
            rows={7}
            placeholder="Write Markdown..."
          />
        </div>
      </Modal>

      {/* Sheet Table Preview Modal */}
      <Modal
        open={Boolean(sheetPreviewMeta)}
        onClose={() => {
          setSheetPreviewMeta(null);
          setSheetPreview(null);
        }}
        title={sheetPreview?.title || sheetPreviewMeta?.name || "Sheet"}
        description={
          sheetPreview
            ? `${sheetPreview.row_count} × ${sheetPreview.col_count} · ${sheetPreview.range}`
            : undefined
        }
        size="xl"
        footer={
          <>
            {sheetPreview?.web_view_link && (
              <a
                href={sheetPreview.web_view_link}
                target="_blank"
                rel="noreferrer"
              >
                <Button variant="outline" size="sm">
                  <ExternalLink className="h-3.5 w-3.5" />
                  Open
                </Button>
              </a>
            )}
            {sheetPreviewMeta && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  const target = sheetPreviewMeta;
                  const rng = sheetPreview?.range || sheetPreviewRange;
                  setSheetPreviewMeta(null);
                  openImportModal("sheet", target, rng);
                }}
              >
                Import to KB
              </Button>
            )}
          </>
        }
      >
        <div className="space-y-3">
          {sheetPreview && sheetPreview.sheets.length > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {sheetPreview.sheets.map((tab) => {
                  const tabRange = `'${tab.title.replace(/'/g, "''")}'!A1:Z200`;
                  const isActive =
                    sheetPreview.range
                      .toLowerCase()
                      .startsWith(tab.title.toLowerCase()) ||
                    sheetPreview.range
                      .toLowerCase()
                      .startsWith(`'${tab.title.toLowerCase()}'`);
                  return (
                    <button
                      key={tab.title}
                      type="button"
                      onClick={() => {
                        if (sheetPreviewMeta) {
                          void handleOpenSheetPreview(
                            sheetPreviewMeta,
                            tabRange
                          );
                        }
                      }}
                      className={cn(
                        "rounded-[6px] px-2.5 py-1 text-[12px] font-medium transition-colors cursor-pointer",
                        isActive
                          ? "bg-[var(--btn-primary-bg)] text-[var(--btn-primary-ink)]"
                          : "bg-[var(--bg-hover)] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]"
                      )}
                    >
                      {tab.title}
                    </button>
                  );
                })}
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (sheetPreviewMeta) {
                    void handleOpenSheetPreview(
                      sheetPreviewMeta,
                      sheetPreviewRange.trim() || undefined
                    );
                  }
                }}
                className="flex items-center gap-1.5"
              >
                <input
                  value={sheetPreviewRange}
                  onChange={(e) => setSheetPreviewRange(e.target.value)}
                  placeholder="Sheet1!A1:Z50"
                  className="h-7 w-[160px] rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 font-mono text-[11.5px] text-[var(--ink-primary)]"
                />
                <Button
                  type="submit"
                  variant="outline"
                  size="xs"
                  loading={loadingSheetPreview}
                >
                  Load
                </Button>
              </form>
            </div>
          )}

          {loadingSheetPreview ? (
            <div className="space-y-2 py-2">
              <Skeleton className="h-8 w-full" />
              <Skeleton className="h-8 w-full" />
              <Skeleton className="h-8 w-full" />
            </div>
          ) : !sheetPreview || sheetPreview.values.length === 0 ? (
            <EmptyState icon={<Sheet className="h-5 w-5" />} title="Empty range" />
          ) : (
            <div className="max-h-[52vh] overflow-auto rounded-[8px] border border-[var(--border-hairline)]">
              <table className="w-full border-collapse text-left text-[12px]">
                <thead className="sticky top-0 bg-[var(--bg-sidebar)] text-[var(--ink-secondary)]">
                  <tr>
                    {Array.from({ length: sheetPreview.col_count }).map(
                      (_, ci) => (
                        <th
                          key={ci}
                          className="border-b border-r border-[var(--border-hairline)] px-2.5 py-2 font-medium whitespace-nowrap last:border-r-0"
                        >
                          {sheetPreview.values[0]?.[ci] || `Col ${ci + 1}`}
                        </th>
                      )
                    )}
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-hairline)]">
                  {sheetPreview.values.slice(1, 101).map((row, ri) => (
                    <tr key={ri} className="hover:bg-[var(--bg-hover)]/50">
                      {Array.from({ length: sheetPreview.col_count }).map(
                        (_, ci) => (
                          <td
                            key={ci}
                            className="border-r border-[var(--border-hairline)] px-2.5 py-1.5 text-[var(--ink-secondary)] last:border-r-0 max-w-[260px] truncate"
                            title={row[ci] || ""}
                          >
                            {row[ci] || ""}
                          </td>
                        )
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </Modal>

      {/* New Google Sheet Modal */}
      <Modal
        open={newSheetOpen}
        onClose={() => setNewSheetOpen(false)}
        title="New Google Sheet"
        size="md"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setNewSheetOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={creatingSheet}
              onClick={handleCreateSheet}
            >
              Create
            </Button>
          </>
        }
      >
        <div className="space-y-3.5">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="sm:col-span-2">
              <Input
                label="Title"
                value={newSheetTitle}
                onChange={(e) => setNewSheetTitle(e.target.value)}
                placeholder="Spreadsheet title"
              />
            </div>
            <Input
              label="Tab"
              value={newSheetTab}
              onChange={(e) => setNewSheetTab(e.target.value)}
              placeholder="Sheet1"
            />
          </div>
          <Input
            label="Headers (comma-separated)"
            value={newSheetHeaders}
            onChange={(e) => setNewSheetHeaders(e.target.value)}
          />
          <Textarea
            label="Rows (optional, CSV per line)"
            value={newSheetRowsText}
            onChange={(e) => setNewSheetRowsText(e.target.value)}
            rows={4}
          />
        </div>
      </Modal>

      {/* Slides Preview Modal */}
      <Modal
        open={Boolean(slidesPreviewMeta)}
        onClose={() => {
          setSlidesPreviewMeta(null);
          setSlidesPreview(null);
        }}
        title={slidesPreview?.title || slidesPreviewMeta?.name || "Slides"}
        description={
          slidesPreview
            ? `${slidesPreview.slide_count} slides`
            : undefined
        }
        size="xl"
        footer={
          <>
            {slidesPreview?.web_view_link && (
              <a
                href={slidesPreview.web_view_link}
                target="_blank"
                rel="noreferrer"
              >
                <Button variant="outline" size="sm">
                  <ExternalLink className="h-3.5 w-3.5" />
                  Open
                </Button>
              </a>
            )}
            {slidesPreviewMeta && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => {
                  const target = slidesPreviewMeta;
                  setSlidesPreviewMeta(null);
                  openImportModal("slides", target);
                }}
              >
                Import to KB
              </Button>
            )}
          </>
        }
      >
        {loadingSlidesPreview ? (
          <div className="space-y-3 py-2">
            <Skeleton className="h-20 w-full" />
            <Skeleton className="h-20 w-full" />
          </div>
        ) : !slidesPreview || slidesPreview.slides.length === 0 ? (
          <EmptyState
            icon={<Presentation className="h-5 w-5" />}
            title="No slides found"
          />
        ) : (
          <div className="divide-y divide-[var(--border-hairline)] max-h-[56vh] overflow-y-auto">
            {slidesPreview.slides.map((sl) => (
              <div key={sl.object_id} className="py-3.5 first:pt-0 space-y-1.5">
                <div className="flex items-center gap-2">
                  <span className="font-mono text-[11.5px] text-[var(--ink-muted)]">
                    {String(sl.slide_number).padStart(2, "0")}
                  </span>
                  <h4 className="truncate text-[13.5px] font-medium text-[var(--ink-primary)]">
                    {sl.title}
                  </h4>
                </div>
                {sl.body_texts.length > 0 && (
                  <div className="space-y-1 pl-6 text-[12.5px] text-[var(--ink-secondary)] whitespace-pre-wrap">
                    {sl.body_texts.map((bt, idx) => (
                      <p key={idx}>{bt}</p>
                    ))}
                  </div>
                )}
                {sl.speaker_notes && (
                  <p className="pl-6 text-[12px] text-[var(--ink-muted)] whitespace-pre-wrap">
                    Notes: {sl.speaker_notes}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </Modal>

      {/* New Presentation Modal */}
      <Modal
        open={newPresOpen}
        onClose={() => setNewPresOpen(false)}
        title="New presentation"
        size="lg"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setNewPresOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={creatingPres}
              onClick={handleCreatePresentation}
            >
              Create
            </Button>
          </>
        }
      >
        <div className="space-y-4">
          <Input
            label="Title"
            value={newPresTitle}
            onChange={(e) => setNewPresTitle(e.target.value)}
            placeholder="Presentation title"
          />

          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <span className="text-[13px] font-medium text-[var(--ink-primary)]">
                Slides ({newPresSlides.length})
              </span>
              <Button
                variant="outline"
                size="xs"
                onClick={() =>
                  setNewPresSlides((prev) => [
                    ...prev,
                    { title: "", body: "", notes: "" },
                  ])
                }
              >
                <Plus className="h-3.5 w-3.5" />
                Add slide
              </Button>
            </div>

            <div className="divide-y divide-[var(--border-hairline)] max-h-[42vh] overflow-y-auto">
              {newPresSlides.map((sl, idx) => (
                <div key={idx} className="py-3 space-y-2.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[12px] font-medium text-[var(--ink-muted)]">
                      Slide {idx + 1}
                    </span>
                    {newPresSlides.length > 1 && (
                      <button
                        type="button"
                        onClick={() =>
                          setNewPresSlides((prev) =>
                            prev.filter((_, i) => i !== idx)
                          )
                        }
                        className="inline-flex items-center gap-1 text-[12px] text-[var(--status-danger)] hover:underline cursor-pointer"
                      >
                        <Trash2 className="h-3 w-3" />
                        Remove
                      </button>
                    )}
                  </div>
                  <Input
                    placeholder="Title"
                    value={sl.title}
                    onChange={(e) => {
                      const val = e.target.value;
                      setNewPresSlides((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, title: val } : item
                        )
                      );
                    }}
                  />
                  <Textarea
                    placeholder="Body"
                    rows={2}
                    value={sl.body || ""}
                    onChange={(e) => {
                      const val = e.target.value;
                      setNewPresSlides((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, body: val } : item
                        )
                      );
                    }}
                  />
                  <Input
                    placeholder="Speaker notes (optional)"
                    value={sl.notes || ""}
                    onChange={(e) => {
                      const val = e.target.value;
                      setNewPresSlides((prev) =>
                        prev.map((item, i) =>
                          i === idx ? { ...item, notes: val } : item
                        )
                      );
                    }}
                  />
                </div>
              ))}
            </div>
          </div>
        </div>
      </Modal>
    </div>
  );
}

export const GoogleDocsPanel = GoogleDriveTab;
