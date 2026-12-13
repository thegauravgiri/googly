from __future__ import annotations

import base64
import io
from pathlib import Path

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import app.seed as seed_module
from app.config import settings
from app.database import FirestoreSyncedAsyncSession, build_engine, init_db
from app.models import (
    Chat,
    EventSpace,
    KbDocument,
    Memory,
    Reference,
    Skill,
    User,
    utcnow,
)
from app.seed import seed_database
from app.services.agent_orchestrator import _execute_builtin_tool, assemble_context
from app.services.firestore_sync import firestore_sync
from tests.test_firestore_sync import FakeFirestoreClient


async def _login_admin(client: AsyncClient) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.googly_admin_email,
            "password": settings.googly_admin_password,
        },
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


async def _register_member(client: AsyncClient, email: str, full_name: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "member-password-2026",
            "full_name": full_name,
            "community_role": "technical",
        },
    )
    assert resp.status_code == 201, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def _tiny_png_data_url() -> str:
    img = Image.new("RGB", (16, 16), color=(66, 133, 244))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/png;base64,{b64}"


@pytest.mark.asyncio
async def test_default_devfest_seeding_and_legacy_backfill_and_sqlite_migration(
    tmp_path: Path,
) -> None:
    """Verify default DevFest Nepal 2026 space seeding, one-time backfill on existing DB, and ALTER TABLE migration."""
    # 1. Simulate a legacy SQLite DB missing event_space_id columns on all 6 child tables
    legacy_db = tmp_path / "legacy_googly.db"
    eng = build_engine(f"sqlite+aiosqlite:///{legacy_db}")
    try:
        async with eng.begin() as conn:
            await conn.execute(
                text(
                    "CREATE TABLE users (id VARCHAR(36) PRIMARY KEY, email VARCHAR(255), "
                    "password_hash VARCHAR(255), full_name VARCHAR(160), community_role VARCHAR(64), "
                    "avatar_color VARCHAR(16), is_admin BOOLEAN, byok_gemini_key_enc TEXT, "
                    "google_oauth_tokens_enc TEXT, created_at DATETIME)"
                )
            )
            await conn.execute(
                text(
                    "CREATE TABLE kb_documents (id VARCHAR(36) PRIMARY KEY, slug VARCHAR(160), "
                    "title VARCHAR(255), category VARCHAR(80), evidence_tag VARCHAR(32), "
                    "status VARCHAR(32), content_md TEXT, tags_json TEXT, source_path VARCHAR(512), "
                    "google_doc_id VARCHAR(128), version INTEGER, created_by_id VARCHAR(36), "
                    "updated_by_id VARCHAR(36), created_at DATETIME, updated_at DATETIME)"
                )
            )
            await conn.execute(
                text(
                    "CREATE TABLE skills (id VARCHAR(36) PRIMARY KEY, slug VARCHAR(120), "
                    "name VARCHAR(160), description TEXT, role_tags_json TEXT, content_md TEXT, "
                    "is_builtin BOOLEAN, created_by_id VARCHAR(36), updated_at DATETIME)"
                )
            )
            await conn.execute(
                text(
                    'CREATE TABLE "references" (id VARCHAR(36) PRIMARY KEY, title VARCHAR(255), '
                    "url VARCHAR(1024), ref_type VARCHAR(32), summary TEXT, content_snippet TEXT, "
                    "tags_json TEXT, created_by_id VARCHAR(36), promoted_kb_id VARCHAR(36), "
                    "created_at DATETIME)"
                )
            )
            await conn.execute(
                text(
                    "CREATE TABLE memories (id VARCHAR(36) PRIMARY KEY, scope VARCHAR(16), "
                    "owner_id VARCHAR(36), category VARCHAR(64), content TEXT, "
                    "source_chat_id VARCHAR(36), pinned BOOLEAN, created_at DATETIME, "
                    "updated_at DATETIME)"
                )
            )
            await conn.execute(
                text(
                    "CREATE TABLE chats (id VARCHAR(36) PRIMARY KEY, title VARCHAR(255), "
                    "owner_id VARCHAR(36), model VARCHAR(64), active_skill_ids_json TEXT, "
                    "active_mcp_ids_json TEXT, share_mode VARCHAR(32), share_slug VARCHAR(64), "
                    "created_at DATETIME, updated_at DATETIME)"
                )
            )
            await conn.execute(
                text(
                    "CREATE TABLE chat_assets (id VARCHAR(36) PRIMARY KEY, chat_id VARCHAR(36), "
                    "owner_id VARCHAR(36), filename VARCHAR(255), mime_type VARCHAR(64), "
                    "source VARCHAR(32), prompt TEXT, width INTEGER, height INTEGER, "
                    "size_bytes INTEGER, data_b64 TEXT, created_at DATETIME)"
                )
            )

        # Running init_db must safely add event_space_id to all 6 tables + create event_spaces
        await init_db(eng)
        # Running init_db a second time must remain completely idempotent
        await init_db(eng)

        factory = async_sessionmaker(bind=eng, class_=AsyncSession, expire_on_commit=False)

        # 2. Simulate an already-seeded DB before Event Spaces existed (event_space_id=None on seeded rows)
        async with factory() as sess:
            await seed_database(sess)
            # Strip event_spaces and clear event_space_id to mimic pre-upgrade live Firestore state
            for cls in (KbDocument, Reference, Memory):
                rows = (await sess.execute(select(cls))).scalars().all()
                for row in rows:
                    row.event_space_id = None
            spaces = (await sess.execute(select(EventSpace))).scalars().all()
            for sp in spaces:
                await sess.delete(sp)
            # Also add a custom Chapter-wide KB doc that should NOT be backfilled
            custom_doc = KbDocument(
                slug="chapter-bylaws-2026",
                title="GDG Kathmandu Chapter Bylaws",
                category="Governance & Routing",
                evidence_tag="published",
                status="published",
                content_md="# Bylaws\nApplies to all events.",
                event_space_id=None,
                version=1,
                created_at=utcnow(),
                updated_at=utcnow(),
            )
            sess.add(custom_doc)
            await sess.commit()

        # 3. Re-run seed_database(): should create devfest-nepal-2026 and backfill seeded DevFest rows only!
        async with factory() as sess:
            counts = await seed_database(sess)
            assert counts["event_spaces"] == 1
            assert counts["kb_documents"] == 0  # no duplicates!
            assert counts["references"] == 0
            assert counts["memories"] == 0

            devfest = (
                await sess.execute(
                    select(EventSpace).where(EventSpace.slug == "devfest-nepal-2026")
                )
            ).scalar_one()
            assert devfest.name == "DevFest Nepal 2026"
            assert devfest.is_default is True
            assert devfest.status == "active"
            assert "#4285F4" in devfest.brand_guidelines_md
            assert "Neo-Tactile" in devfest.brand_guidelines_md

            # All 15 seeded DevFest KB docs backfilled; custom chapter doc remains None
            kb_docs = (await sess.execute(select(KbDocument))).scalars().all()
            assert len(kb_docs) == 16
            devfest_kbs = [d for d in kb_docs if d.event_space_id == devfest.id]
            chapter_kbs = [d for d in kb_docs if d.event_space_id is None]
            assert len(devfest_kbs) == 15
            assert [d.slug for d in chapter_kbs] == ["chapter-bylaws-2026"]

            # All 6 built-in skills remain Chapter-wide (event_space_id is None)
            skills = (await sess.execute(select(Skill))).scalars().all()
            assert len(skills) == 6
            assert all(s.event_space_id is None for s in skills)

            # All 24 seeded references and 26 seeded global memories backfilled to devfest.id
            refs = (await sess.execute(select(Reference))).scalars().all()
            assert len(refs) == 24
            assert all(r.event_space_id == devfest.id for r in refs)

            mems = (
                await sess.execute(select(Memory).where(Memory.scope == "global"))
            ).scalars().all()
            assert len(mems) == 26
            assert all(m.event_space_id == devfest.id for m in mems)
    finally:
        await eng.dispose()


