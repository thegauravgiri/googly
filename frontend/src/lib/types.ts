// ============================================================================
// Googly — Authoritative Frontend TypeScript Contracts
// Matches docs/ARCHITECTURE.md Sections 3, 4, 5, 6, and 9.4
// ============================================================================

export type CommunityRole =
  | "community_lead"
  | "technical"
  | "design"
  | "media"
  | "partnerships"
  | "logistics"
  | "volunteer";

export type EvidenceTag = "published" | "organizer_provided" | "draft";
export type KbStatus = "published" | "pending_review" | "archived";
export type RefType = "url" | "google_doc" | "drive" | "note" | "asset";
export type MemoryScope = "user" | "global";
export type ShareMode =
  | "private"
  | "workspace_view"
  | "workspace_collab"
  | "link_view";
export type CollaboratorPermission = "view" | "edit";
export type MessageRole = "user" | "assistant" | "system";
export type McpTransport = "streamable_http" | "sse" | "stdio";
export type CredentialSource =
  | "byok"
  | "vertex_oauth"
  | "workspace_key"
  | "env_fallback"
  | "none";

export type AllowedGeminiModel =
  | "gemini-4-neon"
  | "gemini-4-hydrogen"
  | "gemini-4-carbon"
  | "gemini-4-argon"
  | "gemini-3.8-flash";

export interface ListResponse<T> {
  items: T[];
  total: number;
}

export interface ApiErrorEnvelope {
  detail: string;
  code?: string;
}

// ----------------------------------------------------------------------------
// Health
// ----------------------------------------------------------------------------
export interface HealthOut {
  status: string;
  version: string;
  database: string;
  default_model: AllowedGeminiModel;
  antigravity_available: boolean;
}

// ----------------------------------------------------------------------------
// Users & Auth (§5.3)
// ----------------------------------------------------------------------------
export interface UserOut {
  id: string;
  email: string;
  full_name: string;
  community_role: CommunityRole;
  avatar_color: string;
  is_admin: boolean;
  has_byok_key: boolean;
  byok_gemini_key_masked?: string | null;
  google_connected: boolean;
  google_email: string | null;
  vertex_enabled: boolean;
  created_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: "bearer";
  user: UserOut;
}

