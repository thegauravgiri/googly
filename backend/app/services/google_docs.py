from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote, urlencode

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import KbDocument, Reference, User, WorkspaceSettings, utcnow
from app.security import GooglyError, secret_vault
from app.services.kb_service import create_kb_document, update_kb_document

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://www.googleapis.com/oauth2/v2/userinfo"
GOOGLE_DRIVE_API = "https://www.googleapis.com/drive/v3"
GOOGLE_DRIVE_UPLOAD_API = "https://www.googleapis.com/upload/drive/v3"
GOOGLE_DOCS_API = "https://docs.googleapis.com/v1/documents"
GOOGLE_SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
GOOGLE_SLIDES_API = "https://slides.googleapis.com/v1/presentations"

BASE_GOOGLE_SCOPES: list[str] = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/presentations",
]
VERTEX_SCOPE = "https://www.googleapis.com/auth/cloud-platform"


@dataclass(frozen=True)
class GoogleOAuthConfig:
    client_id: str
    client_secret: str
    redirect_uri: str


async def _get_workspace_settings(db: AsyncSession) -> WorkspaceSettings:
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


def resolve_google_oauth_config(ws: WorkspaceSettings | None) -> GoogleOAuthConfig | None:
    client_id = (ws.google_client_id if ws and ws.google_client_id else settings.google_client_id) or ""
    client_secret = ""
    if ws and ws.google_client_secret_enc:
        try:
            client_secret = secret_vault.decrypt(ws.google_client_secret_enc)
        except Exception:
            client_secret = ""
    if not client_secret and settings.google_client_secret:
        client_secret = settings.google_client_secret
    redirect_uri = (
        ws.google_redirect_uri if ws and ws.google_redirect_uri else settings.google_redirect_uri
    ) or f"{settings.app_base_url.rstrip('/')}/api/v1/integrations/google/callback"

    if not client_id.strip() or not client_secret.strip():
        return None
    return GoogleOAuthConfig(
        client_id=client_id.strip(),
        client_secret=client_secret.strip(),
        redirect_uri=redirect_uri.strip(),
    )


def _generate_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def _short_scope_names(scopes: list[str]) -> list[str]:
    short: list[str] = []
    for s in scopes:
        text = str(s).strip()
        if not text:
            continue
        if "/auth/" in text:
            short.append(text.split("/auth/", 1)[1])
        else:
            short.append(text)
    return short


async def get_google_status(db: AsyncSession, user: User) -> dict[str, Any]:
    ws = await _get_workspace_settings(db)
    cfg = resolve_google_oauth_config(ws)
    oauth = user.get_google_oauth_payload() or {}
    connected = bool(user.google_oauth_tokens_enc and oauth.get("access_token"))
    sa_email = workspace_service_account()
    if not connected and sa_email:
        oauth = {"email": sa_email, "scopes": [s for s in BASE_GOOGLE_SCOPES if s != "openid"]}
        connected = True
    raw_scopes = [str(s) for s in (oauth.get("scopes") or [])]
    return {
        "oauth_configured": cfg is not None or bool(sa_email),
        "connected": connected,
        "google_email": oauth.get("email") if connected else None,
        "scopes": _short_scope_names(raw_scopes) if connected else [],
        "vertex_enabled": bool(oauth.get("vertex_enabled", False)) if connected else False,
        "vertex_project_id": ws.vertex_project_id,
    }


async def build_google_authorize_url(
    db: AsyncSession,
    user: User,
    *,
    include_vertex_scope: bool = False,
    force_consent: bool = False,
) -> str:
    ws = await _get_workspace_settings(db)
    cfg = resolve_google_oauth_config(ws)
    if cfg is None:
        raise GooglyError(
            status_code=400,
            detail=(
                "Google OAuth2 is not configured. Ask a workspace admin to set "
                "Google Client ID and Client Secret in Settings -> AI & Auth."
            ),
            code="GOOGLE_OAUTH_NOT_CONFIGURED",
        )

    scopes = list(BASE_GOOGLE_SCOPES)
    if include_vertex_scope:
        scopes.append(VERTEX_SCOPE)

    verifier, challenge = _generate_pkce_pair()
    state_token = secret_vault.create_oauth_state(
        {
            "user_id": user.id,
            "verifier": verifier,
            "include_vertex": bool(include_vertex_scope),
        },
        ttl_seconds=600,
    )

    existing = user.get_google_oauth_payload() or {}
    need_consent = force_consent or not existing.get("refresh_token")

    params: dict[str, str] = {
        "client_id": cfg.client_id,
        "redirect_uri": cfg.redirect_uri,
        "response_type": "code",
        "scope": " ".join(scopes),
        "access_type": "offline",
        "include_granted_scopes": "true",
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state_token,
    }
    if need_consent:
        params["prompt"] = "consent"

    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


async def handle_google_oauth_callback(
    db: AsyncSession,
    *,
    code: str,
    state: str,
) -> User:
    state_data = secret_vault.verify_oauth_state(state)
    user_id = state_data.get("user_id")
    verifier = state_data.get("verifier")
    include_vertex = bool(state_data.get("include_vertex", False))

    if not user_id or not verifier:
        raise GooglyError(
            status_code=400,
            detail="Malformed OAuth state payload",
            code="INVALID_OAUTH_STATE",
        )

    user_res = await db.execute(select(User).where(User.id == user_id))
    user = user_res.scalar_one_or_none()
    if user is None:
        raise GooglyError(status_code=404, detail="User not found for OAuth callback", code="USER_NOT_FOUND")

    ws = await _get_workspace_settings(db)
    cfg = resolve_google_oauth_config(ws)
    if cfg is None:
        raise GooglyError(
            status_code=400,
            detail="Google OAuth2 client credentials are not configured",
            code="GOOGLE_OAUTH_NOT_CONFIGURED",
        )

    token_form = {
        "code": code,
        "client_id": cfg.client_id,
        "client_secret": cfg.client_secret,
        "redirect_uri": cfg.redirect_uri,
        "grant_type": "authorization_code",
        "code_verifier": verifier,
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        tok_resp = await client.post(GOOGLE_TOKEN_URL, data=token_form)
        if tok_resp.status_code >= 400:
            detail_msg = tok_resp.text[:300]
            raise GooglyError(
                status_code=400,
                detail=f"Google token exchange failed: {detail_msg}",
                code="GOOGLE_TOKEN_EXCHANGE_FAILED",
            )
        tok_data = tok_resp.json()

        access_token = tok_data.get("access_token")
        if not access_token:
            raise GooglyError(
                status_code=400,
                detail="Google did not return an access_token",
                code="GOOGLE_TOKEN_EXCHANGE_FAILED",
            )

        expires_in = int(tok_data.get("expires_in") or 3600)
        expiry_dt = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

        existing = user.get_google_oauth_payload() or {}
        refresh_token = tok_data.get("refresh_token") or existing.get("refresh_token")

        granted_scopes = str(tok_data.get("scope") or "").split()
        if not granted_scopes:
            granted_scopes = list(BASE_GOOGLE_SCOPES)
            if include_vertex:
                granted_scopes.append(VERTEX_SCOPE)

        google_email = existing.get("email")
        try:
            ui_resp = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if ui_resp.status_code == 200:
                google_email = ui_resp.json().get("email") or google_email
        except Exception:
            pass

    has_vertex_scope = any("cloud-platform" in s for s in granted_scopes)
    payload = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "expiry": expiry_dt.isoformat(),
        "scopes": granted_scopes,
        "email": google_email,
        "vertex_enabled": bool(include_vertex and has_vertex_scope) or bool(
            existing.get("vertex_enabled", False) and has_vertex_scope
        ),
    }

    user.google_oauth_tokens_enc = secret_vault.encrypt_json(payload)
    await db.commit()
    await db.refresh(user)
    return user


async def disconnect_google(db: AsyncSession, user: User) -> None:
    user.google_oauth_tokens_enc = None
    await db.commit()


