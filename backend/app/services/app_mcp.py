from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import require_mcp_scope
from app.models import (
    Chat,
    ChatCollaborator,
    EventSpace,
    KbDocument,
    McpToken,
    Memory,
    Message,
    Reference,
    Skill,
    User,
    ensure_utc,
    iso_utc,
    utcnow,
)
from app.schemas import (
    serialize_kb_doc,
    serialize_memory,
    serialize_reference,
    serialize_skill,
)
from app.security import GooglyError, validate_reference_url
from app.services.google_docs import (
    add_slide_to_presentation,
    append_google_sheet_rows,
    append_text_to_google_doc,
    list_google_docs,
    list_google_sheets,
    list_google_slides,
    read_google_doc_markdown,
    read_google_presentation,
    read_google_sheet,
    update_google_doc,
    update_google_sheet_values,
)
from app.services.kb_service import (
    create_kb_document,
    get_kb_doc_by_id_or_slug,
    search_kb_documents,
    slugify,
    update_kb_document,
)
from app.services.spaces_service import (
    build_space_column_condition,
    resolve_event_space_id,
    resolve_space_filter,
)

MCP_SERVER_NAME = "googly-workspace"
MCP_SERVER_TITLE = "Googly — GDG Kathmandu Community AI Workspace"
MCP_SERVER_VERSION = "1.0.0"
MCP_PROTOCOL_VERSION = "2025-03-26"


