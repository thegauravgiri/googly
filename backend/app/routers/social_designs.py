from __future__ import annotations

import mimetypes
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import SocialDesign, User, utcnow
from app.schemas import (
    SocialDesignCreateRequest,
    SocialDesignGenerateRequest,
    SocialDesignGenerateResponse,
    SocialDesignListOut,
    SocialDesignOut,
    SocialDesignUpdateRequest,
    serialize_social_design,
)
from app.security import GooglyError
from app.services.social_ai import generate_social_design

router = APIRouter(tags=["social-studio"])

ALLOWED_IMAGE_EXTENSIONS: frozenset[str] = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})


class SocialGenerateExtendedRequest(SocialDesignGenerateRequest):
    generate_background_image: bool = False


SOCIAL_STUDIO_PRESETS: dict[str, Any] = {
    "templates": [
        {
            "id": "speaker_spotlight",
            "name": "Speaker Spotlight",
            "description": "Portrait card with speaker name, role, talk topic, and venue metadata.",
            "default_aspect_ratio": "4:5",
        },
        {
            "id": "event_promo",
            "name": "Event Promo",
            "description": "Main announcement banner for Buildathon, workshops, or DevFest conference.",
            "default_aspect_ratio": "1:1",
        },
        {
            "id": "countdown",
            "name": "Countdown",
            "description": "High-impact numeric countdown tile (e.g., 03 DAYS TO GO).",
            "default_aspect_ratio": "1:1",
        },
        {
            "id": "quote_card",
            "name": "Quote Card",
            "description": "Pull-quote card from speakers, mentors, or GDG Kathmandu community leads.",
            "default_aspect_ratio": "4:5",
        },
        {
            "id": "workshop_banner",
            "name": "Workshop Banner",
            "description": "Wide landscape header for Luma, Meetup, Bevy, and YouTube thumbnails.",
            "default_aspect_ratio": "16:9",
        },
        {
            "id": "sponsor_spotlight",
            "name": "Sponsor Spotlight",
            "description": "Partner and sponsor appreciation card with tier badge.",
            "default_aspect_ratio": "1:1",
        },
    ],
    "themes": [
        {
            "id": "dark_blocky_devfest",
            "name": "Dark Blocky DevFest",
            "description": "Deep navy gradient, scalloped spectrum wave, amber-orange accents.",
            "palette": {
                "bg_start": "#101e3f",
                "bg_end": "#070d1c",
                "accent_start": "#fde68a",
                "accent_end": "#f97316",
                "spectrum": ["#CBCE2C", "#22BA5E", "#F8B92A", "#EB3949", "#D4406E", "#4285F4", "#02A8F2"],
            },
        },
        {
            "id": "neo_tactile_blueprint",
            "name": "Neo-Tactile Blueprint",
            "description": "Crisp blueprint grid paper, 2px dark borders, hard offset shadows, Google 4-color bar.",
            "palette": {
                "bg": "#F8FAFC",
                "grid": "#E2E8F0",
                "ink": "#20344b",
                "google_bar": ["#4285f4", "#ea4335", "#fbbc04", "#34a853"],
            },
        },
    ],
    "aspect_ratios": [
        {"id": "1:1", "label": "Square (1080×1080)", "width": 1080, "height": 1080},
        {"id": "4:5", "label": "Portrait Feed (1080×1350)", "width": 1080, "height": 1350},
        {"id": "16:9", "label": "Landscape Banner (1920×1080)", "width": 1920, "height": 1080},
        {"id": "9:16", "label": "Story / Reel (1080×1920)", "width": 1080, "height": 1920},
        {"id": "1.91:1", "label": "OpenGraph / LinkedIn (1200×630)", "width": 1200, "height": 630},
    ],
}


def _speaker_assets_dir() -> Path:
    return (settings.devfest_seed_path / "speaker-post").resolve()


def _list_speaker_assets(url_prefix: str = "/api/v1/social/assets") -> dict[str, Any]:
    assets_dir = _speaker_assets_dir()
    items: list[dict[str, Any]] = []
    if assets_dir.exists() and assets_dir.is_dir():
        for p in sorted(assets_dir.iterdir()):
            if p.is_file() and p.suffix.lower() in ALLOWED_IMAGE_EXTENSIONS:
                stat = p.stat()
                items.append(
                    {
                        "filename": p.name,
                        "url": f"{url_prefix}/{p.name}",
                        "size_bytes": stat.st_size,
                        "mime_type": mimetypes.guess_type(p.name)[0] or "image/jpeg",
                        "source": "devfest-nepal-2026/speaker-post",
                    }
                )
    return {"items": items, "total": len(items)}