@pytest.mark.asyncio
async def test_event_spaces_crud_isolation_inheritance_and_archiving(
    client: AsyncClient,
) -> None:
    """Verify /api/v1/spaces CRUD, RBAC, strict event isolation, Chapter-wide inheritance, and archiving."""
    admin_hdrs = await _login_admin(client)
    member_hdrs = await _register_member(client, "space.member@gdgkathmandu.org", "Space Organizer")

    # 1. Default space devfest-nepal-2026 is seeded with accurate resource counts
    list_resp = await client.get("/api/v1/spaces", headers=admin_hdrs)
    assert list_resp.status_code == 200
    spaces = list_resp.json()["items"]
    assert len(spaces) == 1
    devfest = spaces[0]
    assert devfest["slug"] == "devfest-nepal-2026"
    assert devfest["is_default"] is True
    assert devfest["kb_count"] == 15
    assert devfest["memory_count"] == 26
    assert devfest["reference_count"] == 24
    devfest_id = devfest["id"]

    # Non-admin cannot create an Event Space
    deny_create = await client.post(
        "/api/v1/spaces",
        headers=member_hdrs,
        json={"name": "Unauthorized Event"},
    )
    assert deny_create.status_code == 403

    # 2. Admin creates Build with AI 2027 with distinct brand guidelines
    bwai_resp = await client.post(
        "/api/v1/spaces",
        headers=admin_hdrs,
        json={
            "name": "Build with AI 2027",
            "description": "Hands-on Gemini 4 & Vertex AI workshop series",
            "event_dates": "March 14, 2027",
            "venue": "Pulchowk Campus, Lalitpur",
            "accent_color": "#34A853",
            "brand_guidelines_md": (
                "# Build with AI 2027 Brand\n"
                "Primary theme: Emerald Terminal (#0F172A + #10B981). "
                "Official partner: Kathmandu AI Lab (NEVER mention DevFest sponsors)."
            ),
        },
    )
    assert bwai_resp.status_code == 201, bwai_resp.text
    bwai = bwai_resp.json()
    assert bwai["slug"] == "build-with-ai-2027"
    assert bwai["status"] == "active"
    assert bwai["is_default"] is False
    bwai_id = bwai["id"]

    # 3. Create KB docs: one in Build with AI 2027 (via slug!), one Chapter-wide (None)
    bwai_kb = await client.post(
        "/api/v1/kb",
        headers=admin_hdrs,
        json={
            "title": "Build with AI 2027 Pulchowk Schedule",
            "content_md": "# BWAI 2027\nHosted at Pulchowk Campus with Emerald badges.",
            "evidence_tag": "published",
            "event_space_id": "build-with-ai-2027",
        },
    )
    assert bwai_kb.status_code == 201, bwai_kb.text
    assert bwai_kb.json()["event_space_id"] == bwai_id

    chapter_kb = await client.post(
        "/api/v1/kb",
        headers=admin_hdrs,
        json={
            "title": "GDG Kathmandu Code of Conduct",
            "content_md": "# Code of Conduct\nApplies to every GDG Kathmandu event.",
            "evidence_tag": "published",
            "event_space_id": None,
        },
    )
    assert chapter_kb.status_code == 201
    assert chapter_kb.json()["event_space_id"] is None

    # KB filtering:
    # - space_id=build-with-ai-2027&include_chapter=false -> ONLY BWAI doc (1)
    kb_bwai_strict = await client.get(
        "/api/v1/kb?space_id=build-with-ai-2027&include_chapter=false",
        headers=admin_hdrs,
    )
    assert kb_bwai_strict.status_code == 200
    assert kb_bwai_strict.json()["total"] == 1
    assert kb_bwai_strict.json()["items"][0]["id"] == bwai_kb.json()["id"]

    # - space_id=build-with-ai-2027&include_chapter=true -> BWAI doc + Chapter doc (2), ZERO DevFest docs!
    kb_bwai_inherit = await client.get(
        "/api/v1/kb?space_id=build-with-ai-2027&include_chapter=true",
        headers=admin_hdrs,
    )
    assert kb_bwai_inherit.status_code == 200
    inherited_ids = {d["id"] for d in kb_bwai_inherit.json()["items"]}
    assert inherited_ids == {bwai_kb.json()["id"], chapter_kb.json()["id"]}

    # - space_id=chapter -> ONLY Chapter-wide doc (1)
    kb_chapter = await client.get("/api/v1/kb?space_id=chapter", headers=admin_hdrs)
    assert kb_chapter.status_code == 200
    assert [d["id"] for d in kb_chapter.json()["items"]] == [chapter_kb.json()["id"]]

    # 4. Skills inheritance: 6 built-ins are Chapter-wide; add 1 BWAI-specific skill
    bwai_skill = await client.post(
        "/api/v1/skills",
        headers=admin_hdrs,
        json={
            "name": "BWAI Lab Facilitator",
            "description": "Only for Build with AI 2027",
            "content_md": "# BWAI Lab Skill\nUse Vertex AI Workbench.",
            "event_space_id": bwai_id,
        },
    )
    assert bwai_skill.status_code == 201
    assert bwai_skill.json()["event_space_id"] == bwai_id

    sk_bwai_strict = await client.get(
        "/api/v1/skills?space_id=build-with-ai-2027&include_chapter=false",
        headers=admin_hdrs,
    )
    assert sk_bwai_strict.json()["total"] == 1
    sk_bwai_all = await client.get(
        "/api/v1/skills?space_id=build-with-ai-2027&include_chapter=true",
        headers=admin_hdrs,
    )
    assert sk_bwai_all.json()["total"] == 7  # 6 chapter-wide + 1 bwai
    sk_devfest = await client.get(
        "/api/v1/skills?space_id=devfest-nepal-2026&include_chapter=true",
        headers=admin_hdrs,
    )
    assert sk_devfest.json()["total"] == 6  # does NOT see BWAI skill!

    # 5. Memories: global memories isolate per space; user memories ALWAYS return regardless of space
    bwai_mem = await client.post(
        "/api/v1/memories",
        headers=admin_hdrs,
        json={
            "scope": "global",
            "category": "guardrail",
            "content": "BWAI_2027_ONLY_RULE: Use Pulchowk Hall B.",
            "pinned": True,
            "event_space_id": bwai_id,
        },
    )
    assert bwai_mem.status_code == 201

    chapter_mem = await client.post(
        "/api/v1/memories",
        headers=admin_hdrs,
        json={
            "scope": "global",
            "category": "guardrail",
            "content": "CHAPTER_WIDE_RULE: Always greet in NPT timezone.",
            "pinned": True,
            "event_space_id": None,
        },
    )
    assert chapter_mem.status_code == 201

    user_mem = await client.post(
        "/api/v1/memories",
        headers=admin_hdrs,
        json={
            "scope": "user",
            "category": "preference",
            "content": "PERSONAL_ADMIN_PREF: Prefer bullet points.",
            "event_space_id": devfest_id,
        },
    )
    assert user_mem.status_code == 201

    # Query global memories for BWAI (strict vs inherit)
    m_bwai_strict = await client.get(
        "/api/v1/memories?scope=global&space_id=build-with-ai-2027&include_chapter=false",
        headers=admin_hdrs,
    )
    assert m_bwai_strict.json()["total"] == 1
    assert "BWAI_2027_ONLY_RULE" in m_bwai_strict.json()["items"][0]["content"]

    m_bwai_inherit = await client.get(
        "/api/v1/memories?scope=global&space_id=build-with-ai-2027&include_chapter=true",
        headers=admin_hdrs,
    )
    assert m_bwai_inherit.json()["total"] == 2
    assert all("GM-01" not in m["content"] for m in m_bwai_inherit.json()["items"])

    # Query user memories with BWAI space filter -> user's personal memory ALWAYS returned!
    m_user = await client.get(
        "/api/v1/memories?scope=user&space_id=build-with-ai-2027",
        headers=admin_hdrs,
    )
    assert any("PERSONAL_ADMIN_PREF" in m["content"] for m in m_user.json()["items"])

    # 6. Chats & Assets & Search filtering
    chat_devfest = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "DevFest Planning", "event_space_id": "devfest-nepal-2026"},
    )
    chat_bwai = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "BWAI Workshop Planning", "event_space_id": bwai_id},
    )
    chat_chapter = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "Chapter Monthly Sync"},
    )
    assert chat_devfest.status_code == 201 and chat_devfest.json()["event_space_id"] == devfest_id
    assert chat_bwai.status_code == 201 and chat_bwai.json()["event_space_id"] == bwai_id
    assert chat_chapter.status_code == 201 and chat_chapter.json()["event_space_id"] is None

    chats_bwai = await client.get("/api/v1/chats?space_id=build-with-ai-2027", headers=admin_hdrs)
    assert [c["id"] for c in chats_bwai.json()["items"]] == [chat_bwai.json()["id"]]

    chats_ch = await client.get("/api/v1/chats?space_id=chapter", headers=admin_hdrs)
    assert [c["id"] for c in chats_ch.json()["items"]] == [chat_chapter.json()["id"]]

    # Assets inherit chat.event_space_id automatically and filter by space_id
    asset_resp = await client.post(
        "/api/v1/assets",
        headers=admin_hdrs,
        json={
            "data_url": _tiny_png_data_url(),
            "filename": "bwai-banner.png",
            "chat_id": chat_bwai.json()["id"],
        },
    )
    assert asset_resp.status_code == 201
    assert asset_resp.json()["event_space_id"] == bwai_id

    assets_bwai = await client.get("/api/v1/assets?space_id=build-with-ai-2027", headers=admin_hdrs)
    assert assets_bwai.json()["total"] == 1
    assets_devfest = await client.get("/api/v1/assets?space_id=devfest-nepal-2026", headers=admin_hdrs)
    assert assets_devfest.json()["total"] == 0

    # Global search respects space_id
    search_bwai = await client.get(
        "/api/v1/search?q=Pulchowk&space_id=build-with-ai-2027",
        headers=admin_hdrs,
    )
    assert search_bwai.status_code == 200
    assert len(search_bwai.json()["kb"]) == 1

    search_devfest_for_pulchowk = await client.get(
        "/api/v1/search?q=Pulchowk&space_id=devfest-nepal-2026",
        headers=admin_hdrs,
    )
    assert search_devfest_for_pulchowk.status_code == 200
    assert len(search_devfest_for_pulchowk.json()["kb"]) == 0

    # 7. Archive Build with AI 2027 -> hidden by default in GET /api/v1/spaces, visible with include_archived=true
    arch_resp = await client.patch(
        f"/api/v1/spaces/{bwai_id}",
        headers=admin_hdrs,
        json={"status": "archived"},
    )
    assert arch_resp.status_code == 200
    assert arch_resp.json()["status"] == "archived"

    active_only = await client.get("/api/v1/spaces", headers=admin_hdrs)
    assert {s["slug"] for s in active_only.json()["items"]} == {"devfest-nepal-2026"}

    with_archived = await client.get("/api/v1/spaces?include_archived=true", headers=admin_hdrs)
    assert {s["slug"] for s in with_archived.json()["items"]} == {
        "devfest-nepal-2026",
        "build-with-ai-2027",
    }

    # 8. Delete space cleanly unlinks child rows to Chapter-wide (None)
    del_resp = await client.delete(f"/api/v1/spaces/{bwai_id}", headers=admin_hdrs)
    assert del_resp.status_code == 204

    unlinked_doc = await client.get(f"/api/v1/kb/{bwai_kb.json()['id']}", headers=admin_hdrs)
    assert unlinked_doc.status_code == 200
    assert unlinked_doc.json()["event_space_id"] is None

    unlinked_chat = await client.get(f"/api/v1/chats/{chat_bwai.json()['id']}", headers=admin_hdrs)
    assert unlinked_chat.status_code == 200
    assert unlinked_chat.json()["event_space_id"] is None


