from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import Boolean, DateTime, Integer
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import settings
from app.models import (
    Chat,
    ChatArtifact,
    ChatAsset,
    ChatCollaborator,
    EventSpace,
    Invite,
    KbDocument,
    KbRevision,
    McpServer,
    McpToken,
    Memory,
    Message,
    Reference,
    Skill,
    SocialDesign,
    User,
    WorkspaceSettings,
    ensure_utc,
    iso_utc,
)

logger = logging.getLogger("googly.firestore_sync")

# All 17 SQLAlchemy ORM models in topological FK order (parents before children).
SYNCED_MODELS: list[type[Any]] = [
    User,
    WorkspaceSettings,
    EventSpace,
    Invite,
    KbDocument,
    Skill,
    Reference,
    Chat,
    ChatAsset,
    McpServer,
    McpToken,
    SocialDesign,
    KbRevision,
    ChatCollaborator,
    Message,
    ChatArtifact,
    Memory,
]

SYNCED_MODEL_SET: frozenset[type[Any]] = frozenset(SYNCED_MODELS)
SYNCED_MODELS_BY_TABLENAME: dict[str, type[Any]] = {
    cls.__tablename__: cls for cls in SYNCED_MODELS
}

# Firestore hard limits: 1 MiB per document, 500 writes per WriteBatch.
MAX_FIELD_BYTES = 700 * 1024
MAX_ASSET_B64_BYTES = 650 * 1024
MAX_BATCH_OPS = 450


def is_synced_model(obj: Any) -> bool:
    """Return True if *obj* is an instance of one of the 17 persisted Googly ORM models."""
    return type(obj) in SYNCED_MODEL_SET


def get_model_pk(obj: Any) -> str | None:
    """Return the string representation of *obj*'s primary key, or None if unset."""
    pk_cols = list(type(obj).__table__.primary_key.columns)
    if not pk_cols:
        return None
    pk_val = getattr(obj, pk_cols[0].name, None)
    if pk_val is None:
        return None
    return str(pk_val)


def _truncate_utf8(value: str, max_bytes: int) -> str:
    encoded = value.encode("utf-8")
    if len(encoded) <= max_bytes:
        return value
    return encoded[:max_bytes].decode("utf-8", errors="ignore")


def model_to_doc(obj: Any) -> dict[str, Any]:
    """Serialize a SQLAlchemy ORM model instance to a Firestore-compatible dict.

    - Converts `datetime` fields to ISO-8601 UTC strings.
    - Preserves `None` values so Firestore `set()` overwrites clear nullable fields properly.
    - Guards string fields > 700 KB (e.g., large `preview_data_url`) to stay well under
      Firestore's 1 MiB document size limit.
    """
    doc: dict[str, Any] = {}
    table = type(obj).__table__

    for col in table.columns:
        val = getattr(obj, col.name)
        if val is None:
            doc[col.name] = None
        elif isinstance(val, datetime):
            doc[col.name] = iso_utc(val)
        elif isinstance(val, str):
            byte_len = len(val.encode("utf-8"))
            if col.name == "data_b64" and byte_len > MAX_ASSET_B64_BYTES:
                logger.warning(
                    "Omitting oversized data_b64 (%d bytes > %d bytes) for %s(%s) before Firestore write",
                    byte_len,
                    MAX_ASSET_B64_BYTES,
                    table.name,
                    getattr(obj, "id", "?"),
                )
                doc[col.name] = ""
            elif byte_len > MAX_FIELD_BYTES:
                if col.name == "preview_data_url":
                    logger.warning(
                        "Omitting oversized preview_data_url (%d bytes) for %s(%s) before Firestore write",
                        byte_len,
                        table.name,
                        getattr(obj, "id", "?"),
                    )
                    doc[col.name] = None
                else:
                    logger.warning(
                        "Truncating oversized field %s.%s (%d bytes -> %d bytes) before Firestore write",
                        table.name,
                        col.name,
                        byte_len,
                        MAX_FIELD_BYTES,
                    )
                    doc[col.name] = _truncate_utf8(val, MAX_FIELD_BYTES)
            else:
                doc[col.name] = val
        elif isinstance(val, (bool, int, float)):
            doc[col.name] = val
        else:
            doc[col.name] = str(val)

    return doc


