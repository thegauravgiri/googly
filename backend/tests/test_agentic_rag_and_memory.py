from __future__ import annotations

import pytest
from sqlalchemy import select

import app.services.agent_orchestrator as orchestrator_mod
import app.services.embeddings as embeddings_mod
from app.config import settings
from app.models import Chat, EventSpace, Memory, User, utcnow
from app.security import GooglyError, hash_password_async
from app.services.agent_orchestrator import (
    _builtin_function_declarations,
    _execute_builtin_tool,
    assemble_context,
)
from app.services.embeddings import l2_normalize
from app.services.kb_service import create_kb_document
from app.services.memory_service import (
    delete_memory_record,
    is_conversational_message,
    search_memories,
    select_memories_for_context,
    update_memory_record,
    upsert_memory,
)


def _deterministic_memory_embedder():
    async def fake_embed_text(db, user, text_input: str, *, task_type: str, title=None):
        low = (text_input or "").lower()
        vec = [0.05] * 6
        if any(k in low for k in ("concise", "brief", "bullet", "formatting", "summary")):
            vec[0] = 1.0
        if any(k in low for k in ("budget", "sponsor", "funding", "inr", "npr")):
            vec[1] = 1.0
        if any(k in low for k in ("venue", "campus", "college", "location")):
            vec[2] = 1.0
        if any(k in low for k in ("dietary", "vegetarian", "vegan", "food")):
            vec[3] = 1.0
        if all(x == 0.05 for x in vec):
            vec[5] = 1.0
        return l2_normalize(vec), settings.embedding_model

    return fake_embed_text


def test_is_conversational_message() -> None:
    assert is_conversational_message("") is True
    assert is_conversational_message("hi") is True
    assert is_conversational_message("Hello!") is True
    assert is_conversational_message("thanks!!") is True
    assert is_conversational_message("ok") is True
    assert is_conversational_message("Hey Googly") is True
    assert is_conversational_message("Good morning") is True

    assert is_conversational_message("when is devfest?") is False
    assert is_conversational_message("draft speaker invite email") is False
    assert is_conversational_message("what is our venue?") is False


