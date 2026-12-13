from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import app.seed as seed_module
import app.services.embeddings as embeddings_mod
from app.config import settings
from app.database import FirestoreSyncedAsyncSession, build_engine, get_db, init_db
from app.main import app
from app.models import Chat, KbDocument, McpToken, User, utcnow
from app.services.agent_orchestrator import assemble_context
from app.services.app_mcp import execute_mcp_tool
from app.services.embeddings import (
    clear_query_embedding_cache,
    compute_doc_embedding_hash,
    cosine_similarity,
    ensure_document_embedding,
    l2_normalize,
    prepare_doc_embedding_text,
)
from app.services.firestore_sync import firestore_sync
from app.services.kb_service import create_kb_document, rank_kb_documents, search_kb_documents
from tests.test_firestore_sync import FakeFirestoreClient


def _unit(v: list[float]) -> list[float]:
    return l2_normalize(v)


def _make_deterministic_embedder(
    calls: list[dict[str, Any]] | None = None,
):
    """Deterministic semantic embedder mapping domain concepts onto orthogonal 8-dim unit vectors."""

    async def fake_embed_text(
        db: AsyncSession,
        user: User | None,
        text_input: str,
        *,
        task_type: str,
        title: str | None = None,
    ) -> tuple[list[float], str] | None:
        if calls is not None:
            calls.append(
                {
                    "text": text_input,
                    "task_type": task_type,
                    "title": title,
                    "user_id": user.id if user is not None else None,
                }
            )
        low = (text_input or "").lower()
        # Axis 0: Food / catering / pizza / refreshments
        # Axis 1: Wi-Fi / internet / router / connectivity
        # Axis 2: Speakers / keynote / talks
        # Axis 3: Venue / directions / parking
        # Axis 4: Budget / sponsors / finance
        # Axis 5-7: Noise / orthogonal filler
        vec = [0.05] * 8
        if any(k in low for k in ("catering", "food", "pizza", "refreshment", "lunch", "snacks")):
            vec[0] = 1.0
        if any(k in low for k in ("wifi", "wi-fi", "internet", "router", "network", "hotspot")):
            vec[1] = 1.0
        if any(k in low for k in ("speaker", "siman", "keynote", "talk", "session")):
            vec[2] = 1.0
        if any(k in low for k in ("venue", "islington", "brit cafe", "directions", "parking")):
            vec[3] = 1.0
        if any(k in low for k in ("sponsor", "tier", "outreach")):
            vec[4] = 1.0
        if all(x == 0.05 for x in vec):
            vec[7] = 1.0
        return _unit(vec), settings.embedding_model

    return fake_embed_text


async def _login_admin(client: AsyncClient) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.googly_admin_email,
            "password": settings.googly_admin_password,
        },
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_embedding_math_truncation_and_model_helpers() -> None:
    """Verify L2 normalization, cosine similarity, compact 6-decimal storage, and model truncation."""
    normed = l2_normalize([3.0, 4.0, 0.0])
    assert pytest.approx(normed[0], abs=1e-6) == 0.6
    assert pytest.approx(normed[1], abs=1e-6) == 0.8
    assert pytest.approx(cosine_similarity(normed, [0.6, 0.8, 0.0]), abs=1e-6) == 1.0
    assert pytest.approx(cosine_similarity([1.0, 0.0], [0.0, 1.0]), abs=1e-6) == 0.0
    assert cosine_similarity([], [1.0]) == 0.0

    long_body = "A" * 30000
    txt_v1 = prepare_doc_embedding_text(
        "Long Guide", "Ops", ["tag1"], long_body, model="gemini-embedding-001"
    )
    txt_v2 = prepare_doc_embedding_text(
        "Long Guide", "Ops", ["tag1"], long_body, model="gemini-embedding-2"
    )
    assert len(txt_v1) <= 6400
    assert len(txt_v2) <= 24000
    assert len(txt_v2) > 6400
    assert txt_v1.startswith("Title: Long Guide\nCategory: Ops\nTags: tag1")

    doc = KbDocument(
        slug="test-rounding",
        title="Test",
        category="Ops",
        evidence_tag="published",
        status="published",
        content_md="Hello",
        version=1,
    )
    doc.set_embedding([0.123456789, -0.987654321], "gemini-embedding-001", "abc123")
    assert doc.embedding_model == "gemini-embedding-001"
    assert doc.embedding_content_hash == "abc123"
    assert doc.embedding_vector == [0.123457, -0.987654]