export interface RegisterRequest {
  email: string;
  password: string;
  full_name: string;
  community_role?: CommunityRole;
  invite_token?: string | null;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface UpdateProfileRequest {
  full_name?: string;
  avatar_color?: string;
}

// ----------------------------------------------------------------------------
// Invites & Team (§5.4)
// ----------------------------------------------------------------------------
export type InviteStatus = "pending" | "accepted" | "expired";

export interface InviteOut {
  id: string;
  token: string;
  invite_url: string;
  email: string | null;
  community_role: CommunityRole;
  created_by_id: string | null;
  accepted_by_id: string | null;
  expires_at: string;
  created_at: string;
  status: InviteStatus;
}

export interface CreateInviteRequest {
  email?: string | null;
  community_role: CommunityRole;
  expires_in_days?: number;
}

export interface InviteVerifyOut {
  valid: boolean;
  email: string | null;
  community_role: CommunityRole;
  workspace_name: string;
  expires_at: string;
  invited_by_name?: string | null;
}

export interface UpdateTeamMemberRequest {
  community_role?: CommunityRole;
  is_admin?: boolean;
}

// ----------------------------------------------------------------------------
// Settings & Models (§5.5)
// ----------------------------------------------------------------------------
export interface ModelDescriptor {
  id: AllowedGeminiModel;
  label: string;
  tier: "flagship" | "balanced" | "efficiency" | "deep" | "fast";
  description: string;
}

export interface ModelsListResponse {
  items: ModelDescriptor[];
  default_model: AllowedGeminiModel;
  prohibited_prefixes: string[];
}

export interface WorkspaceSettingsOut {
  workspace_name: string;
  has_workspace_gemini_key: boolean;
  workspace_gemini_key_masked: string | null;
  default_model: AllowedGeminiModel;
  google_client_id: string | null;
  has_google_client_secret: boolean;
  google_redirect_uri: string | null;
  vertex_project_id: string | null;
  vertex_location: string;
  antigravity_enabled: boolean;
  antigravity_sdk_installed: boolean;
  active_credential_source: CredentialSource;
  updated_at: string;
}

export interface UpdateWorkspaceSettingsRequest {
  workspace_name?: string;
  workspace_gemini_key?: string;
  default_model?: AllowedGeminiModel;
  google_client_id?: string;
  google_client_secret?: string;
  google_redirect_uri?: string;
  vertex_project_id?: string;
  vertex_location?: string;
  antigravity_enabled?: boolean;
}

export interface UpdateMyAiSettingsRequest {
  byok_gemini_key?: string;
  vertex_enabled?: boolean;
}

export interface TestAiCredentialResponse {
  ok: boolean;
  source: CredentialSource;
  latency_ms: number;
  detail: string;
}

export type EventSpaceStatus = "active" | "archived";

export interface EventSpaceOut {
  id: string;
  slug: string;
  name: string;
  description: string;
  event_dates: string;
  venue: string;
  brand_guidelines_md: string;
  accent_color: string;
  status: EventSpaceStatus | string;
  is_default: boolean;
  created_by_id: string | null;
  kb_count: number;
  chat_count: number;
  memory_count: number;
  reference_count: number;
  created_at: string;
  updated_at: string;
}

export interface EventSpaceListOut {
  items: EventSpaceOut[];
  total: number;
}

export interface EventSpaceCreateRequest {
  name: string;
  slug?: string | null;
  description?: string;
  event_dates?: string;
  venue?: string;
  brand_guidelines_md?: string;
  accent_color?: string;
  status?: EventSpaceStatus;
  is_default?: boolean;
}

export interface EventSpaceUpdateRequest {
  name?: string;
  description?: string;
  event_dates?: string;
  venue?: string;
  brand_guidelines_md?: string;
  accent_color?: string;
  status?: EventSpaceStatus;
  is_default?: boolean;
}

// ----------------------------------------------------------------------------
// Knowledge Base & Revisions (§5.6)
// ----------------------------------------------------------------------------
export interface KbDocOut {
  id: string;
  slug: string;
  title: string;
  category: string;
  evidence_tag: EvidenceTag;
  status: KbStatus;
  has_draft?: boolean;
  draft_title?: string | null;
  draft_content_md?: string | null;
  content_md: string;
  tags: string[];
  source_path: string | null;
  google_doc_id: string | null;
  event_space_id?: string | null;
  has_embedding?: boolean;
  embedding_model?: string | null;
  version: number;
  created_by_id: string | null;
  updated_by_id: string | null;
  created_at: string;
  updated_at: string;
}

export type KbDocumentOut = KbDocOut;

export interface KbListResponse extends ListResponse<KbDocOut> {
  pending_review_count: number;
  search_mode?: "hybrid" | "lexical";
}

export type KbListOut = KbListResponse;

export interface KbReindexResponse {
  model: string;
  dimensions: number;
  indexed: number;
  skipped: number;
  failed: number;
  total_checked: number;
}

export interface CreateKbDocRequest {
  title: string;
  slug?: string;
  category?: string;
  evidence_tag?: EvidenceTag;
  status?: KbStatus;
  content_md: string;
  tags?: string[];
  source_path?: string | null;
  event_space_id?: string | null;
  change_note?: string;
}

export interface UpdateKbDocRequest {
  title?: string;
  category?: string;
  evidence_tag?: EvidenceTag;
  status?: KbStatus;
  content_md?: string;
  tags?: string[];
  event_space_id?: string | null;
  change_note?: string;
}

export interface KbRevisionOut {
  id: string;
  doc_id: string;
  version: number;
  content_md: string;
  change_note: string;
  edited_by_id: string | null;
  edited_by_name?: string | null;
  created_at: string;
}

// ----------------------------------------------------------------------------
// Skills (§5.7)
// ----------------------------------------------------------------------------
export interface SkillOut {
  id: string;
  slug: string;
  name: string;
  description: string;
  role_tags: CommunityRole[];
  content_md: string;
  is_builtin: boolean;
  event_space_id?: string | null;
  created_by_id: string | null;
  updated_at: string;
}

export interface CreateSkillRequest {
  slug: string;
  name: string;
  description?: string;
  role_tags?: CommunityRole[];
  content_md: string;
  event_space_id?: string | null;
}

export interface UpdateSkillRequest {
  name?: string;
  description?: string;
  role_tags?: CommunityRole[];
  content_md?: string;
  event_space_id?: string | null;
}

// ----------------------------------------------------------------------------
// References (§5.8)
// ----------------------------------------------------------------------------
export interface ReferenceOut {
  id: string;
  title: string;
  url: string | null;
  ref_type: RefType;
  summary: string;
  content_snippet: string;
  tags: string[];
  created_by_id: string | null;
  promoted_kb_id: string | null;
  event_space_id?: string | null;
  created_at: string;
}

export interface CreateReferenceRequest {
  title: string;
  url?: string | null;
  ref_type?: RefType;
  summary?: string;
  content_snippet?: string;
  tags?: string[];
  event_space_id?: string | null;
}

export interface UpdateReferenceRequest {
  title?: string;
  url?: string | null;
  ref_type?: RefType;
  summary?: string;
  content_snippet?: string;
  tags?: string[];
  event_space_id?: string | null;
}

export interface PromoteReferenceRequest {
  title?: string;
  category?: string;
  evidence_tag?: EvidenceTag;
  event_space_id?: string | null;
}

export interface PromoteReferenceResponse {
  reference: ReferenceOut;
  kb_document: KbDocOut;
}

// ----------------------------------------------------------------------------
// Memories (§5.9)
// ----------------------------------------------------------------------------
export interface MemoryOut {
  id: string;
  scope: MemoryScope;
  owner_id: string | null;
  category: string;
  content: string;
  source_chat_id: string | null;
  event_space_id?: string | null;
  pinned: boolean;
  created_at: string;
  updated_at: string;
}

export interface CreateMemoryRequest {
  scope?: MemoryScope;
  category?: string;
  content: string;
  source_chat_id?: string | null;
  event_space_id?: string | null;
  pinned?: boolean;
}

export interface UpdateMemoryRequest {
  category?: string;
  content?: string;
  event_space_id?: string | null;
  pinned?: boolean;
}

export interface PromoteMemoryRequest {
  category?: string;
  event_space_id?: string | null;
  pinned?: boolean;
}

export interface ImportSkillMarkdownRequest {
  content_md: string;
  slug?: string | null;
  role_tags?: CommunityRole[];
  event_space_id?: string | null;
}

export interface PromoteMessageToKbRequest {
  title?: string | null;
  slug?: string | null;
  category?: string;
  evidence_tag?: EvidenceTag;
  tags?: string[];
  event_space_id?: string | null;
}

export interface SaveMessageAsMemoryRequest {
  scope?: MemoryScope;
  category?: string;
  content?: string | null;
  event_space_id?: string | null;
  pinned?: boolean;
}

// ----------------------------------------------------------------------------
// Chats, Messages, Citations, Tool Calls, SSE & Sharing (§5.10)
// ----------------------------------------------------------------------------
export interface CitationOut {
  doc_id: string;
  slug: string;
  title: string;
  evidence_tag: EvidenceTag;
  excerpt?: string;
  score?: number;
  kb_url?: string;
  source_url?: string | null;
  google_doc_id?: string | null;
}

export interface ToolCallOut {
  id: string;
  name: string;
  source: string;
  args: Record<string, unknown>;
  result?: unknown;
  duration_ms?: number;
  status: "running" | "ok" | "error";
}

export type ChatAssetSource = "upload" | "paste" | "generated" | string;

export interface ChatAsset {
  id: string;
  chat_id?: string | null;
  owner_id?: string | null;
  event_space_id?: string | null;
  filename: string;
  mime_type: string;
  source: ChatAssetSource;
  prompt?: string | null;
  width: number;
  height: number;
  size_bytes: number;
  url: string;
  created_at: string;
}

export interface MessageAttachment {
  id: string;
  url: string;
  filename: string;
  mime_type: string;
  width?: number;
  height?: number;
  source?: ChatAssetSource;
}

export interface ChatAssetDataUrlOut {
  id: string;
  mime_type: string;
  data_url: string;
}

export interface ChatArtifact {
  id: string;
  artifact_id?: string;
  chat_id: string;
  message_id?: string | null;
  owner_id?: string | null;
  title: string;
  artifact_type: string;
  width: number;
  height: number;
  html_code: string;
  asset_ids: string[];
  version: number;
  created_at: string;
}

export interface MessageOut {
  id: string;
  chat_id: string;
  sender_id: string | null;
  sender_name?: string | null;
  role: MessageRole;
  content: string;
  tool_calls: ToolCallOut[];
  citations: CitationOut[];
  attachments?: MessageAttachment[];
  artifacts?: ChatArtifact[];
  created_at: string;
}

export interface CollaboratorOut {
  id: string;
  user_id: string;
  full_name: string;
  email: string;
  community_role: CommunityRole;
  avatar_color: string;
  permission: CollaboratorPermission;
  added_at: string;
}

export interface ChatOut {
  id: string;
  title: string;
  owner_id: string;
  owner_name?: string | null;
  model: AllowedGeminiModel;
  active_skill_ids: string[];
  active_mcp_ids: string[];
  share_mode: ShareMode;
  share_slug: string | null;
  event_space_id?: string | null;
  collaborator_count?: number;
  can_edit: boolean;
  created_at: string;
  updated_at: string;
}

export interface ChatDetailOut extends ChatOut {
  messages: MessageOut[];
  collaborators: CollaboratorOut[];
}

export interface CreateChatRequest {
  title?: string;
  model?: AllowedGeminiModel;
  active_skill_ids?: string[];
  active_mcp_ids?: string[];
  event_space_id?: string | null;
}

export interface UpdateChatRequest {
  title?: string;
  model?: AllowedGeminiModel;
  active_skill_ids?: string[];
  active_mcp_ids?: string[];
  event_space_id?: string | null;
}

export interface StreamMessageRequest {
  content: string;
  model?: AllowedGeminiModel;
  active_skill_ids?: string[];
  active_mcp_ids?: string[];
  use_kb_grounding?: boolean;
  referenced_doc_ids?: string[];
  attachment_asset_ids?: string[];
}

export interface ShareConfigRequest {
  share_mode: ShareMode;
  regenerate_slug?: boolean;
}

export interface ShareConfigResponse {
  share_mode: ShareMode;
  share_slug: string | null;
  share_url: string | null;
}

export type ChatSseEvent =
  | { event: "user_message"; data: { message: MessageOut } }
  | { event: "meta"; data: Record<string, unknown> }
  | {
      event: "status";
      data: {
        stage:
          | "retrieving_kb"
          | "loading_skills"
          | "thinking"
          | "calling_tool"
          | "streaming"
          | string;
        label: string;
      };
    }
  | { event: "citations"; data: { citations: CitationOut[] } }
  | {
      event: "tool_call" | "tool_start";
      data: {
        id: string;
        name: string;
        source?: string;
        args?: Record<string, unknown>;
      };
    }
  | {
      event: "tool_result";
      data: {
        id: string;
        name: string;
        source?: string;
        result: unknown;
        duration_ms?: number;
        status?: "ok" | "error";
      };
    }
  | { event: "asset_created"; data: ChatAsset }
  | { event: "artifact_created"; data: ChatArtifact }
  | { event: "thought"; data: { delta: string } }
  | { event: "token"; data: { delta: string } }
  | {
      event: "done";
      data: {
        message: MessageOut;
        chat_title?: string;
        model?: AllowedGeminiModel;
      };
    }
  | { event: "error"; data: { message: string; code?: string } };

// ----------------------------------------------------------------------------
// Google OAuth2, Docs & Drive (§5.11)
// ----------------------------------------------------------------------------
export interface GoogleStatusOut {
  oauth_configured: boolean;
  connected: boolean;
  google_email: string | null;
  scopes: string[];
  vertex_enabled: boolean;
  vertex_project_id: string | null;
}

export interface GoogleDocItemOut {
  file_id: string;
  name: string;
  web_view_link: string;
  modified_time: string;
  linked_kb_id: string | null;
}

export interface GoogleDocImportRequest {
  category?: string;
  evidence_tag?: EvidenceTag;
  tags?: string[];
  event_space_id?: string | null;
}

export interface GoogleSheetImportRequest {
  range_a1?: string;
  category?: string;
  evidence_tag?: EvidenceTag;
  tags?: string[];
  event_space_id?: string | null;
}

export interface GooglePresentationImportRequest {
  category?: string;
  evidence_tag?: EvidenceTag;
  tags?: string[];
  event_space_id?: string | null;
}

export interface GoogleDocExportRequest {
  kb_doc_id?: string;
  title?: string;
  content_md?: string;
  folder_id?: string | null;
}

export interface GoogleDocExportResponse {
  file_id: string;
  name: string;
  web_view_link: string;
  kb_doc_id: string | null;
}

export interface GoogleDocUpdateRequest {
  content_text?: string | null;
  replace_text?: string | null;
  with_text?: string | null;
  match_case?: boolean;
}

export interface GoogleDocUpdateResponse {
  file_id: string;
  updated: boolean;
  mode: string;
  occurrences_changed: number;
  web_view_link: string | null;
}

export interface GoogleDocsSyncItemOut {
  kb_doc_id: string;
  slug: string;
  title: string;
  file_id: string;
  version?: number | null;
  error?: string | null;
}

export interface GoogleDocsSyncAllResponse {
  checked: number;
  updated: GoogleDocsSyncItemOut[];
  unchanged: GoogleDocsSyncItemOut[];
  errors: GoogleDocsSyncItemOut[];
}

export interface GoogleSheetTabInfoOut {
  sheet_id: number | null;
  title: string;
  row_count: number | null;
  column_count: number | null;
}

export interface GoogleSheetReadOut {
  spreadsheet_id: string;
  title: string;
  web_view_link: string | null;
  sheets: GoogleSheetTabInfoOut[];
  range: string;
  values: string[][];
  row_count: number;
  col_count: number;
  markdown_table: string;
}

export interface GoogleSheetCreateRequest {
  title: string;
  headers?: string[];
  rows?: unknown[][];
  sheet_title?: string;
}

export interface GoogleSheetCreateResponse {
  spreadsheet_id: string;
  file_id: string;
  title: string;
  sheet_title: string;
  web_view_link: string | null;
  rows_written: number;
}

export interface GoogleSheetAppendRequest {
  range_a1?: string;
  rows: unknown[][];
}

export interface GoogleSheetAppendResponse {
  spreadsheet_id: string;
  updated_range: string;
  updated_rows: number;
  updated_cells: number;
}

export interface GoogleSheetUpdateValuesRequest {
  range_a1: string;
  values: unknown[][];
}

export interface GoogleSheetUpdateValuesResponse {
  spreadsheet_id: string;
  updated_range: string;
  updated_rows: number;
  updated_columns: number;
  updated_cells: number;
}

export interface GoogleSlideContentOut {
  slide_number: number;
  object_id: string;
  title: string;
  body_texts: string[];
  speaker_notes: string;
}

export interface GooglePresentationReadOut {
  presentation_id: string;
  title: string;
  web_view_link: string | null;
  slide_count: number;
  slides: GoogleSlideContentOut[];
  content_md: string;
}

export interface GoogleSlideSpec {
  title: string;
  body?: string;
  notes?: string;
}

export interface GooglePresentationCreateRequest {
  title: string;
  slides?: GoogleSlideSpec[];
}

export interface GooglePresentationCreateResponse {
  presentation_id: string;
  file_id: string;
  title: string;
  web_view_link: string | null;
  slides_created: number;
}

export interface GoogleSlideAddRequest {
  title: string;
  body?: string;
  speaker_notes?: string;
}

export interface GoogleSlideAddResponse {
  presentation_id: string;
  slide_object_id: string;
  title: string;
  added: boolean;
  notes_added: boolean;
  web_view_link: string | null;
}

// ----------------------------------------------------------------------------
// External MCP Servers & App MCP Tokens (§5.12 & §6)
// ----------------------------------------------------------------------------
export interface McpToolDescriptor {
  name: string;
  description: string;
  input_schema?: Record<string, unknown>;
  inputSchema?: Record<string, unknown>;
  required_scope?: string;
}

export interface McpServerOut {
  id: string;
  name: string;
  transport: McpTransport;
  endpoint_url: string | null;
  command: { command: string; args?: string[] } | null;
  has_headers: boolean;
  enabled: boolean;
  tools: McpToolDescriptor[];
  last_checked_at: string | null;
  last_status: string | null;
  created_by_id: string | null;
  created_at: string;
}

export interface CreateMcpServerRequest {
  name: string;
  transport: McpTransport;
  endpoint_url?: string | null;
  command?: { command: string; args?: string[] } | null;
  headers?: Record<string, string> | null;
  enabled?: boolean;
}

export interface McpTestResponse {
  ok: boolean;
  latency_ms: number;
  status: string;
  tools: McpToolDescriptor[];
  error: string | null;
}

export interface McpCallToolResponse {
  ok: boolean;
  server_id: string;
  tool_name: string;
  result: unknown;
  error: string | null;
}

export interface McpClientConfigsOut {
  mcp_endpoint: string;
  antigravity_cli: {
    cli_command: string;
    config_path: string;
    config_json: Record<string, unknown>;
  };
  claude_code: {
    cli_command: string;
    config_path: string;
    config_json: Record<string, unknown>;
  };
  cursor: {
    config_path: string;
    config_json: Record<string, unknown>;
  };
}

export interface McpTokenOut {
  id: string;
  name: string;
  token_prefix: string;
  scopes: string[];
  last_used_at: string | null;
  revoked_at: string | null;
  created_at: string;
}

export interface CreateMcpTokenRequest {
  name: string;
  scopes?: string[];
}

export interface CreateMcpTokenResponse {
  token: McpTokenOut;
  raw_token: string;
}

export interface GooglyMcpInfoOut {
  name: string;
  title: string;
  version: string;
  protocol_version: string;
  transport: string;
  endpoint: string;
  auth: { type: string; token_prefix: string };
  tools: McpToolDescriptor[];
}

// ----------------------------------------------------------------------------
// Social Studio Designs (§5.13 & §9.4)
// ----------------------------------------------------------------------------
export type SocialTemplateId =
  | "speaker_spotlight"
  | "event_promo"
  | "countdown"
  | "quote_card"
  | "workshop_banner"
  | "sponsor_spotlight";

export type SocialAspectRatio = "1:1" | "4:5" | "16:9" | "9:16" | "1.91:1";
export type SocialThemeId = "dark_blocky_devfest" | "neo_tactile_blueprint";

export interface SocialDesignConfig {
  event_title: string;
  badge_pill: string;
  headline: string;
  subtitle: string;
  topic_label: string;
  topic_body: string;
  time_text: string;
  date_text: string;
  venue_text: string;
  room_code: string;
  audience_tags: string[];
  cta_text: string;
  image_url: string | null;
  image_zoom: number;
  image_offset_x: number;
  image_offset_y: number;
  countdown_number: string;
  countdown_label: string;
  sponsor_tier: string;
}

export interface SocialGeneratedCopy {
  caption_en?: string;
  caption_ne?: string;
  hashtags?: string[];
  citations?: CitationOut[];
  has_draft_warning?: boolean;
  warning_note?: string | null;
}

export interface SocialDesignOut {
  id: string;
  title: string;
  template_id: SocialTemplateId;
  aspect_ratio: SocialAspectRatio;
  theme_id: SocialThemeId;
  config: SocialDesignConfig;
  generated_copy: SocialGeneratedCopy;
  preview_data_url: string | null;
  created_by_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface GenerateSocialDesignRequest {
  prompt: string;
  template_id?: SocialTemplateId;
  aspect_ratio?: SocialAspectRatio;
  theme_id?: SocialThemeId;
  model?: AllowedGeminiModel;
  include_nepali_caption?: boolean;
}

export interface GenerateSocialDesignResponse {
  title: string;
  template_id: SocialTemplateId;
  aspect_ratio: SocialAspectRatio;
  theme_id: SocialThemeId;
  config: SocialDesignConfig;
  generated_copy: SocialGeneratedCopy;
}

export interface SocialAssetOut {
  filename: string;
  url: string;
  size_bytes: number;
  mime_type: string;
  source: string;
}

export interface SocialPresetsOut {
  templates: Array<{
    id: SocialTemplateId;
    name: string;
    description: string;
    default_aspect_ratio: SocialAspectRatio;
  }>;
  themes: Array<{
    id: SocialThemeId;
    name: string;
    description: string;
    palette: Record<string, unknown>;
  }>;
  aspect_ratios: Array<{
    id: SocialAspectRatio;
    label: string;
    width: number;
    height: number;
  }>;
}

// ----------------------------------------------------------------------------
// Global Command Palette Search (§5.14)
// ----------------------------------------------------------------------------
export type SearchScope =
  | "all"
  | "kb"
  | "skills"
  | "chats"
  | "references"
  | "designs"
  | "memories";

export interface SearchResultsOut {
  kb: Array<{
    id: string;
    slug: string;
    title: string;
    category: string;
    evidence_tag: EvidenceTag;
    status: KbStatus;
    event_space_id?: string | null;
  }>;
  skills: Array<{
    id: string;
    slug: string;
    name: string;
    description: string;
    role_tags: CommunityRole[];
    event_space_id?: string | null;
  }>;
  chats: Array<{
    id: string;
    title: string;
    share_mode: ShareMode;
    event_space_id?: string | null;
    updated_at: string;
  }>;
  references: Array<{
    id: string;
    title: string;
    url: string | null;
    ref_type: RefType;
    event_space_id?: string | null;
  }>;
  designs: Array<{
    id: string;
    title: string;
    template_id: SocialTemplateId;
    aspect_ratio: SocialAspectRatio;
  }>;
  memories?: Array<{
    id: string;
    scope: MemoryScope;
    category: string;
    content: string;
    pinned: boolean;
    event_space_id?: string | null;
  }>;
}

// ----------------------------------------------------------------------------
// Static Fallback Model Catalog (Dec 1, 2026 Policy)
// ----------------------------------------------------------------------------
export const DEFAULT_GEMINI_MODELS: ModelDescriptor[] = [
  {
    id: "gemini-4-neon",
    label: "Gemini 4 Neon",
    tier: "flagship",
    description: "Flagship reasoning & multi-step planning",
  },
  {
    id: "gemini-4-hydrogen",
    label: "Gemini 4 Hydrogen",
    tier: "balanced",
    description: "Balanced speed & deep technical accuracy (Default)",
  },
  {
    id: "gemini-4-carbon",
    label: "Gemini 4 Carbon",
    tier: "efficiency",
    description: "High-throughput structured drafting & studio copy",
  },
  {
    id: "gemini-4-argon",
    label: "Gemini 4 Argon",
    tier: "deep",
    description: "Deep analysis & long-context KB audits",
  },
  {
    id: "gemini-3.8-flash",
    label: "Gemini 3.8 Flash",
    tier: "fast",
    description: "Ultra-fast Q&A, lookups & lightweight edits",
  },
];
