"use client";

import React, { useEffect, useState } from "react";
import { Check, ChevronDown, ChevronRight, Save } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { HealthOut } from "@/lib/types";
import { cn, getInitials } from "@/lib/utils";
import { Button, Input, StatusDot, useToast } from "@/components/ui";
import { useWorkspaceShell } from "@/components/layout";

const AVATAR_SWATCHES = [
  "#111318",
  "#1A73E8",
  "#16A34A",
  "#D97706",
  "#DC2626",
  "#4F46E5",
  "#0EA5E9",
];

export function WorkspaceGeneralPanel() {
  const { user, refreshUser } = useAuth();
  const { workspaceSettings, refreshWorkspaceMeta } = useWorkspaceShell();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [workspaceName, setWorkspaceName] = useState(
    workspaceSettings?.workspace_name || "GDG Kathmandu"
  );
  const [savingWs, setSavingWs] = useState(false);

  const [fullName, setFullName] = useState(user?.full_name || "");
  const [avatarColor, setAvatarColor] = useState(
    user?.avatar_color || "#111318"
  );
  const [savingProfile, setSavingProfile] = useState(false);

  const [health, setHealth] = useState<HealthOut | null>(null);
  const [showSystemInfo, setShowSystemInfo] = useState(false);

  useEffect(() => {
    if (workspaceSettings?.workspace_name) {
      setWorkspaceName(workspaceSettings.workspace_name);
    }
  }, [workspaceSettings?.workspace_name]);

  useEffect(() => {
    if (user) {
      setFullName(user.full_name);
      setAvatarColor(user.avatar_color || "#111318");
    }
  }, [user]);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth(null));
  }, []);

  const handleSaveWorkspace = async () => {
    if (!isAdmin || !workspaceName.trim()) return;
    setSavingWs(true);
    try {
      await api.settings.updateWorkspace({
        workspace_name: workspaceName.trim(),
      });
      await refreshWorkspaceMeta();
      toast.success("Workspace updated");
    } catch (err) {
      toast.error(
        "Update failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingWs(false);
    }
  };

  const handleSaveProfile = async () => {
    if (!fullName.trim()) return;
    setSavingProfile(true);
    try {
      await api.auth.updateMe({
        full_name: fullName.trim(),
        avatar_color: avatarColor,
      });
      await refreshUser();
      toast.success("Profile saved");
    } catch (err) {
      toast.error(
        "Update failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingProfile(false);
    }
  };

  return (
    <div className="divide-y divide-[var(--border-hairline)] max-w-xl">
      {/* Profile */}
      <section className="pb-6 space-y-4">
        <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
          Profile
        </h2>

        <div className="flex items-center gap-3">
          <span
            className="flex h-10 w-10 items-center justify-center rounded-full text-[13px] font-semibold text-white"
            style={{ backgroundColor: avatarColor }}
          >
            {getInitials(fullName)}
          </span>
          <div>
            <div className="text-[13.5px] font-medium text-[var(--ink-primary)]">
              {fullName || user?.full_name}
            </div>
            <div className="text-[12px] text-[var(--ink-muted)]">
              {user?.email}
            </div>
          </div>
        </div>

        <Input
          label="Full name"
          value={fullName}
          onChange={(e) => setFullName(e.target.value)}
        />

        <div className="space-y-1.5">
          <span className="text-[13px] font-medium text-[var(--ink-primary)]">
            Avatar color
          </span>
          <div className="flex items-center gap-2">
            {AVATAR_SWATCHES.map((hex) => (
              <button
                key={hex}
                type="button"
                onClick={() => setAvatarColor(hex)}
                aria-label={`Select color ${hex}`}
                className={cn(
                  "flex h-6 w-6 items-center justify-center rounded-full cursor-pointer transition-transform",
                  avatarColor === hex &&
                    "ring-2 ring-offset-2 ring-[var(--ink-primary)] ring-offset-[var(--bg-canvas)]"
                )}
                style={{ backgroundColor: hex }}
              >
                {avatarColor === hex && (
                  <Check className="h-3 w-3 text-white" />
                )}
              </button>
            ))}
          </div>
        </div>

        <div className="pt-1">
          <Button
            variant="primary"
            size="sm"
            loading={savingProfile}
            onClick={handleSaveProfile}
          >
            <Save className="h-3.5 w-3.5" />
            Save profile
          </Button>
        </div>
      </section>

      {/* Workspace */}
      <section className="py-6 space-y-4">
        <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
          Workspace
        </h2>

        <Input
          label="Workspace name"
          value={workspaceName}
          disabled={!isAdmin}
          onChange={(e) => setWorkspaceName(e.target.value)}
        />

        {isAdmin && (
          <div>
            <Button
              variant="primary"
              size="sm"
              loading={savingWs}
              onClick={handleSaveWorkspace}
            >
              <Save className="h-3.5 w-3.5" />
              Save workspace
            </Button>
          </div>
        )}
      </section>

      {/* Collapsed System Info */}
      {health && (
        <section className="py-5">
          <button
            type="button"
            onClick={() => setShowSystemInfo((p) => !p)}
            className="flex w-full items-center justify-between gap-2 text-left cursor-pointer"
          >
            <span className="inline-flex items-center gap-1.5 text-[13px] font-medium text-[var(--ink-secondary)] hover:text-[var(--ink-primary)]">
              {showSystemInfo ? (
                <ChevronDown className="h-3.5 w-3.5" />
              ) : (
                <ChevronRight className="h-3.5 w-3.5" />
              )}
              <span>System info</span>
            </span>
            <StatusDot
              tone="success"
              label={`v${health.version} · ${health.status}`}
            />
          </button>

          {showSystemInfo && (
            <dl className="mt-3 pl-5 divide-y divide-[var(--border-hairline)] text-[12.5px]">
              <div className="flex items-center justify-between py-2">
                <dt className="text-[var(--ink-muted)]">Version</dt>
                <dd className="font-mono text-[var(--ink-primary)]">
                  {health.version}
                </dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="text-[var(--ink-muted)]">Database</dt>
                <dd className="font-mono text-[var(--ink-primary)]">
                  {health.database}
                </dd>
              </div>
              <div className="flex items-center justify-between py-2">
                <dt className="text-[var(--ink-muted)]">Default model</dt>
                <dd className="font-mono text-[var(--ink-primary)]">
                  {health.default_model}
                </dd>
              </div>
            </dl>
          )}
        </section>
      )}
    </div>
  );
}
