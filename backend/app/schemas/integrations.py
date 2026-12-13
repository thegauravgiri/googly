from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from app.schemas.common import GooglyBaseModel

McpTransportLiteral = Literal["streamable_http", "sse", "stdio"]
SocialTemplateLiteral = Literal[
    "speaker_spotlight",
    "event_promo",
    "countdown",
    "quote_card",
    "workshop_banner",
    "sponsor_spotlight",
]
SocialAspectRatioLiteral = Literal["1:1", "4:5", "16:9", "9:16", "1.91:1"]
SocialThemeLiteral = Literal["dark_blocky_devfest", "neo_tactile_blueprint"]


# --- Google OAuth2 & Docs/Drive ---


class GoogleStatusOut(GooglyBaseModel):
    oauth_configured: bool
    connected: bool
    google_email: str | None = None
    scopes: list[str] = Field(default_factory=list)
    vertex_enabled: bool = False
    vertex_project_id: str | None = None


class GoogleAuthorizeRequest(GooglyBaseModel):
    include_vertex_scope: bool = False
    force_consent: bool = False


class GoogleAuthorizeResponse(GooglyBaseModel):
    authorize_url: str


class GoogleDocItem(GooglyBaseModel):
    file_id: str
    name: str
    web_view_link: str | None = None
    modified_time: str | None = None
    linked_kb_id: str | None = None


class GoogleDocsListOut(GooglyBaseModel):
    items: list[GoogleDocItem]
    total: int


class GoogleDocImportRequest(GooglyBaseModel):
    category: str = "Event Operations"
    evidence_tag: Literal["published", "organizer_provided", "draft"] = "organizer_provided"
    tags: list[str] = Field(default_factory=lambda: ["google-doc"])
    event_space_id: str | None = Field(default=None, max_length=128)


class GoogleLinkImportRequest(GooglyBaseModel):
    url: str = Field(min_length=10, max_length=2000)
    tags: list[str] = Field(default_factory=list)
    event_space_id: str | None = Field(default=None, max_length=128)


class GoogleDocExportRequest(GooglyBaseModel):
    kb_doc_id: str | None = None
    title: str | None = None
    content_md: str | None = None
    folder_id: str | None = None


class GoogleDocExportResponse(GooglyBaseModel):
    file_id: str
    name: str
    web_view_link: str | None = None
    kb_doc_id: str | None = None


class GoogleDocAppendRequest(GooglyBaseModel):
    text: str = Field(min_length=1)


class GoogleDocAppendResponse(GooglyBaseModel):
    file_id: str
    appended: bool = True


class GoogleDocUpdateRequest(GooglyBaseModel):
    content_text: str | None = None
    replace_text: str | None = None
    with_text: str | None = None
    match_case: bool = False


class GoogleDocUpdateResponse(GooglyBaseModel):
    file_id: str
    updated: bool = True
    mode: str
    occurrences_changed: int = 0
    web_view_link: str | None = None


class GoogleDocsSyncItem(GooglyBaseModel):
    kb_doc_id: str
    slug: str
    title: str
    file_id: str
    version: int | None = None
    error: str | None = None


class GoogleDocsSyncAllResponse(GooglyBaseModel):
    checked: int
    updated: list[GoogleDocsSyncItem] = Field(default_factory=list)
    unchanged: list[GoogleDocsSyncItem] = Field(default_factory=list)
    errors: list[GoogleDocsSyncItem] = Field(default_factory=list)


# --- Google Sheets ---


class GoogleSheetTabInfo(GooglyBaseModel):
    sheet_id: int | None = None
    title: str
    row_count: int | None = None
    column_count: int | None = None


class GoogleSheetReadOut(GooglyBaseModel):
    spreadsheet_id: str
    title: str
    web_view_link: str | None = None
    sheets: list[GoogleSheetTabInfo] = Field(default_factory=list)
    range: str
    values: list[list[str]] = Field(default_factory=list)
    row_count: int = 0
    col_count: int = 0
    markdown_table: str = ""


