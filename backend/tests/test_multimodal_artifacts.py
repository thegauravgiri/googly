from __future__ import annotations

import base64
import io
import json
import random
from collections.abc import AsyncGenerator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import app.seed as seed_module
import app.services.agent_orchestrator as orchestrator_module
import app.services.assets_service as assets_service_module
from app.config import settings
from app.database import FirestoreSyncedAsyncSession, build_engine, get_db, init_db
from app.main import app
from app.models import Chat, ChatArtifact, ChatAsset, Message, User, utcnow
from app.services.agent_orchestrator import (
    _builtin_function_declarations,
    _execute_builtin_tool,
    assemble_context,
)
from app.services.assets_service import (
    MAX_OPTIMIZED_RAW_BYTES,
    generate_image_asset,
    save_asset,
)
from app.services.firestore_sync import MAX_ASSET_B64_BYTES, firestore_sync
from tests.test_firestore_sync import FakeFirestoreClient


def _make_png_bytes(
    width: int = 120,
    height: int = 80,
    *,
    rgba: bool = False,
    noisy: bool = False,
) -> bytes:
    mode = "RGBA" if rgba else "RGB"
    img = Image.new(mode, (width, height), (66, 133, 244, 128) if rgba else (66, 133, 244))
    if noisy:
        rng = random.Random(42)
        px = img.load()
        for y in range(0, height, 2):
            for x in range(0, width, 2):
                val = (
                    (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255), 180)
                    if rgba
                    else (rng.randint(0, 255), rng.randint(0, 255), rng.randint(0, 255))
                )
                px[x, y] = val
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


async def _login_admin(client: AsyncClient) -> tuple[dict[str, str], dict[str, Any]]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.googly_admin_email,
            "password": settings.googly_admin_password,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


async def _register_member(
    client: AsyncClient, email: str, full_name: str
) -> tuple[dict[str, str], dict[str, Any]]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "member-password-2026",
            "full_name": full_name,
            "community_role": "design",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


def _parse_sse_frames(raw_text: str) -> list[tuple[str, dict[str, Any]]]:
    frames: list[tuple[str, dict[str, Any]]] = []
    for block in raw_text.strip().split("\n\n"):
        event_name = ""
        data_lines: list[str] = []
        for line in block.splitlines():
            if line.startswith("event:"):
                event_name = line[len("event:") :].strip()
            elif line.startswith("data:"):
                data_lines.append(line[len("data:") :].strip())
        if event_name and data_lines:
            frames.append((event_name, json.loads("\n".join(data_lines))))
    return frames


