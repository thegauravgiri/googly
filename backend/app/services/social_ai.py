from __future__ import annotations

import json
from typing import Any

from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Memory, Skill, User
from app.schemas import SocialDesignConfig, SocialGeneratedCopy
from app.security import GooglyError, scrub_secret_from_text, validate_gemini_model
from app.services.ai_provider import (
    create_genai_client,
    generate_imagen_data_url,
    get_workspace_settings,
    resolve_ai_credentials,
)
from app.services.kb_service import search_kb_documents


class _GeminiSocialPayload(BaseModel):
    title: str = Field(description="Concise gallery title for this social post design")
    event_title: str = Field(default="Agents of Change: Buildathon")
    badge_pill: str = Field(default="Speaker")
    headline: str = Field(description="Primary headline (e.g., speaker name or event punchline)")
    subtitle: str = Field(default="", description="Role, title, or secondary line")
    topic_label: str = Field(default="Topic:")
    topic_body: str = Field(default="", description="Talk title, key message, or event details")
    time_text: str = Field(default="09:00 AM - 05:00 PM")
    date_text: str = Field(default="5th December, 2026")
    venue_text: str = Field(default="Islington College")
    room_code: str = Field(default="")
    audience_tags: list[str] = Field(default_factory=lambda: ["Builders", "Developers"])
    cta_text: str = Field(default="Register at gdg.community.dev/gdg-kathmandu")
    countdown_number: str = Field(default="03")
    countdown_label: str = Field(default="DAYS TO GO")
    sponsor_tier: str = Field(default="Powered By")
    caption_en: str = Field(description="Ready-to-publish English social media caption")
    caption_ne: str | None = Field(
        default=None, description="Natural Nepali social media caption if requested"
    )
    hashtags: list[str] = Field(
        default_factory=lambda: ["#DevFestNepal2026", "#GDGKathmandu", "#BuildSecureScale"]
    )
    has_draft_warning: bool = Field(
        default=False,
        description="True if any cited fact comes from a draft or unconfirmed KB source",
    )
    warning_note: str | None = Field(
        default=None,
        description="Explicit warning note when draft/unconfirmed facts are referenced",
    )
    imagen_prompt: str | None = Field(
        default=None,
        description="Clean visual prompt for optional background illustration (no embedded text)",
    )


