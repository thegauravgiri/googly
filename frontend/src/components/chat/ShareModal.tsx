"use client";

import React, { useEffect, useMemo, useState } from "react";
import {
  Check,
  Copy,
  Eye,
  Globe,
  Link2,
  Lock,
  RefreshCw,
  Trash2,
  UserPlus,
  Users,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import type {
  ChatDetailOut,
  CollaboratorPermission,
  ShareMode,
  UserOut,
} from "@/lib/types";
import { cn, getInitials, getRoleMeta } from "@/lib/utils";
import { Button, Modal, Select, useToast } from "@/components/ui";

const SHARE_MODES: Array<{
  id: ShareMode;
  label: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
}> = [
  {
    id: "private",
    label: "Private",
    description: "Only you and invited collaborators.",
    icon: Lock,
  },
  {
    id: "workspace_view",
    label: "Workspace view",
    description: "All workspace members can read and fork.",
    icon: Eye,
  },
  {
    id: "workspace_collab",
    label: "Workspace collaborate",
    description: "All workspace members can reply in this chat.",
    icon: Users,
  },
  {
    id: "link_view",
    label: "Link view",
    description: "Anyone with the link can view and fork.",
    icon: Globe,
  },
];

export function ShareModal({
  open,
  onClose,
  chat,
  onUpdated,
}: {
  open: boolean;
  onClose: () => void;
  chat: ChatDetailOut | null;
  onUpdated: (updated: ChatDetailOut) => void;
}) {
  const toast = useToast();
  const [members, setMembers] = useState<UserOut[]>([]);
  const [selectedUserId, setSelectedUserId] = useState("");
  const [permission, setPermission] = useState<CollaboratorPermission>("edit");
  const [savingMode, setSavingMode] = useState(false);
  const [addingCollab, setAddingCollab] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!open) return;
    api.team
      .listMembers()
      .then((res) => setMembers(res.items || []))
      .catch(() => setMembers([]));
  }, [open]);

  const availableMembers = useMemo(() => {
    if (!chat) return [];
    const existingIds = new Set([
      chat.owner_id,
      ...(chat.collaborators || []).map((c) => c.user_id),
    ]);
    return members.filter((m) => !existingIds.has(m.id));
  }, [members, chat]);

  useEffect(() => {
    if (availableMembers.length > 0 && !selectedUserId) {
      setSelectedUserId(availableMembers[0].id);
    }
  }, [availableMembers, selectedUserId]);

  if (!chat) return null;

  const shareUrl =
    chat.share_slug && typeof window !== "undefined"
      ? `${window.location.origin}/shared/${chat.share_slug}`
      : chat.share_slug
        ? `/shared/${chat.share_slug}`
        : null;

  const handleModeChange = async (
    nextMode: ShareMode,
    regenerateSlug = false
  ) => {
    setSavingMode(true);
    try {
      const res = await api.chats.updateShare(chat.id, {
        share_mode: nextMode,
        regenerate_slug: regenerateSlug,
      });
      onUpdated({
        ...chat,
        share_mode: res.share_mode,
        share_slug: res.share_slug,
      });
      toast.success(
        regenerateSlug
          ? "Link reset"
          : `Access set to ${SHARE_MODES.find((m) => m.id === nextMode)?.label}`
      );
    } catch (err) {
      toast.error(
        "Could not update sharing",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingMode(false);
    }
  };

  const handleCopyLink = async () => {
    if (!shareUrl) return;
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      toast.success("Link copied");
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      toast.error("Could not copy link");
    }
  };

  const handleAddCollaborator = async () => {
    if (!selectedUserId) return;
    setAddingCollab(true);
    try {
      const added = await api.chats.addCollaborator(
        chat.id,
        selectedUserId,
        permission
      );
      onUpdated({
        ...chat,
        collaborators: [...(chat.collaborators || []), added],
      });
      setSelectedUserId("");
      toast.success(`Added ${added.full_name}`);
    } catch (err) {
      toast.error(
        "Could not add collaborator",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setAddingCollab(false);
    }
  };

  const handleRemoveCollaborator = async (userId: string, name: string) => {
    try {
      await api.chats.removeCollaborator(chat.id, userId);
      onUpdated({
        ...chat,
        collaborators: (chat.collaborators || []).filter(
          (c) => c.user_id !== userId
        ),
      });
      toast.info(`Removed ${name}`);
    } catch (err) {
      toast.error(
        "Could not remove collaborator",
        err instanceof ApiError ? err.detail : undefined
      );
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title="Share chat"
      size="md"
      footer={
        <Button variant="outline" onClick={onClose}>
          Done
        </Button>
      }
    >
      <div className="space-y-5">
        {/* Access Scope */}
        <div className="space-y-2">
          <div className="text-[12px] font-medium text-[var(--ink-muted)]">
            Access
          </div>
          <div className="divide-y divide-[var(--border-hairline)] rounded-[8px] border border-[var(--border-hairline)]">
            {SHARE_MODES.map((mode) => {
              const Icon = mode.icon;
              const active = chat.share_mode === mode.id;
              return (
                <button
                  key={mode.id}
                  type="button"
                  disabled={savingMode}
                  onClick={() => handleModeChange(mode.id)}
                  className={cn(
                    "flex w-full items-center gap-3 px-3.5 py-2.5 text-left transition-colors cursor-pointer first:rounded-t-[8px] last:rounded-b-[8px]",
                    active
                      ? "bg-[var(--bg-hover)]"
                      : "hover:bg-[var(--bg-hover)]/50"
                  )}
                >
                  <Icon className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                  <div className="min-w-0 flex-1">
                    <div className="text-[13px] font-medium text-[var(--ink-primary)]">
                      {mode.label}
                    </div>
                    <p className="text-[12px] text-[var(--ink-secondary)]">
                      {mode.description}
                    </p>
                  </div>
                  {active && (
                    <Check className="h-4 w-4 shrink-0 text-[var(--ink-primary)]" />
                  )}
                </button>
              );
            })}
          </div>
        </div>

        {/* Shareable URL */}
        {chat.share_mode !== "private" && shareUrl && (
          <div className="space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[12px] font-medium text-[var(--ink-muted)]">
                Link
              </span>
              <button
                type="button"
                disabled={savingMode}
                onClick={() => handleModeChange(chat.share_mode, true)}
                className="inline-flex items-center gap-1 text-[12px] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
              >
                <RefreshCw className="h-3 w-3" />
                Reset link
              </button>
            </div>
            <div className="flex items-center gap-2">
              <div className="flex h-9 flex-1 items-center gap-2 overflow-hidden rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] px-2.5">
                <Link2 className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                <span className="truncate font-mono text-[12px] text-[var(--ink-primary)]">
                  {shareUrl}
                </span>
              </div>
              <Button variant="primary" size="md" onClick={handleCopyLink}>
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5" />
                    Copied
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    Copy
                  </>
                )}
              </Button>
            </div>
          </div>
        )}

        {/* Collaborators */}
        <div className="space-y-2.5 border-t border-[var(--border-hairline)] pt-4">
          <div className="text-[12px] font-medium text-[var(--ink-muted)]">
            Invite people
          </div>

          {availableMembers.length > 0 ? (
            <div className="flex flex-col gap-2 sm:flex-row">
              <div className="flex-1">
                <Select
                  value={selectedUserId}
                  onChange={(e) => setSelectedUserId(e.target.value)}
                  options={availableMembers.map((m) => ({
                    value: m.id,
                    label: `${m.full_name} (${m.email})`,
                  }))}
                />
              </div>
              <div className="w-full sm:w-28">
                <Select
                  value={permission}
                  onChange={(e) =>
                    setPermission(e.target.value as CollaboratorPermission)
                  }
                  options={[
                    { value: "edit", label: "Can edit" },
                    { value: "view", label: "Can view" },
                  ]}
                />
              </div>
              <Button
                variant="outline"
                loading={addingCollab}
                onClick={handleAddCollaborator}
              >
                <UserPlus className="h-3.5 w-3.5" />
                Add
              </Button>
            </div>
          ) : (
            <p className="text-[12.5px] text-[var(--ink-muted)]">
              Everyone in the workspace is added.
            </p>
          )}

          {chat.collaborators && chat.collaborators.length > 0 && (
            <div className="divide-y divide-[var(--border-hairline)] pt-1">
              {chat.collaborators.map((collab) => (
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
                      <div className="truncate text-[12px] text-[var(--ink-muted)]">
                        {getRoleMeta(collab.community_role).shortLabel} ·{" "}
                        {collab.email}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className="text-[12px] text-[var(--ink-muted)] capitalize">
                      {collab.permission}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        handleRemoveCollaborator(
                          collab.user_id,
                          collab.full_name
                        )
                      }
                      aria-label={`Remove ${collab.full_name}`}
                      className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--danger-tint)] hover:text-[var(--status-danger)] cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
}
