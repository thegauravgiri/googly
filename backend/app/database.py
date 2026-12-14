from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path
from typing import Any

from sqlalchemy import event, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Session

from app.config import settings


class Base(DeclarativeBase):
    """Declarative base for all Googly SQLAlchemy 2.0 ORM models."""


def _prepare_sqlite_path(database_url: str) -> None:
    url = make_url(database_url)
    if not url.drivername.startswith("sqlite"):
        return
    db_path = url.database
    if not db_path or db_path == ":memory:" or db_path.startswith("file:"):
        return
    Path(db_path).expanduser().parent.mkdir(parents=True, exist_ok=True)


def build_engine(database_url: str | None = None) -> AsyncEngine:
    db_url = database_url or settings.database_url
    _prepare_sqlite_path(db_url)

    is_sqlite = db_url.startswith("sqlite")
    engine_kwargs: dict[str, Any] = {
        "echo": False,
        "future": True,
    }

    if is_sqlite:
        engine_kwargs["connect_args"] = {"check_same_thread": False}
    else:
        engine_kwargs["pool_pre_ping"] = True
        engine_kwargs["pool_size"] = 10
        engine_kwargs["max_overflow"] = 20

    eng = create_async_engine(db_url, **engine_kwargs)

    if is_sqlite:

        @event.listens_for(eng.sync_engine, "connect")
        def _set_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            try:
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA synchronous=NORMAL")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.execute("PRAGMA busy_timeout=5000")
            finally:
                cursor.close()

    return eng


@event.listens_for(Session, "after_flush")
def _stage_firestore_changes(sync_session: Session, _flush_context: Any) -> None:
    """Record flushed ORM inserts, updates, and deletes for write-through to Firestore."""
    if not sync_session.info.get("_fs_sync_tracked"):
        return

    from app.services.firestore_sync import (
        firestore_sync,
        get_model_pk,
        is_synced_model,
        model_to_doc,
    )

    if not firestore_sync.enabled:
        return

    upserts: dict[tuple[str, str], dict[str, Any]] = sync_session.info.setdefault(
        "_fs_upserts", {}
    )
    deletes: set[tuple[str, str]] = sync_session.info.setdefault("_fs_deletes", set())

    deleted_set = set(sync_session.deleted)

    for obj in (*sync_session.new, *sync_session.dirty):
        if obj in deleted_set or not is_synced_model(obj):
            continue
        pk = get_model_pk(obj)
        if pk is None:
            continue
        key = (firestore_sync.collection_name_for(obj), pk)
        upserts[key] = model_to_doc(obj)
        deletes.discard(key)

    for obj in deleted_set:
        if not is_synced_model(obj):
            continue
        pk = get_model_pk(obj)
        if pk is None:
            continue
        key = (firestore_sync.collection_name_for(obj), pk)
        upserts.pop(key, None)
        deletes.add(key)


@event.listens_for(Session, "after_rollback")
def _clear_firestore_changes_on_rollback(sync_session: Session) -> None:
    if not sync_session.info.get("_fs_sync_tracked"):
        return
    sync_session.info.pop("_fs_upserts", None)
    sync_session.info.pop("_fs_deletes", None)


