from __future__ import annotations

import copy
from collections.abc import AsyncGenerator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

import app.seed as seed_module
from app.config import settings
from app.database import FirestoreSyncedAsyncSession, build_engine, get_db, init_db
from app.main import app
from app.models import (
    KbDocument,
    KbRevision,
    Reference,
    SocialDesign,
    User,
    WorkspaceSettings,
    utcnow,
)
from app.services.firestore_sync import (
    MAX_BATCH_OPS,
    MAX_FIELD_BYTES,
    SYNCED_MODELS,
    FirestoreSyncManager,
    doc_to_model_kwargs,
    firestore_sync,
    model_to_doc,
)


# ---------------------------------------------------------------------------
# In-memory Fake Async Firestore Client matching google.cloud.firestore.AsyncClient
# ---------------------------------------------------------------------------


class FakeDocumentSnapshot:
    def __init__(self, doc_id: str, data: dict[str, Any]) -> None:
        self.id = doc_id
        self._data = copy.deepcopy(data)

    def to_dict(self) -> dict[str, Any]:
        return copy.deepcopy(self._data)


class FakeDocumentRef:
    def __init__(self, collection_name: str, doc_id: str) -> None:
        self.collection_name = collection_name
        self.id = doc_id


class FakeCollectionRef:
    def __init__(self, store: dict[str, dict[str, dict[str, Any]]], name: str) -> None:
        self._store = store
        self.name = name

    def document(self, doc_id: str) -> FakeDocumentRef:
        return FakeDocumentRef(self.name, str(doc_id))

    async def stream(self):
        docs = self._store.get(self.name, {})
        for doc_id, data in list(docs.items()):
            yield FakeDocumentSnapshot(doc_id, data)


class FakeWriteBatch:
    def __init__(self, client: FakeFirestoreClient) -> None:
        self._client = client
        self._ops: list[tuple[str, FakeDocumentRef, dict[str, Any] | None]] = []

    def set(self, doc_ref: FakeDocumentRef, data: dict[str, Any]) -> None:
        self._ops.append(("set", doc_ref, copy.deepcopy(data)))

    def delete(self, doc_ref: FakeDocumentRef) -> None:
        self._ops.append(("delete", doc_ref, None))

    async def commit(self) -> None:
        assert len(self._ops) <= MAX_BATCH_OPS, f"Batch exceeded {MAX_BATCH_OPS} ops"
        self._client.batch_commit_sizes.append(len(self._ops))
        for op, doc_ref, data in self._ops:
            coll = self._client.store.setdefault(doc_ref.collection_name, {})
            if op == "set":
                coll[doc_ref.id] = copy.deepcopy(data or {})
            elif op == "delete":
                coll.pop(doc_ref.id, None)
        self._ops.clear()


class FakeFirestoreClient:
    def __init__(self) -> None:
        self.store: dict[str, dict[str, dict[str, Any]]] = {}
        self.batch_commit_sizes: list[int] = []
        self.closed = False

    def collection(self, name: str) -> FakeCollectionRef:
        return FakeCollectionRef(self.store, name)

    def batch(self) -> FakeWriteBatch:
        return FakeWriteBatch(self)

    async def close(self) -> None:
        self.closed = True


# ---------------------------------------------------------------------------
# Unit Tests: Serialization, Oversized Field Guard, Batch Chunking, Rollback
# ---------------------------------------------------------------------------


def test_synced_models_covers_all_17_tables_in_topological_order() -> None:
    assert len(SYNCED_MODELS) == 17
    names = [m.__tablename__ for m in SYNCED_MODELS]
    assert names == [
        "users",
        "workspace_settings",
        "event_spaces",
        "invites",
        "kb_documents",
        "skills",
        "references",
        "chats",
        "chat_assets",
        "mcp_servers",
        "mcp_tokens",
        "social_designs",
        "kb_revisions",
        "chat_collaborators",
        "messages",
        "chat_artifacts",
        "memories",
    ]


def test_model_serialization_round_trip_and_oversized_field_guard() -> None:
    now = datetime(2026, 12, 10, 12, 30, 45, tzinfo=timezone.utc)
    huge_preview = "data:image/png;base64," + ("A" * (MAX_FIELD_BYTES + 50_000))
    design = SocialDesign(
        id="design-1",
        title="DevFest Speaker Card",
        template_id="speaker_spotlight",
        aspect_ratio="4:5",
        theme_id="dark_blocky_devfest",
        config_json='{"headline":"Siman Giri"}',
        generated_copy_json="{}",
        preview_data_url=huge_preview,
        created_by_id=None,
        created_at=now,
        updated_at=now,
    )

    doc = model_to_doc(design)
    # Oversized preview_data_url is omitted (set to None) so doc stays under 1 MiB
    assert doc["preview_data_url"] is None
    # Nullable keys are explicitly preserved
    assert "created_by_id" in doc and doc["created_by_id"] is None
    # Datetimes serialized as ISO-8601 UTC strings
    assert doc["created_at"] == "2026-12-10T12:30:45Z"

    # Forward compatibility: unknown keys ignored on deserialization
    doc["future_unrecognized_field"] = "should_be_ignored"
    kwargs = doc_to_model_kwargs(SocialDesign, doc)
    assert "future_unrecognized_field" not in kwargs
    assert kwargs["id"] == "design-1"
    assert kwargs["created_at"] == now
    assert kwargs["preview_data_url"] is None

    # Non-preview huge text fields are safely truncated to MAX_FIELD_BYTES
    huge_md = "X" * (MAX_FIELD_BYTES + 10_000)
    kb_doc = KbDocument(
        id="kb-big",
        slug="kb-big",
        title="Big Doc",
        category="Event Operations",
        evidence_tag="draft",
        status="published",
        content_md=huge_md,
        tags_json="[]",
        version=1,
        created_at=now,
        updated_at=now,
    )
    kb_serialized = model_to_doc(kb_doc)
    assert len(kb_serialized["content_md"].encode("utf-8")) <= MAX_FIELD_BYTES


