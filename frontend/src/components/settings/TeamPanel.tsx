"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import { Check, Copy, Search, Trash2, UserPlus } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { CommunityRole, InviteOut, UserOut } from "@/lib/types";
import {
  COMMUNITY_ROLES,
  formatRelativeTime,
  getInitials,
  getRoleMeta,
} from "@/lib/utils";
import {
  Button,
  Input,
  Modal,
  Select,
  Skeleton,
  StatusDot,
  useToast,
} from "@/components/ui";

export function TeamPanel() {
  const { user, refreshUser } = useAuth();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [members, setMembers] = useState<UserOut[]>([]);
  const [invites, setInvites] = useState<InviteOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<CommunityRole | "all">("all");
  const [updatingId, setUpdatingId] = useState<string | null>(null);

  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<CommunityRole>("technical");
  const [inviteDays, setInviteDays] = useState("7");
  const [creatingInvite, setCreatingInvite] = useState(false);
  const [freshInvite, setFreshInvite] = useState<InviteOut | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const loadTeam = useCallback(async () => {
    try {
      const memRes = await api.team.listMembers();
      setMembers(memRes.items || []);
      if (isAdmin) {
        const invRes = await api.invites.list();
        setInvites(invRes.items || []);
      }
    } catch (err) {
      toast.error(
        "Failed to load team",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [isAdmin, toast]);

  useEffect(() => {
    void loadTeam();
  }, [loadTeam]);

  const filteredMembers = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return members.filter((m) => {
      if (roleFilter !== "all" && m.community_role !== roleFilter) return false;
      if (!q) return true;
      return (
        m.full_name.toLowerCase().includes(q) ||
        m.email.toLowerCase().includes(q) ||
        m.community_role.toLowerCase().includes(q)
      );
    });
  }, [members, searchQuery, roleFilter]);

  const handleUpdateMember = async (
    member: UserOut,
    patch: { community_role?: CommunityRole; is_admin?: boolean }
  ) => {
    setUpdatingId(member.id);
    try {
      const updated = await api.team.updateMember(member.id, patch);
      setMembers((prev) =>
        prev.map((m) => (m.id === updated.id ? updated : m))
      );
      if (updated.id === user?.id) {
        await refreshUser();
      }
      toast.success("Member updated", updated.full_name);
    } catch (err) {
      toast.error(
        "Could not update member",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setUpdatingId(null);
    }
  };

  const buildInviteUrl = (inv: InviteOut) => {
    if (inv.invite_url) return inv.invite_url;
    if (typeof window !== "undefined") {
      return `${window.location.origin}/invite/${inv.token}`;
    }
    return `/invite/${inv.token}`;
  };

  const handleCreateInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreatingInvite(true);
    try {
      const created = await api.invites.create({
        email: inviteEmail.trim() || null,
        community_role: inviteRole,
        expires_in_days: Number(inviteDays) || 7,
      });
      setInvites((prev) => [created, ...prev]);
      setFreshInvite(created);
      setInviteEmail("");
      toast.success("Invite created");
    } catch (err) {
      toast.error(
        "Could not create invite",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setCreatingInvite(false);
    }
  };

  const handleDeleteInvite = async (inv: InviteOut) => {
    try {
      await api.invites.delete(inv.id);
      setInvites((prev) => prev.filter((i) => i.id !== inv.id));
      toast.success("Invite revoked");
    } catch (err) {
      toast.error(
        "Could not revoke invite",
        err instanceof ApiError ? err.detail : undefined
      );
    }
  };

  const handleCopy = async (text: string, id: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(id);
      toast.success("Link copied");
      window.setTimeout(() => setCopiedId(null), 1800);
    } catch {
      toast.error("Clipboard unavailable");
    }
  };

  return (
    <div className="space-y-8">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative w-52">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-[var(--ink-muted)]" />
            <input
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search members..."
              className="h-8 w-full rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] pl-8 pr-2.5 text-[12.5px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)]"
            />
          </div>
          <select
            value={roleFilter}
            onChange={(e) =>
              setRoleFilter(e.target.value as CommunityRole | "all")
            }
            aria-label="Filter by role"
            className="h-8 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-[12.5px] text-[var(--ink-secondary)] cursor-pointer"
          >
            <option value="all">All roles ({members.length})</option>
            {COMMUNITY_ROLES.map((r) => (
              <option key={r.id} value={r.id}>
                {r.label}
              </option>
            ))}
          </select>
        </div>

        {isAdmin && (
          <Button
            variant="primary"
            size="sm"
            onClick={() => {
              setFreshInvite(null);
              setInviteOpen(true);
            }}
          >
            <UserPlus className="h-3.5 w-3.5" />
            Invite member
          </Button>
        )}
      </div>

      {/* Members Directory */}
      <section className="space-y-3">
        <h2 className="text-[14px] font-semibold text-[var(--ink-primary)] tabular-nums">
          Members ({filteredMembers.length})
        </h2>

        {loading ? (
          <div className="space-y-2.5">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-12 w-full" />
            ))}
          </div>
        ) : (
          <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
            {filteredMembers.map((member) => (
              <div
                key={member.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--bg-active)] text-[11.5px] font-medium text-[var(--ink-primary)]">
                    {getInitials(member.full_name)}
                  </span>
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-[13.5px] font-medium text-[var(--ink-primary)]">
                        {member.full_name}
                      </span>
                      {member.id === user?.id && (
                        <span className="text-[11.5px] text-[var(--ink-muted)]">
                          You
                        </span>
                      )}
                      {member.is_admin && (
                        <span className="text-[11.5px] text-[var(--ink-secondary)]">
                          Admin
                        </span>
                      )}
                    </div>
                    <div className="truncate text-[12px] text-[var(--ink-muted)]">
                      {member.email}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {isAdmin ? (
                    <>
                      <select
                        value={member.community_role}
                        disabled={updatingId === member.id}
                        onChange={(e) =>
                          void handleUpdateMember(member, {
                            community_role: e.target.value as CommunityRole,
                          })
                        }
                        aria-label={`Role for ${member.full_name}`}
                        className="h-7 rounded-[6px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 text-[12px] text-[var(--ink-secondary)] cursor-pointer"
                      >
                        {COMMUNITY_ROLES.map((r) => (
                          <option key={r.id} value={r.id}>
                            {r.label}
                          </option>
                        ))}
                      </select>

                      <Button
                        variant="ghost"
                        size="xs"
                        loading={updatingId === member.id}
                        onClick={() =>
                          void handleUpdateMember(member, {
                            is_admin: !member.is_admin,
                          })
                        }
                      >
                        {member.is_admin ? "Revoke admin" : "Make admin"}
                      </Button>
                    </>
                  ) : (
                    <span className="text-[12.5px] text-[var(--ink-secondary)]">
                      {getRoleMeta(member.community_role).label}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Pending Invites (Admins only) */}
      {isAdmin && (
        <section className="space-y-3 border-t border-[var(--border-hairline)] pt-6">
          <h2 className="text-[14px] font-semibold text-[var(--ink-primary)] tabular-nums">
            Invites ({invites.length})
          </h2>

          {invites.length === 0 ? (
            <p className="text-[13px] text-[var(--ink-muted)]">
              No invite links yet.
            </p>
          ) : (
            <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
              {invites.map((inv) => {
                const url = buildInviteUrl(inv);
                return (
                  <div
                    key={inv.id}
                    className="flex flex-wrap items-center justify-between gap-3 py-3"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-3">
                        <StatusDot
                          tone={
                            inv.status === "accepted"
                              ? "success"
                              : inv.status === "expired"
                                ? "danger"
                                : "warning"
                          }
                          label={
                            inv.status
                              ? inv.status.charAt(0).toUpperCase() +
                                inv.status
                                  .slice(1)
                                  .replace(/_/g, " ")
                                  .toLowerCase()
                              : "Pending"
                          }
                        />
                        <span className="text-[13px] font-medium text-[var(--ink-primary)]">
                          {inv.email || "Open link"}
                        </span>
                        <span className="text-[12px] text-[var(--ink-muted)]">
                          {getRoleMeta(inv.community_role).shortLabel}
                        </span>
                        <span className="text-[12px] tabular-nums text-[var(--ink-muted)]">
                          {formatRelativeTime(inv.created_at)}
                        </span>
                      </div>
                      <p className="mt-0.5 truncate font-mono text-[11.5px] text-[var(--ink-muted)]">
                        {url}
                      </p>
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
                      {inv.status === "pending" && (
                        <Button
                          variant="outline"
                          size="xs"
                          onClick={() => void handleCopy(url, inv.id)}
                        >
                          {copiedId === inv.id ? (
                            <Check className="h-3 w-3 text-[var(--status-success)]" />
                          ) : (
                            <Copy className="h-3 w-3" />
                          )}
                          Copy
                        </Button>
                      )}
                      <button
                        type="button"
                        onClick={() => void handleDeleteInvite(inv)}
                        title="Revoke invite"
                        className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--danger-tint)] hover:text-[var(--status-danger)] cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}

      {/* Invite Modal */}
      <Modal
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title="Invite member"
        size="md"
        footer={
          freshInvite ? (
            <Button
              variant="primary"
              size="sm"
              onClick={() => setInviteOpen(false)}
            >
              Done
            </Button>
          ) : (
            <>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setInviteOpen(false)}
              >
                Cancel
              </Button>
              <Button
                variant="primary"
                size="sm"
                loading={creatingInvite}
                onClick={handleCreateInvite}
              >
                Create invite
              </Button>
            </>
          )
        }
      >
        {freshInvite ? (
          <div className="space-y-3">
            <p className="text-[13px] text-[var(--ink-secondary)]">
              Share this single-use link to invite as{" "}
              <strong className="font-medium text-[var(--ink-primary)]">
                {getRoleMeta(freshInvite.community_role).label}
              </strong>
              .
            </p>
            <div className="flex items-center gap-2">
              <code className="flex-1 break-all rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] px-3 py-2 font-mono text-[12px] text-[var(--ink-primary)]">
                {buildInviteUrl(freshInvite)}
              </code>
              <Button
                variant="primary"
                size="sm"
                onClick={() =>
                  void handleCopy(buildInviteUrl(freshInvite), freshInvite.id)
                }
              >
                <Copy className="h-3.5 w-3.5" />
                Copy
              </Button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleCreateInvite} className="space-y-4">
            <Select
              label="Role"
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as CommunityRole)}
              options={COMMUNITY_ROLES.map((r) => ({
                value: r.id,
                label: r.label,
              }))}
            />
            <Input
              label="Email (optional)"
              type="email"
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="Leave blank for an open link"
            />
            <Select
              label="Expires in"
              value={inviteDays}
              onChange={(e) => setInviteDays(e.target.value)}
              options={[
                { value: "1", label: "24 hours" },
                { value: "3", label: "3 days" },
                { value: "7", label: "7 days" },
                { value: "14", label: "14 days" },
                { value: "30", label: "30 days" },
              ]}
            />
          </form>
        )}
      </Modal>
    </div>
  );
}