@pytest.mark.asyncio
async def test_assets_upload_paste_pillow_optimization_serving_and_delete(
    client: AsyncClient,
) -> None:
    admin_hdrs, _ = await _login_admin(client)
    member_hdrs, _ = await _register_member(client, "designer@gdgkathmandu.org", "Sita Designer")

    chat_resp = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "Poster Workshop", "model": "gemini-4-hydrogen"},
    )
    assert chat_resp.status_code == 201
    chat_id = chat_resp.json()["id"]

    # 1. Multipart upload of a transparent RGBA PNG (< 480 KB) keeps image/png
    rgba_bytes = _make_png_bytes(200, 150, rgba=True)
    up_resp = await client.post(
        "/api/v1/assets",
        headers=admin_hdrs,
        files={"file": ("gdg-logo.png", rgba_bytes, "image/png")},
        data={"chat_id": chat_id, "source": "upload"},
    )
    assert up_resp.status_code == 201, up_resp.text
    up_asset = up_resp.json()
    assert up_asset["chat_id"] == chat_id
    assert up_asset["source"] == "upload"
    assert up_asset["mime_type"] == "image/png"
    assert up_asset["width"] == 200
    assert up_asset["height"] == 150
    assert up_asset["url"] == f"/api/v1/assets/{up_asset['id']}"
    assert "data_b64" not in up_asset

    # 2. JSON paste (Ctrl+V data_url) of an oversized >1600px noisy image -> resized & compressed <= 480 KB
    big_bytes = _make_png_bytes(2200, 1100, rgba=False, noisy=True)
    big_data_url = f"data:image/png;base64,{base64.b64encode(big_bytes).decode('ascii')}"
    paste_resp = await client.post(
        "/api/v1/assets",
        headers=admin_hdrs,
        json={
            "data_url": big_data_url,
            "filename": "pasted-banner.png",
            "chat_id": chat_id,
            "source": "paste",
        },
    )
    assert paste_resp.status_code == 201, paste_resp.text
    pasted = paste_resp.json()
    assert pasted["source"] == "paste"
    assert max(pasted["width"], pasted["height"]) == 1600
    assert pasted["width"] == 1600
    assert pasted["height"] == 800
    assert pasted["size_bytes"] <= MAX_OPTIMIZED_RAW_BYTES
    assert pasted["mime_type"] in ("image/webp", "image/jpeg")

    # 3. Invalid non-image bytes rejected cleanly with 422
    bad_resp = await client.post(
        "/api/v1/assets",
        headers=admin_hdrs,
        files={"file": ("not-an-image.txt", b"hello world not an image", "text/plain")},
    )
    assert bad_resp.status_code == 422

    # 4. List chat assets (no data_b64 bloat)
    list_resp = await client.get(f"/api/v1/assets?chat_id={chat_id}", headers=admin_hdrs)
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["total"] == 2
    assert all("data_b64" not in item for item in list_data["items"])
    assert {item["id"] for item in list_data["items"]} == {up_asset["id"], pasted["id"]}

    # 5. Serve binary GET /api/v1/assets/{id} without auth header (for <img> & sandboxed iframes)
    bin_resp = await client.get(f"/api/v1/assets/{up_asset['id']}")
    assert bin_resp.status_code == 200
    assert bin_resp.headers["content-type"].startswith("image/png")
    assert "max-age=86400" in bin_resp.headers.get("cache-control", "")
    with Image.open(io.BytesIO(bin_resp.content)) as decoded_img:
        assert decoded_img.size == (200, 150)

    # 6. Authenticated GET /api/v1/assets/{id}/data-url
    unauth_du = await client.get(f"/api/v1/assets/{up_asset['id']}/data-url")
    assert unauth_du.status_code == 401
    du_resp = await client.get(f"/api/v1/assets/{up_asset['id']}/data-url", headers=admin_hdrs)
    assert du_resp.status_code == 200
    du_data = du_resp.json()
    assert du_data["id"] == up_asset["id"]
    assert du_data["mime_type"] == "image/png"
    assert du_data["data_url"].startswith("data:image/png;base64,")

    # 7. Non-owner member cannot delete admin's asset; owner can delete
    forbid_del = await client.delete(f"/api/v1/assets/{pasted['id']}", headers=member_hdrs)
    assert forbid_del.status_code == 403

    ok_del = await client.delete(f"/api/v1/assets/{pasted['id']}", headers=admin_hdrs)
    assert ok_del.status_code == 204
    gone_resp = await client.get(f"/api/v1/assets/{pasted['id']}")
    assert gone_resp.status_code == 404