@pytest.mark.asyncio
async def test_on_demand_rag_skips_eager_kb_search(test_session_factory, monkeypatch) -> None:
    called = {"search": 0, "refresh": 0}

    async def spy_search(*args, **kwargs):
        called["search"] += 1
        return [], 0

    async def spy_refresh(*args, **kwargs):
        called["refresh"] += 1
        return 0

    monkeypatch.setattr(orchestrator_mod, "search_kb_documents", spy_search)
    monkeypatch.setattr(orchestrator_mod, "refresh_linked_docs", spy_refresh)

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        await create_kb_document(
            db,
            user=admin,
            title="Venue Logistics Guide",
            slug="venue-logistics-guide",
            content_md="Main auditorium doors open at 08:30 AM NPT.",
            status="published",
        )
        chat = Chat(
            title="New Chat",
            owner_id=admin.id,
            model=settings.default_gemini_model,
            event_space_id=None,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(chat)
        await db.commit()
        await db.refresh(chat)

        # 1. On-demand streaming path (eager_kb_retrieval=False): zero upfront KB search even on questions
        sys_prompt_hi, cits_hi = await assemble_context(
            db,
            user=admin,
            chat=chat,
            user_prompt="hi",
            active_skill_ids=[],
            use_kb_grounding=True,
            eager_kb_retrieval=False,
        )
        assert cits_hi == []
        assert called["search"] == 0
        assert called["refresh"] == 0
        assert "## Available Knowledge Base Index" in sys_prompt_hi
        assert "venue-logistics-guide" in sys_prompt_hi

        # 2. Direct eager caller skips KB search on greetings too
        _sys2, cits_eager_hi = await assemble_context(
            db,
            user=admin,
            chat=chat,
            user_prompt="Hello!",
            active_skill_ids=[],
            use_kb_grounding=True,
            eager_kb_retrieval=True,
        )
        assert cits_eager_hi == []
        assert called["search"] == 0
        assert called["refresh"] == 0


@pytest.mark.asyncio
async def test_dynamic_kb_tool_emits_citations(test_session_factory) -> None:
    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        await create_kb_document(
            db,
            user=admin,
            title="Speaker Check-in SOP",
            slug="speaker-checkin-sop",
            content_md="Speakers receive lanyards and green-room access at Gate B.",
            status="published",
        )
        chat = Chat(
            title="Ops Chat",
            owner_id=admin.id,
            model=settings.default_gemini_model,
            event_space_id=None,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(chat)
        await db.commit()
        await db.refresh(chat)

        side_effects: dict = {"sse_events": [], "artifacts": [], "artifact_ids": [], "citations": []}
        res = await _execute_builtin_tool(
            db,
            admin,
            chat,
            "search_knowledge_base",
            {"query": "Speaker Check-in Gate B"},
            turn_side_effects=side_effects,
        )
        assert res["total"] >= 1
        assert res["hits"][0]["url"].startswith("/kb/")
        assert any(
            c["slug"] == "speaker-checkin-sop" and c["kb_url"].startswith("/kb/")
            for c in side_effects["citations"]
        )
        assert any(ev[0] == "citations" for ev in side_effects["sse_events"])


@pytest.mark.asyncio
async def test_memory_upsert_dedup_secrets_and_rbac(test_session_factory, monkeypatch) -> None:
    monkeypatch.setattr(embeddings_mod, "embed_text", _deterministic_memory_embedder())

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        member = User(
            email="member@example.com",
            password_hash=await hash_password_async("password123"),
            full_name="Member Organizer",
            community_role="technical",
            is_admin=False,
            created_at=utcnow(),
        )
        db.add(member)
        await db.commit()
        await db.refresh(member)

        # Create initial personal preference
        m1, act1 = await upsert_memory(
            db,
            user=member,
            content="User prefers concise bullet point replies for announcements.",
            scope="user",
            category="preference",
        )
        assert act1 == "created"
        assert m1.embedding_json is not None

        # Exact normalized duplicate updates in place rather than creating duplicate
        m2, act2 = await upsert_memory(
            db,
            user=member,
            content="  user prefers concise bullet point replies for announcements  ",
            scope="user",
            category="preference",
            pinned=True,
        )
        assert act2 == "updated"
        assert m2.id == m1.id
        assert m2.pinned is True

        # Semantically similar memory also updates in place (cosine >= 0.86 via deterministic embedder)
        m3, act3 = await upsert_memory(
            db,
            user=member,
            content="Keep formatting brief with short summary bullets.",
            scope="user",
            category="preference",
        )
        assert act3 == "updated"
        assert m3.id == m1.id

        # Secrets are blocked
        with pytest.raises(GooglyError) as exc_sec:
            await upsert_memory(
                db,
                user=member,
                content="My key is AIzaSyABCDefGhIjKlMnOpQrStUvWxYz123456",
                scope="user",
            )
        assert exc_sec.value.code == "SECRET_NOT_ALLOWED"

        # Global scope requires admin
        with pytest.raises(GooglyError) as exc_rbac:
            await upsert_memory(
                db,
                user=member,
                content="Workspace rule: always verify speaker bios.",
                scope="global",
            )
        assert exc_rbac.value.code == "ADMIN_REQUIRED"


@pytest.mark.asyncio
async def test_memory_hybrid_recall_context_tiering_and_crud_tools(
    test_session_factory, monkeypatch
) -> None:
    monkeypatch.setattr(embeddings_mod, "embed_text", _deterministic_memory_embedder())

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        member = User(
            email="lead2@example.com",
            password_hash=await hash_password_async("password123"),
            full_name="Lead Two",
            community_role="logistics",
            is_admin=False,
            created_at=utcnow(),
        )
        archived_space = EventSpace(
            slug="archived-2024",
            name="Old Event 2024",
            status="archived",
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add_all([member, archived_space])
        await db.commit()
        await db.refresh(member)
        await db.refresh(archived_space)

        # Pinned memory vs unpinned topic memory + archived-space global memory
        pinned_mem, _ = await upsert_memory(
            db,
            user=member,
            content="Always respond in Nepal Time (NPT).",
            scope="user",
            category="preference",
            pinned=True,
        )
        dietary_mem, _ = await upsert_memory(
            db,
            user=member,
            content="Organizer team requires vegetarian and vegan catering options.",
            scope="user",
            category="logistics",
            pinned=False,
        )
        await upsert_memory(
            db,
            user=admin,
            content="Archived 2024 vegetarian buffet vendor was closed.",
            scope="global",
            category="logistics",
            event_space_id=archived_space.id,
        )

        chat = Chat(
            title="Test Memory Chat",
            owner_id=member.id,
            model=settings.default_gemini_model,
            event_space_id=None,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(chat)
        await db.commit()
        await db.refresh(chat)

        # Tier 1 + Tier 2: conversational message only returns pinned memories (zero unpinned)
        _gp, up_hi, rel_hi = await select_memories_for_context(
            db, user=member, chat=chat, user_prompt="hi"
        )
        assert any(m.id == pinned_mem.id for m in up_hi)
        assert rel_hi == []

        # Substantive query recalls unpinned semantically related memory (food -> dietary/vegetarian/vegan)
        # while excluding archived-space global memories!
        _gp2, _up2, rel_food = await select_memories_for_context(
            db, user=member, chat=chat, user_prompt="What food options do we need?"
        )
        rel_ids = {m.id for m in rel_food}
        assert dietary_mem.id in rel_ids
        assert all(m.event_space_id != archived_space.id for m in rel_food)

        # Tool executions: search_memories, update_memory, delete_memory + RBAC
        found = await _execute_builtin_tool(
            db, member, chat, "search_memories", {"query": "food catering"}
        )
        assert found["total"] >= 1
        assert any(m["id"] == dietary_mem.id for m in found["memories"])

        upd = await _execute_builtin_tool(
            db,
            member,
            chat,
            "update_memory",
            {"memory_id": dietary_mem.id, "content": "Team prefers purely vegan meals."},
        )
        assert upd["updated"] is True
        assert upd["content"] == "Team prefers purely vegan meals."

        # Another user cannot delete member's memory
        with pytest.raises(GooglyError):
            await delete_memory_record(db, user=admin, memory_id=dietary_mem.id)

        deleted = await _execute_builtin_tool(
            db, member, chat, "delete_memory", {"memory_id": dietary_mem.id}
        )
        assert deleted["deleted"] is True

        # Verify update_memory_record also blocks secrets
        with pytest.raises(GooglyError):
            await update_memory_record(
                db, user=member, memory_id=pinned_mem.id, content="sk-abcdefghijklmnopqrstuvwx"
            )


def test_builtin_declarations_toggle_and_workspace_sa(monkeypatch) -> None:
    monkeypatch.setenv("GOOGLE_WORKSPACE_SA", "googly-workspace@example.iam.gserviceaccount.com")
    # Default use_kb_grounding=True exposes KB tools
    decls_on = _builtin_function_declarations(google_connected=True, use_kb_grounding=True)
    names_on = {d.name for d in decls_on}
    assert "search_knowledge_base" in names_on
    assert "get_kb_document" in names_on
    assert "search_memories" in names_on
    assert "update_memory" in names_on
    assert "delete_memory" in names_on
    assert "list_google_docs" in names_on

    # use_kb_grounding=False omits KB search tools cleanly
    decls_off = _builtin_function_declarations(google_connected=False, use_kb_grounding=False)
    names_off = {d.name for d in decls_off}
    assert "search_knowledge_base" not in names_off
    assert "get_kb_document" not in names_off
    assert "list_google_docs" not in names_off


@pytest.mark.asyncio
async def test_google_doc_multitab_extraction(test_session_factory, monkeypatch) -> None:
    import httpx

    import app.services.google_docs as gdocs_mod
    from app.security import secret_vault

    real_async_client = httpx.AsyncClient

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if request.method == "GET" and url.startswith("https://www.googleapis.com/drive/v3/files/doc-tabs"):
            return httpx.Response(
                200,
                json={
                    "id": "doc-tabs",
                    "name": "DevFest Master Plan",
                    "webViewLink": "https://docs.google.com/document/d/doc-tabs/edit",
                },
            )
        if request.method == "GET" and url.startswith("https://docs.googleapis.com/v1/documents/doc-tabs"):
            return httpx.Response(
                200,
                json={
                    "documentId": "doc-tabs",
                    "title": "DevFest Master Plan",
                    "tabs": [
                        {
                            "tabProperties": {"tabId": "t.0", "title": "Overview"},
                            "documentTab": {
                                "body": {
                                    "content": [
                                        {
                                            "paragraph": {
                                                "paragraphStyle": {"namedStyleType": "HEADING_1"},
                                                "elements": [{"textRun": {"content": "Event Overview\n"}}],
                                            }
                                        },
                                        {
                                            "paragraph": {
                                                "elements": [{"textRun": {"content": "Main venue is Islington College.\n"}}],
                                            }
                                        },
                                    ]
                                }
                            },
                            "childTabs": [
                                {
                                    "tabProperties": {"tabId": "t.1", "title": "Stage Ops"},
                                    "documentTab": {
                                        "body": {
                                            "content": [
                                                {
                                                    "paragraph": {
                                                        "elements": [
                                                            {"textRun": {"content": "AV check starts at 07:30 NPT.\n"}}
                                                        ],
                                                    }
                                                }
                                            ]
                                        }
                                    },
                                }
                            ],
                        },
                        {
                            "tabProperties": {"tabId": "t.2", "title": "Contacts"},
                            "documentTab": {
                                "body": {
                                    "content": [
                                        {
                                            "table": {
                                                "tableRows": [
                                                    {
                                                        "tableCells": [
                                                            {
                                                                "content": [
                                                                    {
                                                                        "paragraph": {
                                                                            "elements": [
                                                                                {"textRun": {"content": "Role"}}
                                                                            ]
                                                                        }
                                                                    }
                                                                ]
                                                            },
                                                            {
                                                                "content": [
                                                                    {
                                                                        "paragraph": {
                                                                            "elements": [
                                                                                {"textRun": {"content": "Lead"}}
                                                                            ]
                                                                        }
                                                                    }
                                                                ]
                                                            },
                                                        ]
                                                    },
                                                    {
                                                        "tableCells": [
                                                            {
                                                                "content": [
                                                                    {
                                                                        "paragraph": {
                                                                            "elements": [
                                                                                {"textRun": {"content": "Emcee"}}
                                                                            ]
                                                                        }
                                                                    }
                                                                ]
                                                            },
                                                            {
                                                                "content": [
                                                                    {
                                                                        "paragraph": {
                                                                            "elements": [
                                                                                {"textRun": {"content": "Sita"}}
                                                                            ]
                                                                        }
                                                                    }
                                                                ]
                                                            },
                                                        ]
                                                    },
                                                ]
                                            }
                                        }
                                    ]
                                }
                            },
                        },
                    ],
                },
            )
        return httpx.Response(404, json={"error": f"Unexpected {request.method} {url}"})

    transport = httpx.MockTransport(_handler)
    monkeypatch.setattr(
        gdocs_mod.httpx,
        "AsyncClient",
        lambda *a, **kw: real_async_client(*a, **{**kw, "transport": transport}),
    )

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        admin.google_oauth_tokens_enc = secret_vault.encrypt_json(
            {
                "access_token": "tok-123",
                "refresh_token": "ref-123",
                "expiry": "2099-01-01T00:00:00+00:00",
                "scopes": gdocs_mod.BASE_GOOGLE_SCOPES,
            }
        )
        await db.commit()

        doc = await gdocs_mod.read_google_doc_markdown(db, admin, "doc-tabs")
        assert doc["tabs"] == ["Overview", "Stage Ops", "Contacts"]
        md = doc["content_md"]
        assert "## Overview" in md
        assert "Main venue is Islington College." in md
        assert "### Stage Ops" in md
        assert "AV check starts at 07:30 NPT." in md
        assert "## Contacts" in md
        assert "| Emcee | Sita |" in md


@pytest.mark.asyncio
async def test_google_sheet_multitab_extraction(test_session_factory, monkeypatch) -> None:
    import httpx

    import app.services.google_docs as gdocs_mod
    from app.security import secret_vault

    real_async_client = httpx.AsyncClient

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if request.method == "GET" and url.startswith("https://sheets.googleapis.com/v4/spreadsheets/sheet-multi?"):
            return httpx.Response(
                200,
                json={
                    "spreadsheetId": "sheet-multi",
                    "spreadsheetUrl": "https://docs.google.com/spreadsheets/d/sheet-multi/edit",
                    "properties": {"title": "DevFest Tracker"},
                    "sheets": [
                        {"properties": {"sheetId": 0, "title": "Speakers"}},
                        {"properties": {"sheetId": 1, "title": "Schedule"}},
                        {"properties": {"sheetId": 2, "title": "Budget"}},
                    ],
                },
            )
        if request.method == "GET" and "/spreadsheets/sheet-multi/values:batchGet" in url:
            return httpx.Response(
                200,
                json={
                    "valueRanges": [
                        {"range": "'Speakers'!A1:B2", "values": [["Name", "Topic"], ["Aarav", "Vertex AI"]]},
                        {"range": "'Schedule'!A1:B2", "values": [["Time", "Session"], ["09:00", "Keynote"]]},
                        {"range": "'Budget'!A1:B2", "values": [["Item", "NPR"], ["Catering", "45000"]]},
                    ]
                },
            )
        return httpx.Response(404, json={"error": f"Unexpected {request.method} {url}"})

    transport = httpx.MockTransport(_handler)
    monkeypatch.setattr(
        gdocs_mod.httpx,
        "AsyncClient",
        lambda *a, **kw: real_async_client(*a, **{**kw, "transport": transport}),
    )

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        admin.google_oauth_tokens_enc = secret_vault.encrypt_json(
            {
                "access_token": "tok-123",
                "refresh_token": "ref-123",
                "expiry": "2099-01-01T00:00:00+00:00",
                "scopes": gdocs_mod.BASE_GOOGLE_SCOPES,
            }
        )
        await db.commit()

        sheet = await gdocs_mod.read_google_sheet(db, admin, "sheet-multi")
        assert sheet["tabs_included"] == ["Speakers", "Schedule", "Budget"]
        kb_md = gdocs_mod._format_sheet_kb_markdown(sheet)
        assert "_Tabs: Speakers, Schedule, Budget_" in kb_md
        assert "## Speakers" in kb_md
        assert "| Aarav | Vertex AI |" in kb_md
        assert "## Schedule" in kb_md
        assert "| 09:00 | Keynote |" in kb_md
        assert "## Budget" in kb_md
        assert "| Catering | 45000 |" in kb_md


@pytest.mark.asyncio
async def test_no_inline_embedding_burst_and_client_timeouts(
    test_session_factory, monkeypatch
) -> None:
    from app.services.ai_provider import ResolvedAiCredentials, create_genai_client

    # 1. Single-char typos are treated as conversational
    assert is_conversational_message("i") is True
    assert is_conversational_message("k") is True

    # 2. Client timeout and retry bounds are configured properly
    default_client = create_genai_client(
        ResolvedAiCredentials(source="byok", api_key="AIzaSyDummyTestKey1234567890")
    )
    fast_client = create_genai_client(
        ResolvedAiCredentials(source="byok", api_key="AIzaSyDummyTestKey1234567890"),
        timeout_ms=10_000,
        retry_attempts=1,
    )
    try:
        assert default_client._api_client._http_options.timeout == 60_000
        assert default_client._api_client._http_options.retry_options.attempts == 2
        assert fast_client._api_client._http_options.timeout == 10_000
        assert fast_client._api_client._http_options.retry_options.attempts == 1
    finally:
        default_client.close()
        fast_client.close()

    # 3. select_memories_for_context makes 0 embed_text calls when unpinned memories have no embeddings yet
    embed_calls = {"count": 0}

    async def spy_embed(*args, **kwargs):
        embed_calls["count"] += 1
        return None

    monkeypatch.setattr(embeddings_mod, "embed_text", spy_embed)

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()
        now = utcnow()
        db.add(
            Memory(
                scope="user",
                owner_id=admin.id,
                category="preference",
                content="Organizer likes afternoon sponsor meetings.",
                pinned=False,
                created_at=now,
                updated_at=now,
            )
        )
        chat = Chat(
            title="Timeout Check",
            owner_id=admin.id,
            model=settings.default_gemini_model,
            event_space_id=None,
            created_at=now,
            updated_at=now,
        )
        db.add(chat)
        await db.commit()
        await db.refresh(chat)

        _gp, _up, rel = await select_memories_for_context(
            db,
            user=admin,
            chat=chat,
            user_prompt="When should we schedule sponsor meetings?",
        )
        assert embed_calls["count"] == 0
        assert any("sponsor meetings" in m.content for m in rel)