# Googly MCP Tools Contract (24 tools: Workspace + Event Spaces + Google Docs/Sheets/Slides)
MCP_TOOL_CATALOG: list[dict[str, Any]] = [
    {
        "name": "list_spaces",
        "required_scope": "kb:read",
        "description": (
            "List GDG Kathmandu Event Spaces (active or archived) with dates, venue, description, "
            "and full brand_guidelines_md so external agents can target a specific event."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "include_archived": {
                    "type": "boolean",
                    "default": False,
                    "description": "Include archived past events (default false)",
                },
            },
        },
    },
    {
        "name": "search_knowledge_base",
        "required_scope": "kb:read",
        "description": (
            "Search GDG Kathmandu Knowledge Base documents using Hybrid BM25 + Gemini Embeddings "
            "+ evidence priority ranking, optionally scoped to an Event Space slug/UUID or 'chapter'."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query string"},
                "category": {"type": "string", "description": "Optional KB category filter"},
                "evidence_tag": {
                    "type": "string",
                    "enum": ["published", "organizer_provided", "draft"],
                },
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter' for Chapter-wide only",
                },
                "include_chapter": {
                    "type": "boolean",
                    "default": True,
                    "description": "When filtering by a space, include Chapter-wide shared docs (default true)",
                },
                "include_pending": {"type": "boolean", "default": False},
                "limit": {"type": "integer", "default": 8, "minimum": 1, "maximum": 25},
            },
            "required": ["query"],
        },
    },
    {
        "name": "get_kb_document",
        "required_scope": "kb:read",
        "description": "Retrieve the full Markdown document and metadata for a Knowledge Base entry by UUID or slug.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "id_or_slug": {"type": "string", "description": "Document UUID or URL-safe slug"},
            },
            "required": ["id_or_slug"],
        },
    },
    {
        "name": "upsert_kb_document",
        "required_scope": "kb:write",
        "description": (
            "Create or update a Knowledge Base document by slug. "
            "Non-admin PATs automatically save updates as status='pending_review' for lead approval."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
                "title": {"type": "string"},
                "content_md": {"type": "string"},
                "category": {"type": "string", "default": "Event Operations"},
                "evidence_tag": {
                    "type": "string",
                    "enum": ["published", "organizer_provided", "draft"],
                    "default": "draft",
                },
                "tags": {"type": "array", "items": {"type": "string"}},
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter' for Chapter-wide",
                },
                "change_note": {"type": "string"},
            },
            "required": ["slug", "title", "content_md"],
        },
    },
    {
        "name": "list_skills",
        "required_scope": "skills:read",
        "description": "List Googly SKILL.md playbooks, optionally filtered by community role, search query, or Event Space.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "role": {"type": "string"},
                "query": {"type": "string"},
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter'",
                },
                "include_chapter": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "get_skill",
        "required_scope": "skills:read",
        "description": "Read the complete SKILL.md Markdown instructions for a Googly skill by slug or UUID.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug_or_id": {"type": "string"},
            },
            "required": ["slug_or_id"],
        },
    },
    {
        "name": "upsert_skill",
        "required_scope": "skills:write",
        "description": "Create or update a Googly SKILL.md playbook by slug.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string"},
                "name": {"type": "string"},
                "description": {"type": "string"},
                "content_md": {"type": "string"},
                "role_tags": {"type": "array", "items": {"type": "string"}},
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter'",
                },
            },
            "required": ["slug", "name", "description", "content_md"],
        },
    },
    {
        "name": "list_memories",
        "required_scope": "memory:read",
        "description": (
            "List memories visible to the PAT owner (global workspace guardrails/decisions "
            "optionally filtered by Event Space, and strictly isolated personal user memories)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "scope": {"type": "string", "enum": ["user", "global", "all"], "default": "all"},
                "category": {"type": "string"},
                "pinned_only": {"type": "boolean", "default": False},
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter' (applies to global memories)",
                },
                "include_chapter": {"type": "boolean", "default": True},
            },
        },
    },
    {
        "name": "save_memory",
        "required_scope": "memory:write",
        "description": (
            "Save a personal memory (scope='user') or workspace-wide global memory "
            "(scope='global', requires admin PAT owner), optionally scoped to an Event Space."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "content": {"type": "string"},
                "scope": {"type": "string", "enum": ["user", "global"], "default": "user"},
                "category": {"type": "string", "default": "general"},
                "pinned": {"type": "boolean", "default": False},
                "source_chat_id": {"type": "string"},
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter'",
                },
            },
            "required": ["content"],
        },
    },
    {
        "name": "add_reference",
        "required_scope": "references:write",
        "description": "Add a verified link, Google Doc, Drive folder, or note to the Googly References Collector.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "url": {"type": "string"},
                "ref_type": {
                    "type": "string",
                    "enum": ["url", "google_doc", "drive", "note", "asset"],
                    "default": "url",
                },
                "summary": {"type": "string"},
                "content_snippet": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter'",
                },
            },
            "required": ["title"],
        },
    },
    {
        "name": "list_references",
        "required_scope": "references:read",
        "description": "Search and list curated organizer references (links, forms, docs, notes), optionally filtered by Event Space.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "ref_type": {"type": "string"},
                "tag": {"type": "string"},
                "space": {
                    "type": "string",
                    "description": "Optional Event Space slug, UUID, or 'chapter'",
                },
                "include_chapter": {"type": "boolean", "default": True},
                "limit": {"type": "integer", "default": 25, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "list_shared_chats",
        "required_scope": "chats:read",
        "description": "List workspace-shared chats and the PAT owner's own conversations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "limit": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "get_chat_transcript",
        "required_scope": "chats:read",
        "description": "Read the full message transcript of a chat by UUID or share_slug (enforces access controls).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "chat_id_or_slug": {"type": "string"},
            },
            "required": ["chat_id_or_slug"],
        },
    },
    {
        "name": "list_google_docs",
        "required_scope": "kb:read",
        "description": "List Google Docs shared with the Googly workspace account or connected organizer.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional filename/text search filter"},
                "page_size": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "read_google_doc",
        "required_scope": "kb:read",
        "description": "Read a Google Doc as Markdown (including all tabs and tables) by file ID or Google Docs URL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_id": {"type": "string", "description": "Google Doc file ID or full docs.google.com URL"},
            },
            "required": ["file_id"],
        },
    },
    {
        "name": "append_google_doc",
        "required_scope": "kb:write",
        "description": "Append text or Markdown notes to the end of an existing Google Doc (requires Editor access).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_id": {"type": "string", "description": "Google Doc file ID or full docs.google.com URL"},
                "text": {"type": "string", "description": "Text to append to the document"},
            },
            "required": ["file_id", "text"],
        },
    },
    {
        "name": "update_google_doc",
        "required_scope": "kb:write",
        "description": (
            "Edit an existing Google Doc by replacing the full body (content_text) or performing find-and-replace "
            "(replace_text + with_text). Requires Editor access."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_id": {"type": "string", "description": "Google Doc file ID or full docs.google.com URL"},
                "content_text": {"type": "string", "description": "Full replacement body text (optional)"},
                "replace_text": {"type": "string", "description": "Exact substring to replace (optional)"},
                "with_text": {"type": "string", "description": "Replacement text for replace_text (optional)"},
                "match_case": {"type": "boolean", "default": False},
            },
            "required": ["file_id"],
        },
    },
    {
        "name": "list_google_sheets",
        "required_scope": "kb:read",
        "description": "List Google Sheets shared with the Googly workspace account or connected organizer.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional spreadsheet search filter"},
                "page_size": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "read_google_sheet",
        "required_scope": "kb:read",
        "description": (
            "Read a Google Sheet as structured values + Markdown table by spreadsheet ID or URL. "
            "Omit range_a1 to read across all tabs."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "spreadsheet_id": {"type": "string", "description": "Google Sheet ID or full docs.google.com URL"},
                "range_a1": {"type": "string", "description": "Optional A1 range (e.g. 'Speakers!A1:F50')"},
            },
            "required": ["spreadsheet_id"],
        },
    },
    {
        "name": "append_google_sheet_rows",
        "required_scope": "kb:write",
        "description": "Append one or more rows to a Google Sheet range (e.g. 'Speakers!A:D'). Requires Editor access.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spreadsheet_id": {"type": "string", "description": "Google Sheet ID or full docs.google.com URL"},
                "range_a1": {"type": "string", "description": "Target A1 range (e.g. 'Sheet1!A:D')"},
                "rows": {
                    "type": "array",
                    "items": {"type": "array", "items": {"type": "string"}},
                    "description": "2D array of rows to append",
                },
            },
            "required": ["spreadsheet_id", "range_a1", "rows"],
        },
    },
    {
        "name": "update_google_sheet_values",
        "required_scope": "kb:write",
        "description": "Write/overwrite values in a Google Sheet A1 range (e.g. 'Budget!B2:D5'). Requires Editor access.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "spreadsheet_id": {"type": "string", "description": "Google Sheet ID or full docs.google.com URL"},
                "range_a1": {"type": "string", "description": "Target A1 range (e.g. 'Sheet1!A1:C3')"},
                "values": {
                    "type": "array",
                    "items": {"type": "array", "items": {"type": "string"}},
                    "description": "2D array of cell values to write",
                },
            },
            "required": ["spreadsheet_id", "range_a1", "values"],
        },
    },
    {
        "name": "list_google_slides",
        "required_scope": "kb:read",
        "description": "List Google Slides presentations shared with the Googly workspace account or connected organizer.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Optional presentation search filter"},
                "page_size": {"type": "integer", "default": 20, "minimum": 1, "maximum": 100},
            },
        },
    },
    {
        "name": "read_google_presentation",
        "required_scope": "kb:read",
        "description": "Read a Google Slides deck (slide titles, body text, speaker notes) by ID or URL.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "presentation_id": {"type": "string", "description": "Google Slides ID or full docs.google.com URL"},
            },
            "required": ["presentation_id"],
        },
    },
    {
        "name": "add_google_slide",
        "required_scope": "kb:write",
        "description": "Append a new slide with title, body text, and optional speaker notes to an existing Google Slides deck.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "presentation_id": {"type": "string", "description": "Google Slides ID or full docs.google.com URL"},
                "title": {"type": "string"},
                "body": {"type": "string", "default": ""},
                "speaker_notes": {"type": "string", "default": ""},
            },
            "required": ["presentation_id", "title"],
        },
    },
]

