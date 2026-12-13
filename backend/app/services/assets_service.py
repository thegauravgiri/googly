from __future__ import annotations

import asyncio
import base64
import io
import logging
import re
from dataclasses import dataclass
from typing import Any

from google.genai import types
from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ChatAsset, User, WorkspaceSettings, utcnow
from app.security import GooglyError, scrub_secret_from_text
from app.services.ai_provider import (
    create_genai_client,
    get_workspace_settings,
    resolve_ai_credentials,
)

logger = logging.getLogger("googly.assets")

ALLOWED_IMAGE_FORMATS: frozenset[str] = frozenset({"PNG", "JPEG", "WEBP", "GIF"})
ALLOWED_SOURCES: frozenset[str] = frozenset({"upload", "paste", "generated"})
MAX_UPLOAD_RAW_BYTES = 20 * 1024 * 1024  # 20 MB upload ceiling
MAX_DIMENSION = 1600
MAX_OPTIMIZED_RAW_BYTES = 480 * 1024  # 480 KB raw -> <= 640 KB base64 (< 650 KB Firestore cap)

IMAGE_GENERATION_MODELS: tuple[str, ...] = (
    "gemini-nano-banana-3",
    "gemini-nano-banana-2.1",
    "gemini-3.1-flash-lite-image",
)

SUPPORTED_ASPECT_RATIOS: frozenset[str] = frozenset(
    {"1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9"}
)

_FILENAME_SAFE_RE = re.compile(r"[^a-zA-Z0-9._-]+")
_DATA_URL_RE = re.compile(r"^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$", re.DOTALL)


@dataclass
class OptimizedImage:
    raw_bytes: bytes
    mime_type: str
    width: int
    height: int
    size_bytes: int
    data_b64: str
    ext: str


def _has_real_transparency(img: Image.Image) -> bool:
    if img.mode in ("RGBA", "LA"):
        alpha = img.getchannel("A")
        min_a, _ = alpha.getextrema()
        return int(min_a) < 255
    if img.mode == "P" and "transparency" in img.info:
        rgba = img.convert("RGBA")
        min_a, _ = rgba.getchannel("A").getextrema()
        return int(min_a) < 255
    return False


def _encode_image(img: Image.Image, fmt: str, **kwargs: Any) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


