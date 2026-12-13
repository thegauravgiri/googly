"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
} from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";

export type ToastType = "success" | "error" | "info" | "warning";

export interface ToastItem {
  id: string;
  type: ToastType;
  title: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
}

interface ToastContextValue {
  toast: (item: Omit<ToastItem, "id">) => void;
  success: (title: string, description?: string) => void;
  error: (title: string, description?: string) => void;
  info: (title: string, description?: string) => void;
  warning: (title: string, description?: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const toast = useCallback(
    (item: Omit<ToastItem, "id">) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setItems((prev) => [...prev.slice(-4), { ...item, id }]);
      window.setTimeout(() => dismiss(id), 4200);
    },
    [dismiss]
  );

  const value = useMemo<ToastContextValue>(
    () => ({
      toast,
      success: (title, description) =>
        toast({ type: "success", title, description }),
      error: (title, description) =>
        toast({ type: "error", title, description }),
      info: (title, description) => toast({ type: "info", title, description }),
      warning: (title, description) =>
        toast({ type: "warning", title, description }),
    }),
    [toast]
  );

  const iconMap: Record<ToastType, React.ReactNode> = {
    success: (
      <CheckCircle2 className="h-4 w-4 text-[var(--status-success)] shrink-0" />
    ),
    error: (
      <AlertCircle className="h-4 w-4 text-[var(--status-danger)] shrink-0" />
    ),
    warning: (
      <AlertTriangle className="h-4 w-4 text-[var(--status-warning)] shrink-0" />
    ),
    info: <Info className="h-4 w-4 text-[var(--status-info)] shrink-0" />,
  };

  return (
    <ToastContext.Provider value={value}>
      {children}
      <div
        aria-live="polite"
        className="pointer-events-none fixed bottom-4 right-4 z-[60] flex w-full max-w-[340px] flex-col gap-2"
      >
        {items.map((item) => (
          <div
            key={item.id}
            className={cn(
              "pointer-events-auto flex items-start gap-2.5 rounded-[10px] bg-[var(--bg-surface)] px-3.5 py-3 shadow-[var(--shadow-popover)]"
            )}
          >
            <span className="mt-0.5">{iconMap[item.type]}</span>
            <div className="min-w-0 flex-1">
              <p className="text-[13px] font-medium text-[var(--ink-primary)]">
                {item.title}
              </p>
              {item.description && (
                <p className="mt-0.5 text-[12px] leading-snug text-[var(--ink-secondary)]">
                  {item.description}
                </p>
              )}
              {item.actionLabel && item.onAction && (
                <button
                  type="button"
                  onClick={() => {
                    item.onAction?.();
                    dismiss(item.id);
                  }}
                  className="mt-1.5 text-[12px] font-medium text-[var(--accent)] hover:underline cursor-pointer"
                >
                  {item.actionLabel}
                </button>
              )}
            </div>
            <button
              type="button"
              onClick={() => dismiss(item.id)}
              aria-label="Dismiss notification"
              className="text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return ctx;
}
