"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  Brain,
  Check,
  ChevronDown,
  ChevronRight,
  ChevronsUpDown,
  Globe,
  LogOut,
  MessageSquare,
  Moon,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  Plug,
  Plus,
  Search,
  Settings,
  Sun,
  Trash2,
  X,
  Zap,
} from "lucide-react";
import { useSpace } from "@/lib/space";
import type { ChatOut, UserOut, WorkspaceSettingsOut } from "@/lib/types";
import { cn, getInitials, getRoleMeta } from "@/lib/utils";
import { BrandMark } from "@/components/ui";

interface NavItem {
  id: string;
  label: string;
  href: string;
  match: (pathname: string) => boolean;
  icon: React.ComponentType<{ className?: string }>;
  count?: number;
}

export interface SidebarProps {
  isCollapsed: boolean;
  pathname: string;
  user: UserOut | null;
  theme: "light" | "dark";
  workspaceSettings: WorkspaceSettingsOut | null;
  pendingKbCount: number;
  personalChats: ChatOut[];
  sharedChats: ChatOut[];
  streamingChatIds?: Set<string>;
  onToggleCollapse: () => void;
  onCloseMobile: () => void;
  onOpenPalette: () => void;
  onDeleteChat: (e: React.MouseEvent, chatId: string, title: string) => void;
  onToggleTheme: () => void;
  onLogout: () => void;
}