def optimize_image_bytes(raw_bytes: bytes) -> OptimizedImage:
    """Validate and optimize image bytes with Pillow so base64 stays safely <= 640 KB.

    Rules:
    - Validates real image bytes in PNG, JPEG, WebP, or GIF.
    - Resizes down proportionally ONLY if max(w, h) > 1600.
    - Keeps PNG with alpha if transparent and < 480 KB.
    - Otherwise encodes WebP/JPEG stepping quality 86 -> 75 (and down further/smaller if needed)
      until raw bytes <= 480 KB (so base64 is <= 640 KB for Firestore).
    """
    if not raw_bytes:
        raise GooglyError(status_code=422, detail="Image payload is empty", code="INVALID_IMAGE")
    if len(raw_bytes) > MAX_UPLOAD_RAW_BYTES:
        raise GooglyError(
            status_code=422,
            detail="Image exceeds maximum upload size of 20 MB",
            code="IMAGE_TOO_LARGE",
        )

    try:
        with Image.open(io.BytesIO(raw_bytes)) as opened:
            fmt = (opened.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise GooglyError(
                    status_code=422,
                    detail=f"Unsupported image format '{fmt or 'unknown'}'. Allowed: PNG, JPEG, WebP, GIF.",
                    code="UNSUPPORTED_IMAGE_FORMAT",
                )
            opened.load()
            img = ImageOps.exif_transpose(opened)
            img = img.copy()
    except GooglyError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise GooglyError(
            status_code=422,
            detail=f"Invalid or corrupted image file: {exc}",
            code="INVALID_IMAGE",
        ) from exc

    # Resize down proportionally ONLY if max(w, h) > 1600
    w, h = img.size
    if max(w, h) > MAX_DIMENSION:
        img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)

    transparent = _has_real_transparency(img)

    out_bytes: bytes | None = None
    mime_type = "image/jpeg"
    ext = ".jpg"

    if transparent:
        rgba_img = img.convert("RGBA")
        png_bytes = _encode_image(rgba_img, "PNG", optimize=True)
        if len(png_bytes) < MAX_OPTIMIZED_RAW_BYTES:
            out_bytes = png_bytes
            mime_type = "image/png"
            ext = ".png"
            img = rgba_img
        else:
            # Step WebP quality down while preserving alpha
            work_img = rgba_img
            for _scale_step in range(5):
                for q in (86, 80, 75, 65, 55):
                    candidate = _encode_image(work_img, "WEBP", quality=q, method=4)
                    if len(candidate) <= MAX_OPTIMIZED_RAW_BYTES:
                        out_bytes = candidate
                        mime_type = "image/webp"
                        ext = ".webp"
                        img = work_img
                        break
                if out_bytes is not None:
                    break
                nw = max(64, int(work_img.width * 0.8))
                nh = max(64, int(work_img.height * 0.8))
                work_img = work_img.resize((nw, nh), Image.Resampling.LANCZOS)
            if out_bytes is None:
                out_bytes = _encode_image(work_img, "WEBP", quality=50, method=4)
                mime_type = "image/webp"
                ext = ".webp"
                img = work_img
    else:
        rgb_img = img.convert("RGB")
        work_img = rgb_img
        # Prefer WebP or JPEG stepping quality 86 -> 80 -> 75 until <= 480 KB
        for _scale_step in range(5):
            for q in (86, 80, 75, 65, 55):
                candidate = _encode_image(work_img, "WEBP", quality=q, method=4)
                if len(candidate) <= MAX_OPTIMIZED_RAW_BYTES:
                    out_bytes = candidate
                    mime_type = "image/webp"
                    ext = ".webp"
                    img = work_img
                    break
                jpg_candidate = _encode_image(work_img, "JPEG", quality=q, optimize=True)
                if len(jpg_candidate) <= MAX_OPTIMIZED_RAW_BYTES:
                    out_bytes = jpg_candidate
                    mime_type = "image/jpeg"
                    ext = ".jpg"
                    img = work_img
                    break
            if out_bytes is not None:
                break
            nw = max(64, int(work_img.width * 0.8))
            nh = max(64, int(work_img.height * 0.8))
            work_img = work_img.resize((nw, nh), Image.Resampling.LANCZOS)
        if out_bytes is None:
            out_bytes = _encode_image(work_img, "JPEG", quality=50, optimize=True)
            mime_type = "image/jpeg"
            ext = ".jpg"
            img = work_img

    final_w, final_h = img.size
    b64_str = base64.b64encode(out_bytes).decode("ascii")
    return OptimizedImage(
        raw_bytes=out_bytes,
        mime_type=mime_type,
        width=final_w,
        height=final_h,
        size_bytes=len(out_bytes),
        data_b64=b64_str,
        ext=ext,
    )


def decode_data_url_image(data_url: str) -> bytes:
    """Decode a base64 `data:image/...;base64,...` string into raw image bytes."""
    raw = (data_url or "").strip()
    match = _DATA_URL_RE.match(raw)
    if not match:
        raise GooglyError(
            status_code=422,
            detail="data_url must be a valid base64 data:image/*;base64,... URI",
            code="INVALID_DATA_URL",
        )
    b64_payload = re.sub(r"\s+", "", match.group(2))
    try:
        return base64.b64decode(b64_payload, validate=True)
    except Exception as exc:
        raise GooglyError(
            status_code=422,
            detail=f"Invalid base64 image data: {exc}",
            code="INVALID_DATA_URL",
        ) from exc


def _sanitize_filename(filename: str | None, ext: str, default_stem: str = "image") -> str:
    raw = (filename or "").strip().split("/")[-1].split("\\")[-1]
    cleaned = _FILENAME_SAFE_RE.sub("-", raw).strip(".-")
    if not cleaned:
        cleaned = default_stem
    if "." in cleaned:
        stem = cleaned.rsplit(".", 1)[0] or default_stem
    else:
        stem = cleaned
    return f"{stem[:180]}{ext}"


