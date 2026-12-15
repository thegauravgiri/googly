from __future__ import annotations

import os

import base64
import json
import logging
import re
import time
import uuid
from collections.abc import AsyncGenerator
from typing import Any

import httpx
from google.genai import errors as genai_errors
from google.genai import types
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Chat,
    ChatArtifact,
    ChatAsset,
    ChatCollaborator,
    EventSpace,
    KbDocument,
    McpServer,
    Memory,
    Message,
    Reference,
    Skill,
    User,
    ensure_utc,
    utcnow,
)
from app.schemas import MessageOut
from app.security import GooglyError, scrub_secret_from_text, validate_reference_url
from app.services.ai_provider import (
    create_genai_client,
    get_workspace_settings,
    resolve_ai_credentials,
    resolve_validated_model,
)
from app.services.assets_service import generate_image_asset, serialize_chat_asset
from app.services.external_mcp import call_external_mcp_tool, test_external_mcp_server
from app.services.google_docs import (
    add_slide_to_presentation,
    append_google_sheet_rows,
    append_text_to_google_doc,
    create_google_presentation,
    create_google_sheet,
    export_markdown_to_google_doc,
    list_google_docs,
    list_google_sheets,
    list_google_slides,
    read_google_doc_markdown,
    read_google_presentation,
    read_google_sheet,
    sync_all_linked_google_docs,
    update_google_doc,
    update_google_sheet_values,
)
from app.services.google_docs import refresh_linked_docs
from app.services.kb_service import (
    create_kb_document,
    get_kb_doc_by_id_or_slug,
    search_kb_documents,
    slugify,
    update_kb_document,
)
from app.services.memory_service import (
    delete_memory_record,
    is_conversational_message,
    search_memories,
    select_memories_for_context,
    update_memory_record,
    upsert_memory,
)
from app.services.spaces_service import get_active_space_ids

MAX_TOOL_ROUNDS = 8
MAX_HISTORY_MESSAGES = 24
logger = logging.getLogger("googly.orchestrator")
_SAFE_IDENT_RE = re.compile(r"[^a-zA-Z0-9_]+")
_ASSET_URL_RE = re.compile(r"/api/v1/assets/([0-9a-fA-F-]{36})")


