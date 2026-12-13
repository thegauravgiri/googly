"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  Play,
  Save,
  Trash2,
} from "lucide-react";
import { api, API_BASE_URL, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import {
  DEFAULT_GEMINI_MODELS,
  type AllowedGeminiModel,
  type CredentialSource,
  type ModelDescriptor,
  type WorkspaceSettingsOut,
} from "@/lib/types";
import { cn } from "@/lib/utils";
import {
  Button,
  Input,
  Select,
  Skeleton,
  StatusDot,
  useToast,
} from "@/components/ui";
import { useWorkspaceShell } from "@/components/layout";

const DEFAULT_GOOGLE_REDIRECT_URI = `${API_BASE_URL}/api/v1/integrations/google/callback`;

const VERTEX_LOCATIONS = [
  "us-central1",
  "asia-south1",
  "asia-southeast1",
  "europe-west4",
  "global",
];

const SOURCE_LABELS: Record<CredentialSource, string> = {
  byok: "Personal key",
  vertex_oauth: "Vertex OAuth",
  workspace_key: "Workspace key",
  env_fallback: "Host environment",
  none: "Not configured",
};

export function AiAuthPanel() {
  const { user, refreshUser } = useAuth();
  const { refreshWorkspaceMeta } = useWorkspaceShell();
  const toast = useToast();
  const isAdmin = Boolean(user?.is_admin);

  const [ws, setWs] = useState<WorkspaceSettingsOut | null>(null);
  const [models, setModels] = useState<ModelDescriptor[]>(DEFAULT_GEMINI_MODELS);
  const [loading, setLoading] = useState(true);

  const [wsKeyInput, setWsKeyInput] = useState("");
  const [defaultModel, setDefaultModel] =
    useState<AllowedGeminiModel>("gemini-4-hydrogen");
  const [savingWsAi, setSavingWsAi] = useState(false);

  const [byokInput, setByokInput] = useState("");
  const [vertexEnabled, setVertexEnabled] = useState(
    Boolean(user?.vertex_enabled)
  );
  const [savingByok, setSavingByok] = useState(false);

  const [googleClientId, setGoogleClientId] = useState("");
  const [googleClientSecret, setGoogleClientSecret] = useState("");
  const [googleRedirectUri, setGoogleRedirectUri] = useState(
    DEFAULT_GOOGLE_REDIRECT_URI
  );
  const [vertexProjectId, setVertexProjectId] = useState("");
  const [vertexLocation, setVertexLocation] = useState("us-central1");
  const [savingGoogle, setSavingGoogle] = useState(false);

  const [antigravityEnabled, setAntigravityEnabled] = useState(false);
  const [savingAgy, setSavingAgy] = useState(false);

  // Progressive disclosure accordions (collapsed by default)
  const [oauthExpanded, setOauthExpanded] = useState(false);
  const [sdkExpanded, setSdkExpanded] = useState(false);

  const [testingTarget, setTestingTarget] = useState<
    "byok" | "workspace" | "resolved" | null
  >(null);
  const [testResult, setTestResult] = useState<{
    ok: boolean;
    source: string;
    latency_ms: number;
    detail: string;
  } | null>(null);
  const [copiedCmd, setCopiedCmd] = useState<string | null>(null);

  const loadSettings = useCallback(async () => {
    try {
      const [wsRes, modRes] = await Promise.allSettled([
        api.settings.getWorkspace(),
        api.settings.getModels(),
      ]);
      if (wsRes.status === "fulfilled") {
        const data = wsRes.value;
        setWs(data);
        setDefaultModel(data.default_model);
        setGoogleClientId(data.google_client_id || "");
        setGoogleRedirectUri(
          data.google_redirect_uri || DEFAULT_GOOGLE_REDIRECT_URI
        );
        setVertexProjectId(data.vertex_project_id || "");
        setVertexLocation(data.vertex_location || "us-central1");
        setAntigravityEnabled(Boolean(data.antigravity_enabled));
      }
      if (modRes.status === "fulfilled" && modRes.value.items?.length) {
        setModels(modRes.value.items);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSettings();
  }, [loadSettings]);

  useEffect(() => {
    setVertexEnabled(Boolean(user?.vertex_enabled));
  }, [user?.vertex_enabled]);

  const handleSaveWorkspaceAi = async (clearKey = false) => {
    if (!isAdmin) return;
    setSavingWsAi(true);
    try {
      const payload: {
        default_model: AllowedGeminiModel;
        workspace_gemini_key?: string;
      } = { default_model: defaultModel };
      if (clearKey) {
        payload.workspace_gemini_key = "";
      } else if (wsKeyInput.trim()) {
        payload.workspace_gemini_key = wsKeyInput.trim();
      }
      const updated = await api.settings.updateWorkspace(payload);
      setWs(updated);
      setWsKeyInput("");
      await refreshWorkspaceMeta();
      toast.success(clearKey ? "Workspace key cleared" : "Workspace AI saved");
    } catch (err) {
      toast.error(
        "Update failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingWsAi(false);
    }
  };

  const handleSaveByok = async (clearKey = false) => {
    setSavingByok(true);
    try {
      const payload: { byok_gemini_key?: string; vertex_enabled: boolean } = {
        vertex_enabled: vertexEnabled,
      };
      if (clearKey) {
        payload.byok_gemini_key = "";
      } else if (byokInput.trim()) {
        payload.byok_gemini_key = byokInput.trim();
      }
      await api.settings.updateMyAi(payload);
      setByokInput("");
      await refreshUser();
      await loadSettings();
      toast.success(clearKey ? "Personal key cleared" : "Personal key saved");
    } catch (err) {
      toast.error(
        "Save failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingByok(false);
    }
  };

  const handleSaveGoogleConfig = async (clearSecret = false) => {
    if (!isAdmin) return;
    setSavingGoogle(true);
    try {
      const payload: {
        google_client_id: string;
        google_client_secret?: string;
        google_redirect_uri: string;
        vertex_project_id: string;
        vertex_location: string;
      } = {
        google_client_id: googleClientId.trim(),
        google_redirect_uri: googleRedirectUri.trim(),
        vertex_project_id: vertexProjectId.trim(),
        vertex_location: vertexLocation,
      };
      if (clearSecret) {
        payload.google_client_secret = "";
      } else if (googleClientSecret.trim()) {
        payload.google_client_secret = googleClientSecret.trim();
      }
      const updated = await api.settings.updateWorkspace(payload);
      setWs(updated);
      setGoogleClientSecret("");
      toast.success("Google OAuth config saved");
    } catch (err) {
      toast.error(
        "Save failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingGoogle(false);
    }
  };

  const handleToggleAntigravity = async () => {
    if (!isAdmin) return;
    setSavingAgy(true);
    try {
      const next = !antigravityEnabled;
      const updated = await api.settings.updateWorkspace({
        antigravity_enabled: next,
      });
      setWs(updated);
      setAntigravityEnabled(Boolean(updated.antigravity_enabled));
      toast.success(next ? "SDK enabled" : "SDK disabled");
    } catch (err) {
      toast.error(
        "Update failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setSavingAgy(false);
    }
  };

  const handleTestAi = async (target: "byok" | "workspace" | "resolved") => {
    setTestingTarget(target);
    setTestResult(null);
    try {
      const res = await api.settings.testAi(target);
      setTestResult(res);
      if (res.ok) {
        toast.success(
          `Verified (${res.latency_ms}ms)`,
          SOURCE_LABELS[res.source] || res.source
        );
      } else {
        toast.error("Test failed", res.detail);
      }
    } catch (err) {
      toast.error(
        "Test failed",
        err instanceof ApiError ? err.detail : undefined
      );
    } finally {
      setTestingTarget(null);
    }
  };

  const copyCommand = async (cmd: string, id: string) => {
    try {
      await navigator.clipboard.writeText(cmd);
      setCopiedCmd(id);
      toast.success("Copied");
      window.setTimeout(() => setCopiedCmd(null), 1600);
    } catch {
      toast.error("Clipboard unavailable");
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-44 w-full" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  const activeSource = ws?.active_credential_source || "none";
  const oauthConfigured = Boolean(
    ws?.google_client_id && ws?.has_google_client_secret
  );

  return (
    <div className="divide-y divide-[var(--border-hairline)]">
      {/* 1. Compact Active Key Status Strip */}
      <section className="pb-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="text-[13px] font-medium text-[var(--ink-primary)]">
              Active credential
            </span>
            <StatusDot
              tone={activeSource === "none" ? "warning" : "success"}
              label={SOURCE_LABELS[activeSource]}
            />
          </div>
          <Button
            variant="outline"
            size="xs"
            loading={testingTarget === "resolved"}
            onClick={() => void handleTestAi("resolved")}
          >
            <Play className="h-3 w-3" />
            Test connection
          </Button>
        </div>

        {testResult && (
          <div
            className={cn(
              "flex items-center gap-2 rounded-[7px] border px-3 py-2 text-[12.5px]",
              testResult.ok
                ? "border-[var(--border-hairline)] bg-[var(--bg-sidebar)] text-[var(--ink-primary)]"
                : "border-[var(--danger-border)] bg-[var(--danger-tint)] text-[var(--status-danger)]"
            )}
          >
            {testResult.ok ? (
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[var(--status-success)]" />
            ) : (
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
            )}
            <span className="tabular-nums">
              {testResult.detail} ({testResult.latency_ms}ms)
            </span>
          </div>
        )}
      </section>

      {/* 2. Workspace Shared Key & Default Model */}
      <section className="py-6 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
              Workspace AI
            </h2>
            <p className="mt-0.5 text-[12.5px] text-[var(--ink-secondary)]">
              Shared API key for all members.
            </p>
          </div>
          {ws?.has_workspace_gemini_key ? (
            <StatusDot
              tone="success"
              label={
                <span className="font-mono text-[11.5px]">
                  {ws.workspace_gemini_key_masked || "Configured"}
                </span>
              }
            />
          ) : (
            <StatusDot tone="warning" label="Not set" />
          )}
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          {isAdmin && (
            <Input
              label="Workspace Gemini API key"
              type="password"
              value={wsKeyInput}
              onChange={(e) => setWsKeyInput(e.target.value)}
              placeholder="AIzaSy... (leave blank to keep)"
            />
          )}

          <Select
            label="Default model"
            value={defaultModel}
            disabled={!isAdmin}
            onChange={(e) =>
              setDefaultModel(e.target.value as AllowedGeminiModel)
            }
            options={models.map((m) => ({
              value: m.id,
              label: `${m.label} (${m.id})`,
            }))}
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="xs"
              loading={testingTarget === "workspace"}
              onClick={() => void handleTestAi("workspace")}
            >
              Test key
            </Button>
            {isAdmin && ws?.has_workspace_gemini_key && (
              <Button
                variant="ghost"
                size="xs"
                className="text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                onClick={() => void handleSaveWorkspaceAi(true)}
                loading={savingWsAi}
              >
                <Trash2 className="h-3 w-3" />
                Clear
              </Button>
            )}
          </div>
          {isAdmin && (
            <Button
              variant="primary"
              size="xs"
              loading={savingWsAi}
              onClick={() => void handleSaveWorkspaceAi(false)}
            >
              <Save className="h-3.5 w-3.5" />
              Save
            </Button>
          )}
        </div>
      </section>

      {/* 3. Personal API Key (BYOK) */}
      <section className="py-6 space-y-4">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-[14px] font-semibold text-[var(--ink-primary)]">
              Personal API key
            </h2>
            <p className="mt-0.5 text-[12.5px] text-[var(--ink-secondary)]">
              Overrides the workspace key for your chats.
            </p>
          </div>
          {user?.has_byok_key && (
            <StatusDot
              tone="success"
              label={
                <span className="font-mono text-[11.5px]">
                  {user.byok_gemini_key_masked || "Active"}
                </span>
              }
            />
          )}
        </div>

        <div className="max-w-md">
          <Input
            label="Gemini API key"
            type="password"
            value={byokInput}
            onChange={(e) => setByokInput(e.target.value)}
            placeholder="AIzaSy..."
          />
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="xs"
              loading={testingTarget === "byok"}
              disabled={!user?.has_byok_key}
              onClick={() => void handleTestAi("byok")}
            >
              Test key
            </Button>
            {user?.has_byok_key && (
              <Button
                variant="ghost"
                size="xs"
                className="text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                onClick={() => void handleSaveByok(true)}
                loading={savingByok}
              >
                <Trash2 className="h-3 w-3" />
                Clear
              </Button>
            )}
          </div>
          <Button
            variant="primary"
            size="xs"
            loading={savingByok}
            onClick={() => void handleSaveByok(false)}
          >
            <Save className="h-3.5 w-3.5" />
            Save
          </Button>
        </div>
      </section>

      {/* 4. Collapsible Google OAuth & Vertex AI */}
      <section className="py-5">
        <button
          type="button"
          onClick={() => setOauthExpanded((p) => !p)}
          className="flex w-full items-center justify-between gap-3 text-left cursor-pointer"
        >
          <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-[var(--ink-primary)]">
            {oauthExpanded ? (
              <ChevronDown className="h-4 w-4 text-[var(--ink-muted)]" />
            ) : (
              <ChevronRight className="h-4 w-4 text-[var(--ink-muted)]" />
            )}
            <span>Google OAuth &amp; Vertex AI</span>
          </span>
          <StatusDot
            tone={oauthConfigured ? "success" : "neutral"}
            label={oauthConfigured ? "Configured" : "Not configured"}
          />
        </button>

        {oauthExpanded && (
          <div className="mt-4 space-y-4 pl-5">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              <Input
                label="OAuth Client ID"
                value={googleClientId}
                disabled={!isAdmin}
                onChange={(e) => setGoogleClientId(e.target.value)}
                placeholder="1234567890-abc.apps.googleusercontent.com"
                className="font-mono text-[12px]"
              />
              <Input
                label="OAuth Client Secret"
                type="password"
                value={googleClientSecret}
                disabled={!isAdmin}
                onChange={(e) => setGoogleClientSecret(e.target.value)}
                placeholder={
                  ws?.has_google_client_secret ? "••••••••••••" : "GOCSPX-..."
                }
              />
              <Input
                label="Redirect URI"
                value={googleRedirectUri}
                disabled={!isAdmin}
                onChange={(e) => setGoogleRedirectUri(e.target.value)}
                className="font-mono text-[12px]"
              />
              <div className="grid grid-cols-2 gap-2.5">
                <Input
                  label="Vertex Project ID"
                  value={vertexProjectId}
                  disabled={!isAdmin}
                  onChange={(e) => setVertexProjectId(e.target.value)}
                  placeholder="gcp-project-id"
                  className="font-mono text-[12px]"
                />
                <Select
                  label="Vertex Location"
                  value={vertexLocation}
                  disabled={!isAdmin}
                  onChange={(e) => setVertexLocation(e.target.value)}
                  options={VERTEX_LOCATIONS.map((loc) => ({
                    value: loc,
                    label: loc,
                  }))}
                />
              </div>
            </div>

            <label className="flex items-center gap-2 text-[13px] text-[var(--ink-secondary)] cursor-pointer">
              <input
                type="checkbox"
                checked={vertexEnabled}
                onChange={(e) => setVertexEnabled(e.target.checked)}
                className="h-4 w-4 accent-[var(--accent)]"
              />
              <span>Use my Google OAuth session for Vertex AI</span>
            </label>

            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <div className="flex items-center gap-3">
                <Link
                  href="/integrations?tab=google"
                  className="text-[12.5px] text-[var(--accent)] hover:underline"
                >
                  Open Google Workspace tab
                </Link>
                {isAdmin && ws?.has_google_client_secret && (
                  <Button
                    variant="ghost"
                    size="xs"
                    className="text-[var(--ink-muted)] hover:text-[var(--status-danger)]"
                    onClick={() => void handleSaveGoogleConfig(true)}
                    loading={savingGoogle}
                  >
                    Clear secret
                  </Button>
                )}
              </div>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="xs"
                  loading={savingByok}
                  onClick={() => void handleSaveByok(false)}
                >
                  Save Vertex preference
                </Button>
                {isAdmin && (
                  <Button
                    variant="primary"
                    size="xs"
                    loading={savingGoogle}
                    onClick={() => void handleSaveGoogleConfig(false)}
                  >
                    <Save className="h-3.5 w-3.5" />
                    Save OAuth config
                  </Button>
                )}
              </div>
            </div>
          </div>
        )}
      </section>

      {/* 5. Collapsible Antigravity Local SDK */}
      <section className="py-5">
        <button
          type="button"
          onClick={() => setSdkExpanded((p) => !p)}
          className="flex w-full items-center justify-between gap-3 text-left cursor-pointer"
        >
          <span className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-[var(--ink-primary)]">
            {sdkExpanded ? (
              <ChevronDown className="h-4 w-4 text-[var(--ink-muted)]" />
            ) : (
              <ChevronRight className="h-4 w-4 text-[var(--ink-muted)]" />
            )}
            <span>Antigravity Local SDK</span>
          </span>
          <StatusDot
            tone={antigravityEnabled ? "success" : "neutral"}
            label={antigravityEnabled ? "Enabled" : "Disabled"}
          />
        </button>

        {sdkExpanded && (
          <div className="mt-4 space-y-3 pl-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Link
                href="/integrations?tab=googly-mcp"
                className="text-[13px] text-[var(--accent)] hover:underline"
              >
                Connect via Googly MCP
              </Link>
              {isAdmin && (
                <Button
                  variant={antigravityEnabled ? "secondary" : "outline"}
                  size="xs"
                  loading={savingAgy}
                  onClick={handleToggleAntigravity}
                >
                  {antigravityEnabled ? "Disable SDK" : "Enable SDK"}
                </Button>
              )}
            </div>

            <div className="flex items-center justify-between gap-2 rounded-[7px] border border-[var(--border-hairline)] bg-[var(--bg-sidebar)] px-3 py-2 font-mono text-[12px] text-[var(--ink-primary)]">
              <span className="truncate">
                pip install &quot;google-antigravity&gt;=0.1.24&quot;
              </span>
              <button
                type="button"
                onClick={() =>
                  void copyCommand(
                    'pip install "google-antigravity>=0.1.24"',
                    "pip-agy"
                  )
                }
                className="text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
                title="Copy command"
              >
                {copiedCmd === "pip-agy" ? (
                  <Check className="h-3.5 w-3.5 text-[var(--status-success)]" />
                ) : (
                  <Copy className="h-3.5 w-3.5" />
                )}
              </button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