@pytest.mark.asyncio
async def test_agent_grounding_strict_event_isolation_and_archived_exclusion(
    client: AsyncClient, test_session_factory
) -> None:
    """Verify assemble_context & builtin tools strictly isolate RAG/Memory/Brand per Event Space and exclude archived spaces."""
    admin_hdrs = await _login_admin(client)

    # Create Build with AI 2027 space with distinct brand guidelines
    bwai = (
        await client.post(
            "/api/v1/spaces",
            headers=admin_hdrs,
            json={
                "name": "Build with AI 2027",
                "event_dates": "April 20, 2027",
                "venue": "Patan Tech Hub",
                "description": "Applied Gemini 4 engineering day",
                "brand_guidelines_md": "BWAI_BRAND_TOKEN: Emerald #10B981 + Patan Tech Hub.",
            },
        )
    ).json()
    bwai_id = bwai["id"]

    # Create a BWAI-only KB doc, a Chapter-wide KB doc, and a BWAI-only global memory
    await client.post(
        "/api/v1/kb",
        headers=admin_hdrs,
        json={
            "title": "Build with AI 2027 Speakers",
            "content_md": "# BWAI Speakers\nDr. Aarav Sharma on Vertex AI Agents at Patan Tech Hub.",
            "evidence_tag": "published",
            "event_space_id": bwai_id,
        },
    )
    await client.post(
        "/api/v1/kb",
        headers=admin_hdrs,
        json={
            "title": "GDG Kathmandu Universal Press Kit",
            "content_md": "# Chapter Press Kit\nShared across every GDG Kathmandu event including Aarav Sharma.",
            "evidence_tag": "published",
            "event_space_id": None,
        },
    )
    await client.post(
        "/api/v1/memories",
        headers=admin_hdrs,
        json={
            "scope": "global",
            "category": "guardrail",
            "content": "BWAI_MEM_GUARDRAIL: Never reference Islington College for BWAI 2027.",
            "pinned": True,
            "event_space_id": bwai_id,
        },
    )
    await client.post(
        "/api/v1/memories",
        headers=admin_hdrs,
        json={
            "scope": "global",
            "category": "guardrail",
            "content": "CHAPTER_MEM_GUARDRAIL: Always respect GDG Community Guidelines.",
            "pinned": True,
            "event_space_id": None,
        },
    )

    # Create a BWAI chat and a Chapter-wide chat
    bwai_chat_id = (
        await client.post(
            "/api/v1/chats",
            headers=admin_hdrs,
            json={"title": "BWAI Promo", "event_space_id": bwai_id},
        )
    ).json()["id"]
    chapter_chat_id = (
        await client.post(
            "/api/v1/chats",
            headers=admin_hdrs,
            json={"title": "Chapter General"},
        )
    ).json()["id"]

    async with test_session_factory() as sess:
        admin_user = (
            await sess.execute(select(User).where(User.is_admin.is_(True)))
        ).scalar_one()
        bwai_chat = (
            await sess.execute(select(Chat).where(Chat.id == bwai_chat_id))
        ).scalar_one()

        # 1. BWAI chat prompt includes Active Event Space + BWAI brand + BWAI/Chapter memories,
        #    and STRICTLY excludes DevFest memories & DevFest KB docs (e.g. Siman Giri / Islington / GM-03)
        sys_prompt, citations = await assemble_context(
            sess,
            user=admin_user,
            chat=bwai_chat,
            user_prompt="Tell me about speakers and Siman Giri and Islington College",
            active_skill_ids=["public-copy"],
            use_kb_grounding=True,
        )
        assert "## Active Event Space" in sys_prompt
        assert "Build with AI 2027" in sys_prompt
        assert "BWAI_BRAND_TOKEN: Emerald #10B981" in sys_prompt
        assert "BWAI_MEM_GUARDRAIL" in sys_prompt
        assert "CHAPTER_MEM_GUARDRAIL" in sys_prompt
        # Zero leakage from DevFest Nepal 2026!
        assert "GM-03" not in sys_prompt
        assert "Siman Giri" not in sys_prompt
        assert all(c["slug"] != "dec5-speakers" for c in citations)

        # 2. Builtin tools invoked inside BWAI chat default event_space_id to bwai_id & isolate search
        search_res = await _execute_builtin_tool(
            sess, admin_user, bwai_chat, "search_knowledge_base", {"query": "Siman Giri"}
        )
        assert search_res["total"] == 0  # DevFest doc is invisible inside BWAI chat!

        kb_prop = await _execute_builtin_tool(
            sess,
            admin_user,
            bwai_chat,
            "propose_kb_update",
            {
                "slug": "bwai-agent-created-note",
                "title": "BWAI Agent Note",
                "content_md": "# Note\nCreated by agent inside BWAI chat.",
            },
        )
        assert kb_prop["event_space_id"] == bwai_id

        mem_saved = await _execute_builtin_tool(
            sess,
            admin_user,
            bwai_chat,
            "save_global_memory",
            {"content": "BWAI_AGENT_SAVED_MEM", "category": "guardrail", "pinned": True},
        )
        assert mem_saved["event_space_id"] == bwai_id

        ref_saved = await _execute_builtin_tool(
            sess,
            admin_user,
            bwai_chat,
            "add_reference",
            {"title": "BWAI Agent Ref", "url": "https://gdg.community.dev/gdg-kathmandu/"},
        )
        assert ref_saved["event_space_id"] == bwai_id

    # 3. Archive DevFest Nepal 2026 -> Chapter-wide chat must STRICTLY exclude archived DevFest docs & memories!
    arch = await client.patch(
        "/api/v1/spaces/devfest-nepal-2026",
        headers=admin_hdrs,
        json={"status": "archived"},
    )
    assert arch.status_code == 200

    async with test_session_factory() as sess:
        admin_user = (
            await sess.execute(select(User).where(User.is_admin.is_(True)))
        ).scalar_one()
        chapter_chat = (
            await sess.execute(select(Chat).where(Chat.id == chapter_chat_id))
        ).scalar_one()

        ch_prompt, ch_citations = await assemble_context(
            sess,
            user=admin_user,
            chat=chapter_chat,
            user_prompt="Tell me about Siman Giri and Aarav Sharma",
            active_skill_ids=[],
            use_kb_grounding=True,
        )
        # Active BWAI + Chapter docs/memories are present
        assert "BWAI_MEM_GUARDRAIL" in ch_prompt
        assert "CHAPTER_MEM_GUARDRAIL" in ch_prompt
        assert any("build-with-ai" in c["slug"] or "universal-press-kit" in c["slug"] for c in ch_citations)
        # Archived DevFest Nepal 2026 docs & memories are STRICTLY excluded!
        assert "GM-03" not in ch_prompt
        assert "Siman Giri" not in ch_prompt
        assert all(c["slug"] != "dec5-speakers" for c in ch_citations)