@pytest.mark.asyncio
async def test_embed_text_calls_genai_normalizes_caches_and_handles_errors(
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify embed_text calls client.models.embed_content, L2-normalizes, caches queries, and degrades cleanly."""
    clear_query_embedding_cache()
    recorded: list[dict[str, Any]] = []
    should_fail = False

    class _FakeEmbedding:
        def __init__(self, values: list[float]) -> None:
            self.values = values

    class _FakeResp:
        def __init__(self, values: list[float]) -> None:
            self.embeddings = [_FakeEmbedding(values)]

    class _FakeModels:
        def embed_content(self, *, model: str, contents: str, config: Any) -> Any:
            recorded.append({"model": model, "contents": contents, "config": config})
            if should_fail:
                raise RuntimeError("Transient 503 error")
            return _FakeResp([3.0, 4.0, 0.0])

    class _FakeClient:
        models = _FakeModels()

    monkeypatch.setattr(settings, "fallback_gemini_api_key", "AIza-fake-test-key")
    monkeypatch.setattr(embeddings_mod, "create_genai_client", lambda _resolved: _FakeClient())

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()

        # 1. Query embedding: L2-normalized and cached on case/whitespace-insensitive repeat
        res1 = await embeddings_mod.embed_text(db, admin, "  Venue Parking  ", task_type="RETRIEVAL_QUERY")
        assert res1 is not None
        vec1, model1 = res1
        assert model1 == settings.embedding_model
        assert pytest.approx(vec1[0], abs=1e-6) == 0.6
        assert pytest.approx(vec1[1], abs=1e-6) == 0.8
        assert len(recorded) == 1
        assert recorded[0]["config"].task_type == "RETRIEVAL_QUERY"
        assert recorded[0]["config"].output_dimensionality == settings.embedding_dimensions
        assert recorded[0]["config"].title is None

        # Second identical query hits TTL/LRU cache -> zero extra API calls
        res2 = await embeddings_mod.embed_text(db, admin, "venue parking", task_type="RETRIEVAL_QUERY")
        assert res2 is not None
        assert res2[0] == vec1
        assert len(recorded) == 1

        # 2. Document embedding passes title through config
        res_doc = await embeddings_mod.embed_text(
            db,
            admin,
            "Title: Parking\n\nContent:\nNorth gate.",
            task_type="RETRIEVAL_DOCUMENT",
            title="Parking",
        )
        assert res_doc is not None
        assert len(recorded) == 2
        assert recorded[1]["config"].task_type == "RETRIEVAL_DOCUMENT"
        assert recorded[1]["config"].title == "Parking"

        # 3. Transient API failure degrades cleanly to None without raising
        should_fail = True
        res_err = await embeddings_mod.embed_text(db, admin, "uncached failing query", task_type="RETRIEVAL_QUERY")
        assert res_err is None


@pytest.mark.asyncio
async def test_hybrid_zero_keyword_overlap_semantic_query_ranks_first(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Zero-keyword-overlap query ('catering food budget') ranks 'pizza and refreshments logistics' #1."""
    clear_query_embedding_cache()
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(embeddings_mod, "embed_text", _make_deterministic_embedder(calls))

    admin_headers = await _login_admin(client)

    # Create a doc with ZERO keyword overlap with "catering food budget"
    create_food = await client.post(
        "/api/v1/kb",
        headers=admin_headers,
        json={
            "title": "Refreshments Logistics Runsheet",
            "slug": "refreshments-logistics-runsheet",
            "category": "Event Operations",
            "evidence_tag": "organizer_provided",
            "status": "published",
            "content_md": (
                "Order pizza and refreshments logistics for volunteers and attendees "
                "before the afternoon break at the main hall."
            ),
            "tags": ["hospitality", "ops"],
        },
    )
    assert create_food.status_code == 201, create_food.text
    food_doc = create_food.json()
    assert food_doc["has_embedding"] is True
    assert food_doc["embedding_model"] == settings.embedding_model

    # Create an unrelated published doc
    create_parking = await client.post(
        "/api/v1/kb",
        headers=admin_headers,
        json={
            "title": "Campus Parking Directions",
            "slug": "campus-parking-directions",
            "category": "Event Operations",
            "evidence_tag": "published",
            "status": "published",
            "content_md": "Two-wheeler parking is available near the north gate.",
            "tags": ["venue"],
        },
    )
    assert create_parking.status_code == 201

    # Query with zero literal word overlap against Refreshments Logistics Runsheet
    search_resp = await client.get(
        "/api/v1/kb",
        params={"q": "catering food budget"},
        headers=admin_headers,
    )
    assert search_resp.status_code == 200
    payload = search_resp.json()
    assert payload["search_mode"] == "hybrid"
    assert payload["total"] >= 1
    assert payload["items"][0]["slug"] == "refreshments-logistics-runsheet"
    # Unrelated low-similarity doc must not be dragged in by semantic search
    assert all(item["slug"] != "campus-parking-directions" for item in payload["items"])


def test_exact_keyword_and_evidence_priority_preserved_in_hybrid_mode() -> None:
    """Exact keyword queries rank exact matches #1 and strictly respect published > draft priority."""
    now = utcnow()
    query_vec = _unit([0.0, 1.0, 0.0, 0.0])

    doc_draft_exact = KbDocument(
        id="doc-draft",
        slug="wifi-backup-plan-draft",
        title="Wi-Fi Backup Plan",
        category="Event Operations",
        evidence_tag="draft",
        status="published",
        content_md="Wi-Fi backup plan using 4G LTE routers in LT-04.",
        version=1,
        created_at=now,
        updated_at=now,
    )
    doc_draft_exact.tags = ["wifi"]
    doc_draft_exact.set_embedding(query_vec, "gemini-embedding-001", "h1")

    doc_published_exact = KbDocument(
        id="doc-pub",
        slug="wifi-backup-plan",
        title="Wi-Fi Backup Plan",
        category="Event Operations",
        evidence_tag="published",
        status="published",
        content_md="Wi-Fi backup plan using 4G LTE routers in LT-04.",
        version=1,
        created_at=now,
        updated_at=now,
    )
    doc_published_exact.tags = ["wifi"]
    doc_published_exact.set_embedding(query_vec, "gemini-embedding-001", "h2")

    doc_semantic_only = KbDocument(
        id="doc-sem",
        slug="network-redundancy",
        title="Network Redundancy Notes",
        category="Event Operations",
        evidence_tag="published",
        status="published",
        content_md="Keep portable cellular hotspots charged for streaming tables.",
        version=1,
        created_at=now,
        updated_at=now,
    )
    doc_semantic_only.tags = ["ops"]
    doc_semantic_only.set_embedding(_unit([0.0, 0.85, 0.52, 0.0]), "gemini-embedding-001", "h3")

    hits = rank_kb_documents(
        [doc_draft_exact, doc_semantic_only, doc_published_exact],
        "Wi-Fi Backup Plan",
        query_embedding=query_vec,
        embedding_model="gemini-embedding-001",
    )
    assert len(hits) == 3
    assert all(h.search_mode == "hybrid" for h in hits)
    assert hits[0].document.id == "doc-pub"
    assert hits[1].document.id == "doc-draft"
    assert hits[2].document.id == "doc-sem"
    # Pure semantic hit receives a clean leading summary excerpt
    assert hits[2].excerpt.startswith("Keep portable cellular hotspots")


@pytest.mark.asyncio
async def test_content_hash_prevents_redundant_reembedding(
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Content-hash check skips re-embedding unchanged docs and re-embeds only after edits."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(embeddings_mod, "embed_text", _make_deterministic_embedder(calls))

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()

        doc = await create_kb_document(
            db,
            user=admin,
            title="Volunteer Briefing Checklist",
            content_md="Arrive by 7:30 AM NPT for badge sorting and registration desk setup.",
            category="Event Operations",
            evidence_tag="organizer_provided",
            tags=["volunteers"],
        )
        assert len(calls) == 1
        first_hash = doc.embedding_content_hash
        assert first_hash == compute_doc_embedding_hash(
            doc.title, doc.category, doc.tags, doc.content_md
        )

        # Calling ensure_document_embedding again on unchanged doc -> zero API calls!
        did_embed_again = await ensure_document_embedding(db, doc, user=admin, commit=True)
        assert did_embed_again is False
        assert len(calls) == 1

        # Changing content invalidates hash -> triggers fresh embedding
        doc.content_md = "Arrive by 7:15 AM NPT for badge sorting, Wi-Fi check, and registration."
        did_embed_changed = await ensure_document_embedding(db, doc, user=admin, commit=True)
        assert did_embed_changed is True
        assert len(calls) == 2
        assert doc.embedding_content_hash != first_hash


@pytest.mark.asyncio
async def test_graceful_fallback_to_bm25_without_api_key(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When no Gemini API key is configured, KB create/search smoothly falls back to pure BM25."""
    clear_query_embedding_cache()
    monkeypatch.setattr(settings, "fallback_gemini_api_key", None)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    admin_headers = await _login_admin(client)

    # Creating a KB doc must succeed cleanly even without any API key
    create_resp = await client.post(
        "/api/v1/kb",
        headers=admin_headers,
        json={
            "title": "Stage AV Soundcheck Protocol",
            "slug": "stage-av-soundcheck-protocol",
            "category": "Event Operations",
            "evidence_tag": "published",
            "status": "published",
            "content_md": "Test lapel microphones and HDMI clickers 45 minutes before keynote.",
            "tags": ["av", "stage"],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    assert created["has_embedding"] is False
    assert created["embedding_model"] is None

    # Searching still returns exact BM25 results with search_mode='lexical'
    search_resp = await client.get(
        "/api/v1/kb",
        params={"q": "lapel microphones"},
        headers=admin_headers,
    )
    assert search_resp.status_code == 200
    data = search_resp.json()
    assert data["search_mode"] == "lexical"
    assert data["total"] >= 1
    assert data["items"][0]["slug"] == "stage-av-soundcheck-protocol"


@pytest.mark.asyncio
async def test_chat_rag_and_mcp_use_hybrid_search(
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Both Chat RAG (assemble_context) and Googly MCP (search_knowledge_base) use hybrid search."""
    clear_query_embedding_cache()
    monkeypatch.setattr(embeddings_mod, "embed_text", _make_deterministic_embedder())

    async with test_session_factory() as db:
        admin = (
            await db.execute(select(User).where(User.email == settings.googly_admin_email))
        ).scalar_one()

        await create_kb_document(
            db,
            user=admin,
            title="Volunteer Snacks & Pizza Plan",
            slug="volunteer-snacks-pizza-plan",
            content_md="Coordinate pizza boxes and refreshments delivery at 12:30 PM NPT.",
            category="Event Operations",
            evidence_tag="published",
            status="published",
            tags=["hospitality"],
        )

        chat = Chat(
            title="Catering Inquiry",
            owner_id=admin.id,
            model=settings.default_gemini_model,
            event_space_id=None,
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(chat)
        await db.commit()
        await db.refresh(chat)

        # 1. Chat RAG grounding with zero-keyword-overlap query
        _sys_prompt, citations = await assemble_context(
            db,
            user=admin,
            chat=chat,
            user_prompt="What is our catering food budget plan?",
            active_skill_ids=[],
            use_kb_grounding=True,
        )
        assert citations
        assert citations[0]["slug"] == "volunteer-snacks-pizza-plan"

        # 2. Googly MCP search_knowledge_base with zero-keyword-overlap query
        pat = McpToken(
            user_id=admin.id,
            name="Test PAT",
            token_hash="fakehash",
            token_prefix="googly_pat_test",
            scopes_json='["kb:read"]',
            created_at=utcnow(),
        )
        mcp_result = await execute_mcp_tool(
            db,
            pat=pat,
            user=admin,
            name="search_knowledge_base",
            arguments={"query": "catering food budget", "limit": 5},
        )
        assert mcp_result["total"] >= 1
        assert mcp_result["hits"][0]["slug"] == "volunteer-snacks-pizza-plan"


@pytest.mark.asyncio
async def test_sqlite_idempotent_migration_adds_embedding_columns_without_data_loss(
    tmp_path: Path,
) -> None:
    """Existing SQLite DBs without embedding columns upgrade safely with zero data loss."""
    db_file = tmp_path / "legacy_googly.db"
    eng = build_engine(f"sqlite+aiosqlite:///{db_file}")
    try:
        # Simulate a legacy kb_documents table missing the 3 embedding columns
        async with eng.begin() as conn:
            await conn.execute(
                text(
                    """
                    CREATE TABLE kb_documents (
                        id VARCHAR(36) PRIMARY KEY,
                        slug VARCHAR(160) UNIQUE NOT NULL,
                        title VARCHAR(255) NOT NULL,
                        category VARCHAR(80) NOT NULL,
                        evidence_tag VARCHAR(32) NOT NULL,
                        status VARCHAR(32) NOT NULL,
                        content_md TEXT NOT NULL,
                        tags_json TEXT NOT NULL,
                        source_path VARCHAR(512),
                        google_doc_id VARCHAR(128),
                        version INTEGER NOT NULL,
                        created_by_id VARCHAR(36),
                        updated_by_id VARCHAR(36),
                        created_at DATETIME NOT NULL,
                        updated_at DATETIME NOT NULL
                    )
                    """
                )
            )
            await conn.execute(
                text(
                    """
                    INSERT INTO kb_documents
                    (id, slug, title, category, evidence_tag, status, content_md, tags_json, version, created_at, updated_at)
                    VALUES
                    ('legacy-1', 'legacy-doc', 'Legacy Doc', 'Ops', 'published', 'published', 'Preserved body', '[]', 1, '2026-12-01 00:00:00', '2026-12-01 00:00:00')
                    """
                )
            )

        # Running init_db twice must be idempotent and preserve existing rows
        await init_db(eng)
        await init_db(eng)

        async with eng.connect() as conn:
            cols = await conn.run_sync(
                lambda sc: {c["name"] for c in inspect(sc).get_columns("kb_documents")}
            )
            assert {"embedding_json", "embedding_model", "embedding_content_hash"} <= cols
            row = (
                await conn.execute(
                    text("SELECT slug, content_md, embedding_json FROM kb_documents WHERE id = 'legacy-1'")
                )
            ).one()
            assert row[0] == "legacy-doc"
            assert row[1] == "Preserved body"
            assert row[2] is None
    finally:
        await eng.dispose()


@pytest.mark.asyncio
async def test_reindex_embeddings_endpoint_and_firestore_round_trip(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """POST /api/v1/kb/reindex-embeddings indexes docs and persists embeddings through Firestore sync."""
    clear_query_embedding_cache()
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(embeddings_mod, "embed_text", _make_deterministic_embedder(calls))

    fake_client = FakeFirestoreClient()

    orig_enabled = firestore_sync.enabled
    orig_client = firestore_sync._client
    orig_prefix = firestore_sync.collection_prefix
    orig_seed_factory = seed_module.AsyncSessionLocal

    firestore_sync.enabled = True
    firestore_sync.collection_prefix = "googly_"
    firestore_sync.set_client(fake_client)

    engine1 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'primary_emb.db'}")
    engine2 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'hydrated_emb.db'}")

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

        async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory1() as session:
                yield session

        app.dependency_overrides[get_db] = _override_get_db
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            admin_headers = await _login_admin(ac)

            # Register non-admin member -> verify reindex endpoint requires admin (403)
            reg_resp = await ac.post(
                "/api/v1/auth/register",
                json={
                    "email": "member.reindex@gdgkathmandu.org",
                    "password": "member-password-2026",
                    "full_name": "Regular Member",
                },
            )
            assert reg_resp.status_code == 201
            member_headers = {"Authorization": f"Bearer {reg_resp.json()['access_token']}"}
            forbidden = await ac.post("/api/v1/kb/reindex-embeddings", headers=member_headers)
            assert forbidden.status_code == 403

            # Admin triggers reindex -> indexes all 15 seeded KB docs
            reindex_resp = await ac.post(
                "/api/v1/kb/reindex-embeddings",
                headers=admin_headers,
            )
            assert reindex_resp.status_code == 200, reindex_resp.text
            summary = reindex_resp.json()
            assert summary["model"] == settings.embedding_model
            assert summary["dimensions"] == settings.embedding_dimensions
            assert summary["indexed"] == 15
            assert summary["skipped"] == 0
            assert summary["failed"] == 0
            assert summary["total_checked"] == 15

            # Re-running without force skips all 15 unchanged docs (zero extra API calls)
            calls_before = len(calls)
            reindex_again = await ac.post(
                "/api/v1/kb/reindex-embeddings",
                headers=admin_headers,
            )
            assert reindex_again.status_code == 200
            summary2 = reindex_again.json()
            assert summary2["indexed"] == 0
            assert summary2["skipped"] == 15
            assert len(calls) == calls_before

            # Verify Firestore store persisted embedding columns for all KB docs
            fs_kb_docs = fake_client.store["googly_kb_documents"]
            assert len(fs_kb_docs) == 15
            for fs_doc in fs_kb_docs.values():
                assert fs_doc["embedding_json"] is not None
                assert fs_doc["embedding_model"] == settings.embedding_model
                assert fs_doc["embedding_content_hash"] is not None

        # Cold-start hydrate into a brand-new empty SQLite DB2 and verify embeddings survived intact
        await init_db(engine2)
        await firestore_sync.hydrate_sqlite(engine2)

        factory2 = async_sessionmaker(
            bind=engine2,
            class_=FirestoreSyncedAsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        async with factory2() as sess2:
            hydrated_docs = list((await sess2.execute(select(KbDocument))).scalars().all())
            assert len(hydrated_docs) == 15
            for hdoc in hydrated_docs:
                assert hdoc.embedding_model == settings.embedding_model
                assert hdoc.embedding_content_hash is not None
                assert hdoc.embedding_vector is not None
                assert len(hdoc.embedding_vector) == 8

            # Verify hybrid search works immediately on the hydrated DB without re-embedding docs
            calls_hydrated_before = len(calls)
            hits, _ = await search_kb_documents(
                sess2,
                q="Siman Giri keynote",
                use_semantic=True,
            )
            assert hits
            assert all(h.search_mode == "hybrid" for h in hits)
            # Only 1 query embedding call (zero document re-embedding calls!)
            assert len(calls) == calls_hydrated_before + 1
    finally:
        app.dependency_overrides.clear()
        seed_module.AsyncSessionLocal = orig_seed_factory
        firestore_sync.enabled = orig_enabled
        firestore_sync.collection_prefix = orig_prefix
        firestore_sync._client = orig_client
        await engine1.dispose()
        await engine2.dispose()
