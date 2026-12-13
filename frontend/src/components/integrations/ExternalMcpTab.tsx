"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  ChevronDown,
  ChevronRight,
  Play,
  Plug,
  Plus,
  Power,
  Server,
  Terminal,
  Trash2,
} from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { McpServerOut, McpTransport } from "@/lib/types";
import { cn, formatRelativeTime } from "@/lib/utils";
import {
  Button,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  StatusDot,
  Textarea,
  useToast,
} from "@/components/ui";

export function ExternalMcpTab() {
  const { user } = useAuth();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [servers, setServers] = useState<McpServerOut[]>([]);
  const [loading, setLoading] = useState(true);
  const [testingId, setTestingId] = useState<string | null>(null);
  const [togglingId, setTogglingId] = useState<string | null>(null);
  const [latencies, setLatencies] = useState<Record<string, number>>({});
  const [expandedTools, setExpandedTools] = useState<Record<string, boolean>>(
    {}
  );

  // Add Server Modal
  const [addOpen, setAddOpen] = useState(false);
  const [name, setName] = useState("");
  const [transport, setTransport] = useState<McpTransport>("streamable_http");
  const [endpointUrl, setEndpointUrl] = useState("");
  const [stdioCommand, setStdioCommand] = useState("npx");
  const [stdioArgs, setStdioArgs] = useState("");
  const [bearerToken, setBearerToken] = useState("");
  const [customHeadersJson, setCustomHeadersJson] = useState("");
  const [creating, setCreating] = useState(false);

  const loadServers = useCallback(async () => {
    try {
      const res = await api.mcp.listServers();
      setServers(res.items || []);
    } catch (err) {
      toast.error(
        "Failed to load servers",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadServers();
  }, [loadServers]);

  const handleCreateServer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) return;
    setCreating(true);
    try {
      let headers: Record<string, string> | null = null;
      if (customHeadersJson.trim()) {
        try {
          headers = JSON.parse(customHeadersJson.trim()) as Record<
            string,
            string
          >;
        } catch {
          toast.error("Invalid headers JSON");
          setCreating(false);
          return;
        }
      }
      if (bearerToken.trim()) {
        headers = {
          ...(headers || {}),
          Authorization: bearerToken.trim().startsWith("Bearer ")
            ? bearerToken.trim()
            : `Bearer ${bearerToken.trim()}`,
        };
      }

      const payload =
        transport === "stdio"
          ? {
              name: name.trim(),
              transport,
              endpoint_url: null,
              command: {
                command: stdioCommand.trim(),
                args: stdioArgs
                  .split(/\s+/)
                  .map((s) => s.trim())
                  .filter(Boolean),
              },
              headers,
              enabled: true,
            }
          : {
              name: name.trim(),
              transport,
              endpoint_url: endpointUrl.trim(),
              command: null,
              headers,
              enabled: true,
            };

      const created = await api.mcp.createServer(payload);
      setServers((prev) => [created, ...prev]);
      setAddOpen(false);
      setName("");
      setEndpointUrl("");
      setStdioArgs("");
      setBearerToken("");
      setCustomHeadersJson("");
      toast.success("Server added", created.name);
    } catch (err) {
      toast.error(
        "Failed to add server",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setCreating(false);
    }
  };

  const handleTest = async (server: McpServerOut) => {
    setTestingId(server.id);
    try {
      const res = await api.mcp.testServer(server.id);
      setLatencies((prev) => ({ ...prev, [server.id]: res.latency_ms }));
      await loadServers();
      if (res.ok) {
        setExpandedTools((prev) => ({ ...prev, [server.id]: true }));
        toast.success(
          `Connected to ${server.name}`,
          `${res.tools.length} tools (${res.latency_ms}ms)`
        );
      } else {
        toast.error(
          `Connection failed: ${server.name}`,
          res.error || res.status
        );
      }
    } catch (err) {
      toast.error(
        "Handshake failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setTestingId(null);
    }
  };

  const handleToggleEnabled = async (server: McpServerOut) => {
    setTogglingId(server.id);
    try {
      const updated = await api.mcp.updateServer(server.id, {
        enabled: !server.enabled,
      });
      setServers((prev) =>
        prev.map((s) => (s.id === updated.id ? updated : s))
      );
      toast.info(updated.enabled ? "Enabled" : "Disabled");
    } catch (err) {
      toast.error(
        "Update failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setTogglingId(null);
    }
  };

  const handleDelete = async (server: McpServerOut) => {
    if (!window.confirm(`Remove "${server.name}"?`)) return;
    try {
      await api.mcp.deleteServer(server.id);
      setServers((prev) => prev.filter((s) => s.id !== server.id));
      toast.success("Server removed");
    } catch (err) {
      toast.error(
        "Delete failed",
        err instanceof ApiError ? err.detail : undefined
      );
    }
  };

  const applyPreset = (preset: "notion" | "github" | "chitrakala") => {
    if (preset === "notion") {
      setName("Notion");
      setTransport("streamable_http");
      setEndpointUrl("https://mcp.notion.com/mcp");
    } else if (preset === "github") {
      setName("GitHub");
      setTransport("streamable_http");
      setEndpointUrl("https://api.githubcopilot.com/mcp/");
    } else {
      setName("Chitrakala");
      setTransport("streamable_http");
      setEndpointUrl("https://mcp.chitrakala.example/mcp");
    }
  };

  return (
    <div className="space-y-5">
      {/* Compact Header Row */}
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-[14px] font-semibold text-[var(--ink-primary)] tabular-nums">
          Servers ({servers.length})
        </h2>

        {isAdmin ? (
          <Button variant="primary" size="sm" onClick={() => setAddOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            Add server
          </Button>
        ) : (
          <span className="text-[12px] text-[var(--ink-muted)]">
            Admin only
          </span>
        )}
      </div>

      {/* Flat Hairline Server List */}
      {loading ? (
        <div className="space-y-3">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-16 w-full" />
        </div>
      ) : servers.length === 0 ? (
        <EmptyState
          icon={<Plug className="h-5 w-5" />}
          title="No external MCP servers yet"
          action={
            isAdmin ? (
              <Button
                variant="primary"
                size="sm"
                onClick={() => setAddOpen(true)}
              >
                <Plus className="h-3.5 w-3.5" />
                Add server
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
          {servers.map((srv) => {
            const isConnected = srv.last_status === "connected";
            const hasError = Boolean(
              srv.last_status && srv.last_status.startsWith("error")
            );
            const isExpanded = Boolean(expandedTools[srv.id]);
            const latency = latencies[srv.id];
            const toolCount = (srv.tools || []).length;

            return (
              <div
                key={srv.id}
                className={cn("py-4", !srv.enabled && "opacity-60")}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex items-start gap-3 min-w-0 flex-1">
                    {srv.transport === "stdio" ? (
                      <Terminal className="mt-0.5 h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                    ) : (
                      <Server className="mt-0.5 h-4 w-4 shrink-0 text-[var(--ink-muted)]" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-3">
                        <span className="text-[14px] font-medium text-[var(--ink-primary)]">
                          {srv.name}
                        </span>
                        <StatusDot
                          tone={
                            isConnected
                              ? "success"
                              : hasError
                                ? "danger"
                                : "neutral"
                          }
                          label={
                            isConnected
                              ? latency !== undefined
                                ? `Connected · ${latency}ms`
                                : "Connected"
                              : srv.last_status || "Untested"
                          }
                        />
                        <span className="text-[12px] tabular-nums text-[var(--ink-muted)]">
                          {toolCount} {toolCount === 1 ? "tool" : "tools"}
                        </span>
                      </div>

                      <p className="mt-0.5 truncate font-mono text-[12px] text-[var(--ink-muted)]">
                        {srv.endpoint_url ||
                          (srv.command
                            ? `${srv.command.command} ${(srv.command.args || []).join(" ")}`
                            : "No endpoint")}
                        {srv.last_checked_at
                          ? ` · Checked ${formatRelativeTime(srv.last_checked_at)}`
                          : ""}
                      </p>
                    </div>
                  </div>

                  {isAdmin && (
                    <div className="flex items-center gap-1.5 shrink-0">
                      <Button
                        variant="outline"
                        size="xs"
                        loading={testingId === srv.id}
                        onClick={() => void handleTest(srv)}
                      >
                        <Play className="h-3 w-3" />
                        Test
                      </Button>
                      <Button
                        variant={srv.enabled ? "secondary" : "ghost"}
                        size="xs"
                        loading={togglingId === srv.id}
                        onClick={() => void handleToggleEnabled(srv)}
                      >
                        <Power className="h-3 w-3" />
                        {srv.enabled ? "Enabled" : "Disabled"}
                      </Button>
                      <button
                        type="button"
                        onClick={() => void handleDelete(srv)}
                        title="Remove server"
                        className="flex h-7 w-7 items-center justify-center rounded-[6px] text-[var(--ink-muted)] hover:bg-[var(--danger-tint)] hover:text-[var(--status-danger)] cursor-pointer"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  )}
                </div>

                {/* Collapsible Discovered Tools */}
                {toolCount > 0 && (
                  <div className="mt-2.5 pl-7">
                    <button
                      type="button"
                      onClick={() =>
                        setExpandedTools((prev) => ({
                          ...prev,
                          [srv.id]: !prev[srv.id],
                        }))
                      }
                      className="inline-flex items-center gap-1 text-[12px] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
                    >
                      {isExpanded ? (
                        <ChevronDown className="h-3.5 w-3.5" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5" />
                      )}
                      <span>
                        {isExpanded ? "Hide tools" : `Show ${toolCount} tools`}
                      </span>
                    </button>

                    {isExpanded && (
                      <div className="mt-2 border-l border-[var(--border-hairline)] pl-3.5 divide-y divide-[var(--border-hairline)]">
                        {srv.tools.map((tool) => (
                          <div key={tool.name} className="py-1.5">
                            <div className="font-mono text-[12px] font-medium text-[var(--ink-primary)]">
                              {tool.name}
                            </div>
                            {tool.description && (
                              <p className="text-[12px] text-[var(--ink-secondary)]">
                                {tool.description}
                              </p>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Add Server Modal */}
      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Add MCP server"
        size="md"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setAddOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={creating}
              onClick={handleCreateServer}
            >
              Add
            </Button>
          </>
        }
      >
        <form onSubmit={handleCreateServer} className="space-y-4">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-[12px] text-[var(--ink-muted)]">
              Presets:
            </span>
            <button
              type="button"
              onClick={() => applyPreset("notion")}
              className="rounded-[6px] bg-[var(--bg-hover)] px-2 py-0.5 text-[12px] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              Notion
            </button>
            <button
              type="button"
              onClick={() => applyPreset("github")}
              className="rounded-[6px] bg-[var(--bg-hover)] px-2 py-0.5 text-[12px] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              GitHub
            </button>
            <button
              type="button"
              onClick={() => applyPreset("chitrakala")}
              className="rounded-[6px] bg-[var(--bg-hover)] px-2 py-0.5 text-[12px] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              Chitrakala
            </button>
          </div>

          <Input
            label="Name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Server name"
            required
          />

          <Select
            label="Transport"
            value={transport}
            onChange={(e) => setTransport(e.target.value as McpTransport)}
            options={[
              { value: "streamable_http", label: "Streamable HTTP" },
              { value: "sse", label: "SSE" },
              { value: "stdio", label: "Local stdio" },
            ]}
          />

          {transport === "stdio" ? (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
              <Select
                label="Command"
                value={stdioCommand}
                onChange={(e) => setStdioCommand(e.target.value)}
                options={[
                  { value: "npx", label: "npx" },
                  { value: "uvx", label: "uvx" },
                  { value: "node", label: "node" },
                  { value: "python3", label: "python3" },
                ]}
              />
              <div className="sm:col-span-2">
                <Input
                  label="Arguments"
                  value={stdioArgs}
                  onChange={(e) => setStdioArgs(e.target.value)}
                  placeholder="-y @modelcontextprotocol/server-filesystem /path"
                  className="font-mono"
                />
              </div>
            </div>
          ) : (
            <Input
              label="Endpoint URL"
              value={endpointUrl}
              onChange={(e) => setEndpointUrl(e.target.value)}
              placeholder="https://mcp.example.com/mcp"
              className="font-mono"
              required
            />
          )}

          <Input
            label="Bearer token (optional)"
            type="password"
            value={bearerToken}
            onChange={(e) => setBearerToken(e.target.value)}
            placeholder="Token"
          />

          <Textarea
            label="Headers JSON (optional)"
            value={customHeadersJson}
            onChange={(e) => setCustomHeadersJson(e.target.value)}
            placeholder='{"X-Workspace": "gdg-kathmandu"}'
            rows={2}
            className="font-mono text-[12px]"
          />
        </form>
      </Modal>
    </div>
  );
}
