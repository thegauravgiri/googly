"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  ArrowUpRight,
  Brain,
  Pencil,
  Pin,
  Plus,
  Search,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useSpace } from "@/lib/space";
import type { MemoryOut, MemoryScope } from "@/lib/types";
import { cn, formatRelativeTime } from "@/lib/utils";
import {
  Button,
  EmptyState,
  Modal,
  Select,
  Skeleton,
  StatusDot,
  Tabs,
  Textarea,
  useToast,
  type StatusTone,
} from "@/components/ui";

const USER_MEMORY_CATEGORIES = [
  { value: "preference", label: "Preference" },
  { value: "role_context", label: "Role context" },
  { value: "chat_fact", label: "Saved fact" },
  { value: "general", label: "General" },
];

const GLOBAL_MEMORY_CATEGORIES = [
  { value: "guardrail", label: "Guardrail" },
  { value: "open_decision", label: "Open decision" },
  { value: "resolved_decision", label: "Resolved decision" },
  { value: "general", label: "Policy" },
];

function getCategoryTone(category: string): StatusTone {
  if (category === "guardrail") return "danger";
  if (category === "open_decision") return "warning";
  if (category === "resolved_decision") return "success";
  if (category === "preference" || category === "role_context") return "info";
  return "neutral";
}

function formatCategoryLabel(category: string): string {
  return category
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}