def _parse_iso_expiry(expiry_str: str | None) -> datetime | None:
    if not expiry_str:
        return None
    try:
        dt = datetime.fromisoformat(expiry_str.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return None


_SA_CACHE: dict[str, Any] = {}


def workspace_service_account() -> str | None:
    return os.getenv("GOOGLE_WORKSPACE_SA") or None


def _service_account_payload() -> dict[str, Any] | None:
    """Keyless service-account access (impersonated) for Docs/Sheets/Slides/Drive."""
    sa = workspace_service_account()
    if not sa:
        return None
    cached = _SA_CACHE.get("payload")
    exp = _SA_CACHE.get("exp")
    now = datetime.now(timezone.utc)
    if cached and exp and exp - now > timedelta(minutes=5):
        return cached
    import google.auth
    from google.auth import impersonated_credentials
    from google.auth.transport.requests import Request as GRequest

    scopes = [s for s in BASE_GOOGLE_SCOPES if s not in ("openid", "https://www.googleapis.com/auth/userinfo.email")]
    source, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    creds = impersonated_credentials.Credentials(
        source_credentials=source, target_principal=sa, target_scopes=scopes, lifetime=3600
    )
    creds.refresh(GRequest())
    payload = {
        "access_token": creds.token,
        "email": sa,
        "scopes": scopes,
        "service_account": True,
    }
    _SA_CACHE["payload"] = payload
    _SA_CACHE["exp"] = now + timedelta(minutes=55)
    return payload


async def ensure_valid_google_oauth(
    db: AsyncSession,
    user: User,
    ws: WorkspaceSettings | None = None,
) -> dict[str, Any]:
    """Return a valid (auto-refreshed if near expiry) decrypted Google OAuth payload."""
    oauth = user.get_google_oauth_payload()
    if not oauth or not oauth.get("access_token"):
        sa_payload = await asyncio.to_thread(_service_account_payload)
        if sa_payload:
            return sa_payload
        raise GooglyError(
            status_code=400,
            detail="Google account is not connected. Connect Google Docs & Drive in Integrations.",
            code="GOOGLE_OAUTH_NOT_CONNECTED",
        )

    expiry = _parse_iso_expiry(oauth.get("expiry"))
    now = datetime.now(timezone.utc)
    needs_refresh = expiry is not None and expiry <= (now + timedelta(seconds=120))

    if needs_refresh and oauth.get("refresh_token"):
        ws_row = ws or await _get_workspace_settings(db)
        cfg = resolve_google_oauth_config(ws_row)
        if cfg is None:
            raise GooglyError(
                status_code=400,
                detail="Google OAuth client credentials are missing; cannot refresh expired token.",
                code="GOOGLE_OAUTH_NOT_CONFIGURED",
            )
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "client_id": cfg.client_id,
                    "client_secret": cfg.client_secret,
                    "refresh_token": oauth["refresh_token"],
                    "grant_type": "refresh_token",
                },
            )
            if resp.status_code >= 400:
                raise GooglyError(
                    status_code=401,
                    detail="Google OAuth token expired and refresh failed. Please reconnect Google in Integrations.",
                    code="GOOGLE_TOKEN_REFRESH_FAILED",
                )
            refreshed = resp.json()

        new_access = refreshed.get("access_token")
        if new_access:
            oauth["access_token"] = new_access
        if refreshed.get("refresh_token"):
            # Rotate refresh token if Google issues a new one
            oauth["refresh_token"] = refreshed["refresh_token"]
        expires_in = int(refreshed.get("expires_in") or 3600)
        oauth["expiry"] = (now + timedelta(seconds=expires_in)).isoformat()
        if refreshed.get("scope"):
            oauth["scopes"] = str(refreshed["scope"]).split()

        user.google_oauth_tokens_enc = secret_vault.encrypt_json(oauth)
        await db.commit()
        await db.refresh(user)

    return oauth


async def build_google_credentials(
    db: AsyncSession,
    user: User,
    ws: WorkspaceSettings | None = None,
):
    """Build google.oauth2.credentials.Credentials for Vertex AI / Google SDKs."""
    from google.oauth2.credentials import Credentials

    ws_row = ws or await _get_workspace_settings(db)
    oauth = await ensure_valid_google_oauth(db, user, ws_row)
    cfg = resolve_google_oauth_config(ws_row)
    expiry = _parse_iso_expiry(oauth.get("expiry"))
    return Credentials(
        token=oauth["access_token"],
        refresh_token=oauth.get("refresh_token"),
        token_uri=GOOGLE_TOKEN_URL,
        client_id=cfg.client_id if cfg else None,
        client_secret=cfg.client_secret if cfg else None,
        scopes=oauth.get("scopes") or BASE_GOOGLE_SCOPES,
        expiry=expiry.replace(tzinfo=None) if expiry else None,
    )


async def list_google_docs(
    db: AsyncSession,
    user: User,
    *,
    q: str | None = None,
    page_size: int = 20,
) -> list[dict[str, Any]]:
    oauth = await ensure_valid_google_oauth(db, user)
    query_parts = [
        "mimeType='application/vnd.google-apps.document'",
        "trashed=false",
    ]
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("'", "\\'")
        query_parts.append(f"(name contains '{escaped}' or fullText contains '{escaped}')")

    params = {
        "q": " and ".join(query_parts),
        "pageSize": min(max(page_size, 1), 100),
        "fields": "files(id,name,webViewLink,modifiedTime)",
        "orderBy": "modifiedTime desc",
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{GOOGLE_DRIVE_API}/files",
            params=params,
            headers={"Authorization": f"Bearer {oauth['access_token']}"},
        )
        if resp.status_code == 401:
            raise GooglyError(
                status_code=401,
                detail="Google Drive rejected the OAuth token. Please reconnect Google in Integrations.",
                code="GOOGLE_AUTH_REVOKED",
            )
        if resp.status_code >= 400:
            raise GooglyError(
                status_code=502,
                detail=f"Google Drive API error ({resp.status_code}): {resp.text[:300]}",
                code="GOOGLE_DRIVE_ERROR",
            )
        files = resp.json().get("files", [])

    file_ids = [f["id"] for f in files if f.get("id")]
    linked_map: dict[str, str] = {}
    if file_ids:
        kb_res = await db.execute(
            select(KbDocument.google_doc_id, KbDocument.id).where(
                KbDocument.google_doc_id.in_(file_ids)
            )
        )
        for gdoc_id, kb_id in kb_res.all():
            if gdoc_id:
                linked_map[gdoc_id] = kb_id

    return [
        {
            "file_id": f["id"],
            "name": f.get("name", "Untitled Document"),
            "web_view_link": f.get("webViewLink")
            or f"https://docs.google.com/document/d/{f['id']}/edit",
            "modified_time": f.get("modifiedTime"),
            "linked_kb_id": linked_map.get(f["id"]),
        }
        for f in files
    ]


def _extract_markdown_from_docs_body(body: dict[str, Any]) -> str:
    """Convert a Google Docs DocumentTab/Body JSON object into clean Markdown (paragraphs + tables)."""
    lines: list[str] = []
    for element in body.get("content", []):
        paragraph = element.get("paragraph")
        if paragraph:
            style = (paragraph.get("paragraphStyle") or {}).get("namedStyleType", "")
            text_parts: list[str] = []
            for elem in paragraph.get("elements", []):
                text_run = elem.get("textRun")
                if text_run and text_run.get("content"):
                    text_parts.append(text_run["content"])
            line = "".join(text_parts).rstrip("\n")
            if not line.strip():
                lines.append("")
                continue
            if style == "HEADING_1":
                lines.append(f"# {line}")
            elif style == "HEADING_2":
                lines.append(f"## {line}")
            elif style == "HEADING_3":
                lines.append(f"### {line}")
            elif paragraph.get("bullet"):
                lines.append(f"- {line}")
            else:
                lines.append(line)
            continue

        table = element.get("table")
        if table:
            table_rows: list[list[str]] = []
            for row in table.get("tableRows", []):
                row_cells: list[str] = []
                for cell in row.get("tableCells", []):
                    cell_text = _extract_markdown_from_docs_body({"content": cell.get("content", [])})
                    row_cells.append(re.sub(r"\s*\n+\s*", " ", cell_text).strip())
                table_rows.append(row_cells)
            if table_rows:
                lines.append("")
                lines.append(_rows_to_markdown_table(table_rows))
                lines.append("")
    return "\n".join(lines).strip()


def _flatten_doc_tabs(tabs: list[dict[str, Any]], depth: int = 0) -> list[dict[str, Any]]:
    """Flatten Google Docs API `tabs` tree (including nested `childTabs`) in display order."""
    flat: list[dict[str, Any]] = []
    for tab in tabs or []:
        props = tab.get("tabProperties") or {}
        doc_tab = tab.get("documentTab") or {}
        flat.append(
            {
                "tab_id": props.get("tabId"),
                "title": (props.get("title") or "Untitled Tab").strip(),
                "depth": depth,
                "body": doc_tab.get("body") or {},
            }
        )
        children = tab.get("childTabs") or []
        if children:
            flat.extend(_flatten_doc_tabs(children, depth=depth + 1))
    return flat


