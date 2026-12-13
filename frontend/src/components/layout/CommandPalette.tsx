"use client";

import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import {
  BookOpen,
  Bookmark,
  Brain,
  Check,
  FileText,
  Globe,
  Link2,
  Loader2,
  MessageSquare,
  Moon,
  Plug,
  Plus,
  Search,
  Settings,
  Sun,
  Users,
  Zap,
} from "lucide-react";
import { api } from "@/lib/api";
import { useSpace } from "@/lib/space";
import { useTheme } from "@/lib/theme";
import type { SearchResultsOut, SearchScope } from "@/lib/types";
import { cn, formatRelativeTime } from "@/lib/utils";
import { EvidenceBadge } from "@/components/ui";

interface PaletteItem {
  id: string;
  section: string;
  title: string;
  subtitle?: string;
  icon: React.ReactNode;
  meta?: React.ReactNode;
  shortcut?: string;
  onSelect: () => void;
}

const SCOPE_TABS: Array<{ id: SearchScope; label: string }> = [
  { id: "all", label: "All" },
  { id: "kb", label: "Knowledge" },
  { id: "skills", label: "Skills" },
  { id: "chats", label: "Chats" },
  { id: "references", label: "References" },
  { id: "memories", label: "Memory" },
];

export function CommandPalette({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const router = useRouter();
  const { activeSpaces, activeSpaceId, setActiveSpaceId } = useSpace();
  const { theme, toggleTheme } = useTheme();
  const inputRef = useRef<HTMLInputElement>(null);

  const [rawQuery, setRawQuery] = useState("");
  const [scope, setScope] = useState<SearchScope>("all");
  const [results, setResults] = useState<SearchResultsOut | null>(null);
  const [searching, setSearching] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);

  const { effectiveScope, cleanQuery } = useMemo(() => {
    const trimmed = rawQuery.trim();
    const prefixMap: Array<[string, SearchScope]> = [
      ["kb:", "kb"],
      ["skill:", "skills"],
      ["skills:", "skills"],
      ["chat:", "chats"],
      ["chats:", "chats"],
      ["ref:", "references"],
      ["mem:", "memories"],
      ["memory:", "memories"],
    ];
    for (const [prefix, mapped] of prefixMap) {
      if (trimmed.toLowerCase().startsWith(prefix)) {
        return {
          effectiveScope: mapped,
          cleanQuery: trimmed.slice(prefix.length).trim(),
        };
      }
    }
    return { effectiveScope: scope, cleanQuery: trimmed };
  }, [rawQuery, scope]);

  useEffect(() => {
    if (open) {
      setRawQuery("");
      setScope("all");
      setResults(null);
      setActiveIndex(0);
      window.setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    if (!cleanQuery) {
      setResults(null);
      setSearching(false);
      return;
    }

    let cancelled = false;
    setSearching(true);
    const timer = window.setTimeout(async () => {
      try {
        const res = await api.search.query(cleanQuery, effectiveScope, {
          space_id: activeSpaceId,
          include_chapter: true,
        });
        if (!cancelled) {
          setResults(res);
          setActiveIndex(0);
        }
      } catch {
        if (!cancelled) setResults(null);
      } finally {
        if (!cancelled) setSearching(false);
      }
    }, 180);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [open, cleanQuery, effectiveScope, activeSpaceId]);

  const navigate = useCallback(
    (href: string) => {
      onClose();
      router.push(href);
    },
    [onClose, router]
  );

  const items = useMemo<PaletteItem[]>(() => {
    const list: PaletteItem[] = [];

    const buildSwitchEventItems = (filterQuery?: string): PaletteItem[] => {
      const q = (filterQuery || "").toLowerCase();
      const switchItems: PaletteItem[] = [];

      for (const space of activeSpaces) {
        const matches =
          !q ||
          "switch event".includes(q) ||
          space.name.toLowerCase().includes(q) ||
          space.slug.toLowerCase().includes(q);
        if (!matches) continue;
        const isCurrent = activeSpaceId === space.id;
        switchItems.push({
          id: `space-${space.id}`,
          section: "Switch event",
          title: space.name,
          subtitle: space.event_dates || undefined,
          icon: (
            <span
              className="inline-block h-2 w-2 rounded-full mx-1"
              style={{ backgroundColor: space.accent_color || "#1a73e8" }}
            />
          ),
          meta: isCurrent ? (
            <Check className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
          ) : undefined,
          onSelect: () => {
            setActiveSpaceId(space.id);
            onClose();
          },
        });
      }

      if (
        !q ||
        "switch event".includes(q) ||
        "chapter-wide".includes(q) ||
        "chapter".includes(q)
      ) {
        const isCurrent = activeSpaceId === "chapter";
        switchItems.push({
          id: "space-chapter",
          section: "Switch event",
          title: "Chapter-wide",
          icon: <Globe className="h-4 w-4 text-[var(--ink-muted)]" />,
          meta: isCurrent ? (
            <Check className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
          ) : undefined,
          onSelect: () => {
            setActiveSpaceId("chapter");
            onClose();
          },
        });
      }

      return switchItems;
    };

    if (!cleanQuery) {
      list.push(
        {
          id: "act-new-chat",
          section: "Actions",
          title: "New chat",
          icon: <Plus className="h-4 w-4 text-[var(--ink-muted)]" />,
          shortcut: "⌘⇧O",
          onSelect: () => navigate("/chat"),
        },
        ...buildSwitchEventItems(),
        {
          id: "act-kb",
          section: "Go to",
          title: "Knowledge",
          icon: <BookOpen className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate("/kb"),
        },
        {
          id: "act-skills",
          section: "Go to",
          title: "Skills",
          icon: <Zap className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate("/skills"),
        },
        {
          id: "act-refs",
          section: "Go to",
          title: "References",
          icon: <Bookmark className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate("/memory?tab=references"),
        },
        {
          id: "act-mem",
          section: "Go to",
          title: "Memory",
          icon: <Brain className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate("/memory?tab=memory"),
        },
        {
          id: "act-int",
          section: "Go to",
          title: "Integrations",
          icon: <Plug className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate("/integrations"),
        },
        {
          id: "act-team",
          section: "Go to",
          title: "Team",
          icon: <Users className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate("/settings?tab=team"),
        },
        {
          id: "act-settings",
          section: "Go to",
          title: "Settings",
          icon: <Settings className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate("/settings?tab=ai-auth"),
        },
        {
          id: "act-theme",
          section: "Preferences",
          title: theme === "dark" ? "Light mode" : "Dark mode",
          icon:
            theme === "dark" ? (
              <Sun className="h-4 w-4 text-[var(--ink-muted)]" />
            ) : (
              <Moon className="h-4 w-4 text-[var(--ink-muted)]" />
            ),
          onSelect: () => {
            toggleTheme();
            onClose();
          },
        }
      );
      return list;
    }

    if (effectiveScope === "all") {
      list.push(...buildSwitchEventItems(cleanQuery));
    }

    if (results) {
      for (const doc of results.kb || []) {
        list.push({
          id: `kb-${doc.id}`,
          section: "Knowledge",
          title: doc.title,
          subtitle: doc.category,
          icon: <FileText className="h-4 w-4 text-[var(--ink-muted)]" />,
          onSelect: () => navigate(`/kb/${doc.id}`),
        });
      }

      for (const skill of results.skills || []) {
        list.push({
          id: `skill-${skill.id}`,
          section: "Skills",
          title: skill.name,
          subtitle: skill.description || undefined,
          icon: <Zap className="h-4 w-4 text-[var(--ink-muted)]" />,
          meta: (
            <span className="font-mono text-[11.5px] text-[var(--ink-muted)]">
              /{skill.slug}
            </span>
          ),
          onSelect: () =>
            navigate(`/chat?skill=${encodeURIComponent(skill.id)}`),
        });
      }

      for (const chat of results.chats || []) {
        list.push({
          id: `chat-${chat.id}`,
          section: "Chats",
          title: chat.title,
          icon: <MessageSquare className="h-4 w-4 text-[var(--ink-muted)]" />,
          meta: (
            <span className="text-[12px] tabular-nums text-[var(--ink-muted)]">
              {chat.share_mode !== "private"
                ? "Shared"
                : formatRelativeTime(chat.updated_at)}
            </span>
          ),
          onSelect: () => navigate(`/chat/${chat.id}`),
        });
      }

      for (const ref of results.references || []) {
        list.push({
          id: `ref-${ref.id}`,
          section: "References",
          title: ref.title,
          subtitle: ref.url || undefined,
          icon: <Link2 className="h-4 w-4 text-[var(--ink-muted)]" />,
          meta: (
            <span className="text-[12px] text-[var(--ink-muted)]">
              {ref.ref_type}
            </span>
          ),
          onSelect: () => navigate("/memory?tab=references"),
        });
      }

      for (const mem of results.memories || []) {
        list.push({
          id: `mem-${mem.id}`,
          section: "Memory",
          title: mem.content.slice(0, 96),
          icon: <Brain className="h-4 w-4 text-[var(--ink-muted)]" />,
          meta: (
            <span className="text-[12px] text-[var(--ink-muted)]">
              {mem.scope === "global" ? "Workspace" : "Personal"}
            </span>
          ),
          onSelect: () => navigate("/memory?tab=memory"),
        });
      }
    }

    return list;
  }, [
    cleanQuery,
    effectiveScope,
    results,
    navigate,
    theme,
    toggleTheme,
    onClose,
    activeSpaces,
    activeSpaceId,
    setActiveSpaceId,
  ]);

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "Escape") {
      e.preventDefault();
      onClose();
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActiveIndex((prev) =>
        items.length === 0 ? 0 : (prev + 1) % items.length
      );
      return;
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      setActiveIndex((prev) =>
        items.length === 0 ? 0 : (prev - 1 + items.length) % items.length
      );
      return;
    }
    if (e.key === "Enter" && items[activeIndex]) {
      e.preventDefault();
      items[activeIndex].onSelect();
    }
  };

  if (!open) return null;

  const grouped: Array<{
    section: string;
    entries: Array<{ item: PaletteItem; flatIndex: number }>;
  }> = [];
  items.forEach((item, flatIndex) => {
    const existing = grouped.find((g) => g.section === item.section);
    if (existing) {
      existing.entries.push({ item, flatIndex });
    } else {
      grouped.push({ section: item.section, entries: [{ item, flatIndex }] });
    }
  });

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center px-4 pt-[12vh]"
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
    >
      <div className="fixed inset-0 bg-black/35" onClick={onClose} />
      <div
        onKeyDown={handleKeyDown}
        className="relative z-10 flex w-full max-w-[560px] flex-col overflow-hidden rounded-[12px] bg-[var(--bg-surface)] shadow-[var(--shadow-modal)]"
      >
        {/* Search Input */}
        <div className="flex items-center gap-2.5 border-b border-[var(--border-hairline)] px-4 py-3">
          {searching ? (
            <Loader2 className="h-4 w-4 shrink-0 animate-spin text-[var(--ink-muted)]" />
          ) : (
            <Search className="h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
          )}
          <input
            ref={inputRef}
            value={rawQuery}
            onChange={(e) => setRawQuery(e.target.value)}
            placeholder="Search or jump to..."
            className="w-full bg-transparent text-[14px] text-[var(--ink-primary)] placeholder:text-[var(--ink-muted)] focus:outline-none focus:shadow-none"
          />
          <span className="font-mono text-[11px] text-[var(--ink-muted)]">
            ESC
          </span>
        </div>

        {/* Scope filter bar — disclosed only when searching */}
        {rawQuery.trim().length > 0 && (
          <div className="flex items-center gap-3 border-b border-[var(--border-hairline)] px-4 overflow-x-auto">
            {SCOPE_TABS.map((tab) => {
              const active = effectiveScope === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => {
                    setScope(tab.id);
                    inputRef.current?.focus();
                  }}
                  className={cn(
                    "relative py-2 text-[12px] font-medium transition-colors cursor-pointer whitespace-nowrap",
                    active
                      ? "text-[var(--ink-primary)]"
                      : "text-[var(--ink-muted)] hover:text-[var(--ink-secondary)]"
                  )}
                >
                  {tab.label}
                  {active && (
                    <span className="absolute inset-x-0 bottom-0 h-[1.5px] bg-[var(--ink-primary)]" />
                  )}
                </button>
              );
            })}
          </div>
        )}

        {/* Results */}
        <div className="max-h-[54vh] overflow-y-auto p-1.5">
          {items.length === 0 ? (
            <div className="px-4 py-10 text-center">
              <p className="text-[13px] text-[var(--ink-secondary)]">
                {searching ? "Searching..." : `No results for "${cleanQuery}"`}
              </p>
            </div>
          ) : (
            grouped.map((group) => (
              <div key={group.section} className="mb-1.5 last:mb-0">
                <div className="px-2.5 py-1.5 text-[12px] font-medium text-[var(--ink-muted)]">
                  {group.section}
                </div>
                <div className="flex flex-col gap-0.5">
                  {group.entries.map(({ item, flatIndex }) => {
                    const isSelected = flatIndex === activeIndex;
                    return (
                      <button
                        key={item.id}
                        type="button"
                        onMouseEnter={() => setActiveIndex(flatIndex)}
                        onClick={item.onSelect}
                        className={cn(
                          "flex w-full items-center gap-2.5 rounded-[7px] px-2.5 py-2 text-left transition-colors cursor-pointer",
                          isSelected
                            ? "bg-[var(--bg-hover)] text-[var(--ink-primary)]"
                            : "text-[var(--ink-secondary)] hover:bg-[var(--bg-hover)]/70"
                        )}
                      >
                        <span className="shrink-0">{item.icon}</span>
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-[13px] font-medium text-[var(--ink-primary)]">
                            {item.title}
                          </div>
                          {item.subtitle && (
                            <div className="truncate text-[12px] text-[var(--ink-muted)]">
                              {item.subtitle}
                            </div>
                          )}
                        </div>
                        {item.meta}
                        {item.shortcut && (
                          <span className="font-mono text-[11px] text-[var(--ink-muted)]">
                            {item.shortcut}
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