async def generate_social_design(
    db: AsyncSession,
    *,
    user: User,
    prompt: str,
    template_id: str = "speaker_spotlight",
    aspect_ratio: str = "4:5",
    theme_id: str = "dark_blocky_devfest",
    model: str | None = None,
    include_nepali_caption: bool = True,
    generate_background_image: bool = False,
) -> dict[str, Any]:
    """Generate a KB-grounded Social Studio design config + captions via real Gemini API."""
    ws = await get_workspace_settings(db)
    effective_model = validate_gemini_model(model or "gemini-4-carbon")

    # Resolve real credentials (raises 400 AI_KEY_NOT_CONFIGURED if none set — never mocks)
    resolved = await resolve_ai_credentials(db, user, ws)

    # 1. Gather KB context via Hybrid BM25 + Gemini Embeddings search
    kb_hits, _ = await search_kb_documents(
        db,
        q=prompt,
        status=None,
        include_pending=False,
        limit=5,
        user=user,
    )
    citations = [
        {
            "doc_id": h.document.id,
            "slug": h.document.slug,
            "title": h.document.title,
            "evidence_tag": h.document.evidence_tag,
        }
        for h in kb_hits
    ]
    any_draft_source = any(h.document.evidence_tag == "draft" for h in kb_hits)

    # 2. Load social-media-designer skill if present
    sk_res = await db.execute(select(Skill).where(Skill.slug == "social-media-designer"))
    social_skill = sk_res.scalar_one_or_none()

    # 3. Load pinned global guardrails
    gm_res = await db.execute(
        select(Memory).where(Memory.scope == "global", Memory.pinned.is_(True))
    )
    guardrails = list(gm_res.scalars().all())

    # 4. Assemble grounded system instruction
    sys_parts = [
        "You are Googly's Social Media Post Designer AI for GDG Kathmandu & DevFest Nepal 2026.",
        "Return ONLY valid JSON matching the requested schema.",
        "STRICT FACTUALITY RULES:",
        "- Ground all speaker names, talk topics, dates, venues, room codes, and registration links in the provided Knowledge Base snippets.",
        "- Follow Evidence Priority: `published` > `organizer_provided` > `draft`.",
        "- NEVER invent unverified venue names, times, or speakers. If any detail is from a `draft` source or missing, set `has_draft_warning=true` and explain in `warning_note`.",
        "- Keep canvas slot text crisp, scannable, and sized for a social graphic card.",
    ]
    if guardrails:
        sys_parts.append(
            "## Global Guardrails\n" + "\n".join(f"- {m.content}" for m in guardrails)
        )
    if social_skill is not None:
        sys_parts.append(f"## Active Skill: {social_skill.name}\n{social_skill.content_md[:4500]}")
    if kb_hits:
        kb_text = "\n\n".join(
            f"### [{h.document.slug}] {h.document.title} (evidence: {h.document.evidence_tag})\n"
            f"{h.document.content_md[:2400]}"
            for h in kb_hits
        )
        sys_parts.append(f"## Grounded Knowledge Base Context\n{kb_text}")

    user_instruction = (
        f"Organizer Brief: {prompt}\n"
        f"Target Template: {template_id}\n"
        f"Aspect Ratio: {aspect_ratio}\n"
        f"Brand Theme: {theme_id}\n"
        f"Include Nepali Caption (`caption_ne`): {'YES (natural Devanagari Nepali)' if include_nepali_caption else 'NO (set caption_ne to null)'}\n"
        "Generate a complete, brand-accurate social design config and captions."
    )

    client = create_genai_client(resolved)
    try:
        response = await client.aio.models.generate_content(
            model=effective_model,
            contents=user_instruction,
            config=types.GenerateContentConfig(
                system_instruction="\n\n".join(sys_parts),
                response_mime_type="application/json",
                response_schema=_GeminiSocialPayload,
                temperature=0.35,
            ),
        )
        raw_text = (getattr(response, "text", None) or "").strip()
        if not raw_text:
            raise GooglyError(
                status_code=502,
                detail="Gemini returned an empty response while generating the social design.",
                code="AI_EMPTY_RESPONSE",
            )
        parsed = _GeminiSocialPayload.model_validate(json.loads(raw_text))

        bg_image_url: str | None = None
        if generate_background_image:
            visual_prompt = (
                parsed.imagen_prompt
                or f"Abstract geometric tech community event backdrop for {parsed.event_title}, "
                f"GDG Kathmandu DevFest Nepal 2026, clean modern shapes, Google 4-color accents, no text"
            )
            bg_image_url = await generate_imagen_data_url(
                client, prompt=visual_prompt, aspect_ratio=aspect_ratio
            )
    except GooglyError:
        raise
    except genai_errors.APIError as exc:
        safe_msg = scrub_secret_from_text(
            str(getattr(exc, "message", None) or exc), resolved.api_key
        )
        raise GooglyError(
            status_code=502,
            detail=f"Gemini API error ({effective_model}): {safe_msg}",
            code="GEMINI_API_ERROR",
        ) from exc
    except Exception as exc:
        safe_exc = scrub_secret_from_text(str(exc), resolved.api_key)
        raise GooglyError(
            status_code=502,
            detail=f"Failed to generate structured social design: {safe_exc}",
            code="SOCIAL_GENERATION_FAILED",
        ) from exc
    finally:
        try:
            client.close()
        except Exception:
            pass

    config_obj = SocialDesignConfig(
        event_title=parsed.event_title,
        badge_pill=parsed.badge_pill,
        headline=parsed.headline,
        subtitle=parsed.subtitle,
        topic_label=parsed.topic_label,
        topic_body=parsed.topic_body,
        time_text=parsed.time_text,
        date_text=parsed.date_text,
        venue_text=parsed.venue_text,
        room_code=parsed.room_code,
        audience_tags=parsed.audience_tags or ["Builders", "Developers"],
        cta_text=parsed.cta_text,
        image_url=bg_image_url,
        image_zoom=1.0,
        image_offset_x=0.0,
        image_offset_y=0.0,
        countdown_number=parsed.countdown_number,
        countdown_label=parsed.countdown_label,
        sponsor_tier=parsed.sponsor_tier,
    )

    has_draft_warning = bool(parsed.has_draft_warning or any_draft_source)
    warning_note = parsed.warning_note
    if has_draft_warning and not warning_note:
        warning_note = "One or more cited KB documents are marked as draft; verify details before publishing."

    copy_obj = SocialGeneratedCopy(
        caption_en=parsed.caption_en,
        caption_ne=parsed.caption_ne if include_nepali_caption else None,
        hashtags=parsed.hashtags or ["#DevFestNepal2026", "#GDGKathmandu"],
        citations=citations,
        has_draft_warning=has_draft_warning,
        warning_note=warning_note,
    )

    return {
        "title": parsed.title,
        "template_id": template_id,
        "aspect_ratio": aspect_ratio,
        "theme_id": theme_id,
        "config": config_obj.model_dump(),
        "generated_copy": copy_obj.model_dump(),
    }
