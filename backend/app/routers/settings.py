from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import get_current_user, require_admin
from app.models import User, WorkspaceSettings, utcnow
from app.schemas import (
    AiTestRequest,
    AiTestResponse,
    ModelSpecOut,
    ModelsListOut,
    UserAiSettingsUpdateRequest,
    UserOut,
    WorkspaceSettingsOut,
    WorkspaceSettingsUpdateRequest,
    serialize_user,
    serialize_workspace_settings,
)
from app.security import (
    ALLOWED_GEMINI_MODELS,
    PROHIBITED_MODEL_PREFIXES,
    GooglyError,
    scrub_secret_from_text,
    secret_vault,
    validate_gemini_model,
)

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


async def get_or_create_workspace_settings(db: AsyncSession) -> WorkspaceSettings:
    res = await db.execute(select(WorkspaceSettings).where(WorkspaceSettings.id == 1))
    ws = res.scalar_one_or_none()
    if ws is None:
        ws = WorkspaceSettings(
            id=1,
            workspace_name="GDG Kathmandu",
            default_model=settings.default_gemini_model,
            vertex_location="us-central1",
            antigravity_enabled=settings.enable_antigravity_sdk,
            updated_at=utcnow(),
        )
        db.add(ws)
        await db.commit()
        await db.refresh(ws)
    return ws


