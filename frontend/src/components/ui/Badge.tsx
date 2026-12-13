"use client";

import React from "react";
import { cn, getRoleMeta } from "@/lib/utils";
import type { CommunityRole, EvidenceTag } from "@/lib/types";

export type StatusTone = "success" | "info" | "warning" | "danger" | "neutral";

const statusDotColors: Record<StatusTone, string> = {
  success: "bg-[var(--status-success)]",
  info: "bg-[var(--status-info)]",
  warning: "bg-[var(--status-warning)]",
  danger: "bg-[var(--status-danger)]",
  neutral: "bg-[var(--ink-muted)]",
};

/**
 * Quiet metadata indicator: 6px semantic dot + 12px secondary text.
 * Zero border, zero background fill.
 */
export function StatusDot({
  tone = "neutral",
  label,
  className,
}: {
  tone?: StatusTone;
  label?: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 text-[12px] text-[var(--ink-secondary)] whitespace-nowrap",
        className
      )}
    >
      <span
        className={cn("h-1.5 w-1.5 rounded-full shrink-0", statusDotColors[tone])}
      />
      {label !== undefined && <span>{label}</span>}
    </span>
  );
}

export type BadgeVariant =
  | "neutral"
  | "blue"
  | "green"
  | "amber"
  | "red"
  | "indigo"
  | "outline";

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  dot?: boolean;
  dotColor?: string;
  size?: "sm" | "md";
}

const variantToDot: Record<BadgeVariant, string> = {
  neutral: "var(--ink-muted)",
  outline: "var(--ink-muted)",
  blue: "var(--status-info)",
  green: "var(--status-success)",
  amber: "var(--status-warning)",
  red: "var(--status-danger)",
  indigo: "var(--status-info)",
};

/**
 * Monochrome quiet chip. Colored variants use a subtle semantic dot instead of pastel fills.
 */
export function Badge({
  className,
  variant = "neutral",
  dot = false,
  dotColor,
  size = "sm",
  children,
  ...props
}: BadgeProps) {
  const showDot =
    dot ||
    variant === "green" ||
    variant === "blue" ||
    variant === "amber" ||
    variant === "red";
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 font-medium whitespace-nowrap rounded-[5px]",
        variant === "outline"
          ? "border border-[var(--border-hairline)] bg-transparent text-[var(--ink-secondary)]"
          : "bg-[var(--bg-hover)] text-[var(--ink-secondary)]",
        variant === "red" && "text-[var(--status-danger)]",
        size === "sm"
          ? "px-1.5 py-0.5 text-[11.5px] leading-4"
          : "px-2 py-0.5 text-[12px] leading-5",
        className
      )}
      {...props}
    >
      {showDot && (
        <span
          className="h-1.5 w-1.5 rounded-full shrink-0"
          style={{ backgroundColor: dotColor || variantToDot[variant] }}
        />
      )}
      {children}
    </span>
  );
}

/**
 * Quiet Evidence Indicator: 6px dot + 12px secondary text, no pill fill or border.
 */
export function EvidenceBadge({
  tag,
  className,
}: {
  tag: EvidenceTag | string;
  className?: string;
}) {
  if (tag === "published") {
    return <StatusDot tone="success" label="Published" className={className} />;
  }
  if (tag === "organizer_provided") {
    return (
      <StatusDot tone="info" label="Organizer-provided" className={className} />
    );
  }
  return <StatusDot tone="warning" label="Draft" className={className} />;
}

/**
 * Quiet monochrome role label (plain 12px text, zero rainbow fill).
 */
export function RoleBadge({
  role,
  compact = false,
  className,
}: {
  role: CommunityRole | string;
  compact?: boolean;
  className?: string;
}) {
  const meta = getRoleMeta(role);
  return (
    <span
      className={cn(
        "inline-flex items-center text-[12px] text-[var(--ink-secondary)] whitespace-nowrap",
        className
      )}
    >
      {compact ? meta.shortLabel : meta.label}
    </span>
  );
}