def format_sse_event(event: str, data: dict[str, Any]) -> str:
    payload = json.dumps(data, default=str, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


def serialize_message(msg: Message, sender_name: str | None = None) -> dict[str, Any]:
    out = MessageOut(
        id=msg.id,
        chat_id=msg.chat_id,
        sender_id=msg.sender_id,
        sender_name=sender_name,
        role=msg.role,
        content=msg.content,
        tool_calls=msg.tool_calls,
        citations=msg.citations,
        attachments=msg.attachments,
        artifacts=msg.artifacts,
        created_at=ensure_utc(msg.created_at),
    )
    return out.model_dump(mode="json")


def _clean_json_schema(schema: Any) -> dict[str, Any]:
    """Recursively strip JSON Schema meta-keys rejected by Gemini FunctionDeclaration."""
    if not isinstance(schema, dict):
        return {"type": "object", "properties": {}}

    blocked_keys = {"$schema", "$id", "$defs", "definitions", "additionalProperties", "examples"}
    cleaned: dict[str, Any] = {}
    for k, v in schema.items():
        if k in blocked_keys:
            continue
        if k == "properties" and isinstance(v, dict):
            cleaned[k] = {
                str(pk): _clean_json_schema(pv) if isinstance(pv, dict) else {"type": "string"}
                for pk, pv in v.items()
            }
        elif k == "items" and isinstance(v, dict):
            cleaned[k] = _clean_json_schema(v)
        elif isinstance(v, dict):
            cleaned[k] = _clean_json_schema(v)
        else:
            cleaned[k] = v

    if "type" not in cleaned and "properties" in cleaned:
        cleaned["type"] = "object"
    if not cleaned:
        return {"type": "object", "properties": {}}
    return cleaned


def _make_mcp_tool_alias(server_name: str, tool_name: str, used_names: set[str]) -> str:
    srv = _SAFE_IDENT_RE.sub("_", server_name.lower()).strip("_")[:18] or "srv"
    tl = _SAFE_IDENT_RE.sub("_", tool_name).strip("_")[:36] or "tool"
    base = f"mcp__{srv}__{tl}"[:64]
    candidate = base
    idx = 2
    while candidate in used_names:
        suffix = f"_{idx}"
        candidate = f"{base[: 64 - len(suffix)]}{suffix}"
        idx += 1
    used_names.add(candidate)
    return candidate


def _infer_chat_title(user_prompt: str) -> str:
    first_line = (user_prompt or "").strip().splitlines()[0].strip()
    cleaned = re.sub(r"\s+", " ", first_line)
    if len(cleaned) <= 68:
        return cleaned or "New Chat"
    return cleaned[:65].rstrip() + "..."


def _builtin_function_declarations(
    google_connected: bool,
    *,
    use_kb_grounding: bool = True,
) -> list[types.FunctionDeclaration]:
    decls: list[types.FunctionDeclaration] = []
    if use_kb_grounding:
        decls.extend(
            [
                types.FunctionDeclaration(
                    name="search_knowledge_base",
                    description=(
                        "Search published Knowledge Base documents using Hybrid BM25 + Gemini Embeddings. "
                        "ONLY call this when the conversation needs workspace, chapter, or event-specific "
                        "knowledge (schedules, venues, speakers, policies, deliverables). Do NOT call for "
                        "greetings, small talk, or general questions."
                    ),
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Search query keywords or phrase"},
                            "include_pending": {
                                "type": "boolean",
                                "description": "Include pending/draft proposals (default false)",
                            },
                            "limit": {"type": "integer", "description": "Max hits (1-15, default 6)"},
                        },
                        "required": ["query"],
                    },
                ),
                types.FunctionDeclaration(
                    name="get_kb_document",
                    description="Read the full Markdown content of a Knowledge Base document by UUID or slug.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "id_or_slug": {"type": "string", "description": "Document UUID or slug"},
                        },
                        "required": ["id_or_slug"],
                    },
                ),
            ]
        )
    decls.extend(
        [
        types.FunctionDeclaration(
            name="propose_kb_update",
            description=(
                "Create a new Knowledge Base document or update an existing one by slug. "
                "For non-admin organizers, changes are saved safely as pending_review proposals."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "slug": {"type": "string", "description": "URL-safe document slug"},
                    "title": {"type": "string", "description": "Document title"},
                    "content_md": {"type": "string", "description": "Full Markdown content"},
                    "category": {"type": "string", "description": "KB category"},
                    "evidence_tag": {
                        "type": "string",
                        "enum": ["published", "organizer_provided", "draft"],
                    },
                    "tags": {"type": "array", "items": {"type": "string"}},
                    "change_note": {"type": "string", "description": "Summary of the edit"},
                },
                "required": ["slug", "title", "content_md"],
            },
        ),
        types.FunctionDeclaration(
            name="save_user_memory",
            description=(
                "Save or update a durable personal memory or preference scoped privately to the current organizer. "
                "Automatically deduplicates similar memories; never save secrets or raw API keys."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Concise memory statement"},
                    "category": {"type": "string", "description": "e.g., preference, general, workflow"},
                    "pinned": {"type": "boolean", "description": "Pin to always include in system prompt"},
                },
                "required": ["content"],
            },
        ),
        types.FunctionDeclaration(
            name="save_global_memory",
            description=(
                "Save or update a shared workspace-wide global memory or decision (requires admin role). "
                "Automatically deduplicates similar memories; never save secrets or raw API keys."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "content": {"type": "string", "description": "Concise workspace guardrail or decision"},
                    "category": {
                        "type": "string",
                        "description": "e.g., guardrail, open_decision, resolved_decision, general",
                    },
                    "pinned": {"type": "boolean", "description": "Pin globally for all organizers"},
                },
                "required": ["content"],
            },
        ),
        types.FunctionDeclaration(
            name="search_memories",
            description="Recall relevant personal or workspace memories using hybrid semantic + keyword search.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Topic or phrase to recall from memory"},
                    "scope": {
                        "type": "string",
                        "enum": ["all", "user", "global"],
                        "description": "Optional scope filter (default all)",
                    },
                    "limit": {"type": "integer", "description": "Max memories to return (1-15, default 6)"},
                },
                "required": ["query"],
            },
        ),
        types.FunctionDeclaration(
            name="update_memory",
            description="Update an existing memory in place by ID when a preference, fact, or decision changes.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "memory_id": {"type": "string", "description": "Memory UUID from context or search_memories"},
                    "content": {"type": "string", "description": "Updated memory statement"},
                    "category": {"type": "string", "description": "Optional updated category"},
                    "pinned": {"type": "boolean", "description": "Optional updated pin state"},
                },
                "required": ["memory_id", "content"],
            },
        ),
        types.FunctionDeclaration(
            name="delete_memory",
            description="Forget/delete an outdated, incorrect, or contradicted memory by its ID.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "memory_id": {"type": "string", "description": "Memory UUID to remove"},
                },
                "required": ["memory_id"],
            },
        ),
        types.FunctionDeclaration(
            name="add_reference",
            description="Save a verified URL, Google Doc link, Drive link, or organizer note to the References Collector.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "url": {"type": "string"},
                    "ref_type": {
                        "type": "string",
                        "enum": ["url", "google_doc", "drive", "note", "asset"],
                    },
                    "summary": {"type": "string"},
                    "content_snippet": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["title"],
            },
        ),
        types.FunctionDeclaration(
            name="list_references",
            description="List or search saved organizer References (links, forms, docs, notes).",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "ref_type": {"type": "string"},
                    "tag": {"type": "string"},
                    "limit": {"type": "integer"},
                },
            },
        ),
        types.FunctionDeclaration(
            name="list_skills",
            description="List available GDG Kathmandu SKILL.md playbooks, optionally filtered by role or query.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "role": {"type": "string"},
                    "query": {"type": "string"},
                },
            },
        ),
        types.FunctionDeclaration(
            name="get_skill",
            description="Read the full SKILL.md instructions for a specific skill by slug or UUID.",
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "slug_or_id": {"type": "string"},
                },
                "required": ["slug_or_id"],
            },
        ),
        types.FunctionDeclaration(
            name="generate_image",
            description=(
                "Generate or edit/remix a bespoke image (background, illustration, graphic, or photo remix) "
                "using Gemini image generation (gemini-nano-banana-3). Saves the image as a reusable chat asset "
                "and returns its exact `/api/v1/assets/{id}` URL for embedding in HTML/CSS artifacts."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "prompt": {
                        "type": "string",
                        "description": "Detailed visual prompt describing the image to generate or edit instructions",
                    },
                    "aspect_ratio": {
                        "type": "string",
                        "enum": ["1:1", "4:5", "3:4", "4:3", "16:9", "9:16", "3:2", "2:3"],
                        "description": "Target aspect ratio (default '1:1')",
                    },
                    "reference_asset_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional ChatAsset UUIDs from this chat to edit, style-transfer, or remix",
                    },
                    "filename": {
                        "type": "string",
                        "description": "Optional descriptive filename (e.g., 'devfest-stage-bg.png')",
                    },
                },
                "required": ["prompt"],
            },
        ),
        types.FunctionDeclaration(
            name="render_html_artifact",
            description=(
                "Render and save a live, versioned self-contained HTML5/CSS visual artifact (social post, "
                "poster, speaker spotlight card, carousel slide, banner, or infographic) directly in Chat. "
                "Reference pasted, uploaded, or generated images using their `/api/v1/assets/{id}` URLs."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {
                    "title": {
                        "type": "string",
                        "description": "Concise human-readable title for this visual design",
                    },
                    "html_code": {
                        "type": "string",
                        "description": (
                            "Complete self-contained HTML5 + CSS document sized cleanly to width x height px "
                            "using `/api/v1/assets/{id}` URLs for any embedded images."
                        ),
                    },
                    "width": {
                        "type": "integer",
                        "description": "Canvas width in pixels (default 1080; e.g., 1080 or 1200)",
                    },
                    "height": {
                        "type": "integer",
                        "description": "Canvas height in pixels (default 1080; e.g., 1080, 1350, 675, 1920)",
                    },
                    "asset_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Optional list of ChatAsset UUIDs referenced in html_code",
                    },
                },
                "required": ["title", "html_code"],
            },
        ),
        types.FunctionDeclaration(
            name="list_chat_assets",
            description=(
                "List all image assets available in this chat (pasted, uploaded, or AI-generated) "
                "plus recent workspace assets, returning their IDs, dimensions, prompts, and `/api/v1/assets/{id}` URLs."
            ),
            parameters_json_schema={
                "type": "object",
                "properties": {},
            },
        ),
    ]
    )

    if google_connected:
        decls.extend(
            [
                types.FunctionDeclaration(
                    name="list_google_docs",
                    description="List or search Google Docs in the connected organizer's Google Drive.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Optional search term"},
                            "page_size": {"type": "integer", "description": "Max docs (default 15)"},
                        },
                    },
                ),
                types.FunctionDeclaration(
                    name="read_google_doc",
                    description="Read a Google Doc as Markdown by its Google Drive file_id.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "file_id": {"type": "string"},
                        },
                        "required": ["file_id"],
                    },
                ),
                types.FunctionDeclaration(
                    name="create_google_doc",
                    description="Export Markdown content into a newly created Google Doc in the user's Google Drive.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "content_md": {"type": "string"},
                            "kb_doc_id": {"type": "string", "description": "Optional KB doc ID to link"},
                        },
                        "required": ["title", "content_md"],
                    },
                ),
                types.FunctionDeclaration(
                    name="append_google_doc",
                    description="Append text to the end of an existing Google Doc by file_id.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "file_id": {"type": "string"},
                            "text": {"type": "string"},
                        },
                        "required": ["file_id", "text"],
                    },
                ),
                types.FunctionDeclaration(
                    name="update_google_doc",
                    description=(
                        "Update an existing Google Doc by either replacing its entire body text "
                        "(`content_text`) or performing a find-and-replace (`replace_text` -> `with_text`)."
                    ),
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "file_id": {"type": "string", "description": "Google Doc file_id"},
                            "content_text": {
                                "type": "string",
                                "description": "Optional full body text that replaces the existing document body",
                            },
                            "replace_text": {
                                "type": "string",
                                "description": "Optional text to find and replace across the document",
                            },
                            "with_text": {
                                "type": "string",
                                "description": "Replacement text used with replace_text",
                            },
                        },
                        "required": ["file_id"],
                    },
                ),
                types.FunctionDeclaration(
                    name="sync_linked_google_docs",
                    description=(
                        "Sync all Knowledge Base documents linked to Google Docs/Sheets/Slides "
                        "by pulling the latest content and recording new KB revisions if changed."
                    ),
                    parameters_json_schema={
                        "type": "object",
                        "properties": {},
                    },
                ),
                # Google Sheets tools
                types.FunctionDeclaration(
                    name="list_google_sheets",
                    description="List or search Google Sheets spreadsheets in the connected organizer's Google Drive.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Optional search term"},
                            "page_size": {"type": "integer", "description": "Max sheets (default 15)"},
                        },
                    },
                ),
                types.FunctionDeclaration(
                    name="read_google_sheet",
                    description=(
                        "Read tabs, cell values, and a Markdown table preview from a Google Sheet "
                        "by spreadsheet_id and optional A1 range (defaults to first tab A1:Z200)."
                    ),
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "spreadsheet_id": {"type": "string"},
                            "range_a1": {
                                "type": "string",
                                "description": "Optional A1 range e.g. 'Sheet1!A1:F50'",
                            },
                        },
                        "required": ["spreadsheet_id"],
                    },
                ),
                types.FunctionDeclaration(
                    name="create_google_sheet",
                    description="Create a new Google Sheet with optional headers and initial rows.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "title": {"type": "string", "description": "Spreadsheet title"},
                            "sheet_title": {
                                "type": "string",
                                "description": "First tab name (default 'Sheet1')",
                            },
                            "headers": {
                                "type": "array",
                                "items": {"type": "string"},
                                "description": "Optional column headers for row 1",
                            },
                            "rows": {
                                "type": "array",
                                "items": {"type": "array", "items": {"type": "string"}},
                                "description": "Optional initial data rows",
                            },
                        },
                        "required": ["title"],
                    },
                ),
                types.FunctionDeclaration(
                    name="append_google_sheet_rows",
                    description="Append one or more rows to a Google Sheet range using USER_ENTERED formatting.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "spreadsheet_id": {"type": "string"},
                            "range_a1": {
                                "type": "string",
                                "description": "Target A1 range e.g. 'Sheet1!A1'",
                            },
                            "rows": {
                                "type": "array",
                                "items": {"type": "array", "items": {"type": "string"}},
                                "description": "2D array of row values to append",
                            },
                        },
                        "required": ["spreadsheet_id", "rows"],
                    },
                ),
                types.FunctionDeclaration(
                    name="update_google_sheet_values",
                    description="Update cell values in a specific A1 range of a Google Sheet.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "spreadsheet_id": {"type": "string"},
                            "range_a1": {
                                "type": "string",
                                "description": "Exact A1 range e.g. 'Sheet1!A2:D5'",
                            },
                            "values": {
                                "type": "array",
                                "items": {"type": "array", "items": {"type": "string"}},
                                "description": "2D array of cell values",
                            },
                        },
                        "required": ["spreadsheet_id", "range_a1", "values"],
                    },
                ),
                # Google Slides tools
                types.FunctionDeclaration(
                    name="list_google_slides",
                    description="List or search Google Slides presentations in the connected organizer's Google Drive.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Optional search term"},
                            "page_size": {"type": "integer", "description": "Max presentations (default 15)"},
                        },
                    },
                ),
                types.FunctionDeclaration(
                    name="read_google_presentation",
                    description=(
                        "Read a Google Slides presentation by presentation_id, returning all slides, "
                        "titles, body texts, speaker notes, and Markdown."
                    ),
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "presentation_id": {"type": "string"},
                        },
                        "required": ["presentation_id"],
                    },
                ),
                types.FunctionDeclaration(
                    name="create_google_presentation",
                    description=(
                        "Create a new Google Slides presentation with optional formatted slides "
                        "(each containing title, body, and optional speaker notes)."
                    ),
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "title": {"type": "string", "description": "Presentation title"},
                            "slides": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "title": {"type": "string"},
                                        "body": {"type": "string"},
                                        "notes": {"type": "string"},
                                    },
                                },
                                "description": "Optional list of slides to populate",
                            },
                        },
                        "required": ["title"],
                    },
                ),
                types.FunctionDeclaration(
                    name="add_google_slide",
                    description="Append a new TITLE_AND_BODY slide (with optional speaker notes) to an existing Google Slides presentation.",
                    parameters_json_schema={
                        "type": "object",
                        "properties": {
                            "presentation_id": {"type": "string"},
                            "title": {"type": "string", "description": "Slide title"},
                            "body": {"type": "string", "description": "Slide body text or bullet points"},
                            "speaker_notes": {"type": "string", "description": "Optional speaker notes"},
                        },
                        "required": ["presentation_id", "title"],
                    },
                ),
            ]
        )

    return decls


