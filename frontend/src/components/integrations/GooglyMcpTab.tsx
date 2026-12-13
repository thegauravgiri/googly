"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  KeyRound,
  Plus,
  Trash2,
} from "lucide-react";
import { API_BASE_URL, api, ApiError } from "@/lib/api";
import type {
  GooglyMcpInfoOut,
  McpTokenOut,
  McpToolDescriptor,
} from "@/lib/types";
import { cn, formatRelativeTime } from "@/lib/utils";
import {
  Button,
  Input,
  Modal,
  Skeleton,
  StatusDot,
  Tabs,
  useToast,
} from "@/components/ui";

const ALL_PAT_SCOPES: Array<{
  id: string;
  label: string;
  kind: "read" | "write";
}> = [
  { id: "kb:read", label: "kb:read", kind: "read" },
  { id: "kb:write", label: "kb:write", kind: "write" },
  { id: "skills:read", label: "skills:read", kind: "read" },
  { id: "skills:write", label: "skills:write", kind: "write" },
  { id: "memory:read", label: "memory:read", kind: "read" },
  { id: "memory:write", label: "memory:write", kind: "write" },
  { id: "references:read", label: "references:read", kind: "read" },
  { id: "references:write", label: "references:write", kind: "write" },
  { id: "chats:read", label: "chats:read", kind: "read" },
];

const FALLBACK_12_TOOLS: McpToolDescriptor[] = [
  {
    name: "search_knowledge_base",
    required_scope: "kb:read",
    description: "Search Knowledge Base documents.",
  },
  {
    name: "get_kb_document",
    required_scope: "kb:read",
    description: "Retrieve a document by ID or slug.",
  },
  {
    name: "upsert_kb_document",
    required_scope: "kb:write",
    description: "Create or update a Knowledge Base document.",
  },
  {
    name: "list_skills",
    required_scope: "skills:read",
    description: "List workspace skills.",
  },
  {
    name: "get_skill",
    required_scope: "skills:read",
    description: "Fetch instructions for a skill.",
  },
  {
    name: "upsert_skill",
    required_scope: "skills:write",
    description: "Create or update a skill.",
  },
  {
    name: "list_memories",
    required_scope: "memory:read",
    description: "List personal and workspace memories.",
  },
  {
    name: "save_memory",
    required_scope: "memory:write",
    description: "Save a personal or workspace memory.",
  },
  {
    name: "add_reference",
    required_scope: "references:write",
    description: "Add a reference URL or note.",
  },
  {
    name: "list_references",
    required_scope: "references:read",
    description: "List saved references.",
  },
  {
    name: "list_shared_chats",
    required_scope: "chats:read",
    description: "List accessible chats.",
  },
  {
    name: "get_chat_transcript",
    required_scope: "chats:read",
    description: "Retrieve a chat transcript and citations.",
  },
];

function summarizeScopes(scopes: string[] | undefined): string {
  const list = scopes || [];
  if (list.length >= ALL_PAT_SCOPES.length) return "Full access";
  const hasWrite = list.some((s) => s.includes("write"));
  if (!hasWrite && list.length > 0) return `Read-only (${list.length})`;
  return `${list.length} scopes`;
}

