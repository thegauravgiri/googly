"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { api } from "./api";
import { useAuth } from "./auth";
import type { EventSpaceOut } from "./types";

const ACTIVE_SPACE_STORAGE_KEY = "googly_active_space";

function readStoredSpaceId(): string | "chapter" | null {
  if (typeof window === "undefined") return null;
  try {
    const val = window.localStorage.getItem(ACTIVE_SPACE_STORAGE_KEY);
    return val && val.trim() ? val.trim() : null;
  } catch {
    return null;
  }
}

function writeStoredSpaceId(id: string | "chapter"): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(ACTIVE_SPACE_STORAGE_KEY, id);
  } catch {
    // Ignore storage errors
  }
}

function pickDefaultSpaceId(spaces: EventSpaceOut[]): string | "chapter" {
  const active = spaces.filter((s) => s.status !== "archived");
  const def = active.find((s) => s.is_default);
  if (def) return def.id;
  if (active.length > 0) return active[0].id;
  return "chapter";
}

export interface SpaceContextValue {
  spaces: EventSpaceOut[];
  activeSpaces: EventSpaceOut[];
  archivedSpaces: EventSpaceOut[];
  activeSpace: EventSpaceOut | null;
  activeSpaceId: string | "chapter";
  loading: boolean;
  setActiveSpaceId: (id: string | "chapter") => void;
  refreshSpaces: () => Promise<EventSpaceOut[]>;
  modalOpen: boolean;
  modalMode: "create" | "edit";
  editingSpace: EventSpaceOut | null;
  openManageModal: (space?: EventSpaceOut | null) => void;
  openCreateModal: () => void;
  closeModal: () => void;
}

const SpaceContext = createContext<SpaceContextValue | null>(null);

export function SpaceProvider({ children }: { children: React.ReactNode }) {
  const { isAuthenticated } = useAuth();

  const [spaces, setSpaces] = useState<EventSpaceOut[]>([]);
  const [activeSpaceId, setActiveSpaceIdState] = useState<string | "chapter">(
    () => readStoredSpaceId() || "chapter"
  );
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [modalMode, setModalMode] = useState<"create" | "edit">("create");
  const [editingSpace, setEditingSpace] = useState<EventSpaceOut | null>(null);

  const setActiveSpaceId = useCallback((id: string | "chapter") => {
    setActiveSpaceIdState(id);
    writeStoredSpaceId(id);
  }, []);

  const refreshSpaces = useCallback(async (): Promise<EventSpaceOut[]> => {
    if (!isAuthenticated) {
      setSpaces([]);
      setLoading(false);
      return [];
    }
    try {
      const res = await api.spaces.list(true);
      const list = res.items || [];
      setSpaces(list);

      setActiveSpaceIdState((current) => {
        const stored = readStoredSpaceId();
        const candidate = stored || current;
        if (candidate === "chapter") {
          // If the user explicitly stored "chapter", keep it; otherwise pick default on first load
          if (stored === "chapter") return "chapter";
          const fallback = pickDefaultSpaceId(list);
          writeStoredSpaceId(fallback);
          return fallback;
        }
        const match = list.find(
          (s) => s.id === candidate || s.slug === candidate
        );
        if (match) {
          if (match.id !== candidate) {
            writeStoredSpaceId(match.id);
          }
          return match.id;
        }
        const fallback = pickDefaultSpaceId(list);
        writeStoredSpaceId(fallback);
        return fallback;
      });

      return list;
    } catch {
      return [];
    } finally {
      setLoading(false);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    if (isAuthenticated) {
      void refreshSpaces();
    } else {
      setSpaces([]);
      setLoading(false);
    }
  }, [isAuthenticated, refreshSpaces]);

  const activeSpaces = useMemo(
    () => spaces.filter((s) => s.status !== "archived"),
    [spaces]
  );

  const archivedSpaces = useMemo(
    () => spaces.filter((s) => s.status === "archived"),
    [spaces]
  );

  const activeSpace = useMemo(() => {
    if (activeSpaceId === "chapter") return null;
    return (
      spaces.find((s) => s.id === activeSpaceId || s.slug === activeSpaceId) ??
      null
    );
  }, [spaces, activeSpaceId]);

  const openManageModal = useCallback(
    (space?: EventSpaceOut | null) => {
      const target = space ?? activeSpace;
      if (!target) return;
      setEditingSpace(target);
      setModalMode("edit");
      setModalOpen(true);
    },
    [activeSpace]
  );

  const openCreateModal = useCallback(() => {
    setEditingSpace(null);
    setModalMode("create");
    setModalOpen(true);
  }, []);

  const closeModal = useCallback(() => {
    setModalOpen(false);
  }, []);

  const value = useMemo<SpaceContextValue>(
    () => ({
      spaces,
      activeSpaces,
      archivedSpaces,
      activeSpace,
      activeSpaceId,
      loading,
      setActiveSpaceId,
      refreshSpaces,
      modalOpen,
      modalMode,
      editingSpace,
      openManageModal,
      openCreateModal,
      closeModal,
    }),
    [
      spaces,
      activeSpaces,
      archivedSpaces,
      activeSpace,
      activeSpaceId,
      loading,
      setActiveSpaceId,
      refreshSpaces,
      modalOpen,
      modalMode,
      editingSpace,
      openManageModal,
      openCreateModal,
      closeModal,
    ]
  );

  return (
    <SpaceContext.Provider value={value}>{children}</SpaceContext.Provider>
  );
}

export function useSpace(): SpaceContextValue {
  const ctx = useContext(SpaceContext);
  if (!ctx) {
    throw new Error("useSpace must be used within a SpaceProvider");
  }
  return ctx;
}