def _doc_source_url(doc: KbDocument) -> str | None:
    src = (doc.source_path or "").strip()
    if src.startswith("http://") or src.startswith("https://"):
        return src
    return None


def _build_citation_dict(
    doc: KbDocument,
    *,
    score: float,
    excerpt: str,
) -> dict[str, Any]:
    return {
        "doc_id": doc.id,
        "slug": doc.slug,
        "title": doc.title,
        "evidence_tag": doc.evidence_tag,
        "excerpt": excerpt,
        "score": round(float(score), 4),
        "kb_url": f"/kb/{doc.id}",
        "source_url": _doc_source_url(doc),
        "google_doc_id": doc.google_doc_id,
    }


def _record_kb_citation(
    turn_side_effects: dict[str, list[Any]] | None,
    doc: KbDocument,
    *,
    score: float = 1.0,
    excerpt: str | None = None,
) -> int:
    """Append a retrieved document to turn_side_effects['citations'] if unseen and return 1-based index."""
    if turn_side_effects is None:
        return 1
    cits = turn_side_effects.setdefault("citations", [])
    for idx, existing in enumerate(cits, start=1):
        if existing.get("doc_id") == doc.id:
            return idx
    cits.append(
        _build_citation_dict(
            doc,
            score=score,
            excerpt=(excerpt if excerpt is not None else doc.content_md[:320]).strip(),
        )
    )
    return len(cits)


def _emit_citations_sse(turn_side_effects: dict[str, list[Any]] | None) -> None:
    if turn_side_effects is None:
        return
    cits = turn_side_effects.get("citations") or []
    if cits:
        turn_side_effects.setdefault("sse_events", []).append(("citations", {"citations": list(cits)}))