@pytest.mark.asyncio
async def test_generate_image_nano_banana_3_fallback_and_reference_remix(
    test_session_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    generated_png = _make_png_bytes(320, 320, rgba=False)
    calls: list[dict[str, Any]] = []

    class FakeModels:
        async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
            calls.append({"model": model, "contents": contents, "config": config})
            if len(calls) == 2 and model == "gemini-nano-banana-3":
                # Simulate 404 on second test scenario to verify fallback to gemini-nano-banana-2.1
                raise RuntimeError("404 NOT_FOUND: model gemini-nano-banana-3 not found")
            return SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(
                            parts=[
                                SimpleNamespace(
                                    inline_data=SimpleNamespace(
                                        data=generated_png,
                                        mime_type="image/png",
                                    )
                                )
                            ]
                        )
                    )
                ]
            )

    class FakeGenAIClient:
        def __init__(self) -> None:
            self.aio = SimpleNamespace(models=FakeModels())

        def close(self) -> None:
            pass

    monkeypatch.setattr(assets_service_module, "create_genai_client", lambda _resolved: FakeGenAIClient())

    async with test_session_factory() as db:
        user = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        from app.security import secret_vault

        user.byok_gemini_key_enc = secret_vault.encrypt("AIzaSyFakeTestKeyForNanoBanana1234")
        chat = Chat(title="Image Gen Test", owner_id=user.id, model="gemini-4-hydrogen")
        db.add(chat)
        await db.commit()
        await db.refresh(chat)

        # Save a reference asset to remix
        ref_bytes = _make_png_bytes(160, 120, rgba=True)
        ref_asset = await save_asset(
            db,
            user=user,
            raw_bytes=ref_bytes,
            filename="speaker-cutout.png",
            source="paste",
            chat_id=chat.id,
        )

        # 1. Primary call uses gemini-nano-banana-3 and passes reference image Part.from_bytes
        gen1 = await generate_image_asset(
            db,
            user=user,
            ws=None,
            prompt="Cosmic DevFest Nepal 2026 neon stage background remix",
            aspect_ratio="4:5",
            reference_asset_ids=[ref_asset.id],
            chat_id=chat.id,
            filename="cosmic-remix.png",
        )
        assert gen1.source == "generated"
        assert gen1.chat_id == chat.id
        assert gen1.width == 320
        assert gen1.height == 320
        assert gen1.prompt == "Cosmic DevFest Nepal 2026 neon stage background remix"
        assert calls[0]["model"] == "gemini-nano-banana-3"
        # First part should be the reference image inline_data, second part should be the text prompt
        sent_parts = calls[0]["contents"]
        assert len(sent_parts) == 2
        assert getattr(sent_parts[0], "inline_data", None) is not None
        assert sent_parts[0].inline_data.mime_type == "image/png"
        assert getattr(sent_parts[1], "text", None) == "Cosmic DevFest Nepal 2026 neon stage background remix"
        assert calls[0]["config"].response_modalities == ["IMAGE"]
        assert calls[0]["config"].image_config.aspect_ratio == "4:5"

        # 2. Fallback from gemini-nano-banana-3 (404) -> gemini-nano-banana-2.1
        gen2 = await generate_image_asset(
            db,
            user=user,
            ws=None,
            prompt="Abstract Himalayan geometric pattern",
            aspect_ratio="16:9",
            chat_id=chat.id,
        )
        assert gen2.source == "generated"
        assert calls[1]["model"] == "gemini-nano-banana-3"
        assert calls[2]["model"] == "gemini-nano-banana-2.1"


