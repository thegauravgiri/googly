from __future__ import annotations

import re

import yaml
from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.models import Skill, User, utcnow
from app.schemas import (
    SkillCreateRequest,
    SkillImportMarkdownRequest,
    SkillListOut,
    SkillOut,
    SkillUpdateRequest,
    serialize_skill,
)
from app.security import GooglyError
from app.services.kb_service import slugify
from app.services.spaces_service import (
    build_space_column_condition,
    resolve_event_space_id,
    resolve_space_filter,
)

router = APIRouter(prefix="/api/v1/skills", tags=["skills"])

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)$", re.DOTALL)


def parse_skill_frontmatter(content_md: str) -> tuple[dict, str]:
    match = _FRONTMATTER_RE.match((content_md or "").lstrip())
    if not match:
        return {}, content_md or ""
    raw_yaml, body = match.group(1), match.group(2)
    try:
        meta = yaml.safe_load(raw_yaml) or {}
        if not isinstance(meta, dict):
            meta = {}
    except Exception:
        meta = {}
    return meta, body


def build_skill_markdown(slug: str, name: str, description: str, content_md: str) -> str:
    stripped = (content_md or "").lstrip()
    if _FRONTMATTER_RE.match(stripped):
        return stripped
    fm = yaml.safe_dump(
        {"name": slug, "title": name, "description": description},
        sort_keys=False,
        allow_unicode=True,
    ).strip()
    return f"---\n{fm}\n---\n\n{stripped}".rstrip() + "\n"


async def _find_skill(db: AsyncSession, id_or_slug: str) -> Skill | None:
    res = await db.execute(
        select(Skill).where(or_(Skill.id == id_or_slug, Skill.slug == id_or_slug))
    )
    return res.scalar_one_or_none()


@router.get("", response_model=SkillListOut)
async def list_skills(
    q: str | None = Query(default=None),
    role: str | None = Query(default=None),
    space_id: str | None = Query(default=None),
    include_chapter: bool = Query(default=True),
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillListOut:
    stmt = select(Skill).order_by(Skill.is_builtin.desc(), Skill.name.asc())
    if space_id is not None:
        mode, resolved_id = await resolve_space_filter(db, space_id)
        cond = build_space_column_condition(
            Skill.event_space_id, mode, resolved_id, include_chapter=include_chapter
        )
        if cond is not None:
            stmt = stmt.where(cond)
    res = await db.execute(stmt)
    skills = list(res.scalars().all())

    if role:
        role_l = role.strip().lower()
        skills = [s for s in skills if any(r.lower() == role_l for r in s.role_tags)]

    if q:
        q_l = q.strip().lower()
        skills = [
            s
            for s in skills
            if q_l in s.name.lower()
            or q_l in s.slug.lower()
            or q_l in s.description.lower()
            or q_l in s.content_md.lower()
        ]

    items = [serialize_skill(s) for s in skills]
    return SkillListOut(items=items, total=len(items))


@router.post("/import", response_model=SkillOut, status_code=status.HTTP_201_CREATED)
async def import_skill_markdown(
    payload: SkillImportMarkdownRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    meta, _body = parse_skill_frontmatter(payload.content_md)
    raw_slug = payload.slug or str(meta.get("name") or "").strip()
    title = str(meta.get("title") or meta.get("name") or raw_slug or "Custom Skill").strip()
    description = str(meta.get("description") or "").strip()
    slug = slugify(raw_slug or title, max_length=120)

    role_tags = list(payload.role_tags)
    if not role_tags and isinstance(meta.get("role_tags"), list):
        role_tags = [str(r) for r in meta["role_tags"]]

    existing = await _find_skill(db, slug)
    if existing is not None:
        raise GooglyError(
            status_code=409,
            detail=f"Skill with slug '{slug}' already exists",
            code="DUPLICATE_SLUG",
        )

    resolved_space_id = await resolve_event_space_id(db, payload.event_space_id)
    skill = Skill(
        slug=slug,
        name=title,
        description=description,
        content_md=payload.content_md,
        is_builtin=False,
        event_space_id=resolved_space_id,
        created_by_id=current_user.id,
        updated_at=utcnow(),
    )
    skill.role_tags = role_tags
    db.add(skill)
    await db.commit()
    await db.refresh(skill)
    return serialize_skill(skill)


@router.get("/{id_or_slug}", response_model=SkillOut)
async def get_skill(
    id_or_slug: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    skill = await _find_skill(db, id_or_slug)
    if skill is None:
        raise GooglyError(
            status_code=404,
            detail=f"Skill '{id_or_slug}' not found",
            code="SKILL_NOT_FOUND",
        )
    return serialize_skill(skill)


@router.get("/{id_or_slug}/export", response_class=PlainTextResponse)
async def export_skill_markdown(
    id_or_slug: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PlainTextResponse:
    skill = await _find_skill(db, id_or_slug)
    if skill is None:
        raise GooglyError(
            status_code=404,
            detail=f"Skill '{id_or_slug}' not found",
            code="SKILL_NOT_FOUND",
        )
    md = build_skill_markdown(skill.slug, skill.name, skill.description, skill.content_md)
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{skill.slug}-SKILL.md"'},
    )


@router.post("", response_model=SkillOut, status_code=status.HTTP_201_CREATED)
async def create_skill(
    payload: SkillCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    slug = slugify(payload.slug or payload.name, max_length=120)
    existing = await _find_skill(db, slug)
    if existing is not None:
        raise GooglyError(
            status_code=409,
            detail=f"Skill with slug '{slug}' already exists",
            code="DUPLICATE_SLUG",
        )

    content_md = payload.content_md or build_skill_markdown(
        slug, payload.name, payload.description, f"# {payload.name}\n\n{payload.description}\n"
    )
    resolved_space_id = await resolve_event_space_id(db, payload.event_space_id)
    skill = Skill(
        slug=slug,
        name=payload.name.strip(),
        description=payload.description.strip(),
        content_md=content_md,
        is_builtin=False,
        event_space_id=resolved_space_id,
        created_by_id=current_user.id,
        updated_at=utcnow(),
    )
    skill.role_tags = payload.role_tags
    db.add(skill)
    await db.commit()
    await db.refresh(skill)
    return serialize_skill(skill)


@router.patch("/{id_or_slug}", response_model=SkillOut)
async def update_skill(
    id_or_slug: str,
    payload: SkillUpdateRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillOut:
    skill = await _find_skill(db, id_or_slug)
    if skill is None:
        raise GooglyError(
            status_code=404,
            detail=f"Skill '{id_or_slug}' not found",
            code="SKILL_NOT_FOUND",
        )
    if payload.name is not None:
        skill.name = payload.name.strip()
    if payload.description is not None:
        skill.description = payload.description.strip()
    if payload.role_tags is not None:
        skill.role_tags = payload.role_tags
    if payload.content_md is not None:
        skill.content_md = payload.content_md
    if "event_space_id" in payload.model_fields_set:
        skill.event_space_id = await resolve_event_space_id(db, payload.event_space_id)
    skill.updated_at = utcnow()

    await db.commit()
    await db.refresh(skill)
    return serialize_skill(skill)


@router.delete("/{id_or_slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_skill(
    id_or_slug: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    skill = await _find_skill(db, id_or_slug)
    if skill is None:
        raise GooglyError(
            status_code=404,
            detail=f"Skill '{id_or_slug}' not found",
            code="SKILL_NOT_FOUND",
        )
    if skill.is_builtin and not current_user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Built-in GDG Kathmandu skills can only be deleted by a workspace admin",
            code="BUILTIN_SKILL_PROTECTED",
        )
    await db.delete(skill)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