async def _execute_builtin_tool(
    db: AsyncSession,
    user: User,
    chat: Chat,
    tool_name: str,
    args: dict[str, Any],
    turn_side_effects: dict[str, list[Any]] | None = None,
) -> dict[str, Any]:
    if tool_name == "search_knowledge_base":
        query = str(args.get("query") or "")
        limit = min(max(int(args.get("limit") or 6), 1), 15)
        await refresh_linked_docs(db, user)
        hits, _ = await search_kb_documents(
            db,
            q=query,
            category=args.get("category"),
            evidence_tag=args.get("evidence_tag"),
            status=None,
            space_id=chat.event_space_id,
            include_chapter=True,
            exclude_archived_spaces=(chat.event_space_id is None),
            include_pending=bool(args.get("include_pending", False)),
            limit=limit,
            user=user,
        )
        formatted_hits: list[dict[str, Any]] = []
        for h in hits:
            _record_kb_citation(
                turn_side_effects, h.document, score=h.score, excerpt=h.excerpt
            )
            formatted_hits.append(
                {
                    "id": h.document.id,
                    "slug": h.document.slug,
                    "title": h.document.title,
                    "url": f"/kb/{h.document.id}",
                    "source_url": _doc_source_url(h.document),
                    "status": h.document.status,
                    "event_space_id": h.document.event_space_id,
                    "excerpt": h.excerpt,
                    "content_preview": h.document.content_md[:1800].strip(),
                    "score": h.score,
                    "tags": h.document.tags,
                }
            )
        if formatted_hits:
            _emit_citations_sse(turn_side_effects)
        return {
            "total": len(formatted_hits),
            "hits": formatted_hits,
        }

    if tool_name == "get_kb_document":
        doc = await get_kb_doc_by_id_or_slug(db, str(args.get("id_or_slug") or ""))
        if doc is None:
            return {"error": f"KB document '{args.get('id_or_slug')}' not found"}
        _record_kb_citation(turn_side_effects, doc, score=10.0)
        _emit_citations_sse(turn_side_effects)
        return {
            "id": doc.id,
            "slug": doc.slug,
            "title": doc.title,
            "url": f"/kb/{doc.id}",
            "source_url": _doc_source_url(doc),
            "status": doc.status,
            "content_md": doc.content_md,
            "tags": doc.tags,
            "version": doc.version,
        }

    if tool_name == "propose_kb_update":
        slug = slugify(str(args.get("slug") or args.get("title") or "document"))
        existing = await get_kb_doc_by_id_or_slug(db, slug)
        if existing is not None:
            updated = await update_kb_document(
                db,
                doc=existing,
                user=user,
                title=args.get("title"),
                category=args.get("category"),
                evidence_tag=args.get("evidence_tag"),
                content_md=args.get("content_md"),
                tags=args.get("tags"),
                change_note=str(args.get("change_note") or "Updated via Googly AI chat"),
            )
            return {
                "action": "updated",
                "id": updated.id,
                "slug": updated.slug,
                "status": updated.status,
                "version": updated.version,
                "review_required": updated.status == "pending_review" or updated.has_draft,
            }
        created = await create_kb_document(
            db,
            user=user,
            title=str(args.get("title") or slug),
            slug=slug,
            content_md=str(args.get("content_md") or ""),
            category=str(args.get("category") or "Event Operations"),
            evidence_tag=str(args.get("evidence_tag") or "draft"),
            status="published" if user.is_admin else "pending_review",
            tags=list(args.get("tags") or []),
            event_space_id=chat.event_space_id,
            change_note=str(args.get("change_note") or "Proposed via Googly AI chat"),
        )
        return {
            "action": "created",
            "id": created.id,
            "slug": created.slug,
            "status": created.status,
            "event_space_id": created.event_space_id,
            "version": created.version,
            "review_required": created.status == "pending_review",
        }

    if tool_name in {"save_user_memory", "save_global_memory", "save_memory"}:
        scope = "global" if tool_name == "save_global_memory" else str(args.get("scope") or "user")
        try:
            mem, action = await upsert_memory(
                db,
                user=user,
                content=str(args.get("content") or ""),
                scope=scope,
                category=args.get("category"),
                pinned=bool(args.get("pinned", False)),
                source_chat_id=chat.id,
                event_space_id=chat.event_space_id,
            )
        except GooglyError as exc:
            return {"error": exc.detail, "code": exc.code}
        return {
            "saved": True,
            "action": action,
            "id": mem.id,
            "scope": mem.scope,
            "category": mem.category,
            "event_space_id": mem.event_space_id,
            "pinned": mem.pinned,
            "content": mem.content,
        }

    if tool_name == "search_memories":
        query = str(args.get("query") or "")
        scope = str(args.get("scope") or "all")
        limit = min(max(int(args.get("limit") or 6), 1), 15)
        hits = await search_memories(
            db,
            user=user,
            query=query,
            scope=scope,
            space_id=chat.event_space_id,
            include_chapter=True,
            exclude_archived_spaces=(chat.event_space_id is None),
            include_pinned=True,
            limit=limit,
            min_score=0.12,
            touch_access=True,
        )
        return {
            "total": len(hits),
            "memories": [
                {
                    "id": h.memory.id,
                    "scope": h.memory.scope,
                    "category": h.memory.category,
                    "pinned": h.memory.pinned,
                    "content": h.memory.content,
                    "score": h.score,
                }
                for h in hits
            ],
        }

    if tool_name == "update_memory":
        try:
            mem = await update_memory_record(
                db,
                user=user,
                memory_id=str(args.get("memory_id") or "").strip(),
                content=args.get("content"),
                category=args.get("category"),
                pinned=args.get("pinned"),
            )
        except GooglyError as exc:
            return {"error": exc.detail, "code": exc.code}
        return {
            "updated": True,
            "id": mem.id,
            "scope": mem.scope,
            "category": mem.category,
            "pinned": mem.pinned,
            "content": mem.content,
        }

    if tool_name == "delete_memory":
        try:
            return await delete_memory_record(
                db,
                user=user,
                memory_id=str(args.get("memory_id") or "").strip(),
            )
        except GooglyError as exc:
            return {"error": exc.detail, "code": exc.code}

    if tool_name == "add_reference":
        title = str(args.get("title") or "").strip()
        if not title:
            return {"error": "Reference title is required"}
        url = args.get("url")
        cleaned_url = validate_reference_url(str(url)) if url and str(url).strip() else None
        ref_type = str(args.get("ref_type") or "").strip()
        if not ref_type:
            if not cleaned_url:
                ref_type = "note"
            elif "docs.google.com/document" in cleaned_url:
                ref_type = "google_doc"
            elif "drive.google.com" in cleaned_url:
                ref_type = "drive"
            else:
                ref_type = "url"
        ref = Reference(
            title=title,
            url=cleaned_url,
            ref_type=ref_type,
            summary=str(args.get("summary") or ""),
            content_snippet=str(args.get("content_snippet") or ""),
            event_space_id=chat.event_space_id,
            created_by_id=user.id,
            created_at=utcnow(),
        )
        ref.tags = list(args.get("tags") or [])
        db.add(ref)
        await db.commit()
        await db.refresh(ref)
        return {
            "saved": True,
            "id": ref.id,
            "title": ref.title,
            "url": ref.url,
            "ref_type": ref.ref_type,
            "event_space_id": ref.event_space_id,
        }

    if tool_name == "list_references":
        ref_stmt = select(Reference).order_by(Reference.created_at.desc())
        if chat.event_space_id is not None:
            ref_stmt = ref_stmt.where(
                or_(
                    Reference.event_space_id == chat.event_space_id,
                    Reference.event_space_id.is_(None),
                )
            )
        else:
            active_space_ids = await get_active_space_ids(db)
            if active_space_ids:
                ref_stmt = ref_stmt.where(
                    or_(
                        Reference.event_space_id.is_(None),
                        Reference.event_space_id.in_(active_space_ids),
                    )
                )
            else:
                ref_stmt = ref_stmt.where(Reference.event_space_id.is_(None))
        res = await db.execute(ref_stmt)
        refs = list(res.scalars().all())
        q = str(args.get("query") or "").strip().lower()
        rt = str(args.get("ref_type") or "").strip().lower()
        tag = str(args.get("tag") or "").strip().lower()
        limit = min(max(int(args.get("limit") or 15), 1), 50)
        if rt:
            refs = [r for r in refs if r.ref_type.lower() == rt]
        if tag:
            refs = [r for r in refs if any(t.lower() == tag for t in r.tags)]
        if q:
            refs = [
                r
                for r in refs
                if q in r.title.lower()
                or (r.url and q in r.url.lower())
                or q in r.summary.lower()
                or q in r.content_snippet.lower()
            ]
        return {
            "total": len(refs),
            "references": [
                {
                    "id": r.id,
                    "title": r.title,
                    "url": r.url,
                    "ref_type": r.ref_type,
                    "summary": r.summary,
                    "tags": r.tags,
                }
                for r in refs[:limit]
            ],
        }

    if tool_name == "list_skills":
        sk_stmt = select(Skill).order_by(Skill.is_builtin.desc(), Skill.name.asc())
        if chat.event_space_id is not None:
            sk_stmt = sk_stmt.where(
                or_(
                    Skill.event_space_id == chat.event_space_id,
                    Skill.event_space_id.is_(None),
                )
            )
        else:
            active_space_ids = await get_active_space_ids(db)
            if active_space_ids:
                sk_stmt = sk_stmt.where(
                    or_(
                        Skill.event_space_id.is_(None),
                        Skill.event_space_id.in_(active_space_ids),
                    )
                )
            else:
                sk_stmt = sk_stmt.where(Skill.event_space_id.is_(None))
        res = await db.execute(sk_stmt)
        skills = list(res.scalars().all())
        role = str(args.get("role") or "").strip().lower()
        q = str(args.get("query") or "").strip().lower()
        if role:
            skills = [s for s in skills if any(r.lower() == role for r in s.role_tags)]
        if q:
            skills = [
                s
                for s in skills
                if q in s.name.lower() or q in s.slug.lower() or q in s.description.lower()
            ]
        return {
            "total": len(skills),
            "skills": [
                {
                    "id": s.id,
                    "slug": s.slug,
                    "name": s.name,
                    "description": s.description,
                    "role_tags": s.role_tags,
                    "is_builtin": s.is_builtin,
                }
                for s in skills
            ],
        }

    if tool_name == "get_skill":
        key = str(args.get("slug_or_id") or "")
        res = await db.execute(select(Skill).where(or_(Skill.id == key, Skill.slug == key)))
        skill = res.scalar_one_or_none()
        if skill is None:
            return {"error": f"Skill '{key}' not found"}
        return {
            "id": skill.id,
            "slug": skill.slug,
            "name": skill.name,
            "description": skill.description,
            "role_tags": skill.role_tags,
            "content_md": skill.content_md,
        }

    if tool_name == "generate_image":
        ws = await get_workspace_settings(db)
        ref_ids_raw = args.get("reference_asset_ids")
        ref_ids = (
            [str(aid).strip() for aid in ref_ids_raw if str(aid).strip()]
            if isinstance(ref_ids_raw, list)
            else None
        )
        asset = await generate_image_asset(
            db,
            user=user,
            ws=ws,
            prompt=str(args.get("prompt") or ""),
            aspect_ratio=str(args.get("aspect_ratio") or "1:1"),
            reference_asset_ids=ref_ids,
            chat_id=chat.id,
            filename=str(args.get("filename") or "").strip() or None,
            event_space_id=chat.event_space_id,
        )
        asset_meta = serialize_chat_asset(asset)
        asset_meta["created_at"] = ensure_utc(asset.created_at).isoformat()
        if turn_side_effects is not None:
            turn_side_effects.setdefault("sse_events", []).append(("asset_created", asset_meta))
        return {
            "asset_id": asset.id,
            **asset_meta,
        }

    if tool_name == "render_html_artifact":
        title = str(args.get("title") or "Visual Artifact").strip() or "Visual Artifact"
        html_code = str(args.get("html_code") or "").strip()
        if not html_code:
            return {"error": "html_code cannot be empty"}
        try:
            width = max(120, min(int(args.get("width") or 1080), 4096))
        except (TypeError, ValueError):
            width = 1080
        try:
            height = max(120, min(int(args.get("height") or 1080), 4096))
        except (TypeError, ValueError):
            height = 1080

        explicit_ids = [
            str(a).strip()
            for a in (args.get("asset_ids") or [])
            if str(a).strip()
        ] if isinstance(args.get("asset_ids"), list) else []
        inferred_ids = _ASSET_URL_RE.findall(html_code)
        merged_asset_ids = list(dict.fromkeys([*explicit_ids, *inferred_ids]))

        ver_res = await db.execute(
            select(func.max(ChatArtifact.version)).where(ChatArtifact.chat_id == chat.id)
        )
        max_ver = int(ver_res.scalar() or 0)
        next_version = max_ver + 1

        now = utcnow()
        artifact = ChatArtifact(
            chat_id=chat.id,
            message_id=None,
            owner_id=user.id,
            title=title[:255],
            artifact_type="html",
            width=width,
            height=height,
            html_code=html_code,
            version=next_version,
            created_at=now,
        )
        artifact.asset_ids = merged_asset_ids
        db.add(artifact)
        await db.commit()
        await db.refresh(artifact)

        artifact_payload = {
            "id": artifact.id,
            "artifact_id": artifact.id,
            "chat_id": artifact.chat_id,
            "message_id": artifact.message_id,
            "owner_id": artifact.owner_id,
            "title": artifact.title,
            "artifact_type": artifact.artifact_type,
            "width": artifact.width,
            "height": artifact.height,
            "html_code": artifact.html_code,
            "asset_ids": artifact.asset_ids,
            "version": artifact.version,
            "created_at": ensure_utc(artifact.created_at).isoformat(),
        }
        if turn_side_effects is not None:
            turn_side_effects.setdefault("sse_events", []).append(
                ("artifact_created", artifact_payload)
            )
            turn_side_effects.setdefault("artifacts", []).append(artifact_payload)
            turn_side_effects.setdefault("artifact_ids", []).append(artifact.id)

        return {
            "artifact_id": artifact.id,
            "title": artifact.title,
            "version": artifact.version,
            "width": artifact.width,
            "height": artifact.height,
        }

    if tool_name == "list_chat_assets":
        chat_res = await db.execute(
            select(ChatAsset)
            .where(ChatAsset.chat_id == chat.id)
            .order_by(ChatAsset.created_at.asc())
        )
        chat_assets = list(chat_res.scalars().all())
        chat_asset_ids = {a.id for a in chat_assets}

        collab_res = await db.execute(
            select(ChatCollaborator.chat_id).where(ChatCollaborator.user_id == user.id)
        )
        collab_chat_ids = [cid for (cid,) in collab_res.all()]
        visible_chats_res = await db.execute(
            select(Chat.id).where(
                or_(
                    Chat.owner_id == user.id,
                    Chat.share_mode.in_(("workspace_view", "workspace_collab")),
                    Chat.id.in_(collab_chat_ids) if collab_chat_ids else False,
                )
            )
        )
        visible_chat_ids = [cid for (cid,) in visible_chats_res.all()]

        recent_res = await db.execute(
            select(ChatAsset)
            .where(
                or_(
                    ChatAsset.owner_id == user.id,
                    ChatAsset.chat_id.in_(visible_chat_ids) if visible_chat_ids else False,
                )
            )
            .order_by(ChatAsset.created_at.desc())
            .limit(20)
        )
        recent_assets = [a for a in recent_res.scalars().all() if a.id not in chat_asset_ids][:15]

        def _fmt_asset(a: ChatAsset) -> dict[str, Any]:
            d = serialize_chat_asset(a)
            d["created_at"] = ensure_utc(a.created_at).isoformat()
            return d

        return {
            "chat_assets": [_fmt_asset(a) for a in chat_assets],
            "recent_workspace_assets": [_fmt_asset(a) for a in recent_assets],
            "total": len(chat_assets) + len(recent_assets),
        }

    # Google Docs built-in tools
    if tool_name == "list_google_docs":
        items = await list_google_docs(
            db,
            user,
            q=args.get("query"),
            page_size=int(args.get("page_size") or 15),
        )
        return {"total": len(items), "docs": items}

    if tool_name == "read_google_doc":
        gdoc = await read_google_doc_markdown(db, user, str(args.get("file_id") or ""))
        return {
            "file_id": gdoc["file_id"],
            "name": gdoc["name"],
            "web_view_link": gdoc["web_view_link"],
            "content_md": gdoc["content_md"][:12000],
        }

    if tool_name in {"create_google_doc", "export_to_google_doc"}:
        return await export_markdown_to_google_doc(
            db,
            user,
            title=str(args.get("title") or "Googly Document"),
            content_md=str(args.get("content_md") or ""),
            kb_doc_id=args.get("kb_doc_id"),
        )

    if tool_name == "append_google_doc":
        return await append_text_to_google_doc(
            db,
            user,
            file_id=str(args.get("file_id") or ""),
            text=str(args.get("text") or ""),
        )

    if tool_name == "update_google_doc":
        return await update_google_doc(
            db,
            user,
            file_id=str(args.get("file_id") or ""),
            content_text=args.get("content_text"),
            replace_text=args.get("replace_text"),
            with_text=args.get("with_text"),
        )

    if tool_name == "sync_linked_google_docs":
        return await sync_all_linked_google_docs(db, user)

    # Google Sheets built-in tools
    if tool_name == "list_google_sheets":
        items = await list_google_sheets(
            db,
            user,
            q=args.get("query"),
            page_size=int(args.get("page_size") or 15),
        )
        return {"total": len(items), "sheets": items}

    if tool_name == "read_google_sheet":
        sheet = await read_google_sheet(
            db,
            user,
            spreadsheet_id=str(args.get("spreadsheet_id") or ""),
            range_a1=args.get("range_a1"),
        )
        return {
            "spreadsheet_id": sheet["spreadsheet_id"],
            "title": sheet["title"],
            "web_view_link": sheet["web_view_link"],
            "sheets": sheet["sheets"],
            "range": sheet["range"],
            "row_count": sheet["row_count"],
            "col_count": sheet["col_count"],
            "markdown_table": sheet["markdown_table"][:12000],
            "values": sheet["values"][:100],
        }

    if tool_name == "create_google_sheet":
        return await create_google_sheet(
            db,
            user,
            title=str(args.get("title") or "Googly Spreadsheet"),
            headers=args.get("headers"),
            rows=args.get("rows"),
            sheet_title=str(args.get("sheet_title") or "Sheet1"),
        )

    if tool_name == "append_google_sheet_rows":
        return await append_google_sheet_rows(
            db,
            user,
            spreadsheet_id=str(args.get("spreadsheet_id") or ""),
            range_a1=str(args.get("range_a1") or "Sheet1!A1"),
            rows=list(args.get("rows") or []),
        )

    if tool_name == "update_google_sheet_values":
        return await update_google_sheet_values(
            db,
            user,
            spreadsheet_id=str(args.get("spreadsheet_id") or ""),
            range_a1=str(args.get("range_a1") or "Sheet1!A1"),
            values=list(args.get("values") or []),
        )

    # Google Slides built-in tools
    if tool_name == "list_google_slides":
        items = await list_google_slides(
            db,
            user,
            q=args.get("query"),
            page_size=int(args.get("page_size") or 15),
        )
        return {"total": len(items), "presentations": items}

    if tool_name == "read_google_presentation":
        deck = await read_google_presentation(
            db,
            user,
            presentation_id=str(args.get("presentation_id") or ""),
        )
        return {
            "presentation_id": deck["presentation_id"],
            "title": deck["title"],
            "web_view_link": deck["web_view_link"],
            "slide_count": deck["slide_count"],
            "slides": deck["slides"],
            "content_md": deck["content_md"][:12000],
        }

    if tool_name == "create_google_presentation":
        return await create_google_presentation(
            db,
            user,
            title=str(args.get("title") or "Googly Presentation"),
            slides=args.get("slides"),
        )

    if tool_name == "add_google_slide":
        return await add_slide_to_presentation(
            db,
            user,
            presentation_id=str(args.get("presentation_id") or ""),
            title=str(args.get("title") or ""),
            body=str(args.get("body") or ""),
            speaker_notes=str(args.get("speaker_notes") or ""),
        )

    return {"error": f"Unknown built-in tool '{tool_name}'"}