class GoogleSheetCreateRequest(GooglyBaseModel):
    title: str = Field(min_length=1, max_length=255)
    headers: list[str] | None = None
    rows: list[list[Any]] | None = None
    sheet_title: str = "Sheet1"


class GoogleSheetCreateResponse(GooglyBaseModel):
    spreadsheet_id: str
    file_id: str
    title: str
    sheet_title: str
    web_view_link: str | None = None
    rows_written: int = 0


class GoogleSheetAppendRequest(GooglyBaseModel):
    range_a1: str = "Sheet1!A1"
    rows: list[list[Any]] = Field(min_length=1)


class GoogleSheetAppendResponse(GooglyBaseModel):
    spreadsheet_id: str
    updated_range: str
    updated_rows: int = 0
    updated_cells: int = 0


class GoogleSheetUpdateValuesRequest(GooglyBaseModel):
    range_a1: str = Field(min_length=1)
    values: list[list[Any]] = Field(min_length=1)


class GoogleSheetUpdateValuesResponse(GooglyBaseModel):
    spreadsheet_id: str
    updated_range: str
    updated_rows: int = 0
    updated_columns: int = 0
    updated_cells: int = 0


class GoogleSheetImportRequest(GooglyBaseModel):
    range_a1: str | None = None
    category: str = "Event Operations"
    evidence_tag: Literal["published", "organizer_provided", "draft"] = "organizer_provided"
    tags: list[str] = Field(default_factory=lambda: ["google-sheet"])
    event_space_id: str | None = Field(default=None, max_length=128)


# --- Google Slides ---


class GoogleSlideContentOut(GooglyBaseModel):
    slide_number: int
    object_id: str
    title: str
    body_texts: list[str] = Field(default_factory=list)
    speaker_notes: str = ""


class GooglePresentationReadOut(GooglyBaseModel):
    presentation_id: str
    title: str
    web_view_link: str | None = None
    slide_count: int = 0
    slides: list[GoogleSlideContentOut] = Field(default_factory=list)
    content_md: str = ""


class GoogleSlideSpec(GooglyBaseModel):
    title: str = ""
    body: str = ""
    notes: str = ""


class GooglePresentationCreateRequest(GooglyBaseModel):
    title: str = Field(min_length=1, max_length=255)
    slides: list[GoogleSlideSpec] | None = None


class GooglePresentationCreateResponse(GooglyBaseModel):
    presentation_id: str
    file_id: str
    title: str
    web_view_link: str | None = None
    slides_created: int = 0


class GoogleSlideAddRequest(GooglyBaseModel):
    title: str = Field(min_length=1)
    body: str = ""
    speaker_notes: str = ""


class GoogleSlideAddResponse(GooglyBaseModel):
    presentation_id: str
    slide_object_id: str
    title: str
    added: bool = True
    notes_added: bool = False
    web_view_link: str | None = None


class GooglePresentationImportRequest(GooglyBaseModel):
    category: str = "Event Operations"
    evidence_tag: Literal["published", "organizer_provided", "draft"] = "organizer_provided"
    tags: list[str] = Field(default_factory=lambda: ["google-slides"])
    event_space_id: str | None = Field(default=None, max_length=128)


# --- External MCP Servers & PAT Tokens ---


class McpToolDescriptor(GooglyBaseModel):
    name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)


class McpServerOut(GooglyBaseModel):
    id: str
    name: str
    transport: str
    endpoint_url: str | None = None
    command: dict[str, Any] | None = None
    has_headers: bool = False
    enabled: bool = True
    tools: list[dict[str, Any]] = Field(default_factory=list)
    last_checked_at: datetime | None = None
    last_status: str | None = None
    created_by_id: str | None = None
    created_at: datetime


class McpServerListOut(GooglyBaseModel):
    items: list[McpServerOut]
    total: int


class McpServerCreateRequest(GooglyBaseModel):
    name: str = Field(min_length=1, max_length=120)
    transport: McpTransportLiteral = "streamable_http"
    endpoint_url: str | None = Field(default=None, max_length=1024)
    command: dict[str, Any] | None = None
    headers: dict[str, str] | None = None
    enabled: bool = True


