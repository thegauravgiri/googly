import type {
  ApiErrorEnvelope,
  AuthTokenResponse,
  ChatArtifact,
  ChatAsset,
  ChatAssetDataUrlOut,
  ChatDetailOut,
  ChatOut,
  ChatSseEvent,
  CollaboratorOut,
  CollaboratorPermission,
  CreateChatRequest,
  CreateInviteRequest,
  CreateKbDocRequest,
  CreateMcpServerRequest,
  CreateMcpTokenRequest,
  CreateMcpTokenResponse,
  CreateMemoryRequest,
  CreateReferenceRequest,
  CreateSkillRequest,
  EventSpaceCreateRequest,
  EventSpaceListOut,
  EventSpaceOut,
  EventSpaceUpdateRequest,
  EvidenceTag,
  GoogleDocExportRequest,
  GoogleDocExportResponse,
  GoogleDocImportRequest,
  GoogleDocItemOut,
  GoogleDocUpdateRequest,
  GoogleDocUpdateResponse,
  GoogleDocsSyncAllResponse,
  GooglePresentationCreateRequest,
  GooglePresentationCreateResponse,
  GooglePresentationImportRequest,
  GooglePresentationReadOut,
  GoogleSheetAppendRequest,
  GoogleSheetAppendResponse,
  GoogleSheetCreateRequest,
  GoogleSheetCreateResponse,
  GoogleSheetImportRequest,
  GoogleSheetReadOut,
  GoogleSheetUpdateValuesRequest,
  GoogleSheetUpdateValuesResponse,
  GoogleSlideAddRequest,
  GoogleSlideAddResponse,
  GoogleStatusOut,
  GooglyMcpInfoOut,
  HealthOut,
  ImportSkillMarkdownRequest,
  InviteOut,
  InviteVerifyOut,
  KbDocOut,
  KbListResponse,
  KbReindexResponse,
  KbRevisionOut,
  ListResponse,
  LoginRequest,
  McpCallToolResponse,
  McpClientConfigsOut,
  McpServerOut,
  McpTestResponse,
  McpTokenOut,
  MemoryOut,
  ModelsListResponse,
  PromoteMemoryRequest,
  PromoteMessageToKbRequest,
  PromoteReferenceRequest,
  PromoteReferenceResponse,
  ReferenceOut,
  RegisterRequest,
  SaveMessageAsMemoryRequest,
  SearchResultsOut,
  SearchScope,
  ShareConfigRequest,
  ShareConfigResponse,
  SkillOut,
  StreamMessageRequest,
  TestAiCredentialResponse,
  UpdateChatRequest,
  UpdateKbDocRequest,
  UpdateMemoryRequest,
  UpdateMyAiSettingsRequest,
  UpdateProfileRequest,
  UpdateReferenceRequest,
  UpdateSkillRequest,
  UpdateTeamMemberRequest,
  UpdateWorkspaceSettingsRequest,
  UserOut,
  WorkspaceSettingsOut,
} from "./types";

export const API_BASE_URL =
  (process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000").replace(
    /\/+$/,
    ""
  );

export function resolveAssetUrl(url: string): string {
  if (!url) return "";
  if (
    url.startsWith("http://") ||
    url.startsWith("https://") ||
    url.startsWith("data:") ||
    url.startsWith("blob:")
  ) {
    return url;
  }
  return `${API_BASE_URL}${url.startsWith("/") ? "" : "/"}${url}`;
}

const TOKEN_STORAGE_KEY = "googly_access_token";

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } catch {
    // Ignore storage quota errors
  }
}

export function clearAuthToken(): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore
  }
}

export class ApiError extends Error {
  status: number;
  detail: string;
  code?: string;

  constructor(status: number, detail: string, code?: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    this.code = code;
  }
}

function buildQuery(
  params?: Record<string, string | number | boolean | null | undefined>
): string {
  if (!params) return "";
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== "") {
      sp.set(k, String(v));
    }
  }
  const str = sp.toString();
  return str ? `?${str}` : "";
}