async def assemble_context(
    db: AsyncSession,
    *,
    user: User,
    chat: Chat,
    user_prompt: str,
    active_skill_ids: list[str],
    use_kb_grounding: bool = True,
    referenced_doc_ids: list[str] | None = None,
    eager_kb_retrieval: bool = True,
) -> tuple[str, list[dict[str, Any]]]:
    """Deterministic System Prompt Assembly (ARCHITECTURE.md §7.1) with strict Event Space isolation."""
    sections: list[str] = []

    # 0. Resolve Active Event Space (if chat is scoped to a specific event)
    active_space: EventSpace | None = None
    if chat.event_space_id:
        sp_res = await db.execute(
            select(EventSpace).where(EventSpace.id == chat.event_space_id)
        )
        active_space = sp_res.scalar_one_or_none()

    active_space_ids: list[str] = []
    if chat.event_space_id is None:
        active_space_ids = await get_active_space_ids(db)

    # 1. Identity & Evidence Rules
    if active_space is not None:
        identity_intro = (
            f"You are **Googly**, the GDG Kathmandu Community AI Workspace assistant supporting "
            f"organizers of **{active_space.name}** (`{active_space.slug}`)."
        )
    else:
        identity_intro = (
            "You are **Googly**, the GDG Kathmandu Community AI Workspace assistant supporting "
            "GDG Kathmandu chapter organizers across Chapter-wide resources and active events."
        )

    sections.append(
        f"{identity_intro}\n"
        "STRICT OPERATING RULES:\n"
        "- Knowledge retrieved from the Knowledge Base comes from published documents. Only search the Knowledge Base (`search_knowledge_base` / `get_kb_document`) when the conversation actually needs workspace, event, or chapter knowledge — NEVER for simple greetings (`hi`, `hello`, `thanks`) or general questions.\n"
        "- Never write placeholder citation codes like [KB-1], [KB-2], or raw KB labels in your reply. When referencing a retrieved document inline, write a plain Markdown link without backticks using its title and /kb/<id> path — for example: [Speaker Check-in SOP](/kb/abc-123). Never wrap links in code backticks. Cite each relevant source concisely (once per section/point rather than repeating the same link on every bullet), and share its source_url if the user asks for the original Google Doc or Sheet link.\n"
        "- Never recommend `gemini-2.5-*` models under Dec 1, 2026 policy; always use `gemini-4-*` or `gemini-3.8-flash`.\n"
        "- Format all event times in NPT (UTC+05:45) unless explicitly requested otherwise.\n"
        "- Be concise, accurate, action-oriented, and helpful to community organizers."
    )

    # 1b. Active Event Space Brief & Brand Guidelines (when chat is scoped to an event)
    if active_space is not None:
        space_lines = [
            "## Active Event Space",
            f"- **Event Name:** {active_space.name} (`{active_space.slug}`)",
            f"- **Status:** `{active_space.status}`",
        ]
        if active_space.event_dates:
            space_lines.append(f"- **Dates:** {active_space.event_dates}")
        if active_space.venue:
            space_lines.append(f"- **Venue:** {active_space.venue}")
        if active_space.description:
            space_lines.append(f"- **Description:** {active_space.description}")
        if active_space.accent_color:
            space_lines.append(f"- **Primary Accent Color:** `{active_space.accent_color}`")
        if active_space.brand_guidelines_md and active_space.brand_guidelines_md.strip():
            space_lines.append("")
            space_lines.append("### Event Brand Guidelines & Guardrails")
            space_lines.append(active_space.brand_guidelines_md.strip())
        space_lines.append("")
        space_lines.append(
            "_Strict Event Isolation: Ground all facts, brand visuals, and decisions strictly in "
            f"**{active_space.name}** and Chapter-wide shared resources. Do NOT mix details from other events._"
        )
        sections.append("\n".join(space_lines))

    # 2. Active User Profile
    oauth_payload = user.get_google_oauth_payload() or {}
    google_connected = bool(user.google_oauth_tokens_enc and oauth_payload.get("access_token")) or bool(os.getenv("GOOGLE_WORKSPACE_SA"))
    sections.append(
        "## Active Organizer Profile\n"
        f"- Name: {user.full_name}\n"
        f"- Community Role: `{user.community_role}`\n"
        f"- Admin / Community Lead: `{'yes' if user.is_admin else 'no'}`\n"
        f"- Google Workspace Connected: `{'yes' if google_connected else 'no'}`\n"
        "- Default Timezone: Nepal Time (NPT, UTC+05:45)"
    )

    if google_connected:
        sections.append(
            "## Connected Google Workspace Suite (Docs · Sheets · Slides)\n"
            "This organizer has connected Google Workspace. You have direct tools to read, sync, "
            "create, and write across:\n"
            "- **Google Docs**: `list_google_docs`, `read_google_doc`, `create_google_doc`, "
            "`append_google_doc`, `update_google_doc` (full body replace or find-and-replace), "
            "and `sync_linked_google_docs` (refresh linked KB docs from Drive).\n"
            "- **Google Sheets**: `list_google_sheets`, `read_google_sheet`, `create_google_sheet`, "
            "`append_google_sheet_rows`, and `update_google_sheet_values`.\n"
            "- **Google Slides**: `list_google_slides`, `read_google_presentation`, "
            "`create_google_presentation`, and `add_google_slide`.\n"
            "When an organizer asks to inspect, update, sync, or generate a Doc, Sheet, or Slide deck, "
            "proactively use these tools and include the resulting `web_view_link` in your response."
        )

    # 3. 4-Tier Memory System: Tier 1 (Core/Pinned) + Tier 2 (Relevant Semantic Recall)
    global_pinned, user_pinned, relevant_memories = await select_memories_for_context(
        db,
        user=user,
        chat=chat,
        user_prompt=user_prompt,
        active_space_ids=active_space_ids,
    )

    if global_pinned:
        lines = ["## Pinned Workspace Guardrails & Decisions"]
        for m in global_pinned:
            lines.append(f"- [id:{m.id}] [{m.category.upper()} · PINNED] {m.content}")
        sections.append("\n".join(lines))

    if user_pinned:
        lines = ["## Pinned Personal Preferences"]
        for m in user_pinned:
            lines.append(f"- [id:{m.id}] [{m.category} · PINNED] {m.content}")
        sections.append("\n".join(lines))

    if relevant_memories:
        lines = ["## Relevant Recalled Memories (For Current Topic)"]
        for m in relevant_memories:
            lines.append(f"- [id:{m.id}] [{m.scope}/{m.category}] {m.content}")
        sections.append("\n".join(lines))

    sections.append(
        "## Memory Management Policy\n"
        "- Proactively save durable user preferences, workflow habits, and confirmed event decisions via `save_user_memory` (or `save_global_memory` for workspace-wide rules if admin).\n"
        "- When a user corrects or updates something already remembered (see IDs above), call `update_memory` or `delete_memory` rather than creating duplicate memories.\n"
        "- Use `search_memories` when you need to recall older unpinned memories not shown above.\n"
        "- Never save transient single-turn requests or raw secrets/API keys."
    )

    if chat.summary_md and chat.summary_md.strip():
        sections.append(f"## Earlier Conversation Summary\n{chat.summary_md.strip()}")

    # 4. Active Skills (full SKILL.md Markdown, strictly isolated to active space + Chapter-wide)
    if active_skill_ids:
        sk_stmt = select(Skill).where(
            or_(Skill.id.in_(active_skill_ids), Skill.slug.in_(active_skill_ids))
        )
        if chat.event_space_id is not None:
            sk_stmt = sk_stmt.where(
                or_(
                    Skill.event_space_id == chat.event_space_id,
                    Skill.event_space_id.is_(None),
                )
            )
        elif active_space_ids:
            sk_stmt = sk_stmt.where(
                or_(
                    Skill.event_space_id.is_(None),
                    Skill.event_space_id.in_(active_space_ids),
                )
            )
        else:
            sk_stmt = sk_stmt.where(Skill.event_space_id.is_(None))
        sk_res = await db.execute(sk_stmt)
        active_skills = list(sk_res.scalars().all())
        if active_skills:
            skill_blocks = ["## Active Skills (Follow These SKILL.md Playbooks Strictly)"]
            for sk in active_skills:
                skill_blocks.append(
                    f"### Skill: {sk.name} (`{sk.slug}`)\n{sk.content_md.strip()}"
                )
            sections.append("\n\n".join(skill_blocks))

    # 5. Retrieved KB Context (BM25 RAG + explicit @referenced_doc_ids, strictly event-isolated)
    citations: list[dict[str, Any]] = []
    if use_kb_grounding or referenced_doc_ids:
        selected_docs: list[tuple[KbDocument, float, str]] = []
        seen_ids: set[str] = set()

        if referenced_doc_ids:
            ref_stmt = select(KbDocument).where(
                or_(
                    KbDocument.id.in_(referenced_doc_ids),
                    KbDocument.slug.in_(referenced_doc_ids),
                )
            )
            if chat.event_space_id is not None:
                ref_stmt = ref_stmt.where(
                    or_(
                        KbDocument.event_space_id == chat.event_space_id,
                        KbDocument.event_space_id.is_(None),
                    )
                )
            elif active_space_ids:
                ref_stmt = ref_stmt.where(
                    or_(
                        KbDocument.event_space_id.is_(None),
                        KbDocument.event_space_id.in_(active_space_ids),
                    )
                )
            else:
                ref_stmt = ref_stmt.where(KbDocument.event_space_id.is_(None))
            ref_res = await db.execute(ref_stmt)
            for doc in ref_res.scalars().all():
                if doc.id not in seen_ids:
                    seen_ids.add(doc.id)
                    selected_docs.append((doc, 10.0, doc.content_md[:320].strip()))

        if use_kb_grounding:
            if eager_kb_retrieval:
                if not is_conversational_message(user_prompt):
                    await refresh_linked_docs(db, user)
                    hits, _ = await search_kb_documents(
                        db,
                        q=user_prompt,
                        status=None,
                        space_id=chat.event_space_id,
                        include_chapter=True,
                        exclude_archived_spaces=(chat.event_space_id is None),
                        include_pending=False,
                        limit=5,
                        user=user,
                    )
                    for h in hits:
                        if h.document.id not in seen_ids and len(selected_docs) < 6:
                            seen_ids.add(h.document.id)
                            selected_docs.append((h.document, h.score, h.excerpt))
            else:
                idx_stmt = select(KbDocument.slug, KbDocument.title).where(
                    KbDocument.status == "published"
                )
                if chat.event_space_id is not None:
                    idx_stmt = idx_stmt.where(
                        or_(
                            KbDocument.event_space_id == chat.event_space_id,
                            KbDocument.event_space_id.is_(None),
                        )
                    )
                elif active_space_ids:
                    idx_stmt = idx_stmt.where(
                        or_(
                            KbDocument.event_space_id.is_(None),
                            KbDocument.event_space_id.in_(active_space_ids),
                        )
                    )
                else:
                    idx_stmt = idx_stmt.where(KbDocument.event_space_id.is_(None))
                idx_rows = (
                    await db.execute(idx_stmt.order_by(KbDocument.updated_at.desc()).limit(20))
                ).all()
                if idx_rows:
                    idx_lines = [
                        "## Available Knowledge Base Index (Use `search_knowledge_base` or `get_kb_document` Only When Needed)"
                    ]
                    for slug_val, title_val in idx_rows:
                        idx_lines.append(f"- {title_val} (`{slug_val}`)")
                    sections.append("\n".join(idx_lines))

        if selected_docs:
            kb_blocks = [
                "## Retrieved Document Context (Reference inline as plain Markdown links [Document Title](/kb/<id>) with NO backticks; never write [KB-N])"
            ]
            for doc, score, excerpt in selected_docs:
                cit = _build_citation_dict(doc, score=score, excerpt=excerpt)
                citations.append(cit)
                body_snippet = doc.content_md[:3600].strip()
                src_note = f" | source_url: {cit['source_url']}" if cit.get("source_url") else ""
                kb_blocks.append(
                    f"### {doc.title} (url: /kb/{doc.id}{src_note})\n"
                    f"{body_snippet}"
                )
            sections.append("\n\n".join(kb_blocks))

    # 6. Creative Workflow Guidance, Assets in This Chat, and Latest HTML/CSS Artifact
    sections.append(
        "## Creative Visual Studio Tools (Multimodal Assets & Live HTML/CSS Artifacts)\n"
        "- Use `generate_image` (backed by `gemini-nano-banana-3`) to generate backgrounds, illustrations, "
        "artwork, or remix/edit existing assets via `reference_asset_ids`.\n"
        "- Use `render_html_artifact` to render live, versioned, exportable HTML5/CSS visual artifacts "
        "(posters, social media posts, speaker cards, carousels, infographics) directly inside Chat. "
        "Embed any pasted, uploaded, or generated image using its exact `/api/v1/assets/{id}` URL.\n"
        "- Use `list_chat_assets` to inspect all image assets available in this chat or recent workspace assets."
    )

    chat_assets_res = await db.execute(
        select(ChatAsset)
        .where(ChatAsset.chat_id == chat.id)
        .order_by(ChatAsset.created_at.asc())
    )
    chat_assets = list(chat_assets_res.scalars().all())
    if chat_assets:
        asset_lines = [
            "## Assets in This Chat (Reusable via `/api/v1/assets/{id}` or `reference_asset_ids`)"
        ]
        for a in chat_assets[-30:]:
            prompt_note = f" | prompt: {a.prompt[:180]}" if a.prompt else ""
            asset_lines.append(
                f"- `{a.id}` — **{a.filename}** ({a.source}, {a.width}x{a.height}, {a.mime_type}) "
                f"| url: `/api/v1/assets/{a.id}`{prompt_note}"
            )
        sections.append("\n".join(asset_lines))

    latest_art_res = await db.execute(
        select(ChatArtifact)
        .where(ChatArtifact.chat_id == chat.id)
        .order_by(ChatArtifact.version.desc(), ChatArtifact.created_at.desc())
        .limit(1)
    )
    latest_art = latest_art_res.scalar_one_or_none()
    if latest_art is not None:
        html_snippet = latest_art.html_code[:12000]
        truncated_note = (
            "\n<!-- ...truncated... -->" if len(latest_art.html_code) > 12000 else ""
        )
        sections.append(
            "## Latest HTML/CSS Artifact in This Chat (Iterate on This When User Requests Edits)\n"
            f"- Artifact ID: `{latest_art.id}`\n"
            f"- Title: **{latest_art.title}** (v{latest_art.version})\n"
            f"- Dimensions: `{latest_art.width}x{latest_art.height}` px\n"
            f"- Referenced Asset IDs: `{latest_art.asset_ids}`\n"
            "```html\n"
            f"{html_snippet}{truncated_note}\n"
            "```"
        )

    return "\n\n---\n\n".join(sections), citations