@router.get("/models", response_model=ModelsListOut)
async def list_allowed_models(
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ModelsListOut:
    ws = await get_or_create_workspace_settings(db)
    return ModelsListOut(
        items=[
            ModelSpecOut(
                id=spec.id,
                label=spec.label,
                tier=spec.tier,
                description=spec.description,
            )
            for spec in ALLOWED_GEMINI_MODELS.values()
        ],
        default_model=ws.default_model,
        prohibited_prefixes=list(PROHIBITED_MODEL_PREFIXES),
    )


@router.get("", response_model=WorkspaceSettingsOut, include_in_schema=False)
@router.get("/workspace", response_model=WorkspaceSettingsOut)
async def get_workspace_settings(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceSettingsOut:
    ws = await get_or_create_workspace_settings(db)
    return serialize_workspace_settings(ws, current_user)


@router.patch("/workspace", response_model=WorkspaceSettingsOut)
async def update_workspace_settings(
    payload: WorkspaceSettingsUpdateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceSettingsOut:
    ws = await get_or_create_workspace_settings(db)

    if payload.default_model is not None:
        ws.default_model = validate_gemini_model(payload.default_model)
    if payload.workspace_name is not None:
        ws.workspace_name = payload.workspace_name.strip()
    if payload.workspace_gemini_key is not None:
        cleaned = payload.workspace_gemini_key.strip()
        ws.workspace_gemini_key_enc = secret_vault.encrypt(cleaned) if cleaned else None
    if payload.google_client_id is not None:
        cleaned_cid = payload.google_client_id.strip()
        ws.google_client_id = cleaned_cid or None
    if payload.google_client_secret is not None:
        cleaned_csec = payload.google_client_secret.strip()
        ws.google_client_secret_enc = secret_vault.encrypt(cleaned_csec) if cleaned_csec else None
    if payload.google_redirect_uri is not None:
        cleaned_uri = payload.google_redirect_uri.strip()
        ws.google_redirect_uri = cleaned_uri or None
    if payload.vertex_project_id is not None:
        cleaned_proj = payload.vertex_project_id.strip()
        ws.vertex_project_id = cleaned_proj or None
    if payload.vertex_location is not None:
        cleaned_loc = payload.vertex_location.strip()
        ws.vertex_location = cleaned_loc or "us-central1"
    if payload.antigravity_enabled is not None:
        ws.antigravity_enabled = payload.antigravity_enabled

    ws.updated_at = utcnow()
    await db.commit()
    await db.refresh(ws)
    return serialize_workspace_settings(ws, admin)


@router.put("/me/ai", response_model=UserOut)
async def update_my_ai_settings(
    payload: UserAiSettingsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    if payload.byok_gemini_key is not None:
        cleaned = payload.byok_gemini_key.strip()
        current_user.byok_gemini_key_enc = secret_vault.encrypt(cleaned) if cleaned else None

    if payload.vertex_enabled is not None:
        oauth = current_user.get_google_oauth_payload()
        if payload.vertex_enabled:
            scopes = (oauth or {}).get("scopes") or []
            has_vertex_scope = any("cloud-platform" in str(s) for s in scopes)
            if oauth is None or not has_vertex_scope:
                raise GooglyError(
                    status_code=400,
                    detail="Connect Google OAuth with Vertex AI (cloud-platform) scope before enabling Vertex mode",
                    code="GOOGLE_OAUTH_NOT_CONNECTED",
                )
        if oauth is not None:
            oauth["vertex_enabled"] = bool(payload.vertex_enabled)
            current_user.google_oauth_tokens_enc = secret_vault.encrypt_json(oauth)

    await db.commit()
    await db.refresh(current_user)
    return serialize_user(current_user)


@router.post("/ai/test", response_model=AiTestResponse)
async def test_ai_connection(
    payload: AiTestRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> AiTestResponse:
    ws = await get_or_create_workspace_settings(db)

    api_key: str | None = None
    source = "none"

    if payload.target == "byok":
        if current_user.byok_gemini_key_enc:
            api_key = secret_vault.decrypt(current_user.byok_gemini_key_enc)
            source = "byok"
    elif payload.target == "workspace":
        if ws.workspace_gemini_key_enc:
            api_key = secret_vault.decrypt(ws.workspace_gemini_key_enc)
            source = "workspace_key"
    else:
        # Match exact credential hierarchy: BYOK -> Vertex OAuth2 -> Workspace Key -> Env Fallback
        if current_user.byok_gemini_key_enc:
            api_key = secret_vault.decrypt(current_user.byok_gemini_key_enc)
            source = "byok"
        else:
            oauth = current_user.get_google_oauth_payload() or {}
            scopes = oauth.get("scopes") or []
            has_vertex_scope = any("cloud-platform" in str(s) for s in scopes)
            if oauth.get("vertex_enabled") and has_vertex_scope and ws.vertex_project_id:
                return AiTestResponse(
                    ok=True,
                    source="vertex_oauth",
                    latency_ms=0,
                    detail=f"Vertex AI OAuth2 configured for project '{ws.vertex_project_id}' ({ws.vertex_location})",
                )
            if ws.workspace_gemini_key_enc:
                api_key = secret_vault.decrypt(ws.workspace_gemini_key_enc)
                source = "workspace_key"
            elif settings.fallback_gemini_api_key:
                api_key = settings.fallback_gemini_api_key
                source = "env_fallback"

    if not api_key:
        return AiTestResponse(
            ok=False,
            source="none",
            latency_ms=0,
            detail="No Gemini API key configured for the selected target. Add a key in Settings -> AI & Auth.",
        )

    started = time.perf_counter()
    try:
        from google import genai

        def _probe() -> str:
            client = genai.Client(api_key=api_key)
            try:
                pager = client.models.list(config={"page_size": 1})
                first = next(iter(pager), None)
                return getattr(first, "name", "models") if first else "connected"
            finally:
                client.close()

        model_sample = await asyncio.wait_for(asyncio.to_thread(_probe), timeout=15.0)
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return AiTestResponse(
            ok=True,
            source=source,
            latency_ms=elapsed_ms,
            detail=f"Connected successfully ({model_sample})",
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        safe_exc = scrub_secret_from_text(str(exc), api_key)
        return AiTestResponse(
            ok=False,
            source=source,
            latency_ms=elapsed_ms,
            detail=f"Gemini connection failed: {safe_exc}",
        )
