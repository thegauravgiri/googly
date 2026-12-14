"use client";

import React, { useState } from "react";
import {
  AlertCircle,
  Check,
  ChevronDown,
  ChevronRight,
  Loader2,
  Plug,
  Wrench,
} from "lucide-react";
import type { ToolCallOut } from "@/lib/types";
import { cn } from "@/lib/utils";

function formatToolLabel(name: string): string {
  switch (name) {
    case "search_knowledge_base":
      return "Searched Knowledge Base";
    case "get_kb_document":
      return "Read Knowledge Base doc";
    case "search_memories":
      return "Checked memory";
    case "save_user_memory":
    case "save_global_memory":
      return "Saved memory";
    case "update_memory":
      return "Updated memory";
    case "delete_memory":
      return "Forgot memory";
    default:
      return name;
  }
}

function formatJsonPreview(val: unknown): string {
  if (val === undefined || val === null) return "";
  if (typeof val === "string") {
    return val.length > 600 ? `${val.slice(0, 600)}…` : val;
  }
  try {
    const str = JSON.stringify(val, null, 2);
    return str.length > 800 ? `${str.slice(0, 800)}\n…` : str;
  } catch {
    return String(val);
  }
}

export function ToolCallAccordion({
  toolCalls,
  defaultExpanded = false,
}: {
  toolCalls: ToolCallOut[];
  defaultExpanded?: boolean;
}) {
  const [expanded, setExpanded] = useState(defaultExpanded);
  const [openToolIds, setOpenToolIds] = useState<Record<string, boolean>>({});

  if (!toolCalls || toolCalls.length === 0) return null;

  const isRunning = toolCalls.some((t) => t.status === "running");
  const hasError = toolCalls.some((t) => t.status === "error");
  const totalMs = toolCalls.reduce((sum, t) => sum + (t.duration_ms || 0), 0);

  const toggleItem = (id: string) => {
    setOpenToolIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="mb-2.5">
      {/* Compact Collapsible Status Line */}
      <button
        type="button"
        onClick={() => setExpanded((prev) => !prev)}
        className="inline-flex items-center gap-1.5 rounded-[6px] py-1 pr-2 text-[12.5px] text-[var(--ink-secondary)] transition-colors hover:text-[var(--ink-primary)] cursor-pointer"
      >
        {isRunning ? (
          <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-[var(--ink-muted)]" />
        ) : hasError ? (
          <AlertCircle className="h-3.5 w-3.5 shrink-0 text-[var(--status-danger)]" />
        ) : (
          <Check className="h-3.5 w-3.5 shrink-0 text-[var(--status-success)]" />
        )}
        <span className="font-medium">
          {isRunning
            ? `Running ${toolCalls.find((t) => t.status === "running")?.name || "tool"}...`
            : `Used ${toolCalls.length} ${toolCalls.length === 1 ? "tool" : "tools"}`}
        </span>
        {!isRunning && totalMs > 0 && (
          <span className="font-mono text-[11.5px] tabular-nums text-[var(--ink-muted)]">
            {totalMs >= 1000 ? `${(totalMs / 1000).toFixed(1)}s` : `${totalMs}ms`}
          </span>
        )}
        {expanded ? (
          <ChevronDown className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
        ) : (
          <ChevronRight className="h-3.5 w-3.5 text-[var(--ink-muted)]" />
        )}
      </button>

      {/* Indented Hairline Trace */}
      {expanded && (
        <div className="mt-1 ml-1.5 border-l border-[var(--border-hairline)] pl-3.5 space-y-1.5">
          {toolCalls.map((tc, idx) => {
            const key = tc.id || `${tc.name}-${idx}`;
            const isMcp = tc.source?.startsWith("mcp:");
            const mcpServerName = isMcp ? tc.source.slice(4) : null;
            const detailOpen = Boolean(openToolIds[key]);

            return (
              <div key={key} className="py-0.5">
                <button
                  type="button"
                  onClick={() => toggleItem(key)}
                  className="flex w-full items-center justify-between gap-2 text-left text-[12px] cursor-pointer group"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    {isMcp ? (
                      <Plug className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                    ) : (
                      <Wrench className="h-3 w-3 shrink-0 text-[var(--ink-muted)]" />
                    )}
                    <span className="font-mono text-[12px] text-[var(--ink-primary)] truncate">
                      {formatToolLabel(tc.name)}
                    </span>
                    {mcpServerName && (
                      <span className="text-[11.5px] text-[var(--ink-muted)] truncate">
                        {mcpServerName}
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {tc.duration_ms !== undefined && (
                      <span className="font-mono text-[11px] tabular-nums text-[var(--ink-muted)]">
                        {tc.duration_ms}ms
                      </span>
                    )}
                    <span
                      className={cn(
                        "h-1.5 w-1.5 rounded-full",
                        tc.status === "running" &&
                          "bg-[var(--ink-muted)] animate-pulse",
                        tc.status === "ok" && "bg-[var(--status-success)]",
                        tc.status === "error" && "bg-[var(--status-danger)]"
                      )}
                    />
                    {detailOpen ? (
                      <ChevronDown className="h-3 w-3 text-[var(--ink-muted)]" />
                    ) : (
                      <ChevronRight className="h-3 w-3 text-[var(--ink-muted)]" />
                    )}
                  </div>
                </button>

                {detailOpen && (
                  <div className="mt-2 grid gap-3 sm:grid-cols-2 rounded-[7px] bg-[var(--bg-hover)] p-2.5">
                    <div className="min-w-0">
                      <div className="mb-1 text-[11.5px] font-medium text-[var(--ink-muted)]">
                        Input
                      </div>
                      <pre className="max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-[11.5px] leading-relaxed text-[var(--ink-secondary)]">
                        {formatJsonPreview(tc.args) || "{}"}
                      </pre>
                    </div>
                    <div className="min-w-0">
                      <div className="mb-1 text-[11.5px] font-medium text-[var(--ink-muted)]">
                        Output
                      </div>
                      <pre className="max-h-40 overflow-auto whitespace-pre-wrap break-words font-mono text-[11.5px] leading-relaxed text-[var(--ink-secondary)]">
                        {tc.status === "running"
                          ? "Running..."
                          : formatJsonPreview(tc.result) || "(empty)"}
                      </pre>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