@pytest.mark.asyncio
async def test_mcp_list_spaces_and_space_filtering(client: AsyncClient) -> None:
    """Verify MCP tool list_spaces + optional `space` filter across MCP KB/Skills/Memories/References tools."""
    admin_hdrs = await _login_admin(client)

    # Create second space
    bwai = (
        await client.post(
            "/api/v1/spaces",
            headers=admin_hdrs,
            json={
                "name": "Build with AI 2027",
                "event_dates": "May 2027",
                "venue": "Kathmandu University",
                "brand_guidelines_md": "# BWAI MCP Brand Guidelines",
            },
        )
    ).json()
    bwai_id = bwai["id"]

    # Create admin PAT
    pat_resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=admin_hdrs,
        json={"name": "Spaces MCP Client"},
    )
    assert pat_resp.status_code == 201
    mcp_hdrs = {"Authorization": f"Bearer {pat_resp.json()['raw_token']}"}

    async def rpc(tool_name: str, arguments: dict) -> dict:
        r = await client.post(
            "/mcp",
            headers=mcp_hdrs,
            json={
                "jsonrpc": "2.0",
                "id": 7,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            },
        )
        assert r.status_code == 200, r.text
        return r.json()["result"]

    # 1. list_spaces returns both active spaces with brand_guidelines_md
    ls_res = await rpc("list_spaces", {})
    assert ls_res["isError"] is False
    sc = ls_res["structuredContent"]
    assert sc["total"] == 2
    slugs = {s["slug"] for s in sc["spaces"]}
    assert slugs == {"devfest-nepal-2026", "build-with-ai-2027"}
    bwai_entry = next(s for s in sc["spaces"] if s["slug"] == "build-with-ai-2027")
    assert "BWAI MCP Brand Guidelines" in bwai_entry["brand_guidelines_md"]

    # 2. upsert_kb_document into build-with-ai-2027 + chapter
    up_bwai = await rpc(
        "upsert_kb_document",
        {
            "slug": "mcp-bwai-agenda",
            "title": "BWAI 2027 Agenda",
            "content_md": "# BWAI 2027\nExclusive Kathmandu University agenda token: KU_BWAI_2027.",
            "space": "build-with-ai-2027",
        },
    )
    assert up_bwai["isError"] is False
    assert up_bwai["structuredContent"]["document"]["event_space_id"] == bwai_id

    up_ch = await rpc(
        "upsert_kb_document",
        {
            "slug": "mcp-chapter-policy",
            "title": "Chapter Shared Policy",
            "content_md": "# Chapter Policy\nShared across every event token: CHAPTER_SHARED_99.",
            "space": "chapter",
        },
    )
    assert up_ch["isError"] is False
    assert up_ch["structuredContent"]["document"]["event_space_id"] is None

    # 3. search_knowledge_base with space="build-with-ai-2027" finds BWAI + Chapter, NEVER DevFest!
    s_bwai = await rpc(
        "search_knowledge_base",
        {"query": "KU_BWAI_2027", "space": "build-with-ai-2027"},
    )
    assert s_bwai["structuredContent"]["total"] == 1
    assert s_bwai["structuredContent"]["hits"][0]["slug"] == "mcp-bwai-agenda"

    s_bwai_no_devfest = await rpc(
        "search_knowledge_base",
        {"query": "Siman Giri", "space": "build-with-ai-2027"},
    )
    assert s_bwai_no_devfest["structuredContent"]["total"] == 0

    s_chapter_only = await rpc(
        "search_knowledge_base",
        {"query": "CHAPTER_SHARED_99", "space": "chapter"},
    )
    assert s_chapter_only["structuredContent"]["total"] == 1

    # 4. save_memory & list_memories + add_reference & list_references with space
    sm = await rpc(
        "save_memory",
        {
            "content": "MCP_BWAI_MEM_ONLY",
            "scope": "global",
            "category": "guardrail",
            "space": "build-with-ai-2027",
        },
    )
    assert sm["isError"] is False
    assert sm["structuredContent"]["memory"]["event_space_id"] == bwai_id

    lm_bwai = await rpc(
        "list_memories",
        {"scope": "global", "space": "build-with-ai-2027", "include_chapter": False},
    )
    assert lm_bwai["structuredContent"]["total"] == 1
    assert lm_bwai["structuredContent"]["memories"][0]["content"] == "MCP_BWAI_MEM_ONLY"

    ar = await rpc(
        "add_reference",
        {
            "title": "MCP BWAI Ref",
            "url": "https://gdg.community.dev/gdg-kathmandu/",
            "space": "build-with-ai-2027",
        },
    )
    assert ar["isError"] is False
    assert ar["structuredContent"]["reference"]["event_space_id"] == bwai_id

    lr = await rpc(
        "list_references",
        {"space": "build-with-ai-2027", "include_chapter": False},
    )
    assert lr["structuredContent"]["total"] == 1
    assert lr["structuredContent"]["references"][0]["title"] == "MCP BWAI Ref"