export function GooglyMcpTab() {
  const toast = useToast();

  const [serverInfo, setServerInfo] = useState<GooglyMcpInfoOut | null>(null);
  const [tokens, setTokens] = useState<McpTokenOut[]>([]);
  const [loading, setLoading] = useState(true);

  const [clientTab, setClientTab] = useState<
    "antigravity" | "claude" | "codex" | "cursor" | "other"
  >("antigravity");
  const [showJsonConfig, setShowJsonConfig] = useState(false);
  const [showToolsCatalog, setShowToolsCatalog] = useState(false);
  const [freshRawToken, setFreshRawToken] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const [patModalOpen, setPatModalOpen] = useState(false);
  const [patName, setPatName] = useState("");
  const [selectedScopes, setSelectedScopes] = useState<string[]>(
    ALL_PAT_SCOPES.map((s) => s.id)
  );
  const [creatingPat, setCreatingPat] = useState(false);

  const [expandedTool, setExpandedTool] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    try {
      const [infoRes, tokRes] = await Promise.allSettled([
        api.mcp.getServerInfo(),
        api.mcp.listTokens(),
      ]);
      if (infoRes.status === "fulfilled") setServerInfo(infoRes.value);
      if (tokRes.status === "fulfilled") setTokens(tokRes.value.items || []);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const mcpEndpoint = useMemo(() => {
    const ep = serverInfo?.endpoint || "/mcp";
    if (ep.startsWith("http")) return ep;
    return `${API_BASE_URL}${ep.startsWith("/") ? ep : `/${ep}`}`;
  }, [serverInfo]);

  const displayToken = freshRawToken || "googly_pat_YOUR_TOKEN";

  const clientSnippets = useMemo(() => {
    const antigravityCli = `agy mcp add --transport http \\\n  --header "Authorization: Bearer ${displayToken}" \\\n  googly ${mcpEndpoint}`;
    const antigravityJson = JSON.stringify(
      {
        mcpServers: {
          googly: {
            serverUrl: mcpEndpoint,
            headers: { Authorization: `Bearer ${displayToken}` },
            timeoutSeconds: 60,
          },
        },
      },
      null,
      2
    );

    const claudeCli = `claude mcp add --transport http googly ${mcpEndpoint} \\\n  --header "Authorization: Bearer ${displayToken}"`;
    const claudeJson = JSON.stringify(
      {
        mcpServers: {
          googly: {
            type: "http",
            url: mcpEndpoint,
            headers: { Authorization: `Bearer ${displayToken}` },
          },
        },
      },
      null,
      2
    );

    const codexToml = `[mcp_servers.googly]\nurl = "${mcpEndpoint}"\nhttp_headers = { Authorization = "Bearer ${displayToken}" }`;

    const cursorJson = JSON.stringify(
      {
        mcpServers: {
          googly: {
            url: mcpEndpoint,
            headers: { Authorization: `Bearer ${displayToken}` },
          },
        },
      },
      null,
      2
    );

    const genericJson = JSON.stringify(
      {
        mcpServers: {
          googly: {
            transport: "streamable-http",
            url: mcpEndpoint,
            headers: { Authorization: `Bearer ${displayToken}` },
          },
        },
      },
      null,
      2
    );

    return {
      antigravity: {
        cli: antigravityCli,
        config: antigravityJson,
        configLabel: "JSON config",
        filePath: "~/.gemini/config/mcp_config.json",
      },
      claude: {
        cli: claudeCli,
        config: claudeJson,
        configLabel: "JSON config",
        filePath: ".mcp.json",
      },
      codex: {
        cli: null,
        config: codexToml,
        configLabel: "TOML config",
        filePath: "~/.codex/config.toml",
      },
      cursor: {
        cli: null,
        config: cursorJson,
        configLabel: "JSON config",
        filePath: ".cursor/mcp.json",
      },
      other: {
        cli: null,
        config: genericJson,
        configLabel: "JSON config",
        filePath: "Any MCP client (Streamable HTTP)",
      },
    };
  }, [displayToken, mcpEndpoint]);

  const copyText = async (text: string, key: string, label: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      toast.success(`Copied ${label}`);
      window.setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      toast.error("Clipboard unavailable");
    }
  };

  const toggleScope = (scopeId: string) => {
    setSelectedScopes((prev) =>
      prev.includes(scopeId)
        ? prev.filter((s) => s !== scopeId)
        : [...prev, scopeId]
    );
  };

  const handleGenerateToken = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!patName.trim()) return;
    setCreatingPat(true);
    try {
      const res = await api.mcp.createToken({
        name: patName.trim(),
        scopes: selectedScopes,
      });
      setFreshRawToken(res.raw_token);
      setTokens((prev) => [res.token, ...prev]);
      setPatModalOpen(false);
      setPatName("");
      toast.success("Token created", "Copy it now — shown once.");
    } catch (err) {
      toast.error(
        "Failed to create token",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setCreatingPat(false);
    }
  };

  const handleRevokeToken = async (tok: McpTokenOut) => {
    if (!window.confirm(`Revoke "${tok.name}"?`)) return;
    try {
      await api.mcp.revokeToken(tok.id);
      await loadData();
      toast.success("Token revoked");
    } catch (err) {
      toast.error(
        "Revoke failed",
        err instanceof ApiError ? err.detail : undefined
      );
    }
  };

  const toolsCatalog =
    serverInfo?.tools && serverInfo.tools.length > 0
      ? serverInfo.tools
      : FALLBACK_12_TOOLS;

  const activeSnippet = clientSnippets[clientTab];

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  return (
    <div className="space-y-8">
      {/* Compact Endpoint Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-hairline)] pb-4">
        <div className="flex flex-wrap items-center gap-3 min-w-0">
          <StatusDot tone="success" label="Live" />
          <div className="inline-flex items-center gap-2 rounded-[7px] bg-[var(--bg-hover)] px-2.5 py-1">
            <span className="font-mono text-[12px] text-[var(--ink-primary)] truncate">
              {mcpEndpoint}
            </span>
            <button
              type="button"
              onClick={() =>
                void copyText(mcpEndpoint, "endpoint", "endpoint URL")
              }
              className="text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
              title="Copy endpoint"
            >
              {copiedKey === "endpoint" ? (
                <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
            </button>
          </div>
        </div>

        <Button
          variant="primary"
          size="sm"
          onClick={() => setPatModalOpen(true)}
        >
          <Plus className="h-3.5 w-3.5" />
          Generate token
        </Button>
      </div>

      {/* One-Time Raw Token Reveal */}
      {freshRawToken && (
        <div className="rounded-[8px] border border-[var(--border-strong)] bg-[var(--bg-sidebar)] p-4 space-y-2.5">
          <div className="flex items-center justify-between gap-2">
            <span className="text-[13px] font-medium text-[var(--ink-primary)]">
              Copy your new token now — it won&apos;t be shown again.
            </span>
            <button
              type="button"
              onClick={() => setFreshRawToken(null)}
              className="text-[12px] text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
            >
              Dismiss
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <code className="flex-1 break-all rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-3 py-2 font-mono text-[12px] text-[var(--ink-primary)]">
              {freshRawToken}
            </code>
            <Button
              variant="primary"
              size="sm"
              onClick={() => void copyText(freshRawToken, "raw-pat", "token")}
            >
              {copiedKey === "raw-pat" ? (
                <Check className="h-3.5 w-3.5" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
              Copy
            </Button>
          </div>
        </div>
      )}

      {/* Quick Connect (Single Command + Collapsible JSON) */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
            Connect any agent
          </h2>
          <Tabs
            variant="segmented"
            value={clientTab}
            onChange={(v) =>
              setClientTab(
                v as "antigravity" | "claude" | "codex" | "cursor" | "other"
              )
            }
            items={[
              { id: "antigravity", label: "Antigravity" },
              { id: "claude", label: "Claude Code" },
              { id: "codex", label: "Codex" },
              { id: "cursor", label: "Cursor" },
              { id: "other", label: "Other" },
            ]}
          />
        </div>

        {activeSnippet.cli ? (
          <div className="space-y-2.5">
            <div className="relative rounded-[8px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] p-3.5 pr-20">
              <pre className="overflow-x-auto font-mono text-[12px] leading-relaxed text-[var(--ink-primary)]">
                {activeSnippet.cli}
              </pre>
              <Button
                variant="ghost"
                size="xs"
                onClick={() =>
                  void copyText(
                    activeSnippet.cli!,
                    `cli-${clientTab}`,
                    "command"
                  )
                }
                className="absolute right-2 top-2"
              >
                {copiedKey === `cli-${clientTab}` ? (
                  <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
                ) : (
                  <Copy className="h-3.5 w-3.5" />
                )}
                Copy
              </Button>
            </div>

            <div>
              <button
                type="button"
                onClick={() => setShowJsonConfig((p) => !p)}
                className="inline-flex items-center gap-1 text-[12.5px] text-[var(--ink-secondary)] hover:text-[var(--ink-primary)] cursor-pointer"
              >
                {showJsonConfig ? (
                  <ChevronDown className="h-3.5 w-3.5" />
                ) : (
                  <ChevronRight className="h-3.5 w-3.5" />
                )}
                <span>
                  {activeSnippet.configLabel} (
                  <code className="font-mono text-[11.5px]">
                    {activeSnippet.filePath}
                  </code>
                  )
                </span>
              </button>

              {showJsonConfig && (
                <div className="relative mt-2 rounded-[8px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] p-3.5 pr-20">
                  <pre className="overflow-x-auto font-mono text-[12px] leading-relaxed text-[var(--ink-primary)]">
                    {activeSnippet.config}
                  </pre>
                  <Button
                    variant="ghost"
                    size="xs"
                    onClick={() =>
                      void copyText(
                        activeSnippet.config,
                        `json-${clientTab}`,
                        activeSnippet.configLabel
                      )
                    }
                    className="absolute right-2 top-2"
                  >
                    {copiedKey === `json-${clientTab}` ? (
                      <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
                    ) : (
                      <Copy className="h-3.5 w-3.5" />
                    )}
                    Copy
                  </Button>
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="relative rounded-[8px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] p-3.5 pr-20">
            <div className="mb-1.5 font-mono text-[11.5px] text-[var(--ink-muted)]">
              {activeSnippet.filePath}
            </div>
            <pre className="overflow-x-auto font-mono text-[12px] leading-relaxed text-[var(--ink-primary)]">
              {activeSnippet.config}
            </pre>
            <Button
              variant="ghost"
              size="xs"
              onClick={() =>
                void copyText(
                  activeSnippet.config,
                  `json-${clientTab}`,
                  activeSnippet.configLabel
                )
              }
              className="absolute right-2 top-2"
            >
              {copiedKey === `json-${clientTab}` ? (
                <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
              Copy
            </Button>
          </div>
        )}
      </section>

      {/* Personal Access Tokens (Flat Hairline Rows) */}
      <section className="space-y-3 border-t border-[var(--border-hairline)] pt-6">
        <div className="flex items-center justify-between">
          <h2 className="text-[14px] font-semibold text-[var(--ink-primary)] tabular-nums">
            Access tokens ({tokens.length})
          </h2>
        </div>

        {tokens.length === 0 ? (
          <p className="py-4 text-[13px] text-[var(--ink-muted)]">
            No tokens yet.
          </p>
        ) : (
          <div className="divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
            {tokens.map((tok) => {
              const revoked = Boolean(tok.revoked_at);
              return (
                <div
                  key={tok.id}
                  className={cn(
                    "flex flex-wrap items-center justify-between gap-3 py-3",
                    revoked && "opacity-55"
                  )}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2.5">
                      <KeyRound className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                      <span className="truncate text-[13.5px] font-medium text-[var(--ink-primary)]">
                        {tok.name}
                      </span>
                      <StatusDot
                        tone={revoked ? "danger" : "success"}
                        label={revoked ? "Revoked" : "Active"}
                      />
                    </div>
                    <div className="mt-0.5 flex flex-wrap items-center gap-3 pl-6 text-[12px] text-[var(--ink-muted)]">
                      <span className="font-mono">
                        googly_pat_{tok.token_prefix}_••••
                      </span>
                      <span>{summarizeScopes(tok.scopes)}</span>
                      <span className="tabular-nums">
                        {tok.last_used_at
                          ? `Used ${formatRelativeTime(tok.last_used_at)}`
                          : "Never used"}
                      </span>
                    </div>
                  </div>

                  {!revoked && (
                    <Button
                      variant="ghost"
                      size="xs"
                      className="text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                      onClick={() => void handleRevokeToken(tok)}
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Revoke
                    </Button>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Collapsed MCP Tools Accordion */}
      <section className="border-t border-[var(--border-hairline)] pt-5">
        <button
          type="button"
          onClick={() => setShowToolsCatalog((p) => !p)}
          className="flex w-full items-center justify-between py-1 text-left cursor-pointer group"
        >
          <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-[var(--ink-primary)]">
            {showToolsCatalog ? (
              <ChevronDown className="h-4 w-4 text-[var(--ink-muted)]" />
            ) : (
              <ChevronRight className="h-4 w-4 text-[var(--ink-muted)]" />
            )}
            <span>Available MCP tools ({toolsCatalog.length})</span>
          </span>
        </button>

        {showToolsCatalog && (
          <div className="mt-3 divide-y divide-[var(--border-hairline)] border-t border-[var(--border-hairline)]">
            {toolsCatalog.map((tool) => {
              const isOpen = expandedTool === tool.name;
              const scope = tool.required_scope || "";
              const schema = tool.inputSchema || tool.input_schema;

              return (
                <div key={tool.name} className="py-2.5">
                  <button
                    type="button"
                    onClick={() => setExpandedTool(isOpen ? null : tool.name)}
                    className="flex w-full items-center justify-between gap-3 text-left cursor-pointer"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      {isOpen ? (
                        <ChevronDown className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                      ) : (
                        <ChevronRight className="h-3.5 w-3.5 shrink-0 text-[var(--ink-muted)]" />
                      )}
                      <code className="font-mono text-[12.5px] font-medium text-[var(--ink-primary)]">
                        {tool.name}
                      </code>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <span className="hidden md:inline max-w-[320px] truncate text-[12.5px] text-[var(--ink-secondary)]">
                        {tool.description}
                      </span>
                      {scope && (
                        <span className="font-mono text-[11.5px] text-[var(--ink-muted)]">
                          {scope}
                        </span>
                      )}
                    </div>
                  </button>

                  {isOpen && (
                    <div className="mt-2 ml-5 space-y-2">
                      <p className="text-[12.5px] text-[var(--ink-secondary)]">
                        {tool.description}
                      </p>
                      {schema && (
                        <pre className="overflow-x-auto rounded-[7px] bg-[var(--bg-hover)] p-3 font-mono text-[11.5px] text-[var(--ink-secondary)]">
                          {JSON.stringify(schema, null, 2)}
                        </pre>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Generate PAT Modal */}
      <Modal
        open={patModalOpen}
        onClose={() => setPatModalOpen(false)}
        title="Generate access token"
        description="Inherits your workspace role."
        size="md"
        footer={
          <>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setPatModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              size="sm"
              loading={creatingPat}
              disabled={!patName.trim() || selectedScopes.length === 0}
              onClick={handleGenerateToken}
            >
              Generate
            </Button>
          </>
        }
      >
        <form onSubmit={handleGenerateToken} className="space-y-4">
          <Input
            label="Label"
            value={patName}
            onChange={(e) => setPatName(e.target.value)}
            placeholder="e.g. macbook-cli"
            required
          />

          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[13px] font-medium text-[var(--ink-primary)]">
                Scopes ({selectedScopes.length})
              </span>
              <button
                type="button"
                onClick={() =>
                  setSelectedScopes(
                    selectedScopes.length === ALL_PAT_SCOPES.length
                      ? ALL_PAT_SCOPES.filter((s) => s.kind === "read").map(
                          (s) => s.id
                        )
                      : ALL_PAT_SCOPES.map((s) => s.id)
                  )
                }
                className="text-[12px] text-[var(--accent)] hover:underline cursor-pointer"
              >
                {selectedScopes.length === ALL_PAT_SCOPES.length
                  ? "Read-only"
                  : "Select all"}
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {ALL_PAT_SCOPES.map((sc) => {
                const checked = selectedScopes.includes(sc.id);
                return (
                  <label
                    key={sc.id}
                    className={cn(
                      "flex items-center gap-2 rounded-[7px] border px-2.5 py-2 text-[12px] cursor-pointer transition-colors",
                      checked
                        ? "border-[var(--border-strong)] bg-[var(--bg-hover)] text-[var(--ink-primary)]"
                        : "border-[var(--border-hairline)] text-[var(--ink-secondary)]"
                    )}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleScope(sc.id)}
                      className="accent-[var(--accent)]"
                    />
                    <span className="font-mono text-[11.5px]">{sc.label}</span>
                  </label>
                );
              })}
            </div>
          </div>
        </form>
      </Modal>
    </div>
  );
}
