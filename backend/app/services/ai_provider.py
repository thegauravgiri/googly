from __future__ import annotations

import base64
import importlib
import os
from dataclasses import dataclass
from typing import Any

from google import genai
from google.genai import types
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import User, WorkspaceSettings, utcnow
from app.security import GooglyError, secret_vault, validate_gemini_model
from app.services.google_docs import build_google_credentials


@dataclass
class ResolvedAiCredentials:
    source: str  # "byok" | "vertex_oauth" | "workspace_key" | "env_fallback"
    api_key: str | None = None
    vertex_credentials: Any | None = None
    vertex_project: str | None = None
    vertex_location: str = "us-central1"


async def get_workspace_settings(db: AsyncSession) -> WorkspaceSettings:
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


async def resolve_ai_credentials(
    db: AsyncSession,
    user: User,
    ws: WorkspaceSettings | None = None,
) -> ResolvedAiCredentials:
    """Resolve Gemini credentials in strict hierarchy (ARCHITECTURE.md §4.4):
    1. User personal BYOK Gemini API key
    2. User Google OAuth2 Vertex AI credentials (if vertex_enabled + cloud-platform scope + project)
    3. Workspace shared Gemini API key
    4. Host env fallback key (FALLBACK_GEMINI_API_KEY / GEMINI_API_KEY)
    """
    ws_row = ws or await get_workspace_settings(db)

    # 1. Personal BYOK key
    if user.byok_gemini_key_enc:
        key = secret_vault.decrypt(user.byok_gemini_key_enc).strip()
        if key:
            return ResolvedAiCredentials(source="byok", api_key=key)

    # 2. User Google OAuth2 -> Vertex AI
    oauth = user.get_google_oauth_payload() or {}
    scopes = oauth.get("scopes") or []
    has_vertex_scope = any("cloud-platform" in str(s) for s in scopes)
    if oauth.get("vertex_enabled") and has_vertex_scope and ws_row.vertex_project_id:
        creds = await build_google_credentials(db, user, ws_row)
        return ResolvedAiCredentials(
            source="vertex_oauth",
            vertex_credentials=creds,
            vertex_project=ws_row.vertex_project_id,
            vertex_location=ws_row.vertex_location or "us-central1",
        )

    # 3. Workspace shared key
    if ws_row.workspace_gemini_key_enc:
        key = secret_vault.decrypt(ws_row.workspace_gemini_key_enc).strip()
        if key:
            return ResolvedAiCredentials(source="workspace_key", api_key=key)

    # 4. Env fallback key
    env_key = (settings.fallback_gemini_api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
    if env_key:
        return ResolvedAiCredentials(source="env_fallback", api_key=env_key)

    raise GooglyError(
        status_code=400,
        detail=(
            "No Gemini API key or Vertex AI OAuth2 credential is configured yet. "
            "Configure a Workspace or Personal Gemini API key in Settings (/settings?tab=ai-auth)."
        ),
        code="AI_KEY_NOT_CONFIGURED",
    )


def create_genai_client(
    resolved: ResolvedAiCredentials,
    *,
    timeout_ms: int = 60_000,
    retry_attempts: int = 2,
) -> genai.Client:
    """Construct a real google-genai Client for Gemini API or Vertex AI OAuth2."""
    http_options = types.HttpOptions(
        timeout=timeout_ms,
        retry_options=types.HttpRetryOptions(
            attempts=retry_attempts,
            initial_delay=1.0,
            max_delay=3.0,
        ),
    )
    if resolved.source == "vertex_oauth" and resolved.vertex_credentials is not None:
        return genai.Client(
            vertexai=True,
            credentials=resolved.vertex_credentials,
            project=resolved.vertex_project,
            location=resolved.vertex_location,
            http_options=http_options,
        )
    if not resolved.api_key:
        raise GooglyError(
            status_code=400,
            detail="No Gemini API key configured. Visit /settings?tab=ai-auth to add one.",
            code="AI_KEY_NOT_CONFIGURED",
        )
    return genai.Client(api_key=resolved.api_key, http_options=http_options)


def resolve_validated_model(requested_model: str | None, ws: WorkspaceSettings | None = None) -> str:
    candidate = (requested_model or "").strip()
    if not candidate:
        candidate = (ws.default_model if ws else settings.default_gemini_model) or "gemini-4-hydrogen"
    return validate_gemini_model(candidate)


def get_antigravity_sdk_status(ws: WorkspaceSettings | None = None) -> dict[str, Any]:
    """Gracefully detect optional local google-antigravity Python SDK without crashing if absent."""
    installed = settings.antigravity_sdk_installed
    enabled = bool(ws.antigravity_enabled) if ws is not None else settings.enable_antigravity_sdk
    version: str | None = None
    if installed:
        try:
            mod = importlib.import_module("google.antigravity")
            version = getattr(mod, "__version__", "installed")
        except Exception:
            installed = False
    return {
        "installed": installed,
        "enabled": enabled,
        "available": bool(installed and enabled),
        "version": version,
        "hint": (
            "Antigravity SDK active"
            if (installed and enabled)
            else "Optional local hook: install `pip install '.[antigravity]'` and enable in Workspace Settings."
        ),
    }


async def generate_imagen_data_url(
    client: genai.Client,
    *,
    prompt: str,
    aspect_ratio: str = "1:1",
) -> str | None:
    """Optional real Gemini Imagen background/visual generation returning a PNG data URL."""
    supported_ratios = {"1:1", "3:4", "4:3", "9:16", "16:9"}
    mapped_ratio = aspect_ratio
    if aspect_ratio == "4:5":
        mapped_ratio = "3:4"
    elif aspect_ratio == "1.91:1":
        mapped_ratio = "16:9"
    if mapped_ratio not in supported_ratios:
        mapped_ratio = "1:1"

    try:
        response = await client.aio.models.generate_images(
            model="imagen-4.0-generate-001",
            prompt=prompt,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                aspect_ratio=mapped_ratio,
                output_mime_type="image/png",
            ),
        )
        generated_images = getattr(response, "generated_images", None) or []
        if not generated_images:
            return None
        image_obj = getattr(generated_images[0], "image", None)
        img_bytes = getattr(image_obj, "image_bytes", None)
        if not img_bytes:
            return None
        b64 = base64.b64encode(img_bytes).decode("ascii")
        return f"data:image/png;base64,{b64}"
    except Exception:
        # Try fallback imagen-3.0-generate-002 if imagen-4 isn't enabled on the key
        try:
            response = await client.aio.models.generate_images(
                model="imagen-3.0-generate-002",
                prompt=prompt,
                config=types.GenerateImagesConfig(
                    number_of_images=1,
                    aspect_ratio=mapped_ratio,
                    output_mime_type="image/png",
                ),
            )
            generated_images = getattr(response, "generated_images", None) or []
            if not generated_images:
                return None
            image_obj = getattr(generated_images[0], "image", None)
            img_bytes = getattr(image_obj, "image_bytes", None)
            if not img_bytes:
                return None
            b64 = base64.b64encode(img_bytes).decode("ascii")
            return f"data:image/png;base64,{b64}"
        except Exception:
            return None