def _resolve_asset_file(filename: str) -> Path:
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise GooglyError(status_code=400, detail="Invalid asset filename", code="INVALID_ASSET_NAME")
    assets_dir = _speaker_assets_dir()
    candidate = (assets_dir / filename).resolve()
    try:
        candidate.relative_to(assets_dir)
    except ValueError as exc:
        raise GooglyError(status_code=400, detail="Invalid asset path", code="INVALID_ASSET_NAME") from exc
    if not candidate.exists() or not candidate.is_file() or candidate.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
        raise GooglyError(status_code=404, detail="Social asset not found", code="ASSET_NOT_FOUND")
    return candidate


async def _get_design_or_404(db: AsyncSession, design_id: str) -> SocialDesign:
    res = await db.execute(select(SocialDesign).where(SocialDesign.id == design_id))
    design = res.scalar_one_or_none()
    if design is None:
        raise GooglyError(status_code=404, detail="Social design not found", code="DESIGN_NOT_FOUND")
    return design


async def _list_designs(
    db: AsyncSession,
    current_user: User,
    *,
    mine: bool = False,
    template_id: str | None = None,
    theme_id: str | None = None,
) -> SocialDesignListOut:
    stmt = select(SocialDesign)
    if mine:
        stmt = stmt.where(SocialDesign.created_by_id == current_user.id)
    if template_id:
        stmt = stmt.where(SocialDesign.template_id == template_id)
    if theme_id:
        stmt = stmt.where(SocialDesign.theme_id == theme_id)
    res = await db.execute(stmt.order_by(SocialDesign.updated_at.desc()))
    rows = list(res.scalars().all())
    return SocialDesignListOut(
        items=[serialize_social_design(r) for r in rows],
        total=len(rows),
    )


async def _create_design(
    db: AsyncSession, current_user: User, payload: SocialDesignCreateRequest
) -> SocialDesignOut:
    now = utcnow()
    design = SocialDesign(
        title=payload.title.strip(),
        template_id=payload.template_id,
        aspect_ratio=payload.aspect_ratio,
        theme_id=payload.theme_id,
        preview_data_url=payload.preview_data_url,
        created_by_id=current_user.id,
        created_at=now,
        updated_at=now,
    )
    design.config = payload.config
    design.generated_copy = payload.generated_copy
    db.add(design)
    await db.commit()
    await db.refresh(design)
    return serialize_social_design(design)


async def _update_design(
    db: AsyncSession, design_id: str, payload: SocialDesignUpdateRequest
) -> SocialDesignOut:
    design = await _get_design_or_404(db, design_id)
    if payload.title is not None:
        design.title = payload.title.strip()
    if payload.template_id is not None:
        design.template_id = payload.template_id
    if payload.aspect_ratio is not None:
        design.aspect_ratio = payload.aspect_ratio
    if payload.theme_id is not None:
        design.theme_id = payload.theme_id
    if payload.config is not None:
        design.config = payload.config
    if payload.generated_copy is not None:
        design.generated_copy = payload.generated_copy
    if payload.preview_data_url is not None:
        design.preview_data_url = payload.preview_data_url
    design.updated_at = utcnow()
    await db.commit()
    await db.refresh(design)
    return serialize_social_design(design)


async def _delete_design(
    db: AsyncSession, design_id: str, current_user: User
) -> Response:
    design = await _get_design_or_404(db, design_id)
    if design.created_by_id and design.created_by_id != current_user.id and not current_user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Only the creator or a workspace admin can delete this design",
            code="FORBIDDEN",
        )
    await db.delete(design)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _generate_design_handler(
    db: AsyncSession, current_user: User, payload: SocialGenerateExtendedRequest
) -> SocialDesignGenerateResponse:
    result = await generate_social_design(
        db,
        user=current_user,
        prompt=payload.prompt,
        template_id=payload.template_id,
        aspect_ratio=payload.aspect_ratio,
        theme_id=payload.theme_id,
        model=payload.model,
        include_nepali_caption=payload.include_nepali_caption,
        generate_background_image=payload.generate_background_image,
    )
    return SocialDesignGenerateResponse(**result)