@pytest.mark.asyncio
async def test_multimodal_chat_stream_tools_artifact_versioning_and_context_injection(
    client: AsyncClient, test_session_factory, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Verify built-in declarations have new creative tools and removed rigid draft_social_post
    decl_names = {d.name for d in _builtin_function_declarations(google_connected=False)}
    assert "generate_image" in decl_names
    assert "render_html_artifact" in decl_names
    assert "list_chat_assets" in decl_names
    assert "draft_social_post" not in decl_names

    admin_hdrs, _ = await _login_admin(client)

    # Configure a test BYOK key so stream_chat_turn proceeds to Gemini
    key_resp = await client.put(
        "/api/v1/settings/me/ai",
        headers=admin_hdrs,
        json={"byok_gemini_key": "AIzaSyTestMultimodalCreativeKey9999"},
    )
    assert key_resp.status_code == 200

    chat_resp = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "DevFest Poster Chat", "model": "gemini-4-hydrogen"},
    )
    assert chat_resp.status_code == 201
    chat_id = chat_resp.json()["id"]

    # Upload a speaker logo asset to attach to the user message
    logo_bytes = _make_png_bytes(180, 180, rgba=True)
    up_resp = await client.post(
        "/api/v1/assets",
        headers=admin_hdrs,
        files={"file": ("gdg-ktm-logo.png", logo_bytes, "image/png")},
        data={"chat_id": chat_id, "source": "paste"},
    )
    assert up_resp.status_code == 201
    logo_asset = up_resp.json()

    # Fake Gemini image generator & fake Gemini chat orchestrator streaming client
    bg_png = _make_png_bytes(400, 500, rgba=False)

    class FakeImageModels:
        async def generate_content(self, *, model: str, contents: Any, config: Any) -> Any:
            return SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(
                            parts=[
                                SimpleNamespace(
                                    inline_data=SimpleNamespace(data=bg_png, mime_type="image/png")
                                )
                            ]
                        )
                    )
                ]
            )

    monkeypatch.setattr(
        assets_service_module,
        "create_genai_client",
        lambda _resolved: SimpleNamespace(aio=SimpleNamespace(models=FakeImageModels()), close=lambda: None),
    )

    recorded_stream_calls: list[dict[str, Any]] = []

    async def _aiter(items: list[Any]):
        for item in items:
            yield item

    class FakeChatModels:
        async def generate_content_stream(self, *, model: str, contents: Any, config: Any) -> Any:
            round_idx = len(recorded_stream_calls)
            recorded_stream_calls.append(
                {"model": model, "contents": list(contents), "config": config}
            )
            if round_idx == 0:
                # Round 0: call generate_image
                fc = SimpleNamespace(
                    id="fc_img_1",
                    name="generate_image",
                    args={
                        "prompt": "Dark cosmic DevFest Nepal 2026 backdrop",
                        "aspect_ratio": "4:5",
                        "filename": "cosmic-bg.png",
                    },
                )
                chunk = SimpleNamespace(
                    candidates=[SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(function_call=fc, text=None, thought=False)]))]
                )
                return _aiter([chunk])
            if round_idx == 1:
                # Extract generated asset url from function response in last user turn
                last_parts = contents[-1].parts
                fn_resp = last_parts[0].function_response.response
                bg_url = fn_resp["url"]
                bg_id = fn_resp["id"]
                html_v1 = (
                    f"<!DOCTYPE html><html><body style='width:1080px;height:1350px;background:url({bg_url})'>"
                    f"<img src='/api/v1/assets/{logo_asset['id']}' /><h1>DevFest Nepal 2026</h1></body></html>"
                )
                fc = SimpleNamespace(
                    id="fc_art_1",
                    name="render_html_artifact",
                    args={
                        "title": "DevFest Nepal Speaker Poster",
                        "html_code": html_v1,
                        "width": 1080,
                        "height": 1350,
                        "asset_ids": [bg_id],
                    },
                )
                chunk = SimpleNamespace(
                    candidates=[SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(function_call=fc, text=None, thought=False)]))]
                )
                return _aiter([chunk])
            # Round 2: final assistant text
            chunk = SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(
                            parts=[SimpleNamespace(function_call=None, text="Rendered your DevFest poster v1!", thought=False)]
                        )
                    )
                ]
            )
            return _aiter([chunk])

    monkeypatch.setattr(
        orchestrator_module,
        "create_genai_client",
        lambda _resolved: SimpleNamespace(aio=SimpleNamespace(models=FakeChatModels()), close=lambda: None),
    )

    # Stream turn 1 with attachment_asset_ids
    stream_resp = await client.post(
        f"/api/v1/chats/{chat_id}/stream",
        headers=admin_hdrs,
        json={
            "content": "Design a 4:5 DevFest Nepal poster using this pasted logo!",
            "attachment_asset_ids": [logo_asset["id"]],
        },
    )
    assert stream_resp.status_code == 200, stream_resp.text
    frames = _parse_sse_frames(stream_resp.text)
    event_names = [ev for ev, _ in frames]
    assert "user_message" in event_names
    assert "asset_created" in event_names
    assert "artifact_created" in event_names
    assert "done" in event_names

    # Verify user message persisted attachments
    user_ev = next(data for ev, data in frames if ev == "user_message")
    assert len(user_ev["message"]["attachments"]) == 1
    assert user_ev["message"]["attachments"][0]["id"] == logo_asset["id"]

    # Verify Gemini received multimodal Part.from_bytes in the user turn!
    first_call_contents = recorded_stream_calls[0]["contents"]
    user_parts = first_call_contents[-1].parts
    assert any(getattr(p, "inline_data", None) is not None for p in user_parts)
    assert any("Design a 4:5 DevFest Nepal poster" in (getattr(p, "text", None) or "") for p in user_parts)

    # Verify asset_created and artifact_created SSE payloads
    asset_ev = next(data for ev, data in frames if ev == "asset_created")
    assert asset_ev["source"] == "generated"
    assert asset_ev["url"].startswith("/api/v1/assets/")

    art_ev = next(data for ev, data in frames if ev == "artifact_created")
    assert art_ev["version"] == 1
    assert art_ev["width"] == 1080
    assert art_ev["height"] == 1350
    # Both explicit bg_id and auto-extracted logo_asset["id"] should be tracked
    assert logo_asset["id"] in art_ev["asset_ids"]
    assert asset_ev["id"] in art_ev["asset_ids"]

    # Verify done message includes linked artifacts
    done_ev = next(data for ev, data in frames if ev == "done")
    assert len(done_ev["message"]["artifacts"]) == 1
    assert done_ev["message"]["artifacts"][0]["id"] == art_ev["id"]
    assert done_ev["message"]["artifacts"][0]["message_id"] == done_ev["message"]["id"]

    # Render v2 directly via _execute_builtin_tool and verify versioning v1 -> v2 + context injection
    async with test_session_factory() as db:
        chat_row = (await db.execute(select(Chat).where(Chat.id == chat_id))).scalar_one()
        user_row = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()

        # Verify assemble_context injects Assets in This Chat AND Latest HTML/CSS Artifact
        sys_prompt, _ = await assemble_context(
            db,
            user=user_row,
            chat=chat_row,
            user_prompt="Make the headline bigger",
            active_skill_ids=[],
            use_kb_grounding=False,
        )
        assert "Assets in This Chat" in sys_prompt
        assert logo_asset["id"] in sys_prompt
        assert asset_ev["id"] in sys_prompt
        assert "Latest HTML/CSS Artifact in This Chat" in sys_prompt
        assert "DevFest Nepal Speaker Poster" in sys_prompt
        assert "(v1)" in sys_prompt

        # Verify list_chat_assets tool
        listed = await _execute_builtin_tool(db, user_row, chat_row, "list_chat_assets", {})
        assert len(listed["chat_assets"]) == 2

        # Render v2
        v2_res = await _execute_builtin_tool(
            db,
            user_row,
            chat_row,
            "render_html_artifact",
            {
                "title": "DevFest Nepal Speaker Poster (Bigger Headline)",
                "html_code": "<!DOCTYPE html><html><body><h1 style='font-size:96px'>DevFest Nepal 2026</h1></body></html>",
                "width": 1080,
                "height": 1350,
            },
        )
        assert v2_res["version"] == 2
        v2_id = v2_res["artifact_id"]

    # Verify GET /api/v1/chats/{chat_id}/artifacts (ordered by version asc) & GET /api/v1/artifacts/{id}
    arts_resp = await client.get(f"/api/v1/chats/{chat_id}/artifacts", headers=admin_hdrs)
    assert arts_resp.status_code == 200
    arts_data = arts_resp.json()
    assert arts_data["total"] == 2
    assert [a["version"] for a in arts_data["items"]] == [1, 2]

    single_art = await client.get(f"/api/v1/artifacts/{v2_id}", headers=admin_hdrs)
    assert single_art.status_code == 200
    assert single_art.json()["version"] == 2
    assert "96px" in single_art.json()["html_code"]

    # Verify GET /api/v1/chats/{chat_id} exposes attachments & artifacts on messages
    chat_detail = await client.get(f"/api/v1/chats/{chat_id}", headers=admin_hdrs)
    assert chat_detail.status_code == 200
    msgs = chat_detail.json()["messages"]
    assert len(msgs) == 2
    assert msgs[0]["attachments"][0]["id"] == logo_asset["id"]
    assert msgs[1]["artifacts"][0]["version"] == 1