def _parse_iso_datetime(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return ensure_utc(value)
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return None
        if raw.endswith("Z"):
            raw = raw[:-1] + "+00:00"
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    return None


def doc_to_model_kwargs(model_cls: type[Any], data: dict[str, Any]) -> dict[str, Any]:
    """Convert a Firestore document dict back into SQLAlchemy column kwargs.

    - Converts ISO-8601 strings back to timezone-aware UTC `datetime` for DateTime columns.
    - Ignores unknown keys cleanly for forward compatibility.
    """
    kwargs: dict[str, Any] = {}
    table = model_cls.__table__

    for col in table.columns:
        if col.name not in data:
            continue
        raw = data[col.name]
        if raw is None:
            kwargs[col.name] = None
        elif isinstance(col.type, DateTime):
            kwargs[col.name] = _parse_iso_datetime(raw)
        elif isinstance(col.type, Boolean):
            kwargs[col.name] = bool(raw)
        elif isinstance(col.type, Integer):
            kwargs[col.name] = int(raw)
        else:
            kwargs[col.name] = raw

    return kwargs


class FirestoreSyncManager:
    """Zero-cost Firestore Native write-through persistence & startup hydration manager.

    - Hydrates local SQLite from `{prefix}{tablename}` Firestore collections on startup.
    - Flushes staged ORM upserts and deletes in `AsyncWriteBatch` chunks (<= 450 ops)
      immediately after every SQLite `commit()`.
    """

    def __init__(
        self,
        *,
        enabled: bool | None = None,
        project_id: str | None = None,
        database: str | None = None,
        collection_prefix: str | None = None,
        client: Any | None = None,
    ) -> None:
        self.enabled: bool = (
            settings.firestore_sync_enabled if enabled is None else bool(enabled)
        )
        self.project_id: str | None = (
            settings.firestore_project_id if project_id is None else project_id
        )
        self.database: str = (
            settings.firestore_database if database is None else database
        )
        self.collection_prefix: str = (
            settings.firestore_collection_prefix
            if collection_prefix is None
            else collection_prefix
        )
        self._client: Any | None = client

    def collection_name_for(self, model_or_obj: Any) -> str:
        model_cls = model_or_obj if isinstance(model_or_obj, type) else type(model_or_obj)
        return f"{self.collection_prefix}{model_cls.__tablename__}"

    def get_client(self) -> Any:
        """Lazily initialize and return the Firestore AsyncClient (or injected fake client)."""
        if self._client is None:
            from google.cloud import firestore

            self._client = firestore.AsyncClient(
                project=self.project_id or None,
                database=self.database or "(default)",
            )
        return self._client

    def set_client(self, client: Any | None) -> None:
        """Inject a custom/fake async Firestore client (used in unit tests)."""
        self._client = client

    async def close(self) -> None:
        if self._client is not None:
            close_fn = getattr(self._client, "close", None)
            if callable(close_fn):
                res = close_fn()
                if hasattr(res, "__await__"):
                    await res
            self._client = None

    async def hydrate_sqlite(self, engine: AsyncEngine) -> dict[str, int]:
        """Stream all 17 `googly_*` collections from Firestore and hydrate SQLite in FK order.

        Returns a dict mapping collection_name -> number of hydrated rows.
        """
        counts: dict[str, int] = {
            self.collection_name_for(m): 0 for m in SYNCED_MODELS
        }
        if not self.enabled:
            return counts

        client = self.get_client()
        docs_by_model: list[tuple[type[Any], str, list[dict[str, Any]]]] = []
        total_docs = 0

        for model_cls in SYNCED_MODELS:
            coll_name = self.collection_name_for(model_cls)
            pk_col = list(model_cls.__table__.primary_key.columns)[0]
            rows: list[dict[str, Any]] = []

            async for snap in client.collection(coll_name).stream():
                data = snap.to_dict()
                if not isinstance(data, dict):
                    continue
                row_copy = dict(data)
                if pk_col.name not in row_copy or row_copy[pk_col.name] is None:
                    row_copy[pk_col.name] = (
                        int(snap.id) if isinstance(pk_col.type, Integer) else str(snap.id)
                    )
                rows.append(row_copy)

            docs_by_model.append((model_cls, coll_name, rows))
            total_docs += len(rows)

        if total_docs == 0:
            logger.info(
                "Firestore hydration: 0 documents found across %d collections (prefix=%r); "
                "proceeding with fresh local SQLite + seed.",
                len(SYNCED_MODELS),
                self.collection_prefix,
            )
            return counts

        async with engine.connect() as conn:
            is_sqlite = conn.dialect.name == "sqlite"
            if is_sqlite:
                # SQLite ignores PRAGMA foreign_keys inside an active transaction,
                # so toggle it on the underlying driver connection before BEGIN.
                raw_conn = await conn.get_raw_connection()
                await raw_conn.driver_connection.execute("PRAGMA foreign_keys = OFF")
            try:
                async with conn.begin():
                    for model_cls, coll_name, rows in docs_by_model:
                        if not rows:
                            continue
                        table = model_cls.__table__
                        pk_col = list(table.primary_key.columns)[0]
                        hydrated = 0
                        for raw_doc in rows:
                            kwargs = doc_to_model_kwargs(model_cls, raw_doc)
                            if pk_col.name not in kwargs or kwargs[pk_col.name] is None:
                                continue
                            if is_sqlite:
                                stmt = table.insert().prefix_with("OR REPLACE").values(**kwargs)
                                await conn.execute(stmt)
                            else:
                                await conn.execute(
                                    table.delete().where(pk_col == kwargs[pk_col.name])
                                )
                                await conn.execute(table.insert().values(**kwargs))
                            hydrated += 1
                        counts[coll_name] = hydrated
            finally:
                if is_sqlite:
                    raw_conn = await conn.get_raw_connection()
                    await raw_conn.driver_connection.execute("PRAGMA foreign_keys = ON")

        non_empty_summary = ", ".join(f"{k}={v}" for k, v in counts.items() if v > 0)
        logger.info(
            "Firestore hydration complete: %d total rows restored (%s)",
            total_docs,
            non_empty_summary,
        )
        return counts

    async def persist_changes(
        self,
        upserts: dict[tuple[str, str], dict[str, Any]],
        deletes: set[tuple[str, str]],
    ) -> int:
        """Persist staged ORM upserts and deletes to Firestore in AsyncWriteBatch chunks (<= 450)."""
        if not self.enabled:
            return 0
        if not upserts and not deletes:
            return 0

        ops: list[tuple[str, str, str, dict[str, Any] | None]] = []
        for (coll_name, doc_id), payload in upserts.items():
            if (coll_name, doc_id) in deletes:
                continue
            ops.append(("set", coll_name, str(doc_id), payload))
        for coll_name, doc_id in deletes:
            ops.append(("delete", coll_name, str(doc_id), None))

        if not ops:
            return 0

        client = self.get_client()
        for start in range(0, len(ops), MAX_BATCH_OPS):
            chunk = ops[start : start + MAX_BATCH_OPS]
            batch = client.batch()
            for op, coll_name, doc_id, payload in chunk:
                doc_ref = client.collection(coll_name).document(doc_id)
                if op == "set":
                    batch.set(doc_ref, payload)
                else:
                    batch.delete(doc_ref)
            await batch.commit()

        logger.debug(
            "Firestore write-through committed %d ops (%d upserts, %d deletes)",
            len(ops),
            len(upserts),
            len(deletes),
        )
        return len(ops)


# Global singleton wired into FirestoreSyncedAsyncSession and FastAPI lifespan
firestore_sync = FirestoreSyncManager()