TOOL_SCOPE_MAP: dict[str, str] = {t["name"]: t["required_scope"] for t in MCP_TOOL_CATALOG}


def get_mcp_info_payload() -> dict[str, Any]:
    return {
        "name": MCP_SERVER_NAME,
        "title": MCP_SERVER_TITLE,
        "version": MCP_SERVER_VERSION,
        "protocol_version": MCP_PROTOCOL_VERSION,
        "transport": "streamable_http",
        "endpoint": "/mcp",
        "auth": {"type": "bearer", "token_prefix": "googly_pat_"},
        "tools": MCP_TOOL_CATALOG,
    }


def get_mcp_tools_list_result() -> dict[str, Any]:
    return {
        "tools": [
            {
                "name": t["name"],
                "description": t["description"],
                "inputSchema": t["inputSchema"],
            }
            for t in MCP_TOOL_CATALOG
        ]
    }


_GOOGLE_ID_RE = re.compile(r"/d/([A-Za-z0-9_-]{10,})")


def _extract_google_file_id(value: str, *, field_name: str = "file_id") -> str:
    raw = str(value or "").strip()
    if not raw:
        raise GooglyError(status_code=422, detail=f"'{field_name}' is required", code="INVALID_PARAMS")
    m = _GOOGLE_ID_RE.search(raw)
    return m.group(1) if m else raw


async def _can_user_read_chat(db: AsyncSession, chat: Chat, user: User) -> bool:
    if chat.owner_id == user.id:
        return True
    if chat.share_mode in ("workspace_view", "workspace_collab", "link_view"):
        return True
    collab_res = await db.execute(
        select(ChatCollaborator.id).where(
            ChatCollaborator.chat_id == chat.id,
            ChatCollaborator.user_id == user.id,
        )
    )
    return collab_res.scalar_one_or_none() is not None