@pytest.mark.asyncio
async def test_init_db_safe_sqlite_alter_table_migration_preserves_existing_rows(
    tmp_path: Path,
) -> None:
    """Existing SQLite DB with legacy `messages` table upgrades cleanly without losing rows."""
    db_file = tmp_path / "legacy_googly.db"
    eng = build_engine(f"sqlite+aiosqlite:///{db_file}")
    try:
        async with eng.begin() as conn:
            await conn.execute(
                text(
                    "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255) NOT NULL UNIQUE, "
                    "password_hash VARCHAR(255) NOT NULL, full_name VARCHAR(255) NOT NULL, "
                    "community_role VARCHAR(32) NOT NULL, avatar_color VARCHAR(16) NOT NULL, "
                    "is_admin BOOLEAN NOT NULL, created_at DATETIME NOT NULL)"
                )
            )
            await conn.execute(
                text(
                    "CREATE TABLE chats (id VARCHAR(36) PRIMARY KEY, title VARCHAR(255) NOT NULL, "
                    "owner_id VARCHAR(36) NOT NULL, model VARCHAR(64) NOT NULL, "
                    "active_skill_ids_json TEXT NOT NULL, active_mcp_ids_json TEXT NOT NULL, "
                    "share_mode VARCHAR(32) NOT NULL, share_slug VARCHAR(64), "
                    "created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
                )
            )
            await conn.execute(
                text(
                    "CREATE TABLE messages (id VARCHAR(36) PRIMARY KEY, chat_id VARCHAR(36) NOT NULL, "
                    "sender_id VARCHAR(36), role VARCHAR(16) NOT NULL, content TEXT NOT NULL, "
                    "tool_calls_json TEXT NOT NULL DEFAULT '[]', citations_json TEXT NOT NULL DEFAULT '[]', "
                    "created_at DATETIME NOT NULL)"
                )
            )
            await conn.execute(
                text(
                    "INSERT INTO users VALUES ('u1','old@gdg.org','h','Old User','technical','#4285F4',1,'2026-12-01T00:00:00')"
                )
            )
            await conn.execute(
                text(
                    "INSERT INTO chats VALUES ('c1','Legacy Chat','u1','gemini-4-hydrogen','[]','[]','private',NULL,'2026-12-01T00:00:00','2026-12-01T00:00:00')"
                )
            )
            await conn.execute(
                text(
                    "INSERT INTO messages VALUES ('m1','c1','u1','user','Preserved row!','[]','[]','2026-12-01T00:00:00')"
                )
            )

        # Run init_db() -> should safely ALTER TABLE messages and create chat_assets & chat_artifacts
        await init_db(eng)

        async with eng.connect() as conn:
            row = (
                await conn.execute(
                    text("SELECT content, attachments_json, artifacts_json FROM messages WHERE id = 'm1'")
                )
            ).one()
            assert row[0] == "Preserved row!"
            assert row[1] == "[]"
            assert row[2] == "[]"
    finally:
        await eng.dispose()