class FirestoreSyncedAsyncSession(AsyncSession):
    """AsyncSession subclass that mirrors every committed ORM mutation to Firestore."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.sync_session.info["_fs_sync_tracked"] = True

    async def rollback(self) -> None:
        self.sync_session.info.pop("_fs_upserts", None)
        self.sync_session.info.pop("_fs_deletes", None)
        await super().rollback()

    async def commit(self) -> None:
        await super().commit()
        upserts: dict[tuple[str, str], dict[str, Any]] = self.sync_session.info.pop(
            "_fs_upserts", {}
        )
        deletes: set[tuple[str, str]] = self.sync_session.info.pop("_fs_deletes", set())
        if upserts or deletes:
            from app.services.firestore_sync import firestore_sync

            if firestore_sync.enabled:
                await firestore_sync.persist_changes(upserts, deletes)


engine: AsyncEngine = build_engine()
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=FirestoreSyncedAsyncSession,
    expire_on_commit=False,
    autoflush=False,
)
async_session_factory = AsyncSessionLocal


def get_database_dialect(database_url: str | None = None) -> str:
    db_url = database_url or settings.database_url
    if db_url.startswith("sqlite"):
        return "sqlite"
    if "postgres" in db_url:
        return "postgresql"
    return make_url(db_url).get_backend_name()


def _run_schema_migrations(sync_conn: Any) -> None:
    """Apply safe additive column migrations to existing SQLite/Postgres tables."""
    inspector = inspect(sync_conn)
    table_names = set(inspector.get_table_names())
    if "messages" in table_names:
        existing_cols = {col["name"] for col in inspector.get_columns("messages")}
        if "attachments_json" not in existing_cols:
            sync_conn.execute(
                text("ALTER TABLE messages ADD COLUMN attachments_json TEXT NOT NULL DEFAULT '[]'")
            )
        if "artifacts_json" not in existing_cols:
            sync_conn.execute(
                text("ALTER TABLE messages ADD COLUMN artifacts_json TEXT NOT NULL DEFAULT '[]'")
            )

    for tbl in ("kb_documents", "skills", "references", "memories", "chats", "chat_assets"):
        if tbl in table_names:
            existing_cols = {col["name"] for col in inspector.get_columns(tbl)}
            if "event_space_id" not in existing_cols:
                sync_conn.execute(
                    text(f'ALTER TABLE "{tbl}" ADD COLUMN event_space_id VARCHAR(36)')
                )
                sync_conn.execute(
                    text(
                        f'CREATE INDEX IF NOT EXISTS "ix_{tbl}_event_space_id" '
                        f'ON "{tbl}" (event_space_id)'
                    )
                )

    if "kb_documents" in table_names:
        kb_cols = {col["name"] for col in inspector.get_columns("kb_documents")}
        if "embedding_json" not in kb_cols:
            sync_conn.execute(
                text("ALTER TABLE kb_documents ADD COLUMN embedding_json TEXT")
            )
        if "embedding_model" not in kb_cols:
            sync_conn.execute(
                text("ALTER TABLE kb_documents ADD COLUMN embedding_model VARCHAR(80)")
            )
        if "draft_title" not in kb_cols:
            sync_conn.execute(text("ALTER TABLE kb_documents ADD COLUMN draft_title VARCHAR(255)"))
        if "draft_content_md" not in kb_cols:
            sync_conn.execute(text("ALTER TABLE kb_documents ADD COLUMN draft_content_md TEXT"))
        if "embedding_content_hash" not in kb_cols:
            sync_conn.execute(
                text("ALTER TABLE kb_documents ADD COLUMN embedding_content_hash VARCHAR(64)")
            )

    if "memories" in table_names:
        mem_cols = {col["name"] for col in inspector.get_columns("memories")}
        if "embedding_json" not in mem_cols:
            sync_conn.execute(text("ALTER TABLE memories ADD COLUMN embedding_json TEXT"))
        if "embedding_model" not in mem_cols:
            sync_conn.execute(text("ALTER TABLE memories ADD COLUMN embedding_model VARCHAR(80)"))
        if "embedding_content_hash" not in mem_cols:
            sync_conn.execute(
                text("ALTER TABLE memories ADD COLUMN embedding_content_hash VARCHAR(64)")
            )
        if "last_accessed_at" not in mem_cols:
            sync_conn.execute(text("ALTER TABLE memories ADD COLUMN last_accessed_at DATETIME"))
        if "access_count" not in mem_cols:
            sync_conn.execute(
                text("ALTER TABLE memories ADD COLUMN access_count INTEGER NOT NULL DEFAULT 0")
            )

    if "chats" in table_names:
        chat_cols = {col["name"] for col in inspector.get_columns("chats")}
        if "summary_md" not in chat_cols:
            sync_conn.execute(text("ALTER TABLE chats ADD COLUMN summary_md TEXT"))
        if "summary_message_count" not in chat_cols:
            sync_conn.execute(
                text("ALTER TABLE chats ADD COLUMN summary_message_count INTEGER NOT NULL DEFAULT 0")
            )


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Create all tables idempotently (registers all 17 ORM models) and apply safe migrations."""
    import app.models  # noqa: F401 — ensures all models are attached to Base.metadata

    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_run_schema_migrations)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