async def execute_mcp_tool(
    db: AsyncSession,
    *,
    pat: McpToken,
    user: User,
    name: str,
    arguments: dict[str, Any],
) -> dict[str, Any]:
    """Execute one of the 13 Googly MCP tools with strict PAT scope & RBAC enforcement."""
    if name not in TOOL_SCOPE_MAP:
        raise GooglyError(status_code=404, detail=f"Unknown MCP tool '{name}'", code="UNKNOWN_TOOL")

    require_mcp_scope(pat, TOOL_SCOPE_MAP[name])
    args = arguments if isinstance(arguments, dict) else {}

    # 0. list_spaces
    if name == "list_spaces":
        include_archived = bool(args.get("include_archived", False))
        stmt = select(EventSpace)
        if not include_archived:
            stmt = stmt.where(EventSpace.status != "archived")
        stmt = stmt.order_by(EventSpace.is_default.desc(), EventSpace.created_at.asc())
        spaces = list((await db.execute(stmt)).scalars().all())
        return {
            "total": len(spaces),
            "spaces": [
                {
                    "id": s.id,
                    "slug": s.slug,
                    "name": s.name,
                    "status": s.status,
                    "event_dates": s.event_dates,
                    "venue": s.venue,
                    "description": s.description,
                    "brand_guidelines_md": s.brand_guidelines_md,
                    "accent_color": s.accent_color,
                    "is_default": s.is_default,
                    "updated_at": iso_utc(s.updated_at),
                }
                for s in spaces
            ],
        }

    # 1. search_knowledge_base
    if name == "search_knowledge_base":
        query = str(args.get("query") or "").strip()
        if not query:
            raise GooglyError(status_code=422, detail="'query' is required", code="INVALID_PARAMS")
        limit = min(max(int(args.get("limit") or 8), 1), 25)
        space_arg = args.get("space")
        include_chapter = bool(args.get("include_chapter", True))
        hits, _ = await search_kb_documents(
            db,
            q=query,
            category=args.get("category"),
            evidence_tag=args.get("evidence_tag"),
            status=None,
            space_id=str(space_arg) if space_arg is not None else None,
            include_chapter=include_chapter,
            include_pending=bool(args.get("include_pending", False)),
            limit=limit,
            user=user,
        )
        return {
            "total": len(hits),
            "hits": [
                {
                    "id": h.document.id,
                    "slug": h.document.slug,
                    "title": h.document.title,
                    "category": h.document.category,
                    "evidence_tag": h.document.evidence_tag,
                    "status": h.document.status,
                    "event_space_id": h.document.event_space_id,
                    "excerpt": h.excerpt,
                    "score": h.score,
                    "tags": h.document.tags,
                }
                for h in hits
            ],
        }

    # 2. get_kb_document
    if name == "get_kb_document":
        id_or_slug = str(args.get("id_or_slug") or "").strip()
        if not id_or_slug:
            raise GooglyError(status_code=422, detail="'id_or_slug' is required", code="INVALID_PARAMS")
        doc = await get_kb_doc_by_id_or_slug(db, id_or_slug)
        if doc is None:
            raise GooglyError(status_code=404, detail=f"KB document '{id_or_slug}' not found", code="NOT_FOUND")
        return {
            "id": doc.id,
            "slug": doc.slug,
            "title": doc.title,
            "category": doc.category,
            "evidence_tag": doc.evidence_tag,
            "status": doc.status,
            "content_md": doc.content_md,
            "tags": doc.tags,
            "source_path": doc.source_path,
            "google_doc_id": doc.google_doc_id,
            "event_space_id": doc.event_space_id,
            "version": doc.version,
            "updated_at": iso_utc(doc.updated_at),
        }

    # 3. upsert_kb_document
    if name == "upsert_kb_document":
        raw_slug = str(args.get("slug") or "").strip()
        title = str(args.get("title") or "").strip()
        content_md = str(args.get("content_md") or "")
        if not raw_slug or not title:
            raise GooglyError(
                status_code=422, detail="'slug', 'title', and 'content_md' are required", code="INVALID_PARAMS"
            )
        has_space_arg = "space" in args
        space_arg = args.get("space")
        norm_slug = slugify(raw_slug)
        existing = await get_kb_doc_by_id_or_slug(db, norm_slug)
        if existing is not None:
            updated = await update_kb_document(
                db,
                doc=existing,
                user=user,
                title=title,
                category=args.get("category"),
                evidence_tag=args.get("evidence_tag"),
                content_md=content_md,
                tags=args.get("tags"),
                event_space_id=str(space_arg) if space_arg is not None else None,
                update_space=has_space_arg,
                change_note=str(args.get("change_note") or "Updated via Googly MCP"),
            )
            return {
                "action": "updated",
                "document": serialize_kb_doc(updated).model_dump(mode="json"),
                "review_required": updated.status == "pending_review" or updated.has_draft,
            }
        created = await create_kb_document(
            db,
            user=user,
            title=title,
            slug=norm_slug,
            content_md=content_md,
            category=str(args.get("category") or "Event Operations"),
            evidence_tag=str(args.get("evidence_tag") or "draft"),
            status="published" if user.is_admin else "pending_review",
            tags=list(args.get("tags") or []),
            event_space_id=str(space_arg) if space_arg is not None else None,
            change_note=str(args.get("change_note") or "Created via Googly MCP"),
        )
        return {
            "action": "created",
            "document": serialize_kb_doc(created).model_dump(mode="json"),
            "review_required": created.status == "pending_review",
        }

    # 4. list_skills
    if name == "list_skills":
        sk_stmt = select(Skill).order_by(Skill.is_builtin.desc(), Skill.name.asc())
        space_arg = args.get("space")
        if space_arg is not None:
            mode, resolved_id = await resolve_space_filter(db, str(space_arg))
            cond = build_space_column_condition(
                Skill.event_space_id,
                mode,
                resolved_id,
                include_chapter=bool(args.get("include_chapter", True)),
            )
            if cond is not None:
                sk_stmt = sk_stmt.where(cond)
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
                if q in s.name.lower()
                or q in s.slug.lower()
                or q in s.description.lower()
                or q in s.content_md.lower()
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
                    "event_space_id": s.event_space_id,
                    "updated_at": iso_utc(s.updated_at),
                }
                for s in skills
            ],
        }

    # 5. get_skill
    if name == "get_skill":
        key = str(args.get("slug_or_id") or "").strip()
        if not key:
            raise GooglyError(status_code=422, detail="'slug_or_id' is required", code="INVALID_PARAMS")
        res = await db.execute(select(Skill).where(or_(Skill.id == key, Skill.slug == key)))
        skill = res.scalar_one_or_none()
        if skill is None:
            raise GooglyError(status_code=404, detail=f"Skill '{key}' not found", code="NOT_FOUND")
        return {
            "id": skill.id,
            "slug": skill.slug,
            "name": skill.name,
            "description": skill.description,
            "role_tags": skill.role_tags,
            "content_md": skill.content_md,
            "is_builtin": skill.is_builtin,
            "event_space_id": skill.event_space_id,
            "updated_at": iso_utc(skill.updated_at),
        }

    # 6. upsert_skill
    if name == "upsert_skill":
        raw_slug = str(args.get("slug") or "").strip()
        sk_name = str(args.get("name") or "").strip()
        desc = str(args.get("description") or "").strip()
        content_md = str(args.get("content_md") or "")
        if not raw_slug or not sk_name:
            raise GooglyError(
                status_code=422, detail="'slug', 'name', 'description', and 'content_md' are required", code="INVALID_PARAMS"
            )
        has_space_arg = "space" in args
        resolved_space_id = (
            await resolve_event_space_id(db, str(args["space"]) if args["space"] is not None else None)
            if has_space_arg
            else None
        )
        norm_slug = slugify(raw_slug, max_length=120)
        res = await db.execute(select(Skill).where(Skill.slug == norm_slug))
        existing = res.scalar_one_or_none()
        now = utcnow()
        if existing is not None:
            existing.name = sk_name
            existing.description = desc
            existing.content_md = content_md
            if "role_tags" in args and args["role_tags"] is not None:
                existing.role_tags = list(args["role_tags"])
            if has_space_arg:
                existing.event_space_id = resolved_space_id
            existing.updated_at = now
            await db.commit()
            await db.refresh(existing)
            return {"action": "updated", "skill": serialize_skill(existing).model_dump(mode="json")}

        created = Skill(
            slug=norm_slug,
            name=sk_name,
            description=desc,
            content_md=content_md,
            is_builtin=False,
            event_space_id=resolved_space_id,
            created_by_id=user.id,
            updated_at=now,
        )
        created.role_tags = list(args.get("role_tags") or [])
        db.add(created)
        await db.commit()
        await db.refresh(created)
        return {"action": "created", "skill": serialize_skill(created).model_dump(mode="json")}

    # 7. list_memories (strict user isolation + optional Event Space filter on global memories!)
    if name == "list_memories":
        scope = str(args.get("scope") or "all").strip().lower()
        category = str(args.get("category") or "").strip().lower()
        pinned_only = bool(args.get("pinned_only", False))
        space_arg = args.get("space")
        space_cond = None
        if space_arg is not None:
            mode, resolved_id = await resolve_space_filter(db, str(space_arg))
            space_cond = build_space_column_condition(
                Memory.event_space_id,
                mode,
                resolved_id,
                include_chapter=bool(args.get("include_chapter", True)),
            )

        if scope == "user":
            cond = and_(Memory.scope == "user", Memory.owner_id == user.id)
        elif scope == "global":
            cond = (
                and_(Memory.scope == "global", space_cond)
                if space_cond is not None
                else (Memory.scope == "global")
            )
        else:
            global_cond = (
                and_(Memory.scope == "global", space_cond)
                if space_cond is not None
                else (Memory.scope == "global")
            )
            cond = or_(
                global_cond,
                and_(Memory.scope == "user", Memory.owner_id == user.id),
            )

        stmt = select(Memory).where(cond).order_by(Memory.pinned.desc(), Memory.updated_at.desc())
        if pinned_only:
            stmt = stmt.where(Memory.pinned.is_(True))
        res = await db.execute(stmt)
        memories = list(res.scalars().all())
        if category:
            memories = [m for m in memories if m.category.lower() == category]
        return {
            "total": len(memories),
            "memories": [
                {
                    "id": m.id,
                    "scope": m.scope,
                    "category": m.category,
                    "content": m.content,
                    "pinned": m.pinned,
                    "source_chat_id": m.source_chat_id,
                    "event_space_id": m.event_space_id,
                    "updated_at": iso_utc(m.updated_at),
                }
                for m in memories
            ],
        }

    # 8. save_memory
    if name == "save_memory":
        content = str(args.get("content") or "").strip()
        if not content:
            raise GooglyError(status_code=422, detail="'content' is required", code="INVALID_PARAMS")
        scope = str(args.get("scope") or "user").strip().lower()
        if scope not in ("user", "global"):
            raise GooglyError(status_code=422, detail="scope must be 'user' or 'global'", code="INVALID_PARAMS")
        if scope == "global" and not user.is_admin:
            raise GooglyError(
                status_code=403,
                detail="Only admin PAT owners can save global workspace memories.",
                code="ADMIN_REQUIRED",
            )
        space_arg = args.get("space")
        resolved_space_id = await resolve_event_space_id(
            db, str(space_arg) if space_arg is not None else None
        )
        now = utcnow()
        mem = Memory(
            scope=scope,
            owner_id=user.id,
            category=str(args.get("category") or "general").strip() or "general",
            content=content,
            source_chat_id=args.get("source_chat_id"),
            event_space_id=resolved_space_id,
            pinned=bool(args.get("pinned", False)),
            created_at=now,
            updated_at=now,
        )
        db.add(mem)
        await db.commit()
        await db.refresh(mem)
        return {"memory": serialize_memory(mem).model_dump(mode="json")}

    # 9. add_reference
    if name == "add_reference":
        title = str(args.get("title") or "").strip()
        if not title:
            raise GooglyError(status_code=422, detail="'title' is required", code="INVALID_PARAMS")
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
        space_arg = args.get("space")
        resolved_space_id = await resolve_event_space_id(
            db, str(space_arg) if space_arg is not None else None
        )
        ref = Reference(
            title=title,
            url=cleaned_url,
            ref_type=ref_type,
            summary=str(args.get("summary") or ""),
            content_snippet=str(args.get("content_snippet") or ""),
            event_space_id=resolved_space_id,
            created_by_id=user.id,
            created_at=utcnow(),
        )
        ref.tags = list(args.get("tags") or [])
        db.add(ref)
        await db.commit()
        await db.refresh(ref)
        return {"reference": serialize_reference(ref).model_dump(mode="json")}

    # 10. list_references
    if name == "list_references":
        ref_stmt = select(Reference).order_by(Reference.created_at.desc())
        space_arg = args.get("space")
        if space_arg is not None:
            mode, resolved_id = await resolve_space_filter(db, str(space_arg))
            cond = build_space_column_condition(
                Reference.event_space_id,
                mode,
                resolved_id,
                include_chapter=bool(args.get("include_chapter", True)),
            )
            if cond is not None:
                ref_stmt = ref_stmt.where(cond)
        res = await db.execute(ref_stmt)
        refs = list(res.scalars().all())
        q = str(args.get("query") or "").strip().lower()
        rt = str(args.get("ref_type") or "").strip().lower()
        tag = str(args.get("tag") or "").strip().lower()
        limit = min(max(int(args.get("limit") or 25), 1), 100)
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
                or any(q in t.lower() for t in r.tags)
            ]
        return {
            "total": len(refs),
            "references": [serialize_reference(r).model_dump(mode="json") for r in refs[:limit]],
        }

    # 11. list_shared_chats
    if name == "list_shared_chats":
        q = str(args.get("query") or "").strip().lower()
        limit = min(max(int(args.get("limit") or 20), 1), 100)
        collab_res = await db.execute(
            select(ChatCollaborator.chat_id).where(ChatCollaborator.user_id == user.id)
        )
        collab_ids = set(collab_res.scalars().all())

        c_res = await db.execute(
            select(Chat)
            .where(
                or_(
                    Chat.owner_id == user.id,
                    Chat.share_mode.in_(("workspace_view", "workspace_collab")),
                    Chat.id.in_(collab_ids) if collab_ids else False,
                )
            )
            .order_by(Chat.updated_at.desc())
        )
        chats = list(c_res.scalars().all())
        if q:
            chats = [c for c in chats if q in c.title.lower()]

        owner_ids = {c.owner_id for c in chats}
        owners: dict[str, str] = {}
        if owner_ids:
            u_res = await db.execute(select(User.id, User.full_name).where(User.id.in_(owner_ids)))
            owners = {uid: uname for uid, uname in u_res.all()}

        return {
            "total": len(chats),
            "chats": [
                {
                    "id": c.id,
                    "title": c.title,
                    "owner_name": owners.get(c.owner_id, "Organizer"),
                    "model": c.model,
                    "share_mode": c.share_mode,
                    "share_slug": c.share_slug,
                    "event_space_id": c.event_space_id,
                    "updated_at": iso_utc(c.updated_at),
                }
                for c in chats[:limit]
            ],
        }

    # 12. get_chat_transcript
    if name == "get_chat_transcript":
        key = str(args.get("chat_id_or_slug") or "").strip()
        if not key:
            raise GooglyError(status_code=422, detail="'chat_id_or_slug' is required", code="INVALID_PARAMS")
        c_res = await db.execute(
            select(Chat).where(or_(Chat.id == key, Chat.share_slug == key))
        )
        chat = c_res.scalar_one_or_none()
        if chat is None:
            raise GooglyError(status_code=404, detail=f"Chat '{key}' not found", code="NOT_FOUND")
        if not await _can_user_read_chat(db, chat, user):
            raise GooglyError(
                status_code=403,
                detail="You do not have permission to read this chat transcript.",
                code="FORBIDDEN",
            )

        owner_res = await db.execute(select(User.full_name).where(User.id == chat.owner_id))
        owner_name = owner_res.scalar_one_or_none() or "Organizer"

        m_res = await db.execute(
            select(Message)
            .where(Message.chat_id == chat.id)
            .order_by(Message.created_at.asc())
        )
        msgs = list(m_res.scalars().all())
        sender_ids = {m.sender_id for m in msgs if m.sender_id}
        sender_names: dict[str, str] = {}
        if sender_ids:
            su_res = await db.execute(select(User.id, User.full_name).where(User.id.in_(sender_ids)))
            sender_names = {uid: uname for uid, uname in su_res.all()}

        return {
            "chat": {
                "id": chat.id,
                "title": chat.title,
                "owner_id": chat.owner_id,
                "owner_name": owner_name,
                "model": chat.model,
                "active_skill_ids": chat.active_skill_ids,
                "active_mcp_ids": chat.active_mcp_ids,
                "share_mode": chat.share_mode,
                "share_slug": chat.share_slug,
                "event_space_id": chat.event_space_id,
                "created_at": iso_utc(chat.created_at),
                "updated_at": iso_utc(chat.updated_at),
            },
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "sender_name": sender_names.get(m.sender_id) if m.sender_id else None,
                    "content": m.content,
                    "citations": m.citations,
                    "created_at": iso_utc(m.created_at),
                }
                for m in msgs
            ],
        }

    # 13. Google Docs tools
    if name == "list_google_docs":
        q = str(args.get("query") or "").strip() or None
        page_size = min(max(int(args.get("page_size") or 20), 1), 100)
        items = await list_google_docs(db, user, q=q, page_size=page_size)
        return {"total": len(items), "docs": items}

    if name == "read_google_doc":
        file_id = _extract_google_file_id(str(args.get("file_id") or ""), field_name="file_id")
        return await read_google_doc_markdown(db, user, file_id)

    if name == "append_google_doc":
        file_id = _extract_google_file_id(str(args.get("file_id") or ""), field_name="file_id")
        text = str(args.get("text") or "")
        if not text:
            raise GooglyError(status_code=422, detail="'text' is required", code="INVALID_PARAMS")
        return await append_text_to_google_doc(db, user, file_id, text)

    if name == "update_google_doc":
        file_id = _extract_google_file_id(str(args.get("file_id") or ""), field_name="file_id")
        return await update_google_doc(
            db,
            user,
            file_id,
            content_text=args.get("content_text"),
            replace_text=args.get("replace_text"),
            with_text=args.get("with_text"),
            match_case=bool(args.get("match_case", False)),
        )

    # 14. Google Sheets tools
    if name == "list_google_sheets":
        q = str(args.get("query") or "").strip() or None
        page_size = min(max(int(args.get("page_size") or 20), 1), 100)
        items = await list_google_sheets(db, user, q=q, page_size=page_size)
        return {"total": len(items), "sheets": items}

    if name == "read_google_sheet":
        sheet_id = _extract_google_file_id(
            str(args.get("spreadsheet_id") or ""), field_name="spreadsheet_id"
        )
        range_a1 = str(args.get("range_a1") or "").strip() or None
        return await read_google_sheet(db, user, sheet_id, range_a1=range_a1)

    if name == "append_google_sheet_rows":
        sheet_id = _extract_google_file_id(
            str(args.get("spreadsheet_id") or ""), field_name="spreadsheet_id"
        )
        range_a1 = str(args.get("range_a1") or "").strip()
        rows = args.get("rows")
        if not range_a1 or not isinstance(rows, list):
            raise GooglyError(
                status_code=422,
                detail="'range_a1' and 'rows' array are required",
                code="INVALID_PARAMS",
            )
        return await append_google_sheet_rows(db, user, sheet_id, range_a1=range_a1, rows=rows)

    if name == "update_google_sheet_values":
        sheet_id = _extract_google_file_id(
            str(args.get("spreadsheet_id") or ""), field_name="spreadsheet_id"
        )
        range_a1 = str(args.get("range_a1") or "").strip()
        values = args.get("values")
        if not range_a1 or not isinstance(values, list):
            raise GooglyError(
                status_code=422,
                detail="'range_a1' and 'values' array are required",
                code="INVALID_PARAMS",
            )
        return await update_google_sheet_values(
            db, user, sheet_id, range_a1=range_a1, values=values
        )

    # 15. Google Slides tools
    if name == "list_google_slides":
        q = str(args.get("query") or "").strip() or None
        page_size = min(max(int(args.get("page_size") or 20), 1), 100)
        items = await list_google_slides(db, user, q=q, page_size=page_size)
        return {"total": len(items), "presentations": items}

    if name == "read_google_presentation":
        pres_id = _extract_google_file_id(
            str(args.get("presentation_id") or ""), field_name="presentation_id"
        )
        return await read_google_presentation(db, user, pres_id)

    if name == "add_google_slide":
        pres_id = _extract_google_file_id(
            str(args.get("presentation_id") or ""), field_name="presentation_id"
        )
        title = str(args.get("title") or "").strip()
        if not title:
            raise GooglyError(status_code=422, detail="'title' is required", code="INVALID_PARAMS")
        return await add_slide_to_presentation(
            db,
            user,
            pres_id,
            title=title,
            body=str(args.get("body") or ""),
            speaker_notes=str(args.get("speaker_notes") or ""),
        )

    raise GooglyError(status_code=404, detail=f"Unknown MCP tool '{name}'", code="UNKNOWN_TOOL")