@pytest.mark.asyncio
async def test_firestore_sync_round_trip_for_event_spaces(tmp_path: Path) -> None:
    """Verify googly_event_spaces writes through to Firestore and hydrates BEFORE child tables on cold start."""
    fake_client = FakeFirestoreClient()

    orig_enabled = firestore_sync.enabled
    orig_client = firestore_sync._client
    orig_prefix = firestore_sync.collection_prefix
    orig_seed_factory = seed_module.AsyncSessionLocal

    firestore_sync.enabled = True
    firestore_sync.collection_prefix = "googly_"
    firestore_sync.set_client(fake_client)

    engine1 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'fs_spaces_1.db'}")
    engine2 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'fs_spaces_2.db'}")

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

        assert "googly_event_spaces" in fake_client.store
        assert len(fake_client.store["googly_event_spaces"]) == 1

        # Create a second space + scoped KB doc and verify write-through
        async with factory1() as sess1:
            admin = (await sess1.execute(select(User).where(User.is_admin.is_(True)))).scalar_one()
            now = utcnow()
            bwai = EventSpace(
                slug="build-with-ai-2027",
                name="Build with AI 2027",
                description="Spring 2027 AI workshop",
                event_dates="April 2027",
                venue="Kathmandu",
                brand_guidelines_md="# BWAI Brand",
                accent_color="#34A853",
                status="active",
                is_default=False,
                created_by_id=admin.id,
                created_at=now,
                updated_at=now,
            )
            sess1.add(bwai)
            await sess1.flush()
            bwai_id = bwai.id

            kb = KbDocument(
                slug="bwai-firestore-doc",
                title="BWAI Firestore Synced Doc",
                category="Event Operations",
                evidence_tag="published",
                status="published",
                content_md="# Synced",
                event_space_id=bwai_id,
                version=1,
                created_by_id=admin.id,
                updated_by_id=admin.id,
                created_at=now,
                updated_at=now,
            )
            sess1.add(kb)
            await sess1.commit()

        assert bwai_id in fake_client.store["googly_event_spaces"]

        # Cold-start hydrate into a brand-new empty SQLite DB2
        await init_db(engine2)
        hydrated = await firestore_sync.hydrate_sqlite(engine2)
        assert hydrated["googly_event_spaces"] == 2
        assert hydrated["googly_kb_documents"] >= 16

        factory2 = async_sessionmaker(
            bind=engine2,
            class_=FirestoreSyncedAsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        async with factory2() as sess2:
            restored_space = (
                await sess2.execute(select(EventSpace).where(EventSpace.id == bwai_id))
            ).scalar_one_or_none()
            assert restored_space is not None
            assert restored_space.slug == "build-with-ai-2027"
            assert restored_space.brand_guidelines_md == "# BWAI Brand"

            restored_kb = (
                await sess2.execute(select(KbDocument).where(KbDocument.slug == "bwai-firestore-doc"))
            ).scalar_one_or_none()
            assert restored_kb is not None
            assert restored_kb.event_space_id == bwai_id
    finally:
        seed_module.AsyncSessionLocal = orig_seed_factory
        firestore_sync.enabled = orig_enabled
        firestore_sync.collection_prefix = orig_prefix
        firestore_sync._client = orig_client
        await engine1.dispose()
        await engine2.dispose()