@pytest.mark.asyncio
async def test_persist_changes_chunks_batches_at_450_ops() -> None:
    fake_client = FakeFirestoreClient()
    mgr = FirestoreSyncManager(enabled=True, collection_prefix="googly_", client=fake_client)

    upserts = {
        ("googly_references", f"ref-{i}"): {"id": f"ref-{i}", "title": f"Ref {i}"}
        for i in range(500)
    }
    written = await mgr.persist_changes(upserts, set())
    assert written == 500
    assert fake_client.batch_commit_sizes == [450, 50]
    assert len(fake_client.store["googly_references"]) == 500


# ---------------------------------------------------------------------------
# Full End-to-End Write-Through + Cold-Start Hydration Round-Trip Test
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_firestore_write_through_and_cold_start_hydration_round_trip(tmp_path: Path) -> None:
    """Register user, create & update KB doc, delete a reference -> hydrate brand-new empty SQLite."""
    fake_client = FakeFirestoreClient()

    orig_enabled = firestore_sync.enabled
    orig_client = firestore_sync._client
    orig_prefix = firestore_sync.collection_prefix
    orig_seed_factory = seed_module.AsyncSessionLocal

    firestore_sync.enabled = True
    firestore_sync.collection_prefix = "googly_"
    firestore_sync.set_client(fake_client)

    engine1 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'primary.db'}")
    engine2 = build_engine(f"sqlite+aiosqlite:///{tmp_path / 'cold_start.db'}")

    try:
        # 1. Boot DB1: init_db + run_seed() -> automatically writes through to fake Firestore
        await init_db(engine1)
        factory1 = async_sessionmaker(
            bind=engine1,
            class_=FirestoreSyncedAsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
        seed_module.AsyncSessionLocal = factory1
        await seed_module.run_seed()

        assert "googly_users" in fake_client.store
        assert "googly_kb_documents" in fake_client.store
        assert "googly_workspace_settings" in fake_client.store
        assert len(fake_client.store["googly_kb_documents"]) >= 15

        # Also verify rollback discards staged changes without writing to Firestore
        async with factory1() as rollback_sess:
            ghost_ref = Reference(
                title="Rolled Back Reference",
                url="https://example.com/rollback",
                ref_type="url",
                summary="Should never reach Firestore",
                created_at=utcnow(),
            )
            rollback_sess.add(ghost_ref)
            await rollback_sess.flush()
            ghost_id = ghost_ref.id
            await rollback_sess.rollback()
        assert ghost_id not in fake_client.store.get("googly_references", {})

        # 2. Wire FastAPI client against DB1's FirestoreSyncedAsyncSession
        async def _override_get_db() -> AsyncGenerator[AsyncSession, None]:
            async with factory1() as session:
                yield session

        app.dependency_overrides[get_db] = _override_get_db
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
            # Register a new member
            reg_resp = await ac.post(
                "/api/v1/auth/register",
                json={
                    "email": "cloud.tester@gdgkathmandu.org",
                    "password": "cloud-run-password-2026",
                    "full_name": "Cloud Run Tester",
                },
            )
            assert reg_resp.status_code == 201, reg_resp.text
            reg_data = reg_resp.json()
            new_user_id = reg_data["user"]["id"]

            # Login as admin for KB publish/update + Reference delete
            login_resp = await ac.post(
                "/api/v1/auth/login",
                json={
                    "email": settings.googly_admin_email,
                    "password": settings.googly_admin_password,
                },
            )
            assert login_resp.status_code == 200
            admin_hdrs = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

            # Create a KB doc
            kb_create = await ac.post(
                "/api/v1/kb",
                headers=admin_hdrs,
                json={
                    "title": "Cloud Run Persistence Runbook",
                    "category": "Event Operations",
                    "evidence_tag": "organizer_provided",
                    "content_md": "# Runbook v1\nInitial Firestore sync notes.",
                    "tags": ["cloud-run", "firestore"],
                },
            )
            assert kb_create.status_code == 201, kb_create.text
            kb_id = kb_create.json()["id"]

            # Update that KB doc (creates revision v2)
            kb_update = await ac.patch(
                f"/api/v1/kb/{kb_id}",
                headers=admin_hdrs,
                json={
                    "title": "Cloud Run Persistence Runbook (Updated)",
                    "content_md": "# Runbook v2\nVerified zero-cost Firestore Native write-through!",
                    "change_note": "Updated after write-through verification",
                },
            )
            assert kb_update.status_code == 200, kb_update.text
            # Edits to a published doc are held as a draft; publishing applies them.
            assert kb_update.json()["has_draft"] is True
            assert kb_update.json()["version"] == 1
            kb_publish = await ac.post(
                f"/api/v1/kb/{kb_id}/approve", headers=admin_hdrs,
                json={"change_note": "Updated after write-through verification"},
            )
            assert kb_publish.status_code == 200, kb_publish.text
            assert kb_publish.json()["version"] == 2
            assert kb_publish.json()["has_draft"] is False

            # Create two references, then delete one of them
            ref_keep = await ac.post(
                "/api/v1/references",
                headers=admin_hdrs,
                json={
                    "title": "Firestore Free Tier Docs",
                    "url": "https://firebase.google.com/docs/firestore/quotas",
                    "ref_type": "url",
                    "summary": "Official Firestore free tier quota reference.",
                    "tags": ["firestore"],
                },
            )
            assert ref_keep.status_code == 201
            kept_ref_id = ref_keep.json()["id"]

            ref_del = await ac.post(
                "/api/v1/references",
                headers=admin_hdrs,
                json={
                    "title": "Temporary Obsolete Reference",
                    "url": "https://example.com/obsolete",
                    "ref_type": "url",
                    "summary": "To be deleted before cold start.",
                    "tags": ["temp"],
                },
            )
            assert ref_del.status_code == 201
            deleted_ref_id = ref_del.json()["id"]
            assert deleted_ref_id in fake_client.store["googly_references"]

            del_resp = await ac.delete(f"/api/v1/references/{deleted_ref_id}", headers=admin_hdrs)
            assert del_resp.status_code == 204
            assert deleted_ref_id not in fake_client.store["googly_references"]

        # 3. Simulate a Cloud Run cold start into a brand-new EMPTY SQLite DB2
        await init_db(engine2)
        hydrated_counts = await firestore_sync.hydrate_sqlite(engine2)
        assert hydrated_counts["googly_users"] >= 2
        assert hydrated_counts["googly_kb_documents"] >= 16
        assert hydrated_counts["googly_kb_revisions"] >= 2

        factory2 = async_sessionmaker(
            bind=engine2,
            class_=FirestoreSyncedAsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )

        # Verify PRAGMA foreign_keys was re-enabled after hydration
        async with engine2.connect() as conn:
            fk_state = (await conn.execute(text("PRAGMA foreign_keys"))).scalar_one()
            assert fk_state == 1

        # Verify exact restored state in DB2
        async with factory2() as sess2:
            restored_user = (
                await sess2.execute(select(User).where(User.id == new_user_id))
            ).scalar_one_or_none()
            assert restored_user is not None
            assert restored_user.email == "cloud.tester@gdgkathmandu.org"
            assert restored_user.full_name == "Cloud Run Tester"

            restored_ws = (
                await sess2.execute(select(WorkspaceSettings).where(WorkspaceSettings.id == 1))
            ).scalar_one_or_none()
            assert restored_ws is not None
            assert restored_ws.workspace_name == "GDG Kathmandu · DevFest Nepal 2026"

            restored_kb = (
                await sess2.execute(select(KbDocument).where(KbDocument.id == kb_id))
            ).scalar_one_or_none()
            assert restored_kb is not None
            assert restored_kb.title == "Cloud Run Persistence Runbook (Updated)"
            assert "zero-cost Firestore Native" in restored_kb.content_md
            assert restored_kb.version == 2

            revisions = list(
                (
                    await sess2.execute(
                        select(KbRevision)
                        .where(KbRevision.doc_id == kb_id)
                        .order_by(KbRevision.version.asc())
                    )
                )
                .scalars()
                .all()
            )
            assert [r.version for r in revisions] == [1, 2]
            assert revisions[1].change_note == "Updated after write-through verification"

            restored_kept_ref = (
                await sess2.execute(select(Reference).where(Reference.id == kept_ref_id))
            ).scalar_one_or_none()
            assert restored_kept_ref is not None
            assert restored_kept_ref.title == "Firestore Free Tier Docs"

            restored_deleted_ref = (
                await sess2.execute(select(Reference).where(Reference.id == deleted_ref_id))
            ).scalar_one_or_none()
            assert restored_deleted_ref is None

        # Verify run_seed() after hydration is a clean no-op (does not duplicate rows)
        before_kb_count = len(fake_client.store["googly_kb_documents"])
        seed_module.AsyncSessionLocal = factory2
        await seed_module.run_seed()
        assert len(fake_client.store["googly_kb_documents"]) == before_kb_count
    finally:
        app.dependency_overrides.clear()
        seed_module.AsyncSessionLocal = orig_seed_factory
        firestore_sync.enabled = orig_enabled
        firestore_sync.collection_prefix = orig_prefix
        firestore_sync._client = orig_client
        await engine1.dispose()
        await engine2.dispose()