async def list_mcp_resources(
    db: AsyncSession,
    *,
    pat: McpToken,
    user: User,
) -> dict[str, Any]:
    resources: list[dict[str, Any]] = []
    scopes = set(pat.scopes)
    is_all = "admin" in scopes

    if is_all or "kb:read" in scopes:
        kb_res = await db.execute(
            select(KbDocument)
            .where(KbDocument.status == "published")
            .order_by(KbDocument.updated_at.desc())
            .limit(50)
        )
        for doc in kb_res.scalars().all():
            resources.append(
                {
                    "uri": f"googly://kb/{doc.slug}",
                    "name": doc.title,
                    "description": f"[{doc.category} · {doc.evidence_tag}] Knowledge Base document",
                    "mimeType": "text/markdown",
                }
            )

    if is_all or "skills:read" in scopes:
        sk_res = await db.execute(select(Skill).order_by(Skill.name.asc()).limit(50))
        for sk in sk_res.scalars().all():
            resources.append(
                {
                    "uri": f"googly://skills/{sk.slug}",
                    "name": f"Skill: {sk.name}",
                    "description": sk.description,
                    "mimeType": "text/markdown",
                }
            )

    if is_all or "memory:read" in scopes:
        resources.append(
            {
                "uri": "googly://memory/me",
                "name": f"Memories for {user.full_name}",
                "description": "Pinned global workspace guardrails + personal organizer memories",
                "mimeType": "application/json",
            }
        )

    return {"resources": resources}