export function Sidebar({
  isCollapsed,
  pathname,
  user,
  theme,
  workspaceSettings,
  pendingKbCount,
  personalChats,
  sharedChats,
  streamingChatIds,
  onToggleCollapse,
  onCloseMobile,
  onOpenPalette,
  onDeleteChat,
  onToggleTheme,
  onLogout,
}: SidebarProps) {
  const {
    activeSpaces,
    archivedSpaces,
    activeSpace,
    activeSpaceId,
    setActiveSpaceId,
    openManageModal,
    openCreateModal,
  } = useSpace();
  const isAdmin = Boolean(user?.is_admin);

  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [spaceMenuOpen, setSpaceMenuOpen] = useState(false);
  const [archivedOpen, setArchivedOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const spaceMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!accountMenuOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setAccountMenuOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setAccountMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [accountMenuOpen]);

  useEffect(() => {
    if (!spaceMenuOpen) return;
    const onPointerDown = (e: MouseEvent) => {
      if (
        spaceMenuRef.current &&
        !spaceMenuRef.current.contains(e.target as Node)
      ) {
        setSpaceMenuOpen(false);
      }
    };
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") setSpaceMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [spaceMenuOpen]);

  const navItems: NavItem[] = [
    {
      id: "chat",
      label: "Chat",
      href: "/chat",
      match: (p) => p === "/chat" || p.startsWith("/chat/"),
      icon: MessageSquare,
    },
    {
      id: "kb",
      label: "Knowledge",
      href: "/kb",
      match: (p) =>
        p === "/kb" ||
        p.startsWith("/kb/") ||
        p === "/knowledge" ||
        p.startsWith("/knowledge/"),
      icon: BookOpen,
      count: pendingKbCount > 0 ? pendingKbCount : undefined,
    },
    {
      id: "skills",
      label: "Skills",
      href: "/skills",
      match: (p) => p === "/skills" || p.startsWith("/skills/"),
      icon: Zap,
    },
    {
      id: "memory",
      label: "Memory",
      href: "/memory",
      match: (p) =>
        p === "/memory" ||
        p.startsWith("/memory/") ||
        p === "/references" ||
        p.startsWith("/references/"),
      icon: Brain,
    },
    {
      id: "integrations",
      label: "Integrations",
      href: "/integrations",
      match: (p) => p === "/integrations" || p.startsWith("/integrations/"),
      icon: Plug,
    },
    {
      id: "settings",
      label: "Settings",
      href: "/settings",
      match: (p) =>
        p === "/settings" ||
        p.startsWith("/settings/") ||
        p === "/team" ||
        p.startsWith("/team/"),
      icon: Settings,
    },
  ];

  const roleMeta = user ? getRoleMeta(user.community_role) : null;

  return (
    <div className="flex h-full flex-col bg-[var(--bg-sidebar)] text-[var(--ink-primary)] select-none">
      {/* Brand Row */}
      <div
        className={cn(
          "flex h-12 shrink-0 items-center px-3",
          isCollapsed ? "justify-center" : "justify-between"
        )}
      >
        <Link
          href="/chat"
          className="flex items-center gap-2 min-w-0 py-1"
          title={workspaceSettings?.workspace_name || "Googly"}
        >
          <BrandMark size="md" />
          {!isCollapsed && (
            <span className="text-[14px] font-semibold tracking-[-0.02em] text-[var(--ink-primary)] truncate">
              Googly
            </span>
          )}
        </Link>
        {!isCollapsed && (
          <button
            type="button"
            onClick={onToggleCollapse}
            title="Collapse sidebar (⌘B)"
            aria-label="Collapse sidebar"
            className="hidden md:flex h-7 w-7 items-center justify-center rounded-[7px] text-[var(--ink-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
          >
            <PanelLeftClose className="h-4 w-4 stroke-[1.6]" />
          </button>
        )}
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close sidebar"
          className="flex md:hidden h-7 w-7 items-center justify-center rounded-[7px] text-[var(--ink-muted)] hover:bg-[var(--bg-hover)] cursor-pointer"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Event Switcher */}
      <div
        ref={spaceMenuRef}
        className={cn(
          "relative shrink-0 pb-1.5",
          isCollapsed ? "flex justify-center px-1.5" : "px-2.5"
        )}
      >
        {isCollapsed ? (
          <button
            type="button"
            onClick={() => setSpaceMenuOpen((prev) => !prev)}
            title={activeSpace ? activeSpace.name : "Chapter-wide"}
            aria-label="Switch event"
            className="flex h-8 w-8 items-center justify-center rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-hover)]/50 cursor-pointer"
          >
            {activeSpace ? (
              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: activeSpace.accent_color || "#1a73e8" }}
              />
            ) : (
              <Globe className="h-3.5 w-3.5 text-[var(--ink-secondary)]" />
            )}
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setSpaceMenuOpen((prev) => !prev)}
            aria-expanded={spaceMenuOpen}
            aria-haspopup="listbox"
            className="flex h-9 w-full items-center justify-between gap-2 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2.5 text-left transition-colors hover:border-[var(--border-strong)] hover:bg-[var(--bg-hover)]/40 cursor-pointer"
          >
            <span className="flex min-w-0 items-center gap-2">
              {activeSpace ? (
                <span
                  className="h-2 w-2 shrink-0 rounded-full"
                  style={{
                    backgroundColor: activeSpace.accent_color || "#1a73e8",
                  }}
                />
              ) : (
                <Globe className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
              )}
              <span className="truncate text-[13px] font-medium text-[var(--ink-primary)]">
                {activeSpace ? activeSpace.name : "Chapter-wide"}
              </span>
            </span>
            <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
          </button>
        )}

        {spaceMenuOpen && (
          <div
            role="listbox"
            className={cn(
              "absolute z-40 rounded-[10px] bg-[var(--bg-surface)] p-1.5 shadow-[var(--shadow-popover)]",
              isCollapsed
                ? "left-[calc(100%+6px)] top-0 w-[232px]"
                : "left-2.5 right-2.5 top-[calc(100%-2px)]"
            )}
          >
            <div className="max-h-[280px] overflow-y-auto space-y-0.5">
              {activeSpaces.map((space) => {
                const selected = activeSpaceId === space.id;
                return (
                  <div
                    key={space.id}
                    className={cn(
                      "group flex items-center rounded-[6px] transition-colors",
                      selected
                        ? "bg-[var(--bg-hover)] text-[var(--ink-primary)]"
                        : "text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)]/70 hover:text-[var(--ink-primary)]"
                    )}
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setActiveSpaceId(space.id);
                        setSpaceMenuOpen(false);
                      }}
                      className="flex min-w-0 flex-1 items-center gap-2 px-2 py-1.5 text-left text-[12.5px] cursor-pointer"
                    >
                      <span
                        className="h-2 w-2 shrink-0 rounded-full"
                        style={{
                          backgroundColor: space.accent_color || "#1a73e8",
                        }}
                      />
                      <span
                        className={cn(
                          "flex-1 truncate",
                          selected && "font-medium"
                        )}
                      >
                        {space.name}
                      </span>
                      {selected && (
                        <Check className="h-3.5 w-3.5 shrink-0 text-[var(--ink-primary)]" />
                      )}
                    </button>
                    {isAdmin && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSpaceMenuOpen(false);
                          openManageModal(space);
                        }}
                        title={`Edit ${space.name}`}
                        aria-label={`Edit ${space.name}`}
                        className="mr-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-[5px] text-[var(--ink-muted)] opacity-0 group-hover:opacity-100 focus:opacity-100 hover:bg-[var(--bg-active)] hover:text-[var(--ink-primary)] transition-opacity cursor-pointer"
                      >
                        <Settings className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                );
              })}

              <button
                type="button"
                onClick={() => {
                  setActiveSpaceId("chapter");
                  setSpaceMenuOpen(false);
                }}
                className={cn(
                  "flex w-full items-center gap-2 rounded-[6px] px-2 py-1.5 text-left text-[12.5px] transition-colors cursor-pointer",
                  activeSpaceId === "chapter"
                    ? "bg-[var(--bg-hover)] font-medium text-[var(--ink-primary)]"
                    : "text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)]/70 hover:text-[var(--ink-primary)]"
                )}
              >
                <Globe className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                <span className="flex-1 truncate">Chapter-wide</span>
                {activeSpaceId === "chapter" && (
                  <Check className="h-3.5 w-3.5 shrink-0 text-[var(--ink-primary)]" />
                )}
              </button>

              {archivedSpaces.length > 0 && (
                <div className="pt-1">
                  <button
                    type="button"
                    onClick={() => setArchivedOpen((prev) => !prev)}
                    className="flex w-full items-center gap-1.5 rounded-[6px] px-2 py-1 text-[11.5px] text-[var(--ink-muted)] hover:text-[var(--ink-secondary)] cursor-pointer"
                  >
                    {archivedOpen ? (
                      <ChevronDown className="h-3 w-3" />
                    ) : (
                      <ChevronRight className="h-3 w-3" />
                    )}
                    <span>Archived ({archivedSpaces.length})</span>
                  </button>
                  {archivedOpen && (
                    <div className="mt-0.5 space-y-0.5">
                      {archivedSpaces.map((space) => {
                        const selected = activeSpaceId === space.id;
                        return (
                          <div
                            key={space.id}
                            className={cn(
                              "group flex items-center rounded-[6px] transition-colors",
                              selected
                                ? "bg-[var(--bg-hover)] text-[var(--ink-primary)]"
                                : "text-[var(--ink-muted)] hover:bg-[var(--bg-hover)]/60 hover:text-[var(--ink-secondary)]"
                            )}
                          >
                            <button
                              type="button"
                              onClick={() => {
                                setActiveSpaceId(space.id);
                                setSpaceMenuOpen(false);
                              }}
                              className="flex min-w-0 flex-1 items-center gap-2 px-2 py-1.5 text-left text-[12px] cursor-pointer"
                            >
                              <span
                                className="h-2 w-2 shrink-0 rounded-full opacity-50"
                                style={{
                                  backgroundColor:
                                    space.accent_color || "#475569",
                                }}
                              />
                              <span className="flex-1 truncate">
                                {space.name}
                              </span>
                              {selected && (
                                <Check className="h-3.5 w-3.5 shrink-0" />
                              )}
                            </button>
                            {isAdmin && (
                              <button
                                type="button"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  setSpaceMenuOpen(false);
                                  openManageModal(space);
                                }}
                                title={`Edit ${space.name}`}
                                aria-label={`Edit ${space.name}`}
                                className="mr-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-[5px] text-[var(--ink-muted)] opacity-0 group-hover:opacity-100 focus:opacity-100 hover:bg-[var(--bg-active)] hover:text-[var(--ink-primary)] transition-opacity cursor-pointer"
                              >
                                <Settings className="h-3 w-3" />
                              </button>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              )}
            </div>

            {(isAdmin || activeSpace) && (
              <div className="mt-1 border-t border-[var(--border-hairline)] pt-1 space-y-0.5">
                {activeSpace && (
                  <button
                    type="button"
                    onClick={() => {
                      setSpaceMenuOpen(false);
                      openManageModal(activeSpace);
                    }}
                    className="flex w-full items-center gap-2 rounded-[6px] px-2 py-1.5 text-[12.5px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                  >
                    <Settings className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
                    <span>Event settings</span>
                  </button>
                )}
                {isAdmin && (
                  <button
                    type="button"
                    onClick={() => {
                      setSpaceMenuOpen(false);
                      openCreateModal();
                    }}
                    className="flex w-full items-center gap-2 rounded-[6px] px-2 py-1.5 text-[12.5px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                  >
                    <Plus className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
                    <span>New event</span>
                  </button>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      {/* Primary Actions */}
      <div
        className={cn(
          "flex shrink-0 flex-col gap-1.5 px-2.5 pb-3 pt-1",
          isCollapsed && "items-center px-1.5"
        )}
      >
        {isCollapsed ? (
          <>
            <button
              type="button"
              onClick={onToggleCollapse}
              title="Expand sidebar (⌘B)"
              aria-label="Expand sidebar"
              className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <PanelLeftOpen className="h-4 w-4 stroke-[1.6]" />
            </button>
            <Link
              href="/chat"
              title="New chat (⌘⇧O)"
              className="flex h-8 w-8 items-center justify-center rounded-[7px] bg-[var(--btn-primary-bg)] text-[var(--btn-primary-ink)] hover:bg-[var(--btn-primary-hover)] transition-colors"
            >
              <Plus className="h-4 w-4" />
            </Link>
            <button
              type="button"
              onClick={onOpenPalette}
              title="Search (⌘K)"
              aria-label="Search"
              className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <Search className="h-4 w-4 stroke-[1.6]" />
            </button>
          </>
        ) : (
          <>
            <Link
              href="/chat"
              title="New chat (⌘⇧O)"
              className="flex h-8 w-full items-center gap-2 rounded-[7px] bg-[var(--btn-primary-bg)] px-2.5 text-[13px] font-medium text-[var(--btn-primary-ink)] transition-colors hover:bg-[var(--btn-primary-hover)]"
            >
              <Plus className="h-3.5 w-3.5 stroke-[2]" />
              <span>New chat</span>
            </Link>
            <button
              type="button"
              onClick={onOpenPalette}
              className="flex h-8 w-full items-center justify-between rounded-[7px] bg-[var(--bg-hover)] px-2.5 text-[12.5px] text-[var(--ink-secondary)] transition-colors hover:bg-[var(--bg-active)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <span className="inline-flex items-center gap-2">
                <Search className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
                <span>Search</span>
              </span>
              <span className="font-mono text-[11px] text-[var(--ink-muted)]">
                ⌘K
              </span>
            </button>
          </>
        )}
      </div>

      {/* Navigation + Recent Chats */}
      <div className="flex-1 overflow-y-auto px-2 space-y-5 pb-3">
        <nav aria-label="Workspace navigation" className="space-y-0.5">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = item.match(pathname);
            const hasCollapsedStream =
              isCollapsed && item.id === "chat" && (streamingChatIds?.size || 0) > 0;
            return (
              <Link
                key={item.id}
                href={item.href}
                title={isCollapsed ? item.label : undefined}
                className={cn(
                  "group relative flex items-center gap-2.5 rounded-[7px] text-[13px] transition-colors",
                  isCollapsed
                    ? "h-8 w-8 mx-auto justify-center"
                    : "h-8 px-2.5",
                  active
                    ? "bg-[var(--bg-hover)] font-medium text-[var(--ink-primary)]"
                    : "text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)]/70 hover:text-[var(--ink-primary)]"
                )}
              >
                <Icon
                  className={cn(
                    "h-4 w-4 shrink-0 stroke-[1.6]",
                    active
                      ? "text-[var(--ink-primary)]"
                      : "text-[var(--ink-muted)] group-hover:text-[var(--ink-secondary)]"
                  )}
                />
                {hasCollapsedStream && (
                  <span
                    className="absolute top-1.5 right-1.5 flex h-2 w-2"
                    title="Generating response..."
                    aria-label="Generating response"
                  >
                    <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[var(--accent)] opacity-60" />
                    <span className="relative inline-flex h-2 w-2 rounded-full bg-[var(--accent)] shadow-[0_0_6px_var(--accent)]" />
                  </span>
                )}
                {!isCollapsed && (
                  <>
                    <span className="flex-1 truncate">{item.label}</span>
                    {item.count !== undefined && (
                      <span className="inline-flex items-center gap-1 text-[11.5px] font-medium tabular-nums text-[var(--status-warning)]">
                        <span className="h-1.5 w-1.5 rounded-full bg-[var(--status-warning)]" />
                        {item.count}
                      </span>
                    )}
                  </>
                )}
              </Link>
            );
          })}
        </nav>

        {/* Recents */}
        {!isCollapsed && personalChats.length > 0 && (
          <div className="space-y-0.5">
            <div className="px-2.5 pb-1 text-[12px] font-medium text-[var(--ink-muted)]">
              Recents
            </div>
            {personalChats.map((chat) => {
              const active = pathname === `/chat/${chat.id}`;
              const isChatStreaming = Boolean(streamingChatIds?.has(chat.id));
              return (
                <Link
                  key={chat.id}
                  href={`/chat/${chat.id}`}
                  className={cn(
                    "group flex h-8 items-center gap-2 rounded-[7px] px-2.5 text-[13px] transition-colors",
                    active
                      ? "bg-[var(--bg-hover)] font-medium text-[var(--ink-primary)]"
                      : "text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)]/70 hover:text-[var(--ink-primary)]"
                  )}
                >
                  <span className="flex-1 truncate">{chat.title}</span>
                  {isChatStreaming && (
                    <span
                      className="relative flex h-2 w-2 shrink-0"
                      title="Generating response..."
                      aria-label="Generating response"
                    >
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[var(--accent)] opacity-60" />
                      <span className="relative inline-flex h-2 w-2 rounded-full bg-[var(--accent)] shadow-[0_0_6px_var(--accent)]" />
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={(e) => onDeleteChat(e, chat.id, chat.title)}
                    title="Delete chat"
                    aria-label={`Delete ${chat.title}`}
                    className="opacity-0 group-hover:opacity-100 focus:opacity-100 flex h-5 w-5 shrink-0 items-center justify-center rounded text-[var(--ink-muted)] hover:text-[var(--status-danger)] cursor-pointer transition-opacity"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </Link>
              );
            })}
          </div>
        )}

        {/* Shared */}
        {!isCollapsed && sharedChats.length > 0 && (
          <div className="space-y-0.5">
            <div className="px-2.5 pb-1 text-[12px] font-medium text-[var(--ink-muted)]">
              Shared
            </div>
            {sharedChats.map((chat) => {
              const active = pathname === `/chat/${chat.id}`;
              const isChatStreaming = Boolean(streamingChatIds?.has(chat.id));
              return (
                <Link
                  key={chat.id}
                  href={`/chat/${chat.id}`}
                  className={cn(
                    "group flex h-8 items-center gap-2 rounded-[7px] px-2.5 text-[13px] transition-colors",
                    active
                      ? "bg-[var(--bg-hover)] font-medium text-[var(--ink-primary)]"
                      : "text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)]/70 hover:text-[var(--ink-primary)]"
                  )}
                >
                  <span className="flex-1 truncate">{chat.title}</span>
                  {isChatStreaming && (
                    <span
                      className="relative flex h-2 w-2 shrink-0"
                      title="Generating response..."
                      aria-label="Generating response"
                    >
                      <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-[var(--accent)] opacity-60" />
                      <span className="relative inline-flex h-2 w-2 rounded-full bg-[var(--accent)] shadow-[0_0_6px_var(--accent)]" />
                    </span>
                  )}
                  {(chat.collaborator_count ?? 0) > 0 && (
                    <span className="text-[11.5px] tabular-nums text-[var(--ink-muted)]">
                      {chat.collaborator_count}
                    </span>
                  )}
                </Link>
              );
            })}
          </div>
        )}
      </div>

      {/* Minimal Flat Footer Account Row */}
      <div
        ref={menuRef}
        className="relative shrink-0 border-t border-[var(--border-hairline)] p-2"
      >
        {isCollapsed ? (
          <div className="flex flex-col items-center gap-1">
            <button
              type="button"
              onClick={onToggleTheme}
              title={theme === "dark" ? "Light mode" : "Dark mode"}
              className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4 stroke-[1.6]" />
              ) : (
                <Moon className="h-4 w-4 stroke-[1.6]" />
              )}
            </button>
            <button
              type="button"
              onClick={onLogout}
              title="Sign out"
              className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-secondary)] hover:bg-[var(--danger-tint)] hover:text-[var(--status-danger)] cursor-pointer"
            >
              <LogOut className="h-4 w-4 stroke-[1.6]" />
            </button>
          </div>
        ) : (
          <>
            {accountMenuOpen && (
              <div className="absolute bottom-[calc(100%+6px)] left-2 right-2 z-30 rounded-[10px] bg-[var(--bg-surface)] p-1.5 shadow-[var(--shadow-popover)]">
                <div className="px-2.5 py-1.5 border-b border-[var(--border-hairline)] mb-1">
                  <div className="truncate text-[12.5px] font-medium text-[var(--ink-primary)]">
                    {user?.full_name || "Organizer"}
                  </div>
                  <div className="truncate text-[11.5px] text-[var(--ink-muted)]">
                    {roleMeta?.label}
                    {workspaceSettings?.workspace_name
                      ? ` · ${workspaceSettings.workspace_name}`
                      : ""}
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => {
                    onToggleTheme();
                    setAccountMenuOpen(false);
                  }}
                  className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 text-[12.5px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)] cursor-pointer"
                >
                  {theme === "dark" ? (
                    <Sun className="h-3.5 w-3.5" />
                  ) : (
                    <Moon className="h-3.5 w-3.5" />
                  )}
                  <span>{theme === "dark" ? "Light mode" : "Dark mode"}</span>
                </button>
                <Link
                  href="/settings"
                  onClick={() => setAccountMenuOpen(false)}
                  className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 text-[12.5px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--ink-primary)]"
                >
                  <Settings className="h-3.5 w-3.5" />
                  <span>Settings</span>
                </Link>
                <button
                  type="button"
                  onClick={() => {
                    setAccountMenuOpen(false);
                    onLogout();
                  }}
                  className="flex w-full items-center gap-2 rounded-[6px] px-2.5 py-1.5 text-[12.5px] text-[var(--ink-secondary)] hover:bg-[var(--danger-tint)] hover:text-[var(--status-danger)] cursor-pointer"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Sign out</span>
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => setAccountMenuOpen((prev) => !prev)}
              className="flex w-full items-center gap-2.5 rounded-[7px] px-2 py-1.5 text-left transition-colors hover:bg-[var(--bg-hover)] cursor-pointer"
            >
              <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[var(--bg-active)] text-[11px] font-medium text-[var(--ink-primary)]">
                {getInitials(user?.full_name)}
              </span>
              <span className="flex-1 truncate text-[13px] font-medium text-[var(--ink-primary)]">
                {user?.full_name || "Organizer"}
              </span>
              <MoreHorizontal className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
            </button>
          </>
        )}
      </div>
    </div>
  );
}