@pytest.mark.asyncio
async def test_firestore_sync_round_trip_for_chat_assets_and_chat_artifacts(
    tmp_path: Path,
) -> None:
    """Verify googly_chat_assets and googly_chat_artifacts write-through and hydrate cleanly."""
    fake_client = FakeFirestoreClient()

    orig_enabled = firestore_sync.enabled
    orig_client = firestore_sync._client
    orig_prefix = firestore_sync.collection_prefix
    orig_seed_factory = seed_module.AsyncSessionLocal

    firestore_sync.enabled = True
    firestore_sync.collection_prefix = "googly_"
    firestore_sync.set_client(fake_client)

    engine1 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'fs_primary.db'}")
    engine2 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'fs_cold_start.db'}")

    try:
        await init_db(engine1)
        factory1 = async_sessionmaker(
            bind=engine1,
            class_=FirestoreSyncedAsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        seed_module.AsyncSessionLocal = factory1
        await seed_module.run_seed()

        async with factory1() as sess1:
            admin = (
                await sess1.execute(select(User).where(User.email == settings.googly_admin_email))
            ).scalar_one()
            chat = Chat(title="Firestore Creative Sync Chat", owner_id=admin.id, model="gemini-4-hydrogen")
            sess1.add(chat)
            await sess1.commit()
            await sess1.refresh(chat)

            # Save a ChatAsset and verify base64 stays safely under 650 KB
            asset = await save_asset(
                sess1,
                user=admin,
                raw_bytes=_make_png_bytes(600, 600, rgba=False, noisy=True),
                filename="sync-test-asset.png",
                source="generated",
                chat_id=chat.id,
                prompt="DevFest Kathmandu skyline",
            )
            assert len(asset.data_b64.encode("utf-8")) <= MAX_ASSET_B64_BYTES

            # Save a Message with attachment + ChatArtifact
            msg = Message(
                chat_id=chat.id,
                sender_id=None,
                role="assistant",
                content="Here is your artifact!",
                created_at=utcnow(),
            )
            msg.attachments = [{"id": asset.id, "url": f"/api/v1/assets/{asset.id}"}]
            sess1.add(msg)
            await sess1.flush()

            artifact = ChatArtifact(
                chat_id=chat.id,
                message_id=msg.id,
                owner_id=admin.id,
                title="Synced DevFest Card",
                artifact_type="html",
                width=1080,
                height=1350,
                html_code=f"<html><body><img src='/api/v1/assets/{asset.id}'/></body></html>",
                version=1,
                created_at=utcnow(),
            )
            artifact.asset_ids = [asset.id]
            sess1.add(artifact)
            await sess1.commit()

            asset_id = asset.id
            artifact_id = artifact.id
            expected_b64 = asset.data_b64

        assert asset_id in fake_client.store.get("googly_chat_assets", {})
        assert artifact_id in fake_client.store.get("googly_chat_artifacts", {})
        fs_asset_doc = fake_client.store["googly_chat_assets"][asset_id]
        assert len(fs_asset_doc["data_b64"].encode("utf-8")) <= MAX_ASSET_B64_BYTES

        # Hydrate brand-new cold-start SQLite DB2 from Firestore
        await init_db(engine2)
        counts = await firestore_sync.hydrate_sqlite(engine2)
        assert counts["googly_chat_assets"] == 1
        assert counts["googly_chat_artifacts"] == 1

        factory2 = async_sessionmaker(
            bind=engine2,
            class_=FirestoreSyncedAsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        async with factory2() as sess2:
            restored_asset = (
                await sess2.execute(select(ChatAsset).where(ChatAsset.id == asset_id))
            ).scalar_one_or_none()
            assert restored_asset is not None
            assert restored_asset.filename == "sync-test-asset.webp" or restored_asset.filename.startswith("sync-test-asset.")
            assert restored_asset.prompt == "DevFest Kathmandu skyline"
            assert restored_asset.data_b64 == expected_b64

            restored_art = (
                await sess2.execute(select(ChatArtifact).where(ChatArtifact.id == artifact_id))
            ).scalar_one_or_none()
            assert restored_art is not None
            assert restored_art.title == "Synced DevFest Card"
            assert restored_art.version == 1
            assert restored_art.width == 1080
            assert restored_art.height == 1350
            assert restored_art.asset_ids == [asset_id]
    finally:
        seed_module.AsyncSessionLocal = orig_seed_factory
        firestore_sync.enabled = orig_enabled
        firestore_sync.collection_prefix = orig_prefix
        firestore_sync._client = orig_client
        await engine1.dispose()
        await engine2.dispose()