def serialize_chat_asset(asset: ChatAsset) -> dict[str, Any]:
    """Serialize ChatAsset metadata without exposing raw base64 blob."""
    return {
        "id": asset.id,
        "chat_id": asset.chat_id,
        "owner_id": asset.owner_id,
        "event_space_id": asset.event_space_id,
        "filename": asset.filename,
        "mime_type": asset.mime_type,
        "source": asset.source,
        "prompt": asset.prompt,
        "width": asset.width,
        "height": asset.height,
        "size_bytes": asset.size_bytes,
        "url": f"/api/v1/assets/{asset.id}",
        "created_at": asset.created_at,
    }


async def save_asset(
    db: AsyncSession,
    user: User | None,
    raw_bytes: bytes,
    filename: str | None = None,
    source: str = "upload",
    chat_id: str | None = None,
    prompt: str | None = None,
    event_space_id: str | None = None,
) -> ChatAsset:
    """Validate, optimize via Pillow, and persist a ChatAsset."""
    from app.services.spaces_service import resolve_event_space_id

    resolved_space_id = await resolve_event_space_id(db, event_space_id)
    norm_source = (source or "upload").strip().lower()
    if norm_source not in ALLOWED_SOURCES:
        norm_source = "upload"

    optimized = optimize_image_bytes(raw_bytes)
    safe_name = _sanitize_filename(
        filename,
        optimized.ext,
        default_stem="generated" if norm_source == "generated" else "asset",
    )

    asset = ChatAsset(
        chat_id=chat_id,
        owner_id=user.id if user is not None else None,
        event_space_id=resolved_space_id,
        filename=safe_name,
        mime_type=optimized.mime_type,
        source=norm_source,
        prompt=prompt.strip() if isinstance(prompt, str) and prompt.strip() else None,
        width=optimized.width,
        height=optimized.height,
        size_bytes=optimized.size_bytes,
        data_b64=optimized.data_b64,
        created_at=utcnow(),
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return asset


def _normalize_aspect_ratio(aspect_ratio: str | None) -> str:
    raw = (aspect_ratio or "1:1").strip()
    if raw == "1.91:1":
        return "16:9"
    if raw in SUPPORTED_ASPECT_RATIOS:
        return raw
    return "1:1"


def _build_image_generation_config(aspect_ratio: str) -> types.GenerateContentConfig:
    config_kwargs: dict[str, Any] = {
        "response_modalities": ["IMAGE"],
    }
    image_config_cls = getattr(types, "ImageConfig", None)
    if image_config_cls is not None:
        fields = getattr(image_config_cls, "model_fields", None)
        img_kwargs: dict[str, Any] = {}
        if fields is None or "aspect_ratio" in fields:
            img_kwargs["aspect_ratio"] = aspect_ratio
        if fields is None or "image_size" in fields:
            img_kwargs["image_size"] = "1K"
        try:
            config_kwargs["image_config"] = image_config_cls(**img_kwargs)
        except Exception:
            # Fallback without image_size if SDK rejects it
            try:
                config_kwargs["image_config"] = image_config_cls(aspect_ratio=aspect_ratio)
            except Exception:
                pass
    return types.GenerateContentConfig(**config_kwargs)


def _extract_image_bytes_from_response(response: Any) -> bytes | None:
    candidates = getattr(response, "candidates", None) or []
    for cand in candidates:
        content = getattr(cand, "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            inline_data = getattr(part, "inline_data", None)
            if inline_data is not None:
                data = getattr(inline_data, "data", None)
                if isinstance(data, (bytes, bytearray)) and len(data) > 0:
                    return bytes(data)
                if isinstance(data, str) and data.strip():
                    return base64.b64decode(data)

    top_parts = getattr(response, "parts", None) or []
    for part in top_parts:
        inline_data = getattr(part, "inline_data", None)
        if inline_data is not None:
            data = getattr(inline_data, "data", None)
            if isinstance(data, (bytes, bytearray)) and len(data) > 0:
                return bytes(data)
            if isinstance(data, str) and data.strip():
                return base64.b64decode(data)
    return None


def _is_model_unavailable_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
    msg = str(exc).lower()
    if any(tok in msg for tok in ("api key", "permission denied", "quota", "resource exhausted", "billing")):
        return False
    if code == 404:
        return True
    if any(
        tok in msg
        for tok in (
            "404",
            "not found",
            "not_found",
            "unsupported",
            "not supported",
            "unknown model",
            "invalid model",
            "is not available",
        )
    ):
        return True
    return False


async def generate_image_asset(
    db: AsyncSession,
    user: User,
    ws: WorkspaceSettings | None,
    prompt: str,
    aspect_ratio: str = "1:1",
    reference_asset_ids: list[str] | None = None,
    chat_id: str | None = None,
    filename: str | None = None,
    event_space_id: str | None = None,
) -> ChatAsset:
    """Generate or edit/remix an image with Gemini image models and persist as ChatAsset.

    Tries `gemini-nano-banana-3` -> `gemini-nano-banana-2.1` -> `gemini-3.1-flash-lite-image`.
    """
    cleaned_prompt = (prompt or "").strip()
    if not cleaned_prompt:
        raise GooglyError(
            status_code=422,
            detail="Image generation prompt cannot be empty",
            code="INVALID_PROMPT",
        )

    ws_row = ws or await get_workspace_settings(db)
    resolved = await resolve_ai_credentials(db, user, ws_row)
    client = create_genai_client(resolved)

    norm_ratio = _normalize_aspect_ratio(aspect_ratio)
    gen_config = _build_image_generation_config(norm_ratio)

    # Load optional reference assets for multimodal image editing/remixing
    contents_parts: list[Any] = []
    if reference_asset_ids:
        unique_ids = list(dict.fromkeys(str(aid).strip() for aid in reference_asset_ids if str(aid).strip()))
        if unique_ids:
            res = await db.execute(select(ChatAsset).where(ChatAsset.id.in_(unique_ids)))
            assets_by_id = {a.id: a for a in res.scalars().all()}
            for aid in unique_ids:
                ref_asset = assets_by_id.get(aid)
                if ref_asset is None or not ref_asset.data_b64:
                    continue
                try:
                    ref_bytes = base64.b64decode(ref_asset.data_b64)
                    contents_parts.append(
                        types.Part.from_bytes(data=ref_bytes, mime_type=ref_asset.mime_type)
                    )
                except Exception as exc:
                    logger.warning("Skipping unreadable reference asset %s: %s", aid, exc)

    contents_parts.append(types.Part.from_text(text=cleaned_prompt))

    last_error: Exception | None = None
    generated_bytes: bytes | None = None
    used_model: str | None = None

    try:
        for model_name in IMAGE_GENERATION_MODELS:
            try:
                if (
                    hasattr(client, "aio")
                    and hasattr(client.aio, "models")
                    and hasattr(client.aio.models, "generate_content")
                ):
                    response = await client.aio.models.generate_content(
                        model=model_name,
                        contents=contents_parts,
                        config=gen_config,
                    )
                else:
                    response = await asyncio.to_thread(
                        client.models.generate_content,
                        model=model_name,
                        contents=contents_parts,
                        config=gen_config,
                    )
                img_bytes = _extract_image_bytes_from_response(response)
                if img_bytes:
                    generated_bytes = img_bytes
                    used_model = model_name
                    break
                last_error = RuntimeError(f"Model '{model_name}' returned no inline image data")
            except Exception as exc:
                last_error = exc
                if _is_model_unavailable_error(exc):
                    logger.info(
                        "Image model %s unavailable (%s); trying fallback...",
                        model_name,
                        scrub_secret_from_text(str(exc), resolved.api_key),
                    )
                    continue
                raise GooglyError(
                    status_code=502,
                    detail=f"Image generation failed ({model_name}): {scrub_secret_from_text(str(exc), resolved.api_key)}",
                    code="IMAGE_GENERATION_FAILED",
                ) from exc
    finally:
        try:
            client.close()
        except Exception:
            pass

    if not generated_bytes:
        err_detail = scrub_secret_from_text(str(last_error or "No image returned"), resolved.api_key)
        raise GooglyError(
            status_code=502,
            detail=f"Image generation failed across all models ({', '.join(IMAGE_GENERATION_MODELS)}): {err_detail}",
            code="IMAGE_GENERATION_FAILED",
        )

    logger.info("Generated image asset using model %s (%d raw bytes)", used_model, len(generated_bytes))
    return await save_asset(
        db,
        user=user,
        raw_bytes=generated_bytes,
        filename=filename or "generated-image.png",
        source="generated",
        chat_id=chat_id,
        prompt=cleaned_prompt,
        event_space_id=event_space_id,
    )