interface ApiFetchOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  skipAuth?: boolean;
}

export async function apiFetch<T>(
  path: string,
  options: ApiFetchOptions = {}
): Promise<T> {
  const { body, headers: customHeaders, skipAuth, ...rest } = options;
  const headers = new Headers(customHeaders);

  if (body !== undefined && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  if (!skipAuth) {
    const token = getAuthToken();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
  let response: Response;
  try {
    response = await fetch(url, {
      ...rest,
      headers,
      body:
        body === undefined
          ? undefined
          : typeof body === "string"
            ? body
            : JSON.stringify(body),
    });
  } catch (err) {
    throw new ApiError(
      0,
      err instanceof Error
        ? `Cannot reach Googly backend (${err.message})`
        : "Network error reaching Googly backend",
      "NETWORK_ERROR"
    );
  }

  if (response.status === 204) {
    return undefined as unknown as T;
  }

  const contentType = response.headers.get("content-type") || "";
  const isJson = contentType.includes("application/json");

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    let code: string | undefined;
    if (isJson) {
      try {
        const errData = (await response.json()) as Omit<
          Partial<ApiErrorEnvelope>,
          "detail"
        > & {
          detail?: string | Array<{ msg?: string }>;
        };
        if (typeof errData.detail === "string") {
          detail = errData.detail;
        } else if (Array.isArray(errData.detail) && errData.detail.length > 0) {
          detail = errData.detail
            .map((d) => d.msg || JSON.stringify(d))
            .join("; ");
        }
        code = errData.code;
      } catch {
        // Use default detail
      }
    } else {
      const text = await response.text().catch(() => "");
      if (text) detail = text.slice(0, 300);
    }
    throw new ApiError(response.status, detail, code);
  }

  if (isJson) {
    return (await response.json()) as T;
  }
  return (await response.text()) as unknown as T;
}

// ----------------------------------------------------------------------------
// Real Fetch + ReadableStream SSE Parser for Chat Streaming
// ----------------------------------------------------------------------------
export interface StreamChatCallbacks {
  onEvent: (event: ChatSseEvent) => void;
  onError?: (error: Error) => void;
  onClose?: () => void;
}

export async function streamChatMessage(
  chatId: string,
  payload: StreamMessageRequest,
  callbacks: StreamChatCallbacks,
  signal?: AbortSignal
): Promise<void> {
  const token = getAuthToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    Accept: "text/event-stream",
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const url = `${API_BASE_URL}/api/v1/chats/${encodeURIComponent(chatId)}/stream`;
  let response: Response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      callbacks.onClose?.();
      return;
    }
    const apiErr = new ApiError(
      0,
      err instanceof Error ? err.message : "Stream connection failed",
      "NETWORK_ERROR"
    );
    callbacks.onError?.(apiErr);
    return;
  }

  if (!response.ok) {
    let detail = `Stream request failed (${response.status})`;
    let code: string | undefined;
    try {
      const errJson = (await response.json()) as Partial<ApiErrorEnvelope>;
      if (errJson.detail) detail = String(errJson.detail);
      code = errJson.code;
    } catch {
      // ignore
    }
    const apiErr = new ApiError(response.status, detail, code);
    callbacks.onEvent({
      event: "error",
      data: { message: detail, code },
    });
    callbacks.onError?.(apiErr);
    return;
  }

  if (!response.body) {
    const err = new ApiError(500, "Empty response stream from server");
    callbacks.onError?.(err);
    return;
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const dispatchFrame = (rawFrame: string) => {
    const trimmed = rawFrame.trim();
    if (!trimmed) return;
    let eventName = "message";
    const dataLines: string[] = [];

    for (const rawLine of rawFrame.split(/\r?\n/)) {
      if (rawLine.startsWith(":")) continue; // SSE comment / keepalive
      if (rawLine.startsWith("event:")) {
        eventName = rawLine.slice(6).trim();
      } else if (rawLine.startsWith("data:")) {
        dataLines.push(rawLine.slice(5).trimStart());
      }
    }

    if (dataLines.length === 0) return;
    const rawData = dataLines.join("\n");
    if (rawData === "[DONE]") return;

    let parsed: unknown = rawData;
    try {
      parsed = JSON.parse(rawData);
    } catch {
      // If plain text token fallback
      if (eventName === "token") {
        parsed = { delta: rawData };
      } else {
        return;
      }
    }

    // Normalize both ARCHITECTURE.md event names and aliases
    const normalizedEvent =
      eventName === "tool_start" ? "tool_call" : eventName;

    callbacks.onEvent({
      event: normalizedEvent,
      data: parsed,
    } as ChatSseEvent);
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      // Split on double newline (\n\n or \r\n\r\n)
      let boundaryMatch = /\r?\n\r?\n/.exec(buffer);
      while (boundaryMatch) {
        const frame = buffer.slice(0, boundaryMatch.index);
        buffer = buffer.slice(boundaryMatch.index + boundaryMatch[0].length);
        dispatchFrame(frame);
        boundaryMatch = /\r?\n\r?\n/.exec(buffer);
      }
    }

    if (buffer.trim()) {
      dispatchFrame(buffer);
    }
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      callbacks.onClose?.();
      return;
    }
    callbacks.onError?.(
      err instanceof Error ? err : new Error("SSE stream interrupted")
    );
  } finally {
    reader.releaseLock();
    callbacks.onClose?.();
  }
}