def _extract_markdown_from_docs_json(doc_json: dict[str, Any]) -> str:
    """Convert Google Docs v1 JSON (single-tab or multi-tab) into clean Markdown."""
    raw_tabs = doc_json.get("tabs") or []
    if raw_tabs:
        flattened = _flatten_doc_tabs(raw_tabs)
        if len(flattened) > 1:
            sections: list[str] = []
            for tab in flattened:
                heading_prefix = "##" if tab["depth"] == 0 else "###"
                tab_md = _extract_markdown_from_docs_body(tab["body"]) or "_(Empty tab)_"
                sections.append(f"{heading_prefix} {tab['title']}\n\n{tab_md}")
            return "\n\n---\n\n".join(sections).strip()
        if len(flattened) == 1:
            return _extract_markdown_from_docs_body(flattened[0]["body"])
    return _extract_markdown_from_docs_body(doc_json.get("body") or {})


async def read_google_doc_markdown(
    db: AsyncSession,
    user: User,
    file_id: str,
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {"Authorization": f"Bearer {oauth['access_token']}"}

    async with httpx.AsyncClient(timeout=25.0) as client:
        meta_resp = await client.get(
            f"{GOOGLE_DRIVE_API}/files/{file_id}",
            params={
                "fields": "id,name,webViewLink,modifiedTime",
                "supportsAllDrives": "true",
            },
            headers=headers,
        )
        if meta_resp.status_code == 404:
            raise GooglyError(status_code=404, detail="Google Doc not found", code="GOOGLE_DOC_NOT_FOUND")
        if meta_resp.status_code >= 400:
            raise GooglyError(
                status_code=502,
                detail=f"Failed to read Google Doc metadata: {meta_resp.text[:300]}",
                code="GOOGLE_DRIVE_ERROR",
            )
        meta = meta_resp.json()

        # Check Google Docs v1 API with includeTabsContent=true first so multi-tab docs
        # do not silently lose tabs 2..N (Drive markdown export only includes tab 1).
        tab_titles: list[str] = []
        docs_json: dict[str, Any] | None = None
        try:
            tabs_resp = await client.get(
                f"{GOOGLE_DOCS_API}/{file_id}",
                params={"includeTabsContent": "true"},
                headers=headers,
            )
            if tabs_resp.status_code == 200:
                docs_json = tabs_resp.json()
                flattened_tabs = _flatten_doc_tabs(docs_json.get("tabs") or [])
                tab_titles = [t["title"] for t in flattened_tabs]
        except Exception:
            docs_json = None

        content_md: str
        if len(tab_titles) > 1 and docs_json is not None:
            content_md = _extract_markdown_from_docs_json(docs_json)
        else:
            # Single-tab doc: prefer Drive's native Markdown export for rich inline links/formatting
            exp_resp = await client.get(
                f"{GOOGLE_DRIVE_API}/files/{file_id}/export",
                params={"mimeType": "text/markdown"},
                headers=headers,
            )
            if exp_resp.status_code == 200:
                content_md = exp_resp.text.strip()
            elif docs_json is not None:
                content_md = _extract_markdown_from_docs_json(docs_json)
            else:
                doc_resp = await client.get(f"{GOOGLE_DOCS_API}/{file_id}", headers=headers)
                if doc_resp.status_code == 200:
                    content_md = _extract_markdown_from_docs_json(doc_resp.json())
                else:
                    txt_resp = await client.get(
                        f"{GOOGLE_DRIVE_API}/files/{file_id}/export",
                        params={"mimeType": "text/plain"},
                        headers=headers,
                    )
                    if txt_resp.status_code >= 400:
                        raise GooglyError(
                            status_code=502,
                            detail=f"Failed to export Google Doc content ({txt_resp.status_code})",
                            code="GOOGLE_DOC_EXPORT_FAILED",
                        )
                    content_md = txt_resp.text.strip()

    result: dict[str, Any] = {
        "file_id": meta.get("id", file_id),
        "name": meta.get("name", "Untitled Document"),
        "web_view_link": meta.get("webViewLink")
        or f"https://docs.google.com/document/d/{file_id}/edit",
        "modified_time": meta.get("modifiedTime"),
        "content_md": content_md,
    }
    if tab_titles:
        result["tabs"] = tab_titles
    return result


async def import_google_doc_to_kb(
    db: AsyncSession,
    user: User,
    file_id: str,
    *,
    category: str = "Event Operations",
    evidence_tag: str = "organizer_provided",
    tags: list[str] | None = None,
    event_space_id: str | None = None,
) -> KbDocument:
    gdoc = await read_google_doc_markdown(db, user, file_id)
    effective_tags = list(dict.fromkeys([*(tags or []), "google-doc"]))

    existing_res = await db.execute(
        select(KbDocument).where(KbDocument.google_doc_id == file_id)
    )
    existing = existing_res.scalar_one_or_none()
    if existing is not None:
        return await update_kb_document(
            db,
            doc=existing,
            user=user,
            title=gdoc["name"],
            category=category,
            evidence_tag=evidence_tag,
            content_md=gdoc["content_md"],
            tags=list(dict.fromkeys([*existing.tags, *effective_tags])),
            source_path=gdoc["web_view_link"],
            event_space_id=event_space_id,
            update_space=event_space_id is not None,
            change_note=f"Synced from Google Doc ({file_id})",
            direct=True,
        )

    return await create_kb_document(
        db,
        user=user,
        title=gdoc["name"],
        content_md=gdoc["content_md"],
        category=category,
        evidence_tag=evidence_tag,
        status="published" if user.is_admin else "pending_review",
        tags=effective_tags,
        source_path=gdoc["web_view_link"],
        google_doc_id=file_id,
        event_space_id=event_space_id,
        change_note=f"Imported from Google Doc ({file_id})",
    )


async def import_google_doc_to_reference(
    db: AsyncSession,
    user: User,
    file_id: str,
    *,
    summary: str = "",
    tags: list[str] | None = None,
    event_space_id: str | None = None,
) -> Reference:
    from app.services.spaces_service import resolve_event_space_id

    resolved_space_id = await resolve_event_space_id(db, event_space_id)
    gdoc = await read_google_doc_markdown(db, user, file_id)
    ref = Reference(
        title=gdoc["name"],
        url=gdoc["web_view_link"],
        ref_type="google_doc",
        summary=summary.strip() or f"Imported Google Doc ({file_id})",
        content_snippet=gdoc["content_md"][:4000],
        event_space_id=resolved_space_id,
        created_by_id=user.id,
        created_at=utcnow(),
    )
    ref.tags = list(dict.fromkeys([*(tags or []), "google-doc"]))
    db.add(ref)
    await db.commit()
    await db.refresh(ref)
    return ref


async def export_markdown_to_google_doc(
    db: AsyncSession,
    user: User,
    *,
    title: str,
    content_md: str,
    kb_doc_id: str | None = None,
    folder_id: str | None = None,
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {"Authorization": f"Bearer {oauth['access_token']}"}

    metadata: dict[str, Any] = {
        "name": title.strip() or "Googly Export",
        "mimeType": "application/vnd.google-apps.document",
    }
    if folder_id:
        metadata["parents"] = [folder_id]

    boundary = f"googly_{secrets.token_hex(12)}"
    body_parts = [
        f"--{boundary}\r\n"
        'Content-Type: application/json; charset=UTF-8\r\n\r\n'
        f"{json.dumps(metadata)}\r\n"
        f"--{boundary}\r\n"
        "Content-Type: text/markdown; charset=UTF-8\r\n\r\n"
        f"{content_md}\r\n"
        f"--{boundary}--"
    ]
    multipart_body = "".join(body_parts).encode("utf-8")

    file_id: str | None = None
    doc_name = metadata["name"]
    web_view_link: str | None = None

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.post(
            f"{GOOGLE_DRIVE_UPLOAD_API}/files",
            params={"uploadType": "multipart", "fields": "id,name,webViewLink"},
            headers={
                **headers,
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
            content=multipart_body,
        )
        if resp.status_code in (200, 201):
            created = resp.json()
            file_id = created.get("id")
            doc_name = created.get("name") or doc_name
            web_view_link = created.get("webViewLink")
        else:
            # Fallback: create empty doc via Docs API and insert text
            create_resp = await client.post(
                GOOGLE_DOCS_API,
                headers={**headers, "Content-Type": "application/json"},
                json={"title": doc_name},
            )
            if create_resp.status_code >= 400:
                raise GooglyError(
                    status_code=502,
                    detail=f"Failed to create Google Doc ({create_resp.status_code}): {create_resp.text[:300]}",
                    code="GOOGLE_DOC_CREATE_FAILED",
                )
            doc_data = create_resp.json()
            file_id = doc_data.get("documentId")
            if file_id and content_md:
                await client.post(
                    f"{GOOGLE_DOCS_API}/{file_id}:batchUpdate",
                    headers={**headers, "Content-Type": "application/json"},
                    json={
                        "requests": [
                            {
                                "insertText": {
                                    "endOfSegmentLocation": {},
                                    "text": content_md,
                                }
                            }
                        ]
                    },
                )

    if not file_id:
        raise GooglyError(
            status_code=502,
            detail="Google Docs API did not return a document ID",
            code="GOOGLE_DOC_CREATE_FAILED",
        )

    if not web_view_link:
        web_view_link = f"https://docs.google.com/document/d/{file_id}/edit"

    if kb_doc_id:
        kb_res = await db.execute(select(KbDocument).where(KbDocument.id == kb_doc_id))
        kb_doc = kb_res.scalar_one_or_none()
        if kb_doc is not None:
            kb_doc.google_doc_id = file_id
            await db.commit()

    return {
        "file_id": file_id,
        "name": doc_name,
        "web_view_link": web_view_link,
        "kb_doc_id": kb_doc_id,
    }


async def append_text_to_google_doc(
    db: AsyncSession,
    user: User,
    file_id: str,
    text: str,
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {
        "Authorization": f"Bearer {oauth['access_token']}",
        "Content-Type": "application/json",
    }
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(
            f"{GOOGLE_DOCS_API}/{file_id}:batchUpdate",
            headers=headers,
            json={
                "requests": [
                    {
                        "insertText": {
                            "endOfSegmentLocation": {},
                            "text": text,
                        }
                    }
                ]
            },
        )
        if resp.status_code == 404:
            raise GooglyError(status_code=404, detail="Google Doc not found", code="GOOGLE_DOC_NOT_FOUND")
        if resp.status_code >= 400:
            raise GooglyError(
                status_code=502,
                detail=f"Google Docs append failed ({resp.status_code}): {resp.text[:300]}",
                code="GOOGLE_DOCS_ERROR",
            )
    return {"file_id": file_id, "appended": True}


def _raise_google_api_error(resp: httpx.Response, *, service: str, not_found_detail: str, error_code: str) -> None:
    if resp.status_code == 401:
        raise GooglyError(
            status_code=401,
            detail=f"{service} rejected the OAuth token. Please reconnect Google Workspace in Integrations.",
            code="GOOGLE_AUTH_REVOKED",
        )
    if resp.status_code == 403:
        text_lower = resp.text.lower()
        if "insufficient" in text_lower or "scope" in text_lower or "permission" in text_lower:
            raise GooglyError(
                status_code=403,
                detail=(
                    f"Insufficient permissions for {service}. Please click "
                    "'Reconnect with Full Workspace Scopes' in Integrations."
                ),
                code="GOOGLE_SCOPE_INSUFFICIENT",
            )
        raise GooglyError(
            status_code=403,
            detail=f"{service} access denied (403): {resp.text[:300]}",
            code=error_code,
        )
    if resp.status_code == 404:
        raise GooglyError(
            status_code=404,
            detail=not_found_detail,
            code=f"{error_code}_NOT_FOUND",
        )
    if resp.status_code >= 400:
        raise GooglyError(
            status_code=502,
            detail=f"{service} API error ({resp.status_code}): {resp.text[:300]}",
            code=error_code,
        )


async def _list_drive_files_by_mime(
    db: AsyncSession,
    user: User,
    *,
    mime_type: str,
    default_name: str,
    fallback_url_template: str,
    q: str | None = None,
    page_size: int = 20,
) -> list[dict[str, Any]]:
    oauth = await ensure_valid_google_oauth(db, user)
    query_parts = [
        f"mimeType='{mime_type}'",
        "trashed=false",
    ]
    if q and q.strip():
        escaped = q.strip().replace("\\", "\\\\").replace("'", "\\'")
        query_parts.append(f"(name contains '{escaped}' or fullText contains '{escaped}')")

    params = {
        "q": " and ".join(query_parts),
        "pageSize": min(max(page_size, 1), 100),
        "fields": "files(id,name,webViewLink,modifiedTime)",
        "orderBy": "modifiedTime desc",
        "supportsAllDrives": "true",
        "includeItemsFromAllDrives": "true",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(
            f"{GOOGLE_DRIVE_API}/files",
            params=params,
            headers={"Authorization": f"Bearer {oauth['access_token']}"},
        )
        _raise_google_api_error(
            resp,
            service="Google Drive",
            not_found_detail="Google Drive resource not found",
            error_code="GOOGLE_DRIVE_ERROR",
        )
        files = resp.json().get("files", [])

    file_ids = [f["id"] for f in files if f.get("id")]
    linked_map: dict[str, str] = {}
    if file_ids:
        kb_res = await db.execute(
            select(KbDocument.google_doc_id, KbDocument.id).where(
                KbDocument.google_doc_id.in_(file_ids)
            )
        )
        for gdoc_id, kb_id in kb_res.all():
            if gdoc_id:
                linked_map[gdoc_id] = kb_id

    return [
        {
            "file_id": f["id"],
            "name": f.get("name", default_name),
            "web_view_link": f.get("webViewLink") or fallback_url_template.format(id=f["id"]),
            "modified_time": f.get("modifiedTime"),
            "linked_kb_id": linked_map.get(f["id"]),
        }
        for f in files
    ]


# --- Google Docs Upgrades (Update & Sync All) ---


async def update_google_doc(
    db: AsyncSession,
    user: User,
    file_id: str,
    content_text: str | None = None,
    replace_text: str | None = None,
    with_text: str | None = None,
    match_case: bool = False,
) -> dict[str, Any]:
    if content_text is None and not replace_text:
        raise GooglyError(
            status_code=422,
            detail="Provide either 'content_text' (full body replacement) or 'replace_text' (find & replace).",
            code="INVALID_DOC_UPDATE_REQUEST",
        )

    oauth = await ensure_valid_google_oauth(db, user)
    headers = {
        "Authorization": f"Bearer {oauth['access_token']}",
        "Content-Type": "application/json",
    }

    occurrences_changed = 0
    mode = "replace_body" if content_text is not None else "replace_all_text"

    async with httpx.AsyncClient(timeout=25.0) as client:
        if content_text is not None:
            doc_resp = await client.get(f"{GOOGLE_DOCS_API}/{file_id}", headers=headers)
            _raise_google_api_error(
                doc_resp,
                service="Google Docs",
                not_found_detail="Google Doc not found",
                error_code="GOOGLE_DOCS_ERROR",
            )
            doc_json = doc_resp.json()
            body_content = (doc_json.get("body") or {}).get("content") or []
            end_index = 1
            if body_content:
                end_index = int(body_content[-1].get("endIndex") or 1)

            requests_payload: list[dict[str, Any]] = []
            if end_index > 2:
                requests_payload.append(
                    {
                        "deleteContentRange": {
                            "range": {
                                "startIndex": 1,
                                "endIndex": end_index - 1,
                            }
                        }
                    }
                )
            if content_text:
                requests_payload.append(
                    {
                        "insertText": {
                            "location": {"index": 1},
                            "text": content_text,
                        }
                    }
                )

            if requests_payload:
                upd_resp = await client.post(
                    f"{GOOGLE_DOCS_API}/{file_id}:batchUpdate",
                    headers=headers,
                    json={"requests": requests_payload},
                )
                _raise_google_api_error(
                    upd_resp,
                    service="Google Docs",
                    not_found_detail="Google Doc not found",
                    error_code="GOOGLE_DOCS_ERROR",
                )

        if replace_text:
            rep_resp = await client.post(
                f"{GOOGLE_DOCS_API}/{file_id}:batchUpdate",
                headers=headers,
                json={
                    "requests": [
                        {
                            "replaceAllText": {
                                "containsText": {
                                    "text": replace_text,
                                    "matchCase": bool(match_case),
                                },
                                "replaceText": with_text or "",
                            }
                        }
                    ]
                },
            )
            _raise_google_api_error(
                rep_resp,
                service="Google Docs",
                not_found_detail="Google Doc not found",
                error_code="GOOGLE_DOCS_ERROR",
            )
            rep_data = rep_resp.json()
            replies = rep_data.get("replies") or []
            if replies and isinstance(replies[0], dict):
                occurrences_changed = int(
                    (replies[0].get("replaceAllText") or {}).get("occurrencesChanged") or 0
                )
            if content_text is not None:
                mode = "replace_body_and_text"

    return {
        "file_id": file_id,
        "updated": True,
        "mode": mode,
        "occurrences_changed": occurrences_changed,
        "web_view_link": f"https://docs.google.com/document/d/{file_id}/edit",
    }


async def sync_all_linked_google_docs(
    db: AsyncSession,
    user: User,
) -> dict[str, Any]:
    # Ensure OAuth is valid upfront before iterating
    await ensure_valid_google_oauth(db, user)

    res = await db.execute(
        select(KbDocument).where(KbDocument.google_doc_id.is_not(None))
    )
    linked_docs = list(res.scalars().all())

    updated: list[dict[str, Any]] = []
    unchanged: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []

    for doc in linked_docs:
        file_id = (doc.google_doc_id or "").strip()
        if not file_id:
            continue
        try:
            source_url = doc.source_path or ""
            doc_tags = set(doc.tags or [])
            if "google-sheet" in doc_tags or "/spreadsheets/" in source_url:
                sheet = await read_google_sheet(db, user, file_id)
                new_title = sheet["title"]
                new_content_md = _format_sheet_kb_markdown(sheet)
                new_link = sheet["web_view_link"]
                note_label = "Google Sheet"
            elif "google-slides" in doc_tags or "/presentation/" in source_url:
                deck = await read_google_presentation(db, user, file_id)
                new_title = deck["title"]
                new_content_md = deck["content_md"]
                new_link = deck["web_view_link"]
                note_label = "Google Slides"
            else:
                gdoc = await read_google_doc_markdown(db, user, file_id)
                new_title = gdoc["name"]
                new_content_md = gdoc["content_md"]
                new_link = gdoc["web_view_link"]
                note_label = "Google Doc"

            content_changed = (new_content_md or "").strip() != (doc.content_md or "").strip()
            title_changed = (new_title or "").strip() != (doc.title or "").strip()

            if content_changed or title_changed:
                saved = await update_kb_document(
                    db,
                    doc=doc,
                    user=user,
                    title=new_title,
                    content_md=new_content_md,
                    source_path=new_link,
                    change_note=f"Synced update from {note_label} ({file_id})",
                    direct=True,
                )
                updated.append(
                    {
                        "kb_doc_id": saved.id,
                        "slug": saved.slug,
                        "title": saved.title,
                        "file_id": file_id,
                        "version": saved.version,
                    }
                )
            else:
                unchanged.append(
                    {
                        "kb_doc_id": doc.id,
                        "slug": doc.slug,
                        "title": doc.title,
                        "file_id": file_id,
                    }
                )
        except Exception as exc:
            detail = exc.detail if isinstance(exc, GooglyError) else str(exc)
            errors.append(
                {
                    "kb_doc_id": doc.id,
                    "slug": doc.slug,
                    "title": doc.title,
                    "file_id": file_id,
                    "error": detail,
                }
            )

    return {
        "checked": len(linked_docs),
        "updated": updated,
        "unchanged": unchanged,
        "errors": errors,
    }


# --- Google Sheets ---


def _quote_sheet_title(sheet_title: str) -> str:
    cleaned = (sheet_title or "Sheet1").strip() or "Sheet1"
    escaped = cleaned.replace("'", "''")
    return f"'{escaped}'"


def _rows_to_markdown_table(values: list[list[Any]]) -> str:
    if not values:
        return "_(Empty sheet range)_"

    str_rows = [[str(cell) if cell is not None else "" for cell in row] for row in values]
    col_count = max((len(r) for r in str_rows), default=0)
    if col_count == 0:
        return "_(Empty sheet range)_"

    def _fmt_cell(val: str) -> str:
        return val.replace("|", "\\|").replace("\r\n", "<br>").replace("\n", "<br>").strip()

    normalized = [
        [_fmt_cell(row[i]) if i < len(row) else "" for i in range(col_count)]
        for row in str_rows
    ]
    header = normalized[0]
    body = normalized[1:]
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for row in body:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def _format_sheet_kb_markdown(sheet: dict[str, Any]) -> str:
    title = sheet.get("title") or "Google Sheet"
    tabs_included = sheet.get("tabs_included") or []
    rng = sheet.get("range") or "A1:Z200"
    table_md = sheet.get("markdown_table") or "_(Empty sheet range)_"
    if len(tabs_included) > 1:
        return f"# {title}\n\n_Tabs: {', '.join(tabs_included)}_\n\n{table_md}".strip()
    return f"# {title}\n\n_Range: `{rng}`_\n\n{table_md}".strip()


async def list_google_sheets(
    db: AsyncSession,
    user: User,
    q: str | None = None,
    page_size: int = 20,
) -> list[dict[str, Any]]:
    return await _list_drive_files_by_mime(
        db,
        user,
        mime_type="application/vnd.google-apps.spreadsheet",
        default_name="Untitled Spreadsheet",
        fallback_url_template="https://docs.google.com/spreadsheets/d/{id}/edit",
        q=q,
        page_size=page_size,
    )


async def read_google_sheet(
    db: AsyncSession,
    user: User,
    spreadsheet_id: str,
    range_a1: str | None = None,
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {"Authorization": f"Bearer {oauth['access_token']}"}

    async with httpx.AsyncClient(timeout=25.0) as client:
        meta_resp = await client.get(
            f"{GOOGLE_SHEETS_API}/{spreadsheet_id}",
            params={
                "fields": "spreadsheetId,spreadsheetUrl,properties(title),sheets(properties(sheetId,title,gridProperties(rowCount,columnCount)))"
            },
            headers=headers,
        )
        _raise_google_api_error(
            meta_resp,
            service="Google Sheets",
            not_found_detail="Google Sheet not found",
            error_code="GOOGLE_SHEETS_ERROR",
        )
        meta = meta_resp.json()

        sheets_meta: list[dict[str, Any]] = []
        for s in meta.get("sheets") or []:
            props = s.get("properties") or {}
            grid = props.get("gridProperties") or {}
            sheets_meta.append(
                {
                    "sheet_id": props.get("sheetId"),
                    "title": props.get("title", "Sheet1"),
                    "row_count": grid.get("rowCount"),
                    "column_count": grid.get("columnCount"),
                }
            )

        explicit_range = (range_a1 or "").strip()
        tabs_included: list[str] = []

        if explicit_range or len(sheets_meta) <= 1:
            effective_range = explicit_range or (
                f"{_quote_sheet_title(sheets_meta[0]['title'] if sheets_meta else 'Sheet1')}!A1:Z200"
            )
            val_resp = await client.get(
                f"{GOOGLE_SHEETS_API}/{spreadsheet_id}/values/{quote(effective_range, safe='')}",
                headers=headers,
            )
            _raise_google_api_error(
                val_resp,
                service="Google Sheets",
                not_found_detail="Google Sheet range not found",
                error_code="GOOGLE_SHEETS_ERROR",
            )
            val_data = val_resp.json()
            raw_values = val_data.get("values") or []
            values = [[str(c) if c is not None else "" for c in row] for row in raw_values]
            col_count = max((len(r) for r in values), default=0)
            result_range = val_data.get("range") or effective_range
            markdown_table = _rows_to_markdown_table(values)
            if sheets_meta:
                tabs_included = [sheets_meta[0]["title"]]
        else:
            target_sheets = sheets_meta[:20]
            tab_ranges = [f"{_quote_sheet_title(s['title'])}!A1:Z200" for s in target_sheets]
            batch_resp = await client.get(
                f"{GOOGLE_SHEETS_API}/{spreadsheet_id}/values:batchGet",
                params=[("ranges", rng) for rng in tab_ranges],
                headers=headers,
            )
            value_ranges: list[dict[str, Any]] = []
            if batch_resp.status_code == 200:
                value_ranges = (batch_resp.json().get("valueRanges") or [])
            else:
                for rng in tab_ranges:
                    single_resp = await client.get(
                        f"{GOOGLE_SHEETS_API}/{spreadsheet_id}/values/{quote(rng, safe='')}",
                        headers=headers,
                    )
                    if single_resp.status_code == 200:
                        value_ranges.append(single_resp.json())
                    else:
                        value_ranges.append({"range": rng, "values": []})

            tab_sections: list[str] = []
            first_nonempty_values: list[list[str]] | None = None
            first_values: list[list[str]] = []
            first_range = tab_ranges[0]

            for idx, s in enumerate(target_sheets):
                tab_title = str(s["title"])
                tabs_included.append(tab_title)
                vr = value_ranges[idx] if idx < len(value_ranges) else {}
                raw_vr_vals = vr.get("values") or []
                tab_vals = [[str(c) if c is not None else "" for c in row] for row in raw_vr_vals]
                if idx == 0:
                    first_values = tab_vals
                    first_range = vr.get("range") or tab_ranges[0]
                if first_nonempty_values is None and tab_vals:
                    first_nonempty_values = tab_vals
                tab_sections.append(f"## {tab_title}\n\n{_rows_to_markdown_table(tab_vals)}")

            values = first_nonempty_values if first_nonempty_values is not None else first_values
            col_count = max((len(r) for r in values), default=0)
            result_range = first_range
            markdown_table = "\n\n---\n\n".join(tab_sections).strip()

    title = (meta.get("properties") or {}).get("title") or "Untitled Spreadsheet"
    web_view_link = (
        meta.get("spreadsheetUrl")
        or f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
    )

    return {
        "spreadsheet_id": meta.get("spreadsheetId", spreadsheet_id),
        "title": title,
        "web_view_link": web_view_link,
        "sheets": sheets_meta,
        "tabs_included": tabs_included,
        "range": result_range,
        "values": values,
        "row_count": len(values),
        "col_count": col_count,
        "markdown_table": markdown_table,
    }


async def create_google_sheet(
    db: AsyncSession,
    user: User,
    title: str,
    headers: list[str] | None = None,
    rows: list[list[Any]] | None = None,
    sheet_title: str = "Sheet1",
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    req_headers = {
        "Authorization": f"Bearer {oauth['access_token']}",
        "Content-Type": "application/json",
    }
    clean_title = (title or "").strip() or "Googly Spreadsheet"
    clean_sheet_title = (sheet_title or "").strip() or "Sheet1"

    async with httpx.AsyncClient(timeout=25.0) as client:
        create_resp = await client.post(
            GOOGLE_SHEETS_API,
            headers=req_headers,
            json={
                "properties": {"title": clean_title},
                "sheets": [{"properties": {"title": clean_sheet_title}}],
            },
        )
        _raise_google_api_error(
            create_resp,
            service="Google Sheets",
            not_found_detail="Failed to create Google Sheet",
            error_code="GOOGLE_SHEETS_CREATE_FAILED",
        )
        created = create_resp.json()
        spreadsheet_id = created.get("spreadsheetId")
        if not spreadsheet_id:
            raise GooglyError(
                status_code=502,
                detail="Google Sheets API did not return a spreadsheetId",
                code="GOOGLE_SHEETS_CREATE_FAILED",
            )

        initial_values: list[list[Any]] = []
        if headers:
            initial_values.append([str(h) for h in headers])
        if rows:
            for r in rows:
                initial_values.append(["" if c is None else c for c in r])

        rows_written = 0
        if initial_values:
            target_range = f"{_quote_sheet_title(clean_sheet_title)}!A1"
            append_resp = await client.post(
                f"{GOOGLE_SHEETS_API}/{spreadsheet_id}/values/{quote(target_range, safe='')}:append",
                params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
                headers=req_headers,
                json={"values": initial_values},
            )
            _raise_google_api_error(
                append_resp,
                service="Google Sheets",
                not_found_detail="Created Google Sheet not found when writing rows",
                error_code="GOOGLE_SHEETS_ERROR",
            )
            rows_written = len(initial_values)

    web_view_link = (
        created.get("spreadsheetUrl")
        or f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/edit"
    )
    return {
        "spreadsheet_id": spreadsheet_id,
        "file_id": spreadsheet_id,
        "title": (created.get("properties") or {}).get("title") or clean_title,
        "sheet_title": clean_sheet_title,
        "web_view_link": web_view_link,
        "rows_written": rows_written,
    }


async def append_google_sheet_rows(
    db: AsyncSession,
    user: User,
    spreadsheet_id: str,
    range_a1: str,
    rows: list[list[Any]],
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {
        "Authorization": f"Bearer {oauth['access_token']}",
        "Content-Type": "application/json",
    }
    target_range = (range_a1 or "Sheet1!A1").strip() or "Sheet1!A1"

    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.post(
            f"{GOOGLE_SHEETS_API}/{spreadsheet_id}/values/{quote(target_range, safe='')}:append",
            params={"valueInputOption": "USER_ENTERED", "insertDataOption": "INSERT_ROWS"},
            headers=headers,
            json={"values": rows},
        )
        _raise_google_api_error(
            resp,
            service="Google Sheets",
            not_found_detail="Google Sheet not found",
            error_code="GOOGLE_SHEETS_ERROR",
        )
        data = resp.json()

    updates = data.get("updates") or {}
    return {
        "spreadsheet_id": spreadsheet_id,
        "updated_range": updates.get("updatedRange") or target_range,
        "updated_rows": int(updates.get("updatedRows") or len(rows)),
        "updated_cells": int(updates.get("updatedCells") or 0),
    }


async def update_google_sheet_values(
    db: AsyncSession,
    user: User,
    spreadsheet_id: str,
    range_a1: str,
    values: list[list[Any]],
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {
        "Authorization": f"Bearer {oauth['access_token']}",
        "Content-Type": "application/json",
    }
    target_range = (range_a1 or "Sheet1!A1").strip() or "Sheet1!A1"

    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.put(
            f"{GOOGLE_SHEETS_API}/{spreadsheet_id}/values/{quote(target_range, safe='')}",
            params={"valueInputOption": "USER_ENTERED"},
            headers=headers,
            json={"values": values},
        )
        _raise_google_api_error(
            resp,
            service="Google Sheets",
            not_found_detail="Google Sheet not found",
            error_code="GOOGLE_SHEETS_ERROR",
        )
        data = resp.json()

    return {
        "spreadsheet_id": spreadsheet_id,
        "updated_range": data.get("updatedRange") or target_range,
        "updated_rows": int(data.get("updatedRows") or len(values)),
        "updated_columns": int(data.get("updatedColumns") or 0),
        "updated_cells": int(data.get("updatedCells") or 0),
    }


async def import_google_sheet_to_kb(
    db: AsyncSession,
    user: User,
    spreadsheet_id: str,
    range_a1: str | None = None,
    category: str = "Event Operations",
    evidence_tag: str = "organizer_provided",
    tags: list[str] | None = None,
    event_space_id: str | None = None,
) -> KbDocument:
    sheet = await read_google_sheet(db, user, spreadsheet_id, range_a1=range_a1)
    content_md = _format_sheet_kb_markdown(sheet)
    effective_tags = list(dict.fromkeys([*(tags or []), "google-sheet"]))

    existing_res = await db.execute(
        select(KbDocument).where(KbDocument.google_doc_id == spreadsheet_id)
    )
    existing = existing_res.scalar_one_or_none()
    if existing is not None:
        return await update_kb_document(
            db,
            doc=existing,
            user=user,
            title=sheet["title"],
            category=category,
            evidence_tag=evidence_tag,
            content_md=content_md,
            tags=list(dict.fromkeys([*existing.tags, *effective_tags])),
            source_path=sheet["web_view_link"],
            event_space_id=event_space_id,
            update_space=event_space_id is not None,
            change_note=f"Synced from Google Sheet ({spreadsheet_id})",
            direct=True,
        )

    return await create_kb_document(
        db,
        user=user,
        title=sheet["title"],
        content_md=content_md,
        category=category,
        evidence_tag=evidence_tag,
        status="published" if user.is_admin else "pending_review",
        tags=effective_tags,
        source_path=sheet["web_view_link"],
        google_doc_id=spreadsheet_id,
        event_space_id=event_space_id,
        change_note=f"Imported from Google Sheet ({spreadsheet_id})",
    )


# --- Google Slides / Presentations ---


def _extract_text_from_text_content(text_content: dict[str, Any] | None) -> str:
    if not text_content:
        return ""
    parts: list[str] = []
    for te in text_content.get("textElements") or []:
        text_run = te.get("textRun")
        if text_run and text_run.get("content"):
            parts.append(str(text_run["content"]))
    return "".join(parts).strip()


def _extract_table_markdown_from_slide(table: dict[str, Any]) -> str:
    rows: list[list[str]] = []
    for tr in table.get("tableRows") or []:
        row_cells: list[str] = []
        for cell in tr.get("tableCells") or []:
            row_cells.append(_extract_text_from_text_content(cell.get("text")))
        if any(row_cells):
            rows.append(row_cells)
    return _rows_to_markdown_table(rows) if rows else ""


async def list_google_slides(
    db: AsyncSession,
    user: User,
    q: str | None = None,
    page_size: int = 20,
) -> list[dict[str, Any]]:
    return await _list_drive_files_by_mime(
        db,
        user,
        mime_type="application/vnd.google-apps.presentation",
        default_name="Untitled Presentation",
        fallback_url_template="https://docs.google.com/presentation/d/{id}/edit",
        q=q,
        page_size=page_size,
    )


async def read_google_presentation(
    db: AsyncSession,
    user: User,
    presentation_id: str,
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {"Authorization": f"Bearer {oauth['access_token']}"}

    async with httpx.AsyncClient(timeout=25.0) as client:
        resp = await client.get(
            f"{GOOGLE_SLIDES_API}/{presentation_id}",
            headers=headers,
        )
        _raise_google_api_error(
            resp,
            service="Google Slides",
            not_found_detail="Google Slides presentation not found",
            error_code="GOOGLE_SLIDES_ERROR",
        )
        pres = resp.json()

    deck_title = pres.get("title") or "Untitled Presentation"
    slides_out: list[dict[str, Any]] = []
    md_sections: list[str] = [f"# {deck_title}"]

    for idx, slide in enumerate(pres.get("slides") or [], start=1):
        object_id = slide.get("objectId") or f"slide_{idx}"
        slide_title = ""
        body_texts: list[str] = []

        for elem in slide.get("pageElements") or []:
            shape = elem.get("shape")
            if shape:
                text = _extract_text_from_text_content(shape.get("text"))
                if not text:
                    continue
                placeholder_type = (shape.get("placeholder") or {}).get("type", "")
                if placeholder_type in {"TITLE", "CENTERED_TITLE"} and not slide_title:
                    slide_title = text.replace("\n", " ").strip()
                else:
                    body_texts.append(text)
            table = elem.get("table")
            if table:
                table_md = _extract_table_markdown_from_slide(table)
                if table_md:
                    body_texts.append(table_md)

        if not slide_title and body_texts:
            first_line = body_texts[0].splitlines()[0].strip()
            if len(first_line) <= 120:
                slide_title = first_line

        speaker_notes = ""
        notes_page = (slide.get("slideProperties") or {}).get("notesPage") or {}
        speaker_notes_id = (notes_page.get("notesProperties") or {}).get("speakerNotesObjectId")
        note_parts: list[str] = []
        for ne in notes_page.get("pageElements") or []:
            ne_shape = ne.get("shape")
            if not ne_shape:
                continue
            is_notes_target = (
                (speaker_notes_id and ne.get("objectId") == speaker_notes_id)
                or (ne_shape.get("placeholder") or {}).get("type") == "BODY"
            )
            if is_notes_target:
                nt = _extract_text_from_text_content(ne_shape.get("text"))
                if nt:
                    note_parts.append(nt)
        speaker_notes = "\n".join(note_parts).strip()

        slides_out.append(
            {
                "slide_number": idx,
                "object_id": object_id,
                "title": slide_title or f"Slide {idx}",
                "body_texts": body_texts,
                "speaker_notes": speaker_notes,
            }
        )

        heading = f"## Slide {idx}: {slide_title}" if slide_title else f"## Slide {idx}"
        slide_md_lines = [heading]
        for bt in body_texts:
            if bt.strip() == slide_title:
                continue
            slide_md_lines.append(bt)
        if speaker_notes:
            quoted_notes = "\n".join(f"> {line}" for line in speaker_notes.splitlines())
            slide_md_lines.append(f"> **Speaker Notes:**\n{quoted_notes}")
        md_sections.append("\n\n".join(slide_md_lines))

    web_view_link = f"https://docs.google.com/presentation/d/{presentation_id}/edit"
    return {
        "presentation_id": pres.get("presentationId", presentation_id),
        "title": deck_title,
        "web_view_link": web_view_link,
        "slide_count": len(slides_out),
        "slides": slides_out,
        "content_md": "\n\n---\n\n".join(md_sections).strip(),
    }


async def create_google_presentation(
    db: AsyncSession,
    user: User,
    title: str,
    slides: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {
        "Authorization": f"Bearer {oauth['access_token']}",
        "Content-Type": "application/json",
    }
    clean_title = (title or "").strip() or "Googly Presentation"

    async with httpx.AsyncClient(timeout=30.0) as client:
        create_resp = await client.post(
            GOOGLE_SLIDES_API,
            headers=headers,
            json={"title": clean_title},
        )
        _raise_google_api_error(
            create_resp,
            service="Google Slides",
            not_found_detail="Failed to create Google Slides presentation",
            error_code="GOOGLE_SLIDES_CREATE_FAILED",
        )
        created = create_resp.json()
        presentation_id = created.get("presentationId")
        if not presentation_id:
            raise GooglyError(
                status_code=502,
                detail="Google Slides API did not return a presentationId",
                code="GOOGLE_SLIDES_CREATE_FAILED",
            )

        default_slide_ids = [
            s.get("objectId") for s in (created.get("slides") or []) if s.get("objectId")
        ]

        slide_specs = slides or []
        created_slide_notes: list[tuple[str, str]] = []
        if slide_specs:
            batch_requests: list[dict[str, Any]] = []
            for idx, spec in enumerate(slide_specs, start=1):
                suffix = secrets.token_hex(4)
                slide_id = f"googly_s{idx}_{suffix}"
                title_id = f"{slide_id}_title"
                body_id = f"{slide_id}_body"

                batch_requests.append(
                    {
                        "createSlide": {
                            "objectId": slide_id,
                            "slideLayoutReference": {"predefinedLayout": "TITLE_AND_BODY"},
                            "placeholderIdMappings": [
                                {
                                    "layoutPlaceholder": {"type": "TITLE", "index": 0},
                                    "objectId": title_id,
                                },
                                {
                                    "layoutPlaceholder": {"type": "BODY", "index": 0},
                                    "objectId": body_id,
                                },
                            ],
                        }
                    }
                )
                s_title = str(spec.get("title") or "").strip()
                s_body = str(spec.get("body") or "").strip()
                s_notes = str(spec.get("notes") or spec.get("speaker_notes") or "").strip()

                if s_title:
                    batch_requests.append(
                        {"insertText": {"objectId": title_id, "text": s_title}}
                    )
                if s_body:
                    batch_requests.append(
                        {"insertText": {"objectId": body_id, "text": s_body}}
                    )
                if s_notes:
                    created_slide_notes.append((slide_id, s_notes))

            # Remove the default initial blank slide after creating requested slides
            for old_id in default_slide_ids:
                batch_requests.append({"deleteObject": {"objectId": old_id}})

            upd_resp = await client.post(
                f"{GOOGLE_SLIDES_API}/{presentation_id}:batchUpdate",
                headers=headers,
                json={"requests": batch_requests},
            )
            _raise_google_api_error(
                upd_resp,
                service="Google Slides",
                not_found_detail="Google Slides presentation not found during batchUpdate",
                error_code="GOOGLE_SLIDES_ERROR",
            )

            # Populate speaker notes if requested
            if created_slide_notes:
                get_resp = await client.get(
                    f"{GOOGLE_SLIDES_API}/{presentation_id}",
                    params={
                        "fields": "slides(objectId,slideProperties(notesPage(notesProperties(speakerNotesObjectId))))"
                    },
                    headers=headers,
                )
                if get_resp.status_code == 200:
                    notes_id_map: dict[str, str] = {}
                    for sl in get_resp.json().get("slides") or []:
                        sid = sl.get("objectId")
                        sn_id = (
                            ((sl.get("slideProperties") or {}).get("notesPage") or {}).get(
                                "notesProperties"
                            )
                            or {}
                        ).get("speakerNotesObjectId")
                        if sid and sn_id:
                            notes_id_map[sid] = sn_id
                    note_reqs = [
                        {"insertText": {"objectId": notes_id_map[sid], "text": notes_text}}
                        for sid, notes_text in created_slide_notes
                        if sid in notes_id_map
                    ]
                    if note_reqs:
                        await client.post(
                            f"{GOOGLE_SLIDES_API}/{presentation_id}:batchUpdate",
                            headers=headers,
                            json={"requests": note_reqs},
                        )

    return {
        "presentation_id": presentation_id,
        "file_id": presentation_id,
        "title": created.get("title") or clean_title,
        "web_view_link": f"https://docs.google.com/presentation/d/{presentation_id}/edit",
        "slides_created": len(slide_specs) if slide_specs else len(default_slide_ids),
    }


async def add_slide_to_presentation(
    db: AsyncSession,
    user: User,
    presentation_id: str,
    title: str,
    body: str = "",
    speaker_notes: str = "",
) -> dict[str, Any]:
    oauth = await ensure_valid_google_oauth(db, user)
    headers = {
        "Authorization": f"Bearer {oauth['access_token']}",
        "Content-Type": "application/json",
    }

    suffix = secrets.token_hex(5)
    slide_id = f"googly_slide_{suffix}"
    title_id = f"{slide_id}_title"
    body_id = f"{slide_id}_body"

    batch_requests: list[dict[str, Any]] = [
        {
            "createSlide": {
                "objectId": slide_id,
                "slideLayoutReference": {"predefinedLayout": "TITLE_AND_BODY"},
                "placeholderIdMappings": [
                    {
                        "layoutPlaceholder": {"type": "TITLE", "index": 0},
                        "objectId": title_id,
                    },
                    {
                        "layoutPlaceholder": {"type": "BODY", "index": 0},
                        "objectId": body_id,
                    },
                ],
            }
        }
    ]
    if title and title.strip():
        batch_requests.append({"insertText": {"objectId": title_id, "text": title.strip()}})
    if body and body.strip():
        batch_requests.append({"insertText": {"objectId": body_id, "text": body.strip()}})

    notes_added = False
    async with httpx.AsyncClient(timeout=25.0) as client:
        upd_resp = await client.post(
            f"{GOOGLE_SLIDES_API}/{presentation_id}:batchUpdate",
            headers=headers,
            json={"requests": batch_requests},
        )
        _raise_google_api_error(
            upd_resp,
            service="Google Slides",
            not_found_detail="Google Slides presentation not found",
            error_code="GOOGLE_SLIDES_ERROR",
        )

        if speaker_notes and speaker_notes.strip():
            get_resp = await client.get(
                f"{GOOGLE_SLIDES_API}/{presentation_id}",
                params={
                    "fields": "slides(objectId,slideProperties(notesPage(notesProperties(speakerNotesObjectId))))"
                },
                headers=headers,
            )
            if get_resp.status_code == 200:
                speaker_notes_id = None
                for sl in get_resp.json().get("slides") or []:
                    if sl.get("objectId") == slide_id:
                        speaker_notes_id = (
                            ((sl.get("slideProperties") or {}).get("notesPage") or {}).get(
                                "notesProperties"
                            )
                            or {}
                        ).get("speakerNotesObjectId")
                        break
                if speaker_notes_id:
                    notes_resp = await client.post(
                        f"{GOOGLE_SLIDES_API}/{presentation_id}:batchUpdate",
                        headers=headers,
                        json={
                            "requests": [
                                {
                                    "insertText": {
                                        "objectId": speaker_notes_id,
                                        "text": speaker_notes.strip(),
                                    }
                                }
                            ]
                        },
                    )
                    if notes_resp.status_code < 400:
                        notes_added = True

    return {
        "presentation_id": presentation_id,
        "slide_object_id": slide_id,
        "title": title.strip() if title else "",
        "added": True,
        "notes_added": notes_added,
        "web_view_link": f"https://docs.google.com/presentation/d/{presentation_id}/edit",
    }


async def import_google_presentation_to_kb(
    db: AsyncSession,
    user: User,
    presentation_id: str,
    category: str = "Event Operations",
    evidence_tag: str = "organizer_provided",
    tags: list[str] | None = None,
    event_space_id: str | None = None,
) -> KbDocument:
    deck = await read_google_presentation(db, user, presentation_id)
    effective_tags = list(dict.fromkeys([*(tags or []), "google-slides"]))

    existing_res = await db.execute(
        select(KbDocument).where(KbDocument.google_doc_id == presentation_id)
    )
    existing = existing_res.scalar_one_or_none()
    if existing is not None:
        return await update_kb_document(
            db,
            doc=existing,
            user=user,
            title=deck["title"],
            category=category,
            evidence_tag=evidence_tag,
            content_md=deck["content_md"],
            tags=list(dict.fromkeys([*existing.tags, *effective_tags])),
            source_path=deck["web_view_link"],
            event_space_id=event_space_id,
            update_space=event_space_id is not None,
            change_note=f"Synced from Google Slides ({presentation_id})",
            direct=True,
        )

    return await create_kb_document(
        db,
        user=user,
        title=deck["title"],
        content_md=deck["content_md"],
        category=category,
        evidence_tag=evidence_tag,
        status="published" if user.is_admin else "pending_review",
        tags=effective_tags,
        source_path=deck["web_view_link"],
        google_doc_id=presentation_id,
        event_space_id=event_space_id,
        change_note=f"Imported from Google Slides ({presentation_id})",
    )


# --- Freshness: pick up edits to linked Google files before they are used ---

_FRESH_SEEN: dict[str, tuple[float, str | None]] = {}
_FRESH_LOCK = asyncio.Lock()
_FRESH_MAX_AGE_SECONDS = 45.0


async def _drive_modified_time(oauth: dict[str, Any], file_id: str) -> str | None:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"https://www.googleapis.com/drive/v3/files/{quote(file_id, safe='')}",
            params={"fields": "modifiedTime", "supportsAllDrives": "true"},
            headers={"Authorization": f"Bearer {oauth['access_token']}"},
        )
    if resp.status_code != 200:
        return None
    return resp.json().get("modifiedTime")


async def refresh_linked_docs(db: AsyncSession, user: User) -> int:
    """Re-sync linked Google docs that changed in Drive. Cheap and best-effort.

    Checks each linked file's modifiedTime (throttled per file) and re-imports only
    when Google reports a newer version. Never raises.
    """
    import time

    try:
        if not workspace_service_account() and not user.google_oauth_tokens_enc:
            return 0
        async with _FRESH_LOCK:
            res = await db.execute(
                select(KbDocument).where(KbDocument.google_doc_id.is_not(None))
            )
            linked = list(res.scalars().all())
            if not linked:
                return 0
            oauth = await ensure_valid_google_oauth(db, user)
            refreshed = 0
            for doc in linked:
                file_id = (doc.google_doc_id or "").strip()
                if not file_id:
                    continue
                now = time.monotonic()
                seen = _FRESH_SEEN.get(file_id)
                if seen and now - seen[0] < _FRESH_MAX_AGE_SECONDS:
                    continue
                try:
                    modified = await _drive_modified_time(oauth, file_id)
                    _FRESH_SEEN[file_id] = (now, modified)
                    if seen and modified is not None and modified == seen[1]:
                        continue
                    source_url = doc.source_path or ""
                    tags = set(doc.tags or [])
                    if "google-sheet" in tags or "/spreadsheets/" in source_url:
                        sheet = await read_google_sheet(db, user, file_id)
                        title, content = sheet["title"], _format_sheet_kb_markdown(sheet)
                        link = sheet["web_view_link"]
                    elif "google-slides" in tags or "/presentation/" in source_url:
                        deck = await read_google_presentation(db, user, file_id)
                        title, content = deck["title"], deck["content_md"]
                        link = deck["web_view_link"]
                    else:
                        gdoc = await read_google_doc_markdown(db, user, file_id)
                        title, content = gdoc["name"], gdoc["content_md"]
                        link = gdoc["web_view_link"]
                    if (content or "").strip() != (doc.content_md or "").strip() or (
                        (title or "").strip() != (doc.title or "").strip()
                    ):
                        await update_kb_document(
                            db,
                            doc=doc,
                            user=user,
                            title=title,
                            content_md=content,
                            source_path=link,
                            change_note=f"Auto-synced from Google ({file_id})",
                            direct=True,
                        )
                        refreshed += 1
                except Exception:
                    continue
            return refreshed
    except Exception:
        return 0
