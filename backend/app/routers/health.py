from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_database_dialect, get_db
from app.models import WorkspaceSettings
from app.schemas import HealthOut

router = APIRouter(tags=["health"])


async def _build_health(db: AsyncSession) -> HealthOut:
    default_model = settings.default_gemini_model
    antigravity_available = False
    try:
        res = await db.execute(select(WorkspaceSettings).where(WorkspaceSettings.id == 1))
        ws = res.scalar_one_or_none()
        if ws is not None:
            default_model = ws.default_model
            antigravity_available = bool(
                ws.antigravity_enabled and settings.antigravity_sdk_installed
            )
    except Exception:
        pass
    return HealthOut(
        status="ok",
        version=settings.app_version,
        database=get_database_dialect(),
        default_model=default_model,
        antigravity_available=antigravity_available,
    )


@router.get("/health", response_model=HealthOut)
async def health_root(db: AsyncSession = Depends(get_db)) -> HealthOut:
    return await _build_health(db)


@router.get("/api/v1/health", response_model=HealthOut)
async def health_v1(db: AsyncSession = Depends(get_db)) -> HealthOut:
    return await _build_health(db)