// ----------------------------------------------------------------------------
// Typed Endpoint Client
// ----------------------------------------------------------------------------
export const api = {
  health: () => apiFetch<HealthOut>("/health", { skipAuth: true }),

  auth: {
    register: (data: RegisterRequest) =>
      apiFetch<AuthTokenResponse>("/api/v1/auth/register", {
        method: "POST",
        body: data,
        skipAuth: true,
      }),
    google: (idToken: string) =>
      apiFetch<AuthTokenResponse>("/api/v1/auth/google", {
        method: "POST",
        body: { id_token: idToken },
        skipAuth: true,
      }),
    login: (data: LoginRequest) =>
      apiFetch<AuthTokenResponse>("/api/v1/auth/login", {
        method: "POST",
        body: data,
        skipAuth: true,
      }),
    me: () => apiFetch<UserOut>("/api/v1/auth/me"),
    updateMe: (data: UpdateProfileRequest) =>
      apiFetch<UserOut>("/api/v1/auth/me", {
        method: "PATCH",
        body: data,
      }),
  },

  invites: {
    list: () => apiFetch<ListResponse<InviteOut>>("/api/v1/invites"),
    create: (data: CreateInviteRequest) =>
      apiFetch<InviteOut>("/api/v1/invites", {
        method: "POST",
        body: data,
      }),
    verify: (token: string) =>
      apiFetch<InviteVerifyOut>(
        `/api/v1/invites/${encodeURIComponent(token)}/verify`,
        { skipAuth: true }
      ),
    delete: (id: string) =>
      apiFetch<void>(`/api/v1/invites/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
  },

  team: {
    listMembers: () => apiFetch<ListResponse<UserOut>>("/api/v1/team/members"),
    updateMember: (id: string, data: UpdateTeamMemberRequest) =>
      apiFetch<UserOut>(`/api/v1/team/members/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: data,
      }),
  },

  settings: {
    getModels: () => apiFetch<ModelsListResponse>("/api/v1/settings/models"),
    getWorkspace: () =>
      apiFetch<WorkspaceSettingsOut>("/api/v1/settings/workspace"),
    updateWorkspace: (data: UpdateWorkspaceSettingsRequest) =>
      apiFetch<WorkspaceSettingsOut>("/api/v1/settings/workspace", {
        method: "PATCH",
        body: data,
      }),
    updateMyAi: (data: UpdateMyAiSettingsRequest) =>
      apiFetch<UserOut>("/api/v1/settings/me/ai", {
        method: "PUT",
        body: data,
      }),
    testAi: (target: "byok" | "workspace" | "resolved" = "resolved") =>
      apiFetch<TestAiCredentialResponse>("/api/v1/settings/ai/test", {
        method: "POST",
        body: { target },
      }),
  },

  spaces: {
    list: (includeArchived = false) =>
      apiFetch<EventSpaceListOut>(
        `/api/v1/spaces${buildQuery({ include_archived: includeArchived })}`
      ),
    get: (idOrSlug: string) =>
      apiFetch<EventSpaceOut>(`/api/v1/spaces/${encodeURIComponent(idOrSlug)}`),
    create: (payload: EventSpaceCreateRequest) =>
      apiFetch<EventSpaceOut>("/api/v1/spaces", {
        method: "POST",
        body: payload,
      }),
    update: (idOrSlug: string, payload: EventSpaceUpdateRequest) =>
      apiFetch<EventSpaceOut>(`/api/v1/spaces/${encodeURIComponent(idOrSlug)}`, {
        method: "PATCH",
        body: payload,
      }),
    delete: (idOrSlug: string) =>
      apiFetch<void>(`/api/v1/spaces/${encodeURIComponent(idOrSlug)}`, {
        method: "DELETE",
      }),
  },

  kb: {
    list: (params?: {
      q?: string;
      category?: string;
      evidence_tag?: EvidenceTag;
      status?: string;
      tag?: string;
      space_id?: string;
      include_chapter?: boolean;
    }) => apiFetch<KbListResponse>(`/api/v1/kb${buildQuery(params)}`),
    get: (idOrSlug: string) =>
      apiFetch<KbDocOut>(`/api/v1/kb/${encodeURIComponent(idOrSlug)}`),
    create: (data: CreateKbDocRequest) =>
      apiFetch<KbDocOut>("/api/v1/kb", {
        method: "POST",
        body: data,
      }),
    update: (id: string, data: UpdateKbDocRequest) =>
      apiFetch<KbDocOut>(`/api/v1/kb/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: data,
      }),
    approve: (
      id: string,
      data?: { evidence_tag?: EvidenceTag; change_note?: string }
    ) =>
      apiFetch<KbDocOut>(`/api/v1/kb/${encodeURIComponent(id)}/approve`, {
        method: "POST",
        body: data || {},
      }),
    reject: (id: string, change_note: string) =>
      apiFetch<KbDocOut>(`/api/v1/kb/${encodeURIComponent(id)}/reject`, {
        method: "POST",
        body: { change_note },
      }),
    revisions: (id: string) =>
      apiFetch<ListResponse<KbRevisionOut>>(
        `/api/v1/kb/${encodeURIComponent(id)}/revisions`
      ),
    delete: (id: string) =>
      apiFetch<void>(`/api/v1/kb/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    reindexEmbeddings: (params?: {
      force?: boolean;
      space_id?: string | null;
      limit?: number;
    }) =>
      apiFetch<KbReindexResponse>("/api/v1/kb/reindex-embeddings", {
        method: "POST",
        body: params || {},
      }),
  },

  skills: {
    list: (params?: {
      q?: string;
      role?: string;
      space_id?: string;
      include_chapter?: boolean;
    }) =>
      apiFetch<ListResponse<SkillOut>>(`/api/v1/skills${buildQuery(params)}`),
    get: (idOrSlug: string) =>
      apiFetch<SkillOut>(`/api/v1/skills/${encodeURIComponent(idOrSlug)}`),
    create: (data: CreateSkillRequest) =>
      apiFetch<SkillOut>("/api/v1/skills", {
        method: "POST",
        body: data,
      }),
    update: (id: string, data: UpdateSkillRequest) =>
      apiFetch<SkillOut>(`/api/v1/skills/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: data,
      }),
    delete: (id: string) =>
      apiFetch<void>(`/api/v1/skills/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    exportMarkdown: (idOrSlug: string) =>
      apiFetch<string>(`/api/v1/skills/${encodeURIComponent(idOrSlug)}/export`),
    importMarkdown: (data: ImportSkillMarkdownRequest) =>
      apiFetch<SkillOut>("/api/v1/skills/import", {
        method: "POST",
        body: data,
      }),
  },

  references: {
    list: (params?: {
      q?: string;
      ref_type?: string;
      tag?: string;
      space_id?: string;
      include_chapter?: boolean;
    }) =>
      apiFetch<ListResponse<ReferenceOut>>(
        `/api/v1/references${buildQuery(params)}`
      ),
    create: (data: CreateReferenceRequest) =>
      apiFetch<ReferenceOut>("/api/v1/references", {
        method: "POST",
        body: data,
      }),
    update: (id: string, data: UpdateReferenceRequest) =>
      apiFetch<ReferenceOut>(`/api/v1/references/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: data,
      }),
    delete: (id: string) =>
      apiFetch<void>(`/api/v1/references/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    promote: (id: string, data?: PromoteReferenceRequest) =>
      apiFetch<PromoteReferenceResponse>(
        `/api/v1/references/${encodeURIComponent(id)}/promote`,
        {
          method: "POST",
          body: data || {},
        }
      ),
  },

  memories: {
    list: (params?: {
      scope?: "user" | "global" | "all";
      category?: string;
      q?: string;
      space_id?: string;
      include_chapter?: boolean;
    }) =>
      apiFetch<ListResponse<MemoryOut>>(
        `/api/v1/memories${buildQuery(params)}`
      ),
    create: (data: CreateMemoryRequest) =>
      apiFetch<MemoryOut>("/api/v1/memories", {
        method: "POST",
        body: data,
      }),
    update: (id: string, data: UpdateMemoryRequest) =>
      apiFetch<MemoryOut>(`/api/v1/memories/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: data,
      }),
    delete: (id: string) =>
      apiFetch<void>(`/api/v1/memories/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    promote: (id: string, data?: PromoteMemoryRequest) =>
      apiFetch<MemoryOut>(`/api/v1/memories/${encodeURIComponent(id)}/promote`, {
        method: "POST",
        body: data || {},
      }),
  },

  chats: {
    list: (params?: {
      scope?: "mine" | "shared" | "all";
      q?: string;
      space_id?: string;
      include_chapter?: boolean;
    }) =>
      apiFetch<ListResponse<ChatOut>>(`/api/v1/chats${buildQuery(params)}`),
    listShared: (params?: { q?: string }) =>
      apiFetch<ListResponse<ChatOut>>(`/api/v1/chats/shared${buildQuery(params)}`),
    create: (data?: CreateChatRequest) =>
      apiFetch<ChatDetailOut>("/api/v1/chats", {
        method: "POST",
        body: data || {},
      }),
    get: (id: string) =>
      apiFetch<ChatDetailOut>(`/api/v1/chats/${encodeURIComponent(id)}`),
    update: (id: string, data: UpdateChatRequest) =>
      apiFetch<ChatOut>(`/api/v1/chats/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: data,
      }),
    delete: (id: string) =>
      apiFetch<void>(`/api/v1/chats/${encodeURIComponent(id)}`, {
        method: "DELETE",
      }),
    stream: streamChatMessage,
    streamMessage: streamChatMessage,
    listArtifacts: (chatId: string) =>
      apiFetch<ListResponse<ChatArtifact>>(
        `/api/v1/chats/${encodeURIComponent(chatId)}/artifacts`
      ),
    getArtifact: (artifactId: string) =>
      apiFetch<ChatArtifact>(
        `/api/v1/artifacts/${encodeURIComponent(artifactId)}`
      ),
    fork: (id: string) =>
      apiFetch<ChatDetailOut>(`/api/v1/chats/${encodeURIComponent(id)}/fork`, {
        method: "POST",
      }),
    promoteMessageToKb: (
      chatId: string,
      msgId: string,
      data?: PromoteMessageToKbRequest
    ) =>
      apiFetch<KbDocOut>(
        `/api/v1/chats/${encodeURIComponent(chatId)}/messages/${encodeURIComponent(msgId)}/promote-kb`,
        {
          method: "POST",
          body: data || {},
        }
      ),
    saveMessageAsMemory: (
      chatId: string,
      msgId: string,
      data?: SaveMessageAsMemoryRequest
    ) =>
      apiFetch<MemoryOut>(
        `/api/v1/chats/${encodeURIComponent(chatId)}/messages/${encodeURIComponent(msgId)}/save-memory`,
        {
          method: "POST",
          body: data || {},
        }
      ),
    updateShare: (id: string, data: ShareConfigRequest) =>
      apiFetch<ShareConfigResponse>(
        `/api/v1/chats/${encodeURIComponent(id)}/share`,
        {
          method: "PATCH",
          body: data,
        }
      ),
    addCollaborator: (
      id: string,
      user_id: string,
      permission: CollaboratorPermission = "edit"
    ) =>
      apiFetch<CollaboratorOut>(
        `/api/v1/chats/${encodeURIComponent(id)}/collaborators`,
        {
          method: "POST",
          body: { user_id, permission },
        }
      ),
    removeCollaborator: (id: string, userId: string) =>
      apiFetch<void>(
        `/api/v1/chats/${encodeURIComponent(id)}/collaborators/${encodeURIComponent(userId)}`,
        { method: "DELETE" }
      ),
    getShared: (slug: string) =>
      apiFetch<ChatDetailOut>(`/api/v1/shared/${encodeURIComponent(slug)}`),
    forkShared: (slug: string) =>
      apiFetch<ChatDetailOut>(
        `/api/v1/shared/${encodeURIComponent(slug)}/fork`,
        { method: "POST" }
      ),
  },

  google: {
    status: () =>
      apiFetch<GoogleStatusOut>("/api/v1/integrations/google/status"),
    authorize: (data?: {
      include_vertex_scope?: boolean;
      force_consent?: boolean;
    }) =>
      apiFetch<{ authorize_url: string }>(
        "/api/v1/integrations/google/authorize",
        {
          method: "POST",
          body: data || {},
        }
      ),
    disconnect: () =>
      apiFetch<void>("/api/v1/integrations/google/disconnect", {
        method: "DELETE",
      }),
    listDocs: (params?: { q?: string; page_size?: number }) =>
      apiFetch<ListResponse<GoogleDocItemOut>>(
        `/api/v1/integrations/google/docs${buildQuery(params)}`
      ),
    importDoc: (fileId: string, data?: GoogleDocImportRequest) =>
      apiFetch<KbDocOut>(
        `/api/v1/integrations/google/docs/${encodeURIComponent(fileId)}/import`,
        {
          method: "POST",
          body: data || {},
        }
      ),
    importLink: (data: { url: string; tags?: string[]; event_space_id?: string | null }) =>
      apiFetch<KbDocOut>("/api/v1/integrations/google/import-link", {
        method: "POST",
        body: data,
      }),
    exportDoc: (data: GoogleDocExportRequest) =>
      apiFetch<GoogleDocExportResponse>(
        "/api/v1/integrations/google/docs/export",
        {
          method: "POST",
          body: data,
        }
      ),
    appendDoc: (fileId: string, text: string) =>
      apiFetch<{ file_id: string; appended: boolean }>(
        `/api/v1/integrations/google/docs/${encodeURIComponent(fileId)}/append`,
        {
          method: "POST",
          body: { text },
        }
      ),
    updateDoc: (fileId: string, data: GoogleDocUpdateRequest) =>
      apiFetch<GoogleDocUpdateResponse>(
        `/api/v1/integrations/google/docs/${encodeURIComponent(fileId)}/update`,
        {
          method: "POST",
          body: data,
        }
      ),
    syncAllLinkedDocs: () =>
      apiFetch<GoogleDocsSyncAllResponse>(
        "/api/v1/integrations/google/docs/sync-all",
        {
          method: "POST",
        }
      ),
    // Google Sheets
    listSheets: (params?: { q?: string; page_size?: number }) =>
      apiFetch<ListResponse<GoogleDocItemOut>>(
        `/api/v1/integrations/google/sheets${buildQuery(params)}`
      ),
    readSheet: (spreadsheetId: string, rangeA1?: string) =>
      apiFetch<GoogleSheetReadOut>(
        `/api/v1/integrations/google/sheets/${encodeURIComponent(spreadsheetId)}${buildQuery({ range_a1: rangeA1 })}`
      ),
    createSheet: (data: GoogleSheetCreateRequest) =>
      apiFetch<GoogleSheetCreateResponse>(
        "/api/v1/integrations/google/sheets",
        {
          method: "POST",
          body: data,
        }
      ),
    appendSheetRows: (spreadsheetId: string, data: GoogleSheetAppendRequest) =>
      apiFetch<GoogleSheetAppendResponse>(
        `/api/v1/integrations/google/sheets/${encodeURIComponent(spreadsheetId)}/append`,
        {
          method: "POST",
          body: data,
        }
      ),
    updateSheetValues: (
      spreadsheetId: string,
      data: GoogleSheetUpdateValuesRequest
    ) =>
      apiFetch<GoogleSheetUpdateValuesResponse>(
        `/api/v1/integrations/google/sheets/${encodeURIComponent(spreadsheetId)}/values`,
        {
          method: "PUT",
          body: data,
        }
      ),
    importSheetToKb: (spreadsheetId: string, data?: GoogleSheetImportRequest) =>
      apiFetch<KbDocOut>(
        `/api/v1/integrations/google/sheets/${encodeURIComponent(spreadsheetId)}/import`,
        {
          method: "POST",
          body: data || {},
        }
      ),
    // Google Slides
    listSlides: (params?: { q?: string; page_size?: number }) =>
      apiFetch<ListResponse<GoogleDocItemOut>>(
        `/api/v1/integrations/google/slides${buildQuery(params)}`
      ),
    readPresentation: (presentationId: string) =>
      apiFetch<GooglePresentationReadOut>(
        `/api/v1/integrations/google/slides/${encodeURIComponent(presentationId)}`
      ),
    createPresentation: (data: GooglePresentationCreateRequest) =>
      apiFetch<GooglePresentationCreateResponse>(
        "/api/v1/integrations/google/slides",
        {
          method: "POST",
          body: data,
        }
      ),
    addSlide: (presentationId: string, data: GoogleSlideAddRequest) =>
      apiFetch<GoogleSlideAddResponse>(
        `/api/v1/integrations/google/slides/${encodeURIComponent(presentationId)}/slides`,
        {
          method: "POST",
          body: data,
        }
      ),
    importPresentationToKb: (
      presentationId: string,
      data?: GooglePresentationImportRequest
    ) =>
      apiFetch<KbDocOut>(
        `/api/v1/integrations/google/slides/${encodeURIComponent(presentationId)}/import`,
        {
          method: "POST",
          body: data || {},
        }
      ),
  },

  mcp: {
    listServers: () =>
      apiFetch<ListResponse<McpServerOut>>("/api/v1/integrations/mcp-servers"),
    createServer: (data: CreateMcpServerRequest) =>
      apiFetch<McpServerOut>("/api/v1/integrations/mcp-servers", {
        method: "POST",
        body: data,
      }),
    updateServer: (id: string, data: Partial<CreateMcpServerRequest>) =>
      apiFetch<McpServerOut>(
        `/api/v1/integrations/mcp-servers/${encodeURIComponent(id)}`,
        {
          method: "PATCH",
          body: data,
        }
      ),
    deleteServer: (id: string) =>
      apiFetch<void>(
        `/api/v1/integrations/mcp-servers/${encodeURIComponent(id)}`,
        { method: "DELETE" }
      ),
    testServer: (id: string) =>
      apiFetch<McpTestResponse>(
        `/api/v1/integrations/mcp-servers/${encodeURIComponent(id)}/test`,
        { method: "POST" }
      ),
    callTool: (
      serverId: string,
      tool_name: string,
      argumentsPayload: Record<string, unknown> = {}
    ) =>
      apiFetch<McpCallToolResponse>(
        `/api/v1/integrations/mcp-servers/${encodeURIComponent(serverId)}/call-tool`,
        {
          method: "POST",
          body: { tool_name, arguments: argumentsPayload },
        }
      ),
    listTokens: () =>
      apiFetch<ListResponse<McpTokenOut>>("/api/v1/integrations/mcp-tokens"),
    getClientConfigs: (token?: string) =>
      apiFetch<McpClientConfigsOut>(
        `/api/v1/integrations/mcp-tokens/client-configs${buildQuery({ token })}`
      ),
    createToken: (data: CreateMcpTokenRequest) =>
      apiFetch<CreateMcpTokenResponse>("/api/v1/integrations/mcp-tokens", {
        method: "POST",
        body: data,
      }),
    revokeToken: (id: string) =>
      apiFetch<void>(
        `/api/v1/integrations/mcp-tokens/${encodeURIComponent(id)}`,
        { method: "DELETE" }
      ),
    getServerInfo: () =>
      apiFetch<GooglyMcpInfoOut>("/mcp/info", { skipAuth: true }),
  },

  assets: {
    uploadFile: async (
      file: File,
      chatId?: string | null,
      source: "upload" | "paste" = "upload"
    ): Promise<ChatAsset> => {
      const formData = new FormData();
      formData.append("file", file);
      if (chatId) formData.append("chat_id", chatId);
      formData.append("source", source);

      const headers = new Headers();
      const token = getAuthToken();
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }

      let response: Response;
      try {
        response = await fetch(`${API_BASE_URL}/api/v1/assets`, {
          method: "POST",
          headers,
          body: formData,
        });
      } catch (err) {
        throw new ApiError(
          0,
          err instanceof Error
            ? `Cannot reach Googly backend (${err.message})`
            : "Network error uploading asset",
          "NETWORK_ERROR"
        );
      }

      if (!response.ok) {
        let detail = `Asset upload failed (${response.status})`;
        let code: string | undefined;
        try {
          const errData = (await response.json()) as Partial<ApiErrorEnvelope>;
          if (errData.detail) detail = String(errData.detail);
          code = errData.code;
        } catch {
          // ignore
        }
        throw new ApiError(response.status, detail, code);
      }

      return (await response.json()) as ChatAsset;
    },
    uploadBase64: (
      dataUrl: string,
      filename = "pasted-image.png",
      chatId?: string | null,
      source: "paste" | "upload" = "paste"
    ) =>
      apiFetch<ChatAsset>("/api/v1/assets", {
        method: "POST",
        body: {
          data_url: dataUrl,
          filename,
          chat_id: chatId || null,
          source,
        },
      }),
    list: (chatId?: string | null, limit = 50) =>
      apiFetch<ListResponse<ChatAsset>>(
        `/api/v1/assets${buildQuery({ chat_id: chatId, limit })}`
      ),
    getDataUrl: (assetId: string) =>
      apiFetch<ChatAssetDataUrlOut>(
        `/api/v1/assets/${encodeURIComponent(assetId)}/data-url`
      ),
    delete: (assetId: string) =>
      apiFetch<void>(`/api/v1/assets/${encodeURIComponent(assetId)}`, {
        method: "DELETE",
      }),
  },

  search: {
    query: (
      q: string,
      scope: SearchScope = "all",
      params?: { space_id?: string; include_chapter?: boolean; limit?: number }
    ) =>
      apiFetch<SearchResultsOut>(
        `/api/v1/search${buildQuery({ q, scope, ...params })}`
      ),
  },
};