class McpServerUpdateRequest(GooglyBaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    transport: McpTransportLiteral | None = None
    endpoint_url: str | None = Field(default=None, max_length=1024)
    command: dict[str, Any] | None = None
    headers: dict[str, str] | None = None
    enabled: bool | None = None


class McpServerTestResponse(GooglyBaseModel):
    ok: bool
    latency_ms: int
    status: str
    tools: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None


class McpTokenOut(GooglyBaseModel):
    id: str
    name: str
    token_prefix: str
    scopes: list[str] = Field(default_factory=list)
    last_used_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class McpTokenListOut(GooglyBaseModel):
    items: list[McpTokenOut]
    total: int


class McpTokenCreateRequest(GooglyBaseModel):
    name: str = Field(min_length=1, max_length=120)
    scopes: list[str] | None = None


class McpTokenCreateResponse(GooglyBaseModel):
    token: McpTokenOut
    raw_token: str


# --- Social Designs Studio ---


class SocialDesignConfig(GooglyBaseModel):
    event_title: str = "Agents of Change: Buildathon"
    badge_pill: str = "Speaker"
    headline: str = ""
    subtitle: str = ""
    topic_label: str = "Topic:"
    topic_body: str = ""
    time_text: str = "09:00 AM - 05:00 PM"
    date_text: str = "5th December, 2026"
    venue_text: str = "Islington College"
    room_code: str = "LT-04"
    audience_tags: list[str] = Field(default_factory=lambda: ["Builders", "Developers"])
    cta_text: str = "Register at gdg.community.dev/gdg-kathmandu"
    image_url: str | None = None
    image_zoom: float = 1.0
    image_offset_x: float = 0.0
    image_offset_y: float = 0.0
    countdown_number: str = "03"
    countdown_label: str = "DAYS TO GO"
    sponsor_tier: str = "Powered By"


class SocialGeneratedCopy(GooglyBaseModel):
    caption_en: str = ""
    caption_ne: str | None = None
    hashtags: list[str] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    has_draft_warning: bool = False
    warning_note: str | None = None


class SocialDesignOut(GooglyBaseModel):
    id: str
    title: str
    template_id: str
    aspect_ratio: str
    theme_id: str
    config: dict[str, Any] = Field(default_factory=dict)
    generated_copy: dict[str, Any] = Field(default_factory=dict)
    preview_data_url: str | None = None
    created_by_id: str | None = None
    created_at: datetime
    updated_at: datetime


class SocialDesignListOut(GooglyBaseModel):
    items: list[SocialDesignOut]
    total: int


class SocialDesignCreateRequest(GooglyBaseModel):
    title: str = Field(min_length=1, max_length=255)
    template_id: SocialTemplateLiteral = "speaker_spotlight"
    aspect_ratio: SocialAspectRatioLiteral = "4:5"
    theme_id: SocialThemeLiteral = "dark_blocky_devfest"
    config: dict[str, Any] = Field(default_factory=dict)
    generated_copy: dict[str, Any] = Field(default_factory=dict)
    preview_data_url: str | None = None


class SocialDesignUpdateRequest(GooglyBaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    template_id: SocialTemplateLiteral | None = None
    aspect_ratio: SocialAspectRatioLiteral | None = None
    theme_id: SocialThemeLiteral | None = None
    config: dict[str, Any] | None = None
    generated_copy: dict[str, Any] | None = None
    preview_data_url: str | None = None


class SocialDesignGenerateRequest(GooglyBaseModel):
    prompt: str = Field(min_length=3)
    template_id: SocialTemplateLiteral = "speaker_spotlight"
    aspect_ratio: SocialAspectRatioLiteral = "4:5"
    theme_id: SocialThemeLiteral = "dark_blocky_devfest"
    model: str | None = None
    include_nepali_caption: bool = True


class SocialDesignGenerateResponse(GooglyBaseModel):
    title: str
    template_id: str
    aspect_ratio: str
    theme_id: str
    config: dict[str, Any]
    generated_copy: dict[str, Any]
