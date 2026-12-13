import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { CommunityRole } from "./types";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function getInitials(name: string | null | undefined): string {
  if (!name) return "?";
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function formatRelativeTime(isoDate: string | null | undefined): string {
  if (!isoDate) return "";
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return "";
  const diffMs = Date.now() - date.getTime();
  const diffSec = Math.floor(diffMs / 1000);
  if (diffSec < 45) return "just now";
  const diffMin = Math.floor(diffSec / 60);
  if (diffMin < 60) return `${diffMin}m ago`;
  const diffHr = Math.floor(diffMin / 60);
  if (diffHr < 24) return `${diffHr}h ago`;
  const diffDay = Math.floor(diffHr / 24);
  if (diffDay < 7) return `${diffDay}d ago`;
  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}

export function formatTimeShort(isoDate: string | null | undefined): string {
  if (!isoDate) return "";
  const date = new Date(isoDate);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
}

export interface RoleMeta {
  id: CommunityRole;
  label: string;
  shortLabel: string;
  color: string;
  badgeVariant: "neutral" | "blue" | "indigo" | "red" | "amber" | "green";
}

export const COMMUNITY_ROLES: RoleMeta[] = [
  {
    id: "community_lead",
    label: "Community Lead",
    shortLabel: "Lead",
    color: "var(--ink-secondary)",
    badgeVariant: "neutral",
  },
  {
    id: "technical",
    label: "Technical",
    shortLabel: "Technical",
    color: "var(--ink-secondary)",
    badgeVariant: "neutral",
  },
  {
    id: "design",
    label: "Design & Editing",
    shortLabel: "Design",
    color: "var(--ink-secondary)",
    badgeVariant: "neutral",
  },
  {
    id: "media",
    label: "Media Squad",
    shortLabel: "Media",
    color: "var(--ink-secondary)",
    badgeVariant: "neutral",
  },
  {
    id: "partnerships",
    label: "Partnership",
    shortLabel: "Partnership",
    color: "var(--ink-secondary)",
    badgeVariant: "neutral",
  },
  {
    id: "logistics",
    label: "Logistics",
    shortLabel: "Logistics",
    color: "var(--ink-secondary)",
    badgeVariant: "neutral",
  },
  {
    id: "volunteer",
    label: "Volunteer",
    shortLabel: "Volunteer",
    color: "var(--ink-muted)",
    badgeVariant: "neutral",
  },
];

export function getRoleMeta(role: string | null | undefined): RoleMeta {
  return (
    COMMUNITY_ROLES.find((r) => r.id === role) ||
    COMMUNITY_ROLES[COMMUNITY_ROLES.length - 1]
  );
}

export function slugify(text: string): string {
  return text
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120);
}
