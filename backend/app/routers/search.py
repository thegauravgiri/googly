from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.models import (
    Chat,
    ChatCollaborator,
    Memory,
    Reference,
    Skill,
    SocialDesign,
    User,
    ensure_utc,
)
from app.schemas import (
    SearchChatHit,
    SearchDesignHit,
    SearchKbHit,
    SearchMemoryHit,
    SearchOut,
    SearchReferenceHit,
    SearchSkillHit,
)
from app.services.kb_service import search_kb_documents
from app.services.spaces_service import build_space_column_condition, resolve_space_filter

router = APIRouter(prefix="/api/v1/search", tags=["search"])


@router.get("", response_model=SearchOut)
async def global_search(
    q: str = Query(default=""),
    scope: str = Query(default="all"),
    space_id: str | None = Query(default=None),
    include_chapter: bool = Query(default=True),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SearchOut:
    q_clean = q.strip()
    q_l = q_clean.lower()
    scopes = (
        {"kb", "skills", "chats", "references", "designs", "memories"}
        if scope == "all"
        else {scope.strip().lower()}
    )

    space_mode, resolved_space_id = (
        await resolve_space_filter(db, space_id) if space_id is not None else ("all", None)
    )

    result = SearchOut()

    if "kb" in scopes:
        hits, _ = await search_kb_documents(
            db,
            q=q_clean,
            status=None,
            space_id=space_id,
            include_chapter=include_chapter,
            include_pending=True,
            limit=limit,
            user=current_user,
        )
        result.kb = [
            SearchKbHit(
                id=h.document.id,
                slug=h.document.slug,
                title=h.document.title,
                category=h.document.category,
                evidence_tag=h.document.evidence_tag,
                status=h.document.status,
                event_space_id=h.document.event_space_id,
            )
            for h in hits
        ]

    if "skills" in scopes:
        sk_stmt = select(Skill).order_by(Skill.is_builtin.desc(), Skill.name.asc())
        sk_cond = build_space_column_condition(
            Skill.event_space_id, space_mode, resolved_space_id, include_chapter=include_chapter
        )
        if sk_cond is not None:
            sk_stmt = sk_stmt.where(sk_cond)
        s_res = await db.execute(sk_stmt)
        skills = list(s_res.scalars().all())
        if q_l:
            skills = [
                s
                for s in skills
                if q_l in s.name.lower()
                or q_l in s.slug.lower()
                or q_l in s.description.lower()
                or q_l in s.content_md.lower()
            ]
        result.skills = [
            SearchSkillHit(
                id=s.id,
                slug=s.slug,
                name=s.name,
                description=s.description,
                role_tags=s.role_tags,
                event_space_id=s.event_space_id,
            )
            for s in skills[:limit]
        ]

    if "chats" in scopes:
        collab_res = await db.execute(
            select(ChatCollaborator.chat_id).where(ChatCollaborator.user_id == current_user.id)
        )
        collab_chat_ids = set(collab_res.scalars().all())

        chat_stmt = select(Chat).where(
            or_(
                Chat.owner_id == current_user.id,
                Chat.share_mode.in_(("workspace_view", "workspace_collab")),
                Chat.id.in_(collab_chat_ids) if collab_chat_ids else False,
            )
        )
        chat_space_cond = build_space_column_condition(
            Chat.event_space_id, space_mode, resolved_space_id, include_chapter=False
        )
        if chat_space_cond is not None:
            chat_stmt = chat_stmt.where(chat_space_cond)
        c_res = await db.execute(chat_stmt.order_by(Chat.updated_at.desc()))
        chats = list(c_res.scalars().all())
        if q_l:
            chats = [c for c in chats if q_l in c.title.lower()]
        result.chats = [
            SearchChatHit(
                id=c.id,
                title=c.title,
                share_mode=c.share_mode,
                event_space_id=c.event_space_id,
                updated_at=ensure_utc(c.updated_at),
            )
            for c in chats[:limit]
        ]

    if "references" in scopes:
        ref_stmt = select(Reference).order_by(Reference.created_at.desc())
        ref_cond = build_space_column_condition(
            Reference.event_space_id, space_mode, resolved_space_id, include_chapter=include_chapter
        )
        if ref_cond is not None:
            ref_stmt = ref_stmt.where(ref_cond)
        r_res = await db.execute(ref_stmt)
        refs = list(r_res.scalars().all())
        if q_l:
            refs = [
                r
                for r in refs
                if q_l in r.title.lower()
                or (r.url and q_l in r.url.lower())
                or q_l in r.summary.lower()
                or q_l in r.content_snippet.lower()
                or any(q_l in t.lower() for t in r.tags)
            ]
        result.references = [
            SearchReferenceHit(
                id=r.id,
                title=r.title,
                url=r.url,
                ref_type=r.ref_type,
                event_space_id=r.event_space_id,
            )
            for r in refs[:limit]
        ]

    if "designs" in scopes:
        d_res = await db.execute(select(SocialDesign).order_by(SocialDesign.updated_at.desc()))
        designs = list(d_res.scalars().all())
        if q_l:
            designs = [
                d
                for d in designs
                if q_l in d.title.lower()
                or q_l in d.template_id.lower()
                or q_l in d.config_json.lower()
            ]
        result.designs = [
            SearchDesignHit(
                id=d.id,
                title=d.title,
                template_id=d.template_id,
                aspect_ratio=d.aspect_ratio,
            )
            for d in designs[:limit]
        ]

    if "memories" in scopes:
        mem_space_cond = build_space_column_condition(
            Memory.event_space_id, space_mode, resolved_space_id, include_chapter=include_chapter
        )
        global_mem_cond = (
            and_(Memory.scope == "global", mem_space_cond)
            if mem_space_cond is not None
            else (Memory.scope == "global")
        )
        m_res = await db.execute(
            select(Memory)
            .where(
                or_(
                    global_mem_cond,
                    and_(Memory.scope == "user", Memory.owner_id == current_user.id),
                )
            )
            .order_by(Memory.pinned.desc(), Memory.updated_at.desc())
        )
        mems = list(m_res.scalars().all())
        if q_l:
            mems = [
                m
                for m in mems
                if q_l in m.content.lower() or q_l in m.category.lower()
            ]
        result.memories = [
            SearchMemoryHit(
                id=m.id,
                scope=m.scope,
                category=m.category,
                content=m.content,
                pinned=m.pinned,
                event_space_id=m.event_space_id,
            )
            for m in mems[:limit]
        ]

    return result