async def read_mcp_resource(
    db: AsyncSession,
    *,
    pat: McpToken,
    user: User,
    uri: str,
) -> dict[str, Any]:
    cleaned = (uri or "").strip()
    if cleaned.startswith("googly://kb/"):
        require_mcp_scope(pat, "kb:read")
        slug = cleaned[len("googly://kb/") :]
        doc = await get_kb_doc_by_id_or_slug(db, slug)
        if doc is None:
            raise GooglyError(status_code=404, detail=f"KB resource '{uri}' not found", code="NOT_FOUND")
        return {
            "contents": [
                {
                    "uri": cleaned,
                    "mimeType": "text/markdown",
                    "text": doc.content_md,
                }
            ]
        }

    if cleaned.startswith("googly://skills/"):
        require_mcp_scope(pat, "skills:read")
        slug = cleaned[len("googly://skills/") :]
        res = await db.execute(select(Skill).where(or_(Skill.slug == slug, Skill.id == slug)))
        sk = res.scalar_one_or_none()
        if sk is None:
            raise GooglyError(status_code=404, detail=f"Skill resource '{uri}' not found", code="NOT_FOUND")
        return {
            "contents": [
                {
                    "uri": cleaned,
                    "mimeType": "text/markdown",
                    "text": sk.content_md,
                }
            ]
        }

    if cleaned == "googly://memory/me":
        require_mcp_scope(pat, "memory:read")
        m_res = await db.execute(
            select(Memory)
            .where(
                or_(
                    Memory.scope == "global",
                    and_(Memory.scope == "user", Memory.owner_id == user.id),
                )
            )
            .order_by(Memory.pinned.desc(), Memory.updated_at.desc())
        )
        mems = [
            {
                "id": m.id,
                "scope": m.scope,
                "category": m.category,
                "content": m.content,
                "pinned": m.pinned,
                "updated_at": iso_utc(ensure_utc(m.updated_at)),
            }
            for m in m_res.scalars().all()
        ]
        return {
            "contents": [
                {
                    "uri": cleaned,
                    "mimeType": "application/json",
                    "text": json.dumps({"user": user.full_name, "memories": mems}, ensure_ascii=False, indent=2),
                }
            ]
        }

    raise GooglyError(status_code=404, detail=f"Unknown resource URI '{uri}'", code="NOT_FOUND")