export function MemoryPanel() {
  const { user } = useAuth();
  const { activeSpace, activeSpaceId } = useSpace();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [scopeTab, setScopeTab] = useState<MemoryScope>("user");
  const [memories, setMemories] = useState<MemoryOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingMem, setEditingMem] = useState<MemoryOut | null>(null);
  const [formScope, setFormScope] = useState<MemoryScope>("user");
  const [formSpaceScope, setFormSpaceScope] = useState<"event" | "chapter">(
    "event"
  );
  const [formCategory, setFormCategory] = useState("preference");
  const [formContent, setFormContent] = useState("");
  const [formPinned, setFormPinned] = useState(true);
  const [saving, setSaving] = useState(false);
  const [promotingId, setPromotingId] = useState<string | null>(null);

  const loadMemories = useCallback(async () => {
    try {
      const res = await api.memories.list({
        scope: "all",
        space_id: activeSpaceId,
        include_chapter: true,
      });
      setMemories(res.items || []);
    } catch (err) {
      toast.error(
        "Failed to load memories",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [toast, activeSpaceId]);

  useEffect(() => {
    void loadMemories();
  }, [loadMemories]);

  const userMemories = useMemo(
    () =>
      memories
        .filter((m) => m.scope === "user")
        .sort((a, b) => Number(b.pinned) - Number(a.pinned)),
    [memories]
  );

  const globalMemories = useMemo(
    () =>
      memories
        .filter((m) => m.scope === "global")
        .sort((a, b) => Number(b.pinned) - Number(a.pinned)),
    [memories]
  );

  const activeList = scopeTab === "user" ? userMemories : globalMemories;

  const filteredList = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return activeList.filter((m) => {
      if (categoryFilter !== "all" && m.category !== categoryFilter)
        return false;
      if (!q) return true;
      return (
        m.content.toLowerCase().includes(q) ||
        m.category.toLowerCase().includes(q)
      );
    });
  }, [activeList, searchQuery, categoryFilter]);

  const openAddModal = (targetScope: MemoryScope) => {
    setEditingMem(null);
    setFormScope(targetScope);
    setFormSpaceScope(activeSpace ? "event" : "chapter");
    setFormCategory(targetScope === "user" ? "preference" : "open_decision");
    setFormContent("");
    setFormPinned(true);
    setModalOpen(true);
  };

  const openEditModal = (mem: MemoryOut) => {
    setEditingMem(mem);
    setFormScope(mem.scope);
    setFormSpaceScope(mem.event_space_id ? "event" : "chapter");
    setFormCategory(mem.category);
    setFormContent(mem.content);
    setFormPinned(mem.pinned);
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formContent.trim()) return;
    setSaving(true);
    const resolvedSpaceId =
      formScope === "global"
        ? formSpaceScope === "event" && activeSpace
          ? activeSpace.id
          : null
        : null;
    try {
      if (editingMem) {
        const updated = await api.memories.update(editingMem.id, {
          category: formCategory,
          content: formContent.trim(),
          pinned: formPinned,
          ...(formScope === "global"
            ? { event_space_id: resolvedSpaceId }
            : {}),
        });
        setMemories((prev) =>
          prev.map((m) => (m.id === updated.id ? updated : m))
        );
        toast.success("Memory saved");
      } else {
        const created = await api.memories.create({
          scope: formScope,
          category: formCategory,
          content: formContent.trim(),
          pinned: formPinned,
          event_space_id: resolvedSpaceId,
        });
        setMemories((prev) => [created, ...prev]);
        toast.success("Memory saved");
      }
      setModalOpen(false);
    } catch (err) {
      toast.error(
        "Failed to save memory",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSaving(false);
    }
  };

  const handleTogglePin = async (mem: MemoryOut) => {
    try {
      const updated = await api.memories.update(mem.id, {
        pinned: !mem.pinned,
      });
      setMemories((prev) =>
        prev.map((m) => (m.id === updated.id ? updated : m))
      );
      toast.info(updated.pinned ? "Pinned" : "Unpinned");
    } catch (err) {
      toast.error(
        "Could not update pin",
        err instanceof ApiError ? err.detail : undefined
      );
    }
  };

  const handleDelete = async (mem: MemoryOut) => {
    if (!window.confirm("Delete this memory?")) return;
    try {
      await api.memories.delete(mem.id);
      setMemories((prev) => prev.filter((m) => m.id !== mem.id));
      toast.success("Memory deleted");
    } catch (err) {
      toast.error(
        "Could not delete memory",
        err instanceof ApiError ? err.detail : undefined
      );
    }
  };

  const handlePromoteToGlobal = async (mem: MemoryOut) => {
    if (!isAdmin) {
      toast.info("Only admins can promote to workspace memory.");
      return;
    }
    setPromotingId(mem.id);
    try {
      const created = await api.memories.promote(mem.id, {
        category: "guardrail",
        event_space_id: activeSpace?.id ?? null,
        pinned: true,
      });
      setMemories((prev) => [created, ...prev]);
      toast.success("Promoted to workspace memory");
    } catch (err) {
      toast.error(
        "Promotion failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setPromotingId(null);
    }
  };

  const canModifyScope = scopeTab === "user" || isAdmin;
  const activeCategories =
    scopeTab === "user" ? USER_MEMORY_CATEGORIES : GLOBAL_MEMORY_CATEGORIES;

  return (
    <div className="space-y-5">
      {/* Single Clean Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Tabs
            variant="segmented"
            value={scopeTab}
            onChange={(v) => {
              setScopeTab(v as MemoryScope);
              setCategoryFilter("all");
            }}
            items={[
              {
                id: "user",
                label: "Personal",
                badge: userMemories.length,
              },
              {
                id: "global",
                label: "Workspace",
                badge: globalMemories.length,
              },
            ]}
          />

          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            aria-label="Filter by category"
            className="h-8 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--ink-secondary)] cursor-pointer"
          >
            <option value="all">All categories</option>
            {activeCategories.map((cat) => (
              <option key={cat.value} value={cat.value}>
                {cat.label}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative w-48">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search memory..."
              className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] hover:border-[var(--border-strong)] focus:border-[var(--accent)]"
            />
          </div>

          {canModifyScope ? (
            <Button
              variant="primary"
              size="sm"
              onClick={() => openAddModal(scopeTab)}
            >
              <Plus className="h-3.5 w-3.5" />
              Add memory
            </Button>
          ) : (
            <span className="text-[12px] text-[var(--ink-muted)]">
              Read-only
            </span>
          )}
        </div>
      </div>

      {/* Hairline List */}
      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-14 w-full" />
          ))}
        </div>
      ) : filteredList.length === 0 ? (
        <EmptyState
          icon={<Brain className="h-5 w-5" />}
          title={
            scopeTab === "user"
              ? "No personal memories yet"
              : "No workspace memories yet"
          }
          action={
            canModifyScope ? (
              <Button
                variant="primary"
                size="sm"
                onClick={() => openAddModal(scopeTab)}
              >
                <Plus className="h-3.5 w-3.5" />
                Add memory
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
          {filteredList.map((mem) => (
            <div
              key={mem.id}
              className="group flex items-start justify-between gap-4 py-3.5"
            >
              <div className="min-w-0 flex-1">
                <p className="text-[14px] leading-relaxed text-[var(--ink-primary)] whitespace-pre-wrap">
                  {mem.content}
                </p>
                <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[12px] text-[var(--ink-muted)]">
                  <StatusDot
                    tone={getCategoryTone(mem.category)}
                    label={formatCategoryLabel(mem.category)}
                  />
                  {mem.scope === "global" &&
                    activeSpace &&
                    !mem.event_space_id && <span>Chapter</span>}
                  {mem.source_chat_id && (
                    <Link
                      href={`/chat/${mem.source_chat_id}`}
                      className="text-[var(--accent)] hover:underline"
                    >
                      Source chat
                    </Link>
                  )}
                  <span className="tabular-nums">
                    {formatRelativeTime(mem.updated_at)}
                  </span>
                </div>
              </div>

              {canModifyScope && (
                <div className="flex items-center gap-0.5 shrink-0">
                  <button
                    type="button"
                    onClick={() => void handleTogglePin(mem)}
                    title={mem.pinned ? "Unpin" : "Always include in chats"}
                    className={cn(
                      "flex h-7 w-7 items-center justify-center rounded-[6px] transition-colors cursor-pointer",
                      mem.pinned
                        ? "text-[var(--accent)] hover:bg-[var(--bg-hover)]"
                        : "text-[var(--ink-muted)] sm:opacity-0 sm:group-hover:opacity-100 hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)]"
                    )}
                  >
                    <Pin className="h-3.5 w-3.5" />
                  </button>

                  <div className="flex items-center gap-0.5 sm:opacity-0 sm:group-hover:opacity-100 focus-within:opacity-100 transition-opacity">
                    {scopeTab === "user" && isAdmin && (
                      <Button
                        variant="ghost"
                        size="xs"
                        loading={promotingId === mem.id}
                        onClick={() => void handlePromoteToGlobal(mem)}
                        title="Promote to workspace"
                      >
                        <ArrowUpRight className="h-3.5 w-3.5" />
                        Promote
                      </Button>
                    )}
                    <button
                      type="button"
                      onClick={() => openEditModal(mem)}
                      title="Edit"
                      className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDelete(mem)}
                      title="Delete"
                      className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--danger-tint)] hover:text-[var(--status-danger)] cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Add / Edit Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={
          editingMem
            ? "Edit memory"
            : formScope === "global"
              ? "Add workspace memory"
              : "Add personal memory"
        }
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
              loading={saving}
              onClick={handleSave}
            >
              Save
            </Button>
          </>
        }
      >
        <form onSubmit={handleSave} className="space-y-4">
          <div
            className={cn(
              "grid gap-3",
              formScope === "global" ? "grid-cols-1 sm:grid-cols-2" : "grid-cols-1"
            )}
          >
            <Select
              label="Category"
              value={formCategory}
              onChange={(e) => setFormCategory(e.target.value)}
              options={
                formScope === "global"
                  ? GLOBAL_MEMORY_CATEGORIES
                  : USER_MEMORY_CATEGORIES
              }
            />
            {formScope === "global" && (
              <Select
                label="Event scope"
                value={activeSpace ? formSpaceScope : "chapter"}
                onChange={(e) =>
                  setFormSpaceScope(e.target.value as "event" | "chapter")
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
            )}
          </div>
          <Textarea
            label="Memory"
            value={formContent}
            onChange={(e) => setFormContent(e.target.value)}
            placeholder="Write a concise note..."
            rows={4}
            required
          />
          <label className="flex items-center gap-2 text-[13px] text-[var(--ink-primary)] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={formPinned}
              onChange={(e) => setFormPinned(e.target.checked)}
              className="h-4 w-4 accent-[var(--accent)]"
            />
            <span>Always include in chats</span>
          </label>
        </form>
      </Modal>
    </div>
  );
}
