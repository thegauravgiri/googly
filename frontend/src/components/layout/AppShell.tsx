"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { Menu, Search } from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useChatStreams } from "@/lib/chat-streams";
import { useSpace } from "@/lib/space";
import { useTheme } from "@/lib/theme";
import type { ChatOut, WorkspaceSettingsOut } from "@/lib/types";
import { cn } from "@/lib/utils";
import { BrandMark, useToast } from "@/components/ui";
import { CommandPalette } from "./CommandPalette";
import { EventSpaceModal } from "./EventSpaceModal";
import { Sidebar } from "./Sidebar";

interface WorkspaceShellContextValue {
  chats: ChatOut[];
  sharedChats: ChatOut[];
  pendingKbCount: number;
  workspaceSettings: WorkspaceSettingsOut | null;
  refreshChats: () => Promise<void>;
  refreshWorkspaceMeta: () => Promise<void>;
  openCommandPalette: () => void;
}

const WorkspaceShellContext = createContext<WorkspaceShellContextValue | null>(
  null
);

export function useWorkspaceShell(): WorkspaceShellContextValue {
  const ctx = useContext(WorkspaceShellContext);
  if (!ctx) {
    throw new Error("useWorkspaceShell must be used inside AppShell");
  }
  return ctx;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const { activeChatIds, stopStream, completionSeq } = useChatStreams();
  const { activeSpaceId } = useSpace();
  const { theme, toggleTheme } = useTheme();
  const toast = useToast();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const activeTab = searchParams.get("tab");

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);

  const [chats, setChats] = useState<ChatOut[]>([]);
  const [pendingKbCount, setPendingKbCount] = useState(0);
  const [workspaceSettings, setWorkspaceSettings] =
    useState<WorkspaceSettingsOut | null>(null);

  const refreshChats = useCallback(async () => {
    try {
      const res = await api.chats.list({
        scope: "all",
        space_id: activeSpaceId,
      });
      setChats(res.items || []);
    } catch {
      // Keep current list on transient errors
    }
  }, [activeSpaceId]);

  const refreshWorkspaceMeta = useCallback(async () => {
    try {
      const [kbRes, wsRes] = await Promise.allSettled([
        api.kb.list({
          status: "pending_review",
          space_id: activeSpaceId,
          include_chapter: true,
        }),
        api.settings.getWorkspace(),
      ]);
      if (kbRes.status === "fulfilled") {
        setPendingKbCount(
          kbRes.value.pending_review_count ?? kbRes.value.total ?? 0
        );
      }
      if (wsRes.status === "fulfilled") {
        setWorkspaceSettings(wsRes.value);
      }
    } catch {
      // Ignore metadata refresh failures
    }
  }, [activeSpaceId]);

  useEffect(() => {
    void refreshChats();
    void refreshWorkspaceMeta();
  }, [refreshChats, refreshWorkspaceMeta]);

  useEffect(() => {
    if (completionSeq > 0) {
      void refreshChats();
    }
  }, [completionSeq, refreshChats]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname, activeTab]);

  // Global keyboard shortcuts (Cmd/Ctrl+K, Cmd/Ctrl+Shift+O, Cmd/Ctrl+B)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      if (!mod) return;

      if (e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      } else if (e.shiftKey && e.key.toLowerCase() === "o") {
        e.preventDefault();
        router.push("/chat");
      } else if (e.key.toLowerCase() === "b" && !e.shiftKey) {
        const tag = (e.target as HTMLElement | null)?.tagName;
        if (tag === "INPUT" || tag === "TEXTAREA") return;
        e.preventDefault();
        setCollapsed((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [router]);

  const personalChats = useMemo(
    () =>
      chats
        .filter((c) => c.owner_id === user?.id && c.share_mode === "private")
        .slice(0, 7),
    [chats, user?.id]
  );

  const sharedChats = useMemo(
    () =>
      chats
        .filter((c) => c.share_mode !== "private" || c.owner_id !== user?.id)
        .slice(0, 5),
    [chats, user?.id]
  );

  const handleDeleteChat = async (
    e: React.MouseEvent,
    chatId: string,
    title: string
  ) => {
    e.preventDefault();
    e.stopPropagation();
    try {
      stopStream(chatId);
      await api.chats.delete(chatId);
      setChats((prev) => prev.filter((c) => c.id !== chatId));
      toast.success("Chat deleted", title);
      if (pathname === `/chat/${chatId}`) {
        router.push("/chat");
      }
    } catch {
      toast.error("Could not delete chat");
    }
  };

  const shellContextValue = useMemo<WorkspaceShellContextValue>(
    () => ({
      chats,
      sharedChats,
      pendingKbCount,
      workspaceSettings,
      refreshChats,
      refreshWorkspaceMeta,
      openCommandPalette: () => setPaletteOpen(true),
    }),
    [
      chats,
      sharedChats,
      pendingKbCount,
      workspaceSettings,
      refreshChats,
      refreshWorkspaceMeta,
    ]
  );

  return (
    <WorkspaceShellContext.Provider value={shellContextValue}>
      <div className="flex h-screen w-full overflow-hidden bg-[var(--bg-canvas)] text-[var(--ink-primary)]">
        {/* Desktop Collapsible Sidebar (240px expanded / 52px collapsed) */}
        <aside
          className={cn(
            "hidden md:block shrink-0 border-r border-[var(--border-hairline)] transition-[width] duration-150 ease-out",
            collapsed ? "w-[52px]" : "w-[240px]"
          )}
        >
          <Sidebar
            isCollapsed={collapsed}
            pathname={pathname}
            user={user}
            theme={theme}
            workspaceSettings={workspaceSettings}
            pendingKbCount={pendingKbCount}
            personalChats={personalChats}
            sharedChats={sharedChats}
            streamingChatIds={activeChatIds}
            onToggleCollapse={() => setCollapsed((prev) => !prev)}
            onCloseMobile={() => setMobileOpen(false)}
            onOpenPalette={() => setPaletteOpen(true)}
            onDeleteChat={handleDeleteChat}
            onToggleTheme={toggleTheme}
            onLogout={logout}
          />
        </aside>

        {/* Mobile Slide-Over Drawer */}
        {mobileOpen && (
          <div className="fixed inset-0 z-50 flex md:hidden">
            <div
              className="fixed inset-0 bg-black/35"
              onClick={() => setMobileOpen(false)}
            />
            <aside className="relative z-10 h-full w-[256px] border-r border-[var(--border-hairline)] shadow-[var(--shadow-modal)]">
              <Sidebar
                isCollapsed={false}
                pathname={pathname}
                user={user}
                theme={theme}
                workspaceSettings={workspaceSettings}
                pendingKbCount={pendingKbCount}
                personalChats={personalChats}
                sharedChats={sharedChats}
                streamingChatIds={activeChatIds}
                onToggleCollapse={() => setCollapsed((prev) => !prev)}
                onCloseMobile={() => setMobileOpen(false)}
                onOpenPalette={() => setPaletteOpen(true)}
                onDeleteChat={handleDeleteChat}
                onToggleTheme={toggleTheme}
                onLogout={logout}
              />
            </aside>
          </div>
        )}

        {/* Main Viewport */}
        <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
          {/* Mobile Header Bar */}
          <header className="flex h-12 shrink-0 items-center justify-between border-b border-[var(--border-hairline)] bg-[var(--bg-canvas)] px-3 md:hidden">
            <div className="flex items-center gap-2.5">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                aria-label="Open menu"
                className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] cursor-pointer"
              >
                <Menu className="h-4 w-4" />
              </button>
              <Link href="/chat" className="flex items-center gap-2">
                <BrandMark size="sm" />
                <span className="text-[14px] font-semibold">Googly</span>
              </Link>
            </div>
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              aria-label="Search"
              className="flex h-8 w-8 items-center justify-center rounded-[7px] text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)] cursor-pointer"
            >
              <Search className="h-4 w-4" />
            </button>
          </header>

          <main className="relative flex min-h-0 flex-1 flex-col overflow-hidden">
            {children}
          </main>
        </div>
      </div>

      <CommandPalette
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
      />
      <EventSpaceModal />
    </WorkspaceShellContext.Provider>
  );
}