async def _compact_chat_history_if_needed(
    db: AsyncSession,
    *,
    chat: Chat,
    resolved_creds: Any,
    ws: Any,
) -> None:
    """Tier 4 rolling summary: compact overflowed messages beyond MAX_HISTORY_MESSAGES."""
    try:
        res = await db.execute(
            select(Message)
            .where(Message.chat_id == chat.id)
            .order_by(Message.created_at.asc())
        )
        all_msgs = list(res.scalars().all())
        overflow_end = len(all_msgs) - MAX_HISTORY_MESSAGES
        if overflow_end <= 0 or overflow_end < int(chat.summary_message_count or 0) + 6:
            return
        start_idx = max(0, int(chat.summary_message_count or 0))
        chunk = all_msgs[start_idx:overflow_end]
        if not chunk:
            return

        transcript_lines = []
        for m in chunk:
            speaker = "Assistant" if m.role == "assistant" else "Organizer"
            body = (m.content or "").strip()
            if body:
                transcript_lines.append(f"{speaker}: {body[:600]}")
        if not transcript_lines:
            return

        prev_summary = (chat.summary_md or "").strip()
        summary_prompt = (
            "Update this concise conversation memory summary (<= 220 words) with key decisions, "
            "entities, open tasks, and stated preferences. Preserve still-relevant facts.\n\n"
            + (f"Existing summary:\n{prev_summary}\n\n" if prev_summary else "")
            + "New messages to fold in:\n"
            + "\n".join(transcript_lines)
        )
        compact_model = resolve_validated_model("gemini-3.8-flash", ws)
        client = create_genai_client(resolved_creds)
        try:
            resp = await client.aio.models.generate_content(
                model=compact_model,
                contents=summary_prompt,
                config=types.GenerateContentConfig(temperature=0.2),
            )
            new_summary = (getattr(resp, "text", None) or "").strip()
        finally:
            try:
                client.close()
            except Exception:
                pass

        if new_summary:
            chat.summary_md = new_summary[:2400]
            chat.summary_message_count = overflow_end
            await db.commit()
            await db.refresh(chat)
    except Exception:
        pass