# ---------------------------------------------------------------------------
# Canonical Routes (/api/v1/social-designs/* — ARCHITECTURE.md §5.13)
# ---------------------------------------------------------------------------


@router.get("/api/v1/social-designs/presets")
@router.get("/api/v1/social-designs/templates", include_in_schema=False)
async def get_social_presets_v1(
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return SOCIAL_STUDIO_PRESETS


@router.get("/api/v1/social-designs/assets")
async def list_social_assets_v1(
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return _list_speaker_assets("/api/v1/social-designs/assets")


@router.get("/api/v1/social-designs/assets/{filename}")
async def serve_social_asset_v1(filename: str) -> FileResponse:
    path = _resolve_asset_file(filename)
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "public, max-age=3600"})


@router.post("/api/v1/social-designs/generate", response_model=SocialDesignGenerateResponse)
async def generate_social_design_v1(
    payload: SocialGenerateExtendedRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignGenerateResponse:
    return await _generate_design_handler(db, current_user, payload)


@router.get("/api/v1/social-designs", response_model=SocialDesignListOut)
async def list_social_designs_v1(
    mine: bool = Query(default=False),
    template_id: str | None = Query(default=None),
    theme_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignListOut:
    return await _list_designs(db, current_user, mine=mine, template_id=template_id, theme_id=theme_id)


@router.post(
    "/api/v1/social-designs",
    response_model=SocialDesignOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_social_design_v1(
    payload: SocialDesignCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignOut:
    return await _create_design(db, current_user, payload)


@router.get("/api/v1/social-designs/{design_id}", response_model=SocialDesignOut)
async def get_social_design_v1(
    design_id: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignOut:
    design = await _get_design_or_404(db, design_id)
    return serialize_social_design(design)


@router.patch("/api/v1/social-designs/{design_id}", response_model=SocialDesignOut)
async def update_social_design_v1(
    design_id: str,
    payload: SocialDesignUpdateRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignOut:
    return await _update_design(db, design_id, payload)


@router.delete("/api/v1/social-designs/{design_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_social_design_v1(
    design_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    return await _delete_design(db, design_id, current_user)


# ---------------------------------------------------------------------------
# Alias Routes (/api/v1/social/*)
# ---------------------------------------------------------------------------


@router.get("/api/v1/social/presets", include_in_schema=False)
@router.get("/api/v1/social/templates", include_in_schema=False)
async def get_social_presets_alias(
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return SOCIAL_STUDIO_PRESETS


@router.get("/api/v1/social/assets")
async def list_social_assets_alias(
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return _list_speaker_assets("/api/v1/social/assets")


@router.get("/api/v1/social/assets/{filename}")
async def serve_social_asset_alias(filename: str) -> FileResponse:
    path = _resolve_asset_file(filename)
    media_type = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return FileResponse(path, media_type=media_type, headers={"Cache-Control": "public, max-age=3600"})


@router.post("/api/v1/social/generate", response_model=SocialDesignGenerateResponse)
async def generate_social_design_alias(
    payload: SocialGenerateExtendedRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignGenerateResponse:
    return await _generate_design_handler(db, current_user, payload)


@router.get("/api/v1/social/designs", response_model=SocialDesignListOut, include_in_schema=False)
async def list_social_designs_alias(
    mine: bool = Query(default=False),
    template_id: str | None = Query(default=None),
    theme_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignListOut:
    return await _list_designs(db, current_user, mine=mine, template_id=template_id, theme_id=theme_id)


@router.post(
    "/api/v1/social/designs",
    response_model=SocialDesignOut,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_social_design_alias(
    payload: SocialDesignCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignOut:
    return await _create_design(db, current_user, payload)


@router.get("/api/v1/social/designs/{design_id}", response_model=SocialDesignOut, include_in_schema=False)
async def get_social_design_alias(
    design_id: str,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignOut:
    design = await _get_design_or_404(db, design_id)
    return serialize_social_design(design)


@router.patch("/api/v1/social/designs/{design_id}", response_model=SocialDesignOut, include_in_schema=False)
async def update_social_design_alias(
    design_id: str,
    payload: SocialDesignUpdateRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SocialDesignOut:
    return await _update_design(db, design_id, payload)


@router.delete(
    "/api/v1/social/designs/{design_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
)
async def delete_social_design_alias(
    design_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    return await _delete_design(db, design_id, current_user)