async def stream_chat_turn(
    db: AsyncSession,
    *,
    chat: Chat,
    user: User,
    content: str,
    model_override: str | None = None,
    active_skill_ids_override: list[str] | None = None,
    active_mcp_ids_override: list[str] | None = None,
    use_kb_grounding: bool = True,
    referenced_doc_ids: list[str] | None = None,
    attachment_asset_ids: list[str] | None = None,
) -> AsyncGenerator[str, None]:
    """Run a full agentic Gemini chat turn and yield exact SSE frames (ARCHITECTURE.md §5.10)."""
    ws = await get_workspace_settings(db)

    # Validate model BEFORE persisting or calling API
    try:
        effective_model = resolve_validated_model(model_override or chat.model, ws)
    except GooglyError as exc:
        yield format_sse_event("error", {"message": exc.detail, "code": exc.code or "PROHIBITED_MODEL"})
        return

    effective_skills = (
        active_skill_ids_override if active_skill_ids_override is not None else chat.active_skill_ids
    )
    effective_mcps = (
        active_mcp_ids_override if active_mcp_ids_override is not None else chat.active_mcp_ids
    )

    # Sync chat settings if overridden
    if model_override and effective_model != chat.model:
        chat.model = effective_model
    if active_skill_ids_override is not None:
        chat.active_skill_ids = effective_skills
    if active_mcp_ids_override is not None:
        chat.active_mcp_ids = effective_mcps
    if chat.title.strip().lower() == "new chat":
        chat.title = _infer_chat_title(content)

    # Resolve attached assets (if any) and link unattached assets to this chat
    attached_assets_meta: list[dict[str, Any]] = []
    if attachment_asset_ids:
        unique_att_ids = list(
            dict.fromkeys(str(aid).strip() for aid in attachment_asset_ids if str(aid).strip())
        )
        if unique_att_ids:
            att_res = await db.execute(select(ChatAsset).where(ChatAsset.id.in_(unique_att_ids)))
            att_by_id = {a.id: a for a in att_res.scalars().all()}
            for aid in unique_att_ids:
                asset_obj = att_by_id.get(aid)
                if asset_obj is None:
                    continue
                if asset_obj.chat_id is None:
                    asset_obj.chat_id = chat.id
                attached_assets_meta.append(
                    {
                        "id": asset_obj.id,
                        "url": f"/api/v1/assets/{asset_obj.id}",
                        "filename": asset_obj.filename,
                        "mime_type": asset_obj.mime_type,
                        "width": asset_obj.width,
                        "height": asset_obj.height,
                    }
                )

    # 1. Persist user message immediately
    now = utcnow()
    user_msg = Message(
        chat_id=chat.id,
        sender_id=user.id,
        role="user",
        content=content,
        created_at=now,
    )
    user_msg.attachments = attached_assets_meta
    db.add(user_msg)
    chat.updated_at = now
    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(chat)

    yield format_sse_event(
        "user_message",
        {"message": serialize_message(user_msg, sender_name=user.full_name)},
    )

    # 2. Resolve AI credentials (never fake canned AI text if missing)
    try:
        resolved_creds = await resolve_ai_credentials(db, user, ws)
    except GooglyError as exc:
        yield format_sse_event(
            "error",
            {
                "message": exc.detail,
                "code": exc.code or "AI_KEY_NOT_CONFIGURED",
            },
        )
        return

    # 3. Tier 4 Rolling Compaction + On-Demand Context Assembly
    await _compact_chat_history_if_needed(
        db,
        chat=chat,
        resolved_creds=resolved_creds,
        ws=ws,
    )
    if effective_skills:
        yield format_sse_event(
            "status",
            {"stage": "loading_skills", "label": f"Loading {len(effective_skills)} active skill(s)..."},
        )

    t_turn_start = time.perf_counter()
    system_instruction, citations = await assemble_context(
        db,
        user=user,
        chat=chat,
        user_prompt=content,
        active_skill_ids=effective_skills,
        use_kb_grounding=use_kb_grounding,
        referenced_doc_ids=referenced_doc_ids or [],
        eager_kb_retrieval=False,
    )
    t_assemble_ms = int((time.perf_counter() - t_turn_start) * 1000)

    if citations:
        yield format_sse_event("citations", {"citations": citations})

    # 4. Prepare Built-in + Google Docs + External MCP FunctionDeclarations
    oauth = user.get_google_oauth_payload() or {}
    google_connected = bool(user.google_oauth_tokens_enc and oauth.get("access_token")) or bool(
        os.getenv("GOOGLE_WORKSPACE_SA")
    )
    declarations = _builtin_function_declarations(
        google_connected=google_connected,
        use_kb_grounding=use_kb_grounding,
    )
    used_tool_names = {d.name for d in declarations if d.name}

    mcp_dispatch_map: dict[str, tuple[McpServer, str]] = {}
    if effective_mcps:
        srv_res = await db.execute(
            select(McpServer).where(
                McpServer.id.in_(effective_mcps),
                McpServer.enabled.is_(True),
            )
        )
        for srv in srv_res.scalars().all():
            tools_list = srv.tools_cache
            if not tools_list:
                # Try live discovery once if cache empty
                probe = await test_external_mcp_server(srv)
                if probe.get("ok") and probe.get("tools"):
                    tools_list = probe["tools"]
                    srv.tools_cache = tools_list
                    srv.last_status = "connected"
                    srv.last_checked_at = utcnow()
                    await db.commit()
            for td in tools_list:
                orig_name = str(td.get("name") or "")
                if not orig_name:
                    continue
                alias = _make_mcp_tool_alias(srv.name, orig_name, used_tool_names)
                mcp_dispatch_map[alias] = (srv, orig_name)
                schema = _clean_json_schema(td.get("input_schema") or td.get("inputSchema"))
                declarations.append(
                    types.FunctionDeclaration(
                        name=alias,
                        description=f"[MCP: {srv.name}] {td.get('description') or orig_name}"[:1024],
                        parameters_json_schema=schema,
                    )
                )

    gemini_tools = [types.Tool(function_declarations=declarations)] if declarations else None

    # 5. Build multimodal conversation history for Gemini
    hist_res = await db.execute(
        select(Message)
        .where(Message.chat_id == chat.id)
        .order_by(Message.created_at.asc())
    )
    history_msgs = list(hist_res.scalars().all())[-MAX_HISTORY_MESSAGES:]

    # Collect asset IDs referenced on the current turn and recent messages so Gemini sees images natively
    recent_msgs_with_att = history_msgs[-4:]
    needed_asset_ids: set[str] = set()
    for hm in recent_msgs_with_att:
        for att in hm.attachments:
            aid = att.get("id")
            if aid:
                needed_asset_ids.add(str(aid))

    loaded_assets_map: dict[str, ChatAsset] = {}
    if needed_asset_ids:
        a_res = await db.execute(select(ChatAsset).where(ChatAsset.id.in_(needed_asset_ids)))
        loaded_assets_map = {a.id: a for a in a_res.scalars().all()}

    recent_msg_ids = {hm.id for hm in recent_msgs_with_att}
    contents: list[types.Content] = []
    for hm in history_msgs:
        role = "model" if hm.role == "assistant" else "user"
        msg_parts: list[types.Part] = []
        if hm.id in recent_msg_ids and hm.attachments:
            for att in hm.attachments:
                aid = str(att.get("id") or "")
                asset_obj = loaded_assets_map.get(aid)
                if asset_obj is not None and asset_obj.data_b64:
                    try:
                        img_bytes = base64.b64decode(asset_obj.data_b64)
                        msg_parts.append(
                            types.Part.from_bytes(data=img_bytes, mime_type=asset_obj.mime_type)
                        )
                    except Exception:
                        pass
        if hm.content:
            msg_parts.append(types.Part.from_text(text=hm.content))
        if msg_parts:
            contents.append(types.Content(role=role, parts=msg_parts))

    # 6. Execute Manual Agentic Tool-Calling Loop
    client = create_genai_client(resolved_creds)
    collected_text_parts: list[str] = []
    recorded_tool_calls: list[dict[str, Any]] = []
    turn_side_effects: dict[str, list[Any]] = {
        "sse_events": [],
        "artifacts": [],
        "artifact_ids": [],
        "citations": list(citations),
    }
    first_token_ms: int | None = None
    rounds_run = 0

    try:
        for _round in range(MAX_TOOL_ROUNDS):
            rounds_run = _round + 1
            yield format_sse_event(
                "status",
                {"stage": "thinking", "label": f"Generating with {effective_model}..."},
            )

            gen_config = types.GenerateContentConfig(
                system_instruction=system_instruction,
                tools=gemini_tools,
                automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
                temperature=0.4,
            )

            # SDK quirk: ALWAYS await generate_content_stream BEFORE async for
            stream = await client.aio.models.generate_content_stream(
                model=effective_model,
                contents=contents,
                config=gen_config,
            )

            round_model_parts: list[types.Part] = []
            round_function_calls: list[types.FunctionCall] = []
            streamed_any_token = False

            async for chunk in stream:
                candidates = getattr(chunk, "candidates", None) or []
                if candidates:
                    cand_content = getattr(candidates[0], "content", None)
                    parts = getattr(cand_content, "parts", None) or []
                    for part in parts:
                        round_model_parts.append(part)
                        is_thought = bool(getattr(part, "thought", False))
                        part_text = getattr(part, "text", None)
                        part_fc = getattr(part, "function_call", None)

                        if part_fc is not None:
                            round_function_calls.append(part_fc)
                        elif part_text:
                            if is_thought:
                                yield format_sse_event("thought", {"delta": part_text})
                            else:
                                if not streamed_any_token:
                                    streamed_any_token = True
                                    if first_token_ms is None:
                                        first_token_ms = int((time.perf_counter() - t_turn_start) * 1000)
                                    yield format_sse_event(
                                        "status",
                                        {"stage": "streaming", "label": "Writing response..."},
                                    )
                                collected_text_parts.append(part_text)
                                yield format_sse_event("token", {"delta": part_text})

            if not round_function_calls:
                break

            # Append model turn (preserving thought_signature & function_call parts)
            contents.append(types.Content(role="model", parts=round_model_parts))

            fn_response_parts: list[types.Part] = []
            for fc in round_function_calls:
                tc_id = getattr(fc, "id", None) or f"tc_{uuid.uuid4().hex[:8]}"
                fc_name = str(getattr(fc, "name", "") or "")
                fc_args = dict(getattr(fc, "args", None) or {})

                is_mcp = fc_name in mcp_dispatch_map
                source_label = f"mcp:{mcp_dispatch_map[fc_name][0].name}" if is_mcp else "builtin"
                display_name = mcp_dispatch_map[fc_name][1] if is_mcp else fc_name

                yield format_sse_event(
                    "status",
                    {"stage": "calling_tool", "label": f"Running tool: {display_name}..."},
                )
                yield format_sse_event(
                    "tool_call",
                    {
                        "id": tc_id,
                        "name": display_name,
                        "source": source_label,
                        "args": fc_args,
                    },
                )

                t0 = time.perf_counter()
                status_str = "ok"
                try:
                    if is_mcp:
                        srv, orig_tool_name = mcp_dispatch_map[fc_name]
                        tool_output = await call_external_mcp_tool(
                            srv, tool_name=orig_tool_name, arguments=fc_args
                        )
                    else:
                        tool_output = await _execute_builtin_tool(
                            db,
                            user,
                            chat,
                            fc_name,
                            fc_args,
                            turn_side_effects=turn_side_effects,
                        )
                    if isinstance(tool_output, dict) and tool_output.get("error"):
                        status_str = "error"
                except GooglyError as exc:
                    status_str = "error"
                    tool_output = {"error": exc.detail, "code": exc.code}
                except Exception as exc:
                    status_str = "error"
                    tool_output = {"error": str(exc)}

                duration_ms = int((time.perf_counter() - t0) * 1000)

                record = {
                    "id": tc_id,
                    "name": display_name,
                    "source": source_label,
                    "args": fc_args,
                    "result": tool_output,
                    "duration_ms": duration_ms,
                    "status": status_str,
                }
                recorded_tool_calls.append(record)
                yield format_sse_event("tool_result", record)

                # Flush any SSE side-effect events emitted by creative tools (asset_created, artifact_created)
                pending_sse = turn_side_effects.get("sse_events") or []
                while pending_sse:
                    ev_name, ev_payload = pending_sse.pop(0)
                    yield format_sse_event(ev_name, ev_payload)

                fn_response_parts.append(
                    types.Part.from_function_response(
                        name=fc_name,
                        response=tool_output if isinstance(tool_output, dict) else {"result": tool_output},
                    )
                )

            contents.append(types.Content(role="user", parts=fn_response_parts))

    except genai_errors.APIError as exc:
        err_msg = scrub_secret_from_text(
            str(getattr(exc, "message", None) or exc), resolved_creds.api_key
        )
        err_code_num = getattr(exc, "code", None)
        if err_code_num == 429 or "429" in err_msg or "RESOURCE_EXHAUSTED" in err_msg:
            yield format_sse_event(
                "error",
                {
                    "message": "Gemini API rate limit reached (429). Wait a few seconds and try again, or switch models in the composer.",
                    "code": "GEMINI_RATE_LIMITED",
                },
            )
            return
        yield format_sse_event(
            "error",
            {
                "message": f"Gemini API error ({effective_model}): {err_msg}",
                "code": "GEMINI_API_ERROR",
            },
        )
        return
    except (TimeoutError, httpx.TimeoutException):
        yield format_sse_event(
            "error",
            {
                "message": "Gemini timed out waiting for a response. Please try again.",
                "code": "GEMINI_TIMEOUT",
            },
        )
        return
    except GooglyError as exc:
        yield format_sse_event(
            "error",
            {
                "message": scrub_secret_from_text(exc.detail, resolved_creds.api_key),
                "code": exc.code or "AI_ERROR",
            },
        )
        return
    except Exception as exc:
        safe_exc = scrub_secret_from_text(str(exc), resolved_creds.api_key)
        if "timeout" in safe_exc.lower() or "timed out" in safe_exc.lower():
            yield format_sse_event(
                "error",
                {
                    "message": "Gemini timed out waiting for a response. Please try again.",
                    "code": "GEMINI_TIMEOUT",
                },
            )
            return
        yield format_sse_event(
            "error",
            {"message": f"Unexpected AI orchestration error: {safe_exc}", "code": "AI_ORCHESTRATION_ERROR"},
        )
        return
    finally:
        logger.info(
            "chat_stream chat=%s model=%s assemble_ms=%d first_token_ms=%s total_ms=%d rounds=%d tools=%d",
            chat.id,
            effective_model,
            t_assemble_ms,
            first_token_ms,
            int((time.perf_counter() - t_turn_start) * 1000),
            rounds_run,
            len(recorded_tool_calls),
        )
        try:
            client.close()
        except Exception:
            pass

    # 7. Persist final assistant message and link any created artifacts
    final_content = "".join(collected_text_parts).strip()
    done_ts = utcnow()
    created_artifacts = turn_side_effects.get("artifacts") or []
    created_artifact_ids = turn_side_effects.get("artifact_ids") or []

    assistant_msg = Message(
        chat_id=chat.id,
        sender_id=None,
        role="assistant",
        content=final_content,
        created_at=done_ts,
    )
    assistant_msg.tool_calls = recorded_tool_calls
    assistant_msg.citations = turn_side_effects.get("citations") or citations
    assistant_msg.artifacts = created_artifacts
    db.add(assistant_msg)
    await db.flush()

    if created_artifact_ids:
        art_res = await db.execute(
            select(ChatArtifact).where(ChatArtifact.id.in_(created_artifact_ids))
        )
        for art in art_res.scalars().all():
            art.message_id = assistant_msg.id
        for art_payload in created_artifacts:
            art_payload["message_id"] = assistant_msg.id
        assistant_msg.artifacts = created_artifacts

    chat.updated_at = done_ts
    await db.commit()
    await db.refresh(assistant_msg)

    yield format_sse_event(
        "done",
        {
            "message": serialize_message(assistant_msg, sender_name=None),
            "chat_title": chat.title,
            "model": effective_model,
        },
    )
