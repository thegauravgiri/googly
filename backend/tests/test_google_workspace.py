from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select

import app.services.google_docs as gdocs_service
from app.config import settings
from app.models import KbDocument, User
from app.security import secret_vault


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


async def _seed_admin_google_oauth(test_session_factory) -> None:
    """Attach a valid non-expiring Google Workspace OAuth payload to the seeded admin user."""
    async with test_session_factory() as db:
        res = await db.execute(select(User).where(User.email == settings.googly_admin_email))
        admin = res.scalar_one()
        payload = {
            "access_token": "ya29.mock-workspace-token",
            "refresh_token": "1//mock-refresh-token",
            "expiry": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(),
            "scopes": list(gdocs_service.BASE_GOOGLE_SCOPES),
            "email": "organizer@gdgkathmandu.org",
            "vertex_enabled": False,
        }
        admin.google_oauth_tokens_enc = secret_vault.encrypt_json(payload)
        await db.commit()


def _install_mock_google_transport(
    monkeypatch: pytest.MonkeyPatch,
    handler,
) -> list[dict[str, Any]]:
    """Patch app.services.google_docs.httpx.AsyncClient to route through an httpx.MockTransport."""
    recorded: list[dict[str, Any]] = []
    real_async_client = httpx.AsyncClient

    def _recording_handler(request: httpx.Request) -> httpx.Response:
        body_text = request.content.decode("utf-8") if request.content else ""
        try:
            body_json = json.loads(body_text) if body_text else None
        except Exception:
            body_json = None
        recorded.append(
            {
                "method": request.method,
                "url": str(request.url),
                "path": request.url.path,
                "query": dict(request.url.params),
                "auth": request.headers.get("authorization"),
                "json": body_json,
            }
        )
        return handler(request)

    transport = httpx.MockTransport(_recording_handler)

    def _patched_client(*args: Any, **kwargs: Any) -> httpx.AsyncClient:
        kwargs["transport"] = transport
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(gdocs_service.httpx, "AsyncClient", _patched_client)
    return recorded


@pytest.mark.asyncio
async def test_google_authorize_includes_docs_sheets_and_slides_scopes(
    client: AsyncClient,
) -> None:
    admin_hdrs = await _login_admin(client)
    cfg = await client.patch(
        "/api/v1/settings/workspace",
        headers=admin_hdrs,
        json={
            "google_client_id": "googly-workspace-client.apps.googleusercontent.com",
            "google_client_secret": "googly-workspace-secret",
            "google_redirect_uri": "http://localhost:8000/api/v1/integrations/google/callback",
        },
    )
    assert cfg.status_code == 200

    resp = await client.post(
        "/api/v1/integrations/google/authorize",
        headers=admin_hdrs,
        json={"include_vertex_scope": False, "force_consent": True},
    )
    assert resp.status_code == 200
    auth_url = resp.json()["authorize_url"]
    qs = parse_qs(urlparse(auth_url).query)
    scopes = set(qs["scope"][0].split())
    assert "https://www.googleapis.com/auth/documents" in scopes
    assert "https://www.googleapis.com/auth/spreadsheets" in scopes
    assert "https://www.googleapis.com/auth/presentations" in scopes
    assert "https://www.googleapis.com/auth/drive.readonly" in scopes
    assert "https://www.googleapis.com/auth/drive.file" in scopes


@pytest.mark.asyncio
async def test_google_docs_update_and_sync_all(
    client: AsyncClient,
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_hdrs = await _login_admin(client)
    await _seed_admin_google_oauth(test_session_factory)

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        # 1. Docs full-body GET + batchUpdate
        if request.method == "GET" and url == "https://docs.googleapis.com/v1/documents/doc-abc":
            return httpx.Response(
                200,
                json={
                    "documentId": "doc-abc",
                    "title": "DevFest Runsheet",
                    "body": {"content": [{"startIndex": 1, "endIndex": 42}]},
                },
            )
        if request.method == "POST" and url == "https://docs.googleapis.com/v1/documents/doc-abc:batchUpdate":
            payload = json.loads(request.content.decode("utf-8"))
            reqs = payload.get("requests") or []
            if any("replaceAllText" in r for r in reqs):
                return httpx.Response(
                    200,
                    json={"replies": [{"replaceAllText": {"occurrencesChanged": 3}}]},
                )
            return httpx.Response(200, json={"replies": [{}]})

        # 2. Drive metadata + markdown export for sync-all
        if request.method == "GET" and url.startswith("https://www.googleapis.com/drive/v3/files/doc-updated/export"):
            return httpx.Response(200, text="# Updated Dec 19 Runsheet\nNew keynote slot confirmed!")
        if request.method == "GET" and url.startswith("https://www.googleapis.com/drive/v3/files/doc-updated"):
            return httpx.Response(
                200,
                json={
                    "id": "doc-updated",
                    "name": "Dec 19 Master Runsheet v2",
                    "webViewLink": "https://docs.google.com/document/d/doc-updated/edit",
                },
            )
        if request.method == "GET" and url.startswith("https://www.googleapis.com/drive/v3/files/doc-same/export"):
            return httpx.Response(200, text="# Stable Doc\nNo changes yet.")
        if request.method == "GET" and url.startswith("https://www.googleapis.com/drive/v3/files/doc-same"):
            return httpx.Response(
                200,
                json={
                    "id": "doc-same",
                    "name": "Stable Linked Doc",
                    "webViewLink": "https://docs.google.com/document/d/doc-same/edit",
                },
            )
        return httpx.Response(404, json={"error": f"Unexpected {request.method} {url}"})

    recorded = _install_mock_google_transport(monkeypatch, _handler)

    # A) Update Google Doc: full body replacement
    upd_body = await client.post(
        "/api/v1/integrations/google/docs/doc-abc/update",
        headers=admin_hdrs,
        json={"content_text": "DevFest Nepal 2026 — Updated Schedule\nKickoff 10:00 AM"},
    )
    assert upd_body.status_code == 200, upd_body.text
    upd_body_data = upd_body.json()
    assert upd_body_data["updated"] is True
    assert upd_body_data["mode"] == "replace_body"
    assert upd_body_data["web_view_link"] == "https://docs.google.com/document/d/doc-abc/edit"

    batch_calls = [r for r in recorded if r["url"].endswith("/doc-abc:batchUpdate")]
    assert len(batch_calls) == 1
    assert batch_calls[0]["auth"] == "Bearer ya29.mock-workspace-token"
    assert batch_calls[0]["json"]["requests"][0]["deleteContentRange"]["range"] == {
        "startIndex": 1,
        "endIndex": 41,
    }
    assert batch_calls[0]["json"]["requests"][1]["insertText"]["text"].startswith(
        "DevFest Nepal 2026"
    )

    # B) Update Google Doc: find & replace
    upd_find = await client.post(
        "/api/v1/integrations/google/docs/doc-abc/update",
        headers=admin_hdrs,
        json={"replace_text": "TBD", "with_text": "Islington College", "match_case": True},
    )
    assert upd_find.status_code == 200, upd_find.text
    upd_find_data = upd_find.json()
    assert upd_find_data["mode"] == "replace_all_text"
    assert upd_find_data["occurrences_changed"] == 3
    replace_req = recorded[-1]["json"]["requests"][0]["replaceAllText"]
    assert replace_req["containsText"] == {"text": "TBD", "matchCase": True}
    assert replace_req["replaceText"] == "Islington College"

    # C) Seed two linked KB docs (one stale, one unchanged) and run sync-all
    async with test_session_factory() as db:
        kb_stale = KbDocument(
            slug="dec19-master-runsheet-linked",
            title="Dec 19 Master Runsheet v1",
            category="Event Operations",
            evidence_tag="organizer_provided",
            status="published",
            content_md="# Old Runsheet\nDraft.",
            google_doc_id="doc-updated",
            source_path="https://docs.google.com/document/d/doc-updated/edit",
            version=1,
        )
        kb_same = KbDocument(
            slug="stable-linked-doc",
            title="Stable Linked Doc",
            category="Event Operations",
            evidence_tag="published",
            status="published",
            content_md="# Stable Doc\nNo changes yet.",
            google_doc_id="doc-same",
            source_path="https://docs.google.com/document/d/doc-same/edit",
            version=1,
        )
        db.add_all([kb_stale, kb_same])
        await db.commit()
        stale_id = kb_stale.id

    sync_resp = await client.post(
        "/api/v1/integrations/google/docs/sync-all",
        headers=admin_hdrs,
    )
    assert sync_resp.status_code == 200, sync_resp.text
    sync_data = sync_resp.json()
    assert sync_data["checked"] == 2
    assert len(sync_data["updated"]) == 1
    assert sync_data["updated"][0]["file_id"] == "doc-updated"
    assert sync_data["updated"][0]["version"] == 2
    assert len(sync_data["unchanged"]) == 1
    assert sync_data["unchanged"][0]["file_id"] == "doc-same"
    assert sync_data["errors"] == []

    # Verify KB doc in DB actually got updated
    kb_after = await client.get(f"/api/v1/kb/{stale_id}", headers=admin_hdrs)
    assert kb_after.status_code == 200
    assert kb_after.json()["title"] == "Dec 19 Master Runsheet v2"
    assert "New keynote slot confirmed!" in kb_after.json()["content_md"]


@pytest.mark.asyncio
async def test_google_sheets_list_read_create_append_update_and_import(
    client: AsyncClient,
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_hdrs = await _login_admin(client)
    await _seed_admin_google_oauth(test_session_factory)

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        # 1. List spreadsheets via Drive v3
        if request.method == "GET" and url.startswith("https://www.googleapis.com/drive/v3/files"):
            return httpx.Response(
                200,
                json={
                    "files": [
                        {
                            "id": "sheet-123",
                            "name": "DevFest Volunteers Roster",
                            "webViewLink": "https://docs.google.com/spreadsheets/d/sheet-123/edit",
                            "modifiedTime": "2026-12-10T08:00:00Z",
                        }
                    ]
                },
            )
        # 2. Read spreadsheet metadata
        if request.method == "GET" and url.startswith("https://sheets.googleapis.com/v4/spreadsheets/sheet-123?"):
            return httpx.Response(
                200,
                json={
                    "spreadsheetId": "sheet-123",
                    "spreadsheetUrl": "https://docs.google.com/spreadsheets/d/sheet-123/edit",
                    "properties": {"title": "DevFest Volunteers Roster"},
                    "sheets": [
                        {
                            "properties": {
                                "sheetId": 0,
                                "title": "Shifts",
                                "gridProperties": {"rowCount": 100, "columnCount": 5},
                            }
                        }
                    ],
                },
            )
        # 3. Read spreadsheet values
        if request.method == "GET" and "/spreadsheets/sheet-123/values/" in url:
            return httpx.Response(
                200,
                json={
                    "range": "'Shifts'!A1:C3",
                    "values": [
                        ["Name", "Zone", "Shift"],
                        ["Aarav", "Kumari Hall", "Morning"],
                        ["Sita", "Brit Cafe", "Afternoon"],
                    ],
                },
            )
        # 4. Create spreadsheet
        if request.method == "POST" and url == "https://sheets.googleapis.com/v4/spreadsheets":
            return httpx.Response(
                200,
                json={
                    "spreadsheetId": "sheet-new-99",
                    "spreadsheetUrl": "https://docs.google.com/spreadsheets/d/sheet-new-99/edit",
                    "properties": {"title": "Sponsor Deliverables Tracker"},
                },
            )
        # 5. Append rows (for create initial rows AND /append endpoint)
        if request.method == "POST" and ":append" in url:
            payload = json.loads(request.content.decode("utf-8"))
            rows = payload.get("values") or []
            return httpx.Response(
                200,
                json={
                    "updates": {
                        "updatedRange": "'Partners'!A1:C3",
                        "updatedRows": len(rows),
                        "updatedCells": sum(len(r) for r in rows),
                    }
                },
            )
        # 6. Update cell range values
        if request.method == "PUT" and "/spreadsheets/sheet-123/values/" in url:
            payload = json.loads(request.content.decode("utf-8"))
            vals = payload.get("values") or []
            return httpx.Response(
                200,
                json={
                    "updatedRange": "Shifts!B2:C2",
                    "updatedRows": len(vals),
                    "updatedColumns": max((len(r) for r in vals), default=0),
                    "updatedCells": sum(len(r) for r in vals),
                },
            )
        return httpx.Response(404, json={"error": f"Unexpected {request.method} {url}"})

    recorded = _install_mock_google_transport(monkeypatch, _handler)

    # 1. LIST
    list_resp = await client.get(
        "/api/v1/integrations/google/sheets?q=Volunteers",
        headers=admin_hdrs,
    )
    assert list_resp.status_code == 200, list_resp.text
    assert list_resp.json()["total"] == 1
    assert list_resp.json()["items"][0]["file_id"] == "sheet-123"
    assert "application/vnd.google-apps.spreadsheet" in recorded[-1]["query"]["q"]

    # 2. READ
    read_resp = await client.get(
        "/api/v1/integrations/google/sheets/sheet-123",
        headers=admin_hdrs,
    )
    assert read_resp.status_code == 200, read_resp.text
    sheet_data = read_resp.json()
    assert sheet_data["spreadsheet_id"] == "sheet-123"
    assert sheet_data["row_count"] == 3
    assert sheet_data["col_count"] == 3
    assert "| Name | Zone | Shift |" in sheet_data["markdown_table"]
    assert "| Sita | Brit Cafe | Afternoon |" in sheet_data["markdown_table"]

    # 3. CREATE
    create_resp = await client.post(
        "/api/v1/integrations/google/sheets",
        headers=admin_hdrs,
        json={
            "title": "Sponsor Deliverables Tracker",
            "sheet_title": "Partners",
            "headers": ["Partner", "Tier", "Status"],
            "rows": [
                ["Niural AI", "Powered By", "Confirmed"],
                ["UBA Solutions", "In Association", "Confirmed"],
            ],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    assert created["spreadsheet_id"] == "sheet-new-99"
    assert created["rows_written"] == 3
    assert recorded[-1]["query"]["valueInputOption"] == "USER_ENTERED"
    assert recorded[-1]["query"]["insertDataOption"] == "INSERT_ROWS"
    assert len(recorded[-1]["json"]["values"]) == 3

    # 4. APPEND
    append_resp = await client.post(
        "/api/v1/integrations/google/sheets/sheet-123/append",
        headers=admin_hdrs,
        json={
            "range_a1": "Shifts!A1",
            "rows": [["Bikash", "LT-04", "Full Day"]],
        },
    )
    assert append_resp.status_code == 200, append_resp.text
    assert append_resp.json()["updated_rows"] == 1
    assert append_resp.json()["updated_cells"] == 3

    # 5. UPDATE VALUES
    update_resp = await client.put(
        "/api/v1/integrations/google/sheets/sheet-123/values",
        headers=admin_hdrs,
        json={
            "range_a1": "Shifts!B2:C2",
            "values": [["LT-05", "Full Day"]],
        },
    )
    assert update_resp.status_code == 200, update_resp.text
    assert update_resp.json()["updated_cells"] == 2
    assert recorded[-1]["method"] == "PUT"
    assert "Shifts!B2:C2" in unquote(recorded[-1]["url"])

    # 6. IMPORT TO KB
    import_resp = await client.post(
        "/api/v1/integrations/google/sheets/sheet-123/import",
        headers=admin_hdrs,
        json={
            "category": "Team & Partners",
            "evidence_tag": "organizer_provided",
            "tags": ["volunteers", "roster"],
        },
    )
    assert import_resp.status_code == 201, import_resp.text
    kb_doc = import_resp.json()
    assert kb_doc["title"] == "DevFest Volunteers Roster"
    assert kb_doc["google_doc_id"] == "sheet-123"
    assert "google-sheet" in kb_doc["tags"]
    assert "| Name | Zone | Shift |" in kb_doc["content_md"]


@pytest.mark.asyncio
async def test_google_slides_list_read_create_add_slide_and_import(
    client: AsyncClient,
    test_session_factory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_hdrs = await _login_admin(client)
    await _seed_admin_google_oauth(test_session_factory)

    last_created_slide_ids: list[str] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        # 1. List presentations via Drive v3
        if request.method == "GET" and url.startswith("https://www.googleapis.com/drive/v3/files"):
            return httpx.Response(
                200,
                json={
                    "files": [
                        {
                            "id": "deck-456",
                            "name": "DevFest Nepal 2026 Keynote Deck",
                            "webViewLink": "https://docs.google.com/presentation/d/deck-456/edit",
                            "modifiedTime": "2026-12-10T09:15:00Z",
                        }
                    ]
                },
            )
        # 2. Read presentation (both full read and speakerNotesObjectId field query)
        if request.method == "GET" and url.startswith("https://slides.googleapis.com/v1/presentations/"):
            if "speakerNotesObjectId" in url:
                return httpx.Response(
                    200,
                    json={
                        "slides": [
                            {
                                "objectId": sid,
                                "slideProperties": {
                                    "notesPage": {
                                        "notesProperties": {
                                            "speakerNotesObjectId": f"{sid}_notes"
                                        }
                                    }
                                },
                            }
                            for sid in last_created_slide_ids
                        ]
                    },
                )
            return httpx.Response(
                200,
                json={
                    "presentationId": "deck-456",
                    "title": "DevFest Nepal 2026 Keynote Deck",
                    "slides": [
                        {
                            "objectId": "slide_1",
                            "pageElements": [
                                {
                                    "shape": {
                                        "placeholder": {"type": "CENTERED_TITLE"},
                                        "text": {
                                            "textElements": [
                                                {"textRun": {"content": "Build, Secure, Scale\n"}}
                                            ]
                                        },
                                    }
                                },
                                {
                                    "shape": {
                                        "placeholder": {"type": "BODY"},
                                        "text": {
                                            "textElements": [
                                                {
                                                    "textRun": {
                                                        "content": "Islington College · Kathmandu\n"
                                                    }
                                                }
                                            ]
                                        },
                                    }
                                },
                            ],
                            "slideProperties": {
                                "notesPage": {
                                    "notesProperties": {"speakerNotesObjectId": "notes_1"},
                                    "pageElements": [
                                        {
                                            "objectId": "notes_1",
                                            "shape": {
                                                "placeholder": {"type": "BODY"},
                                                "text": {
                                                    "textElements": [
                                                        {
                                                            "textRun": {
                                                                "content": "Welcome Builders and Developers!"
                                                            }
                                                        }
                                                    ]
                                                },
                                            },
                                        }
                                    ],
                                }
                            },
                        }
                    ],
                },
            )
        # 3. Create presentation
        if request.method == "POST" and url == "https://slides.googleapis.com/v1/presentations":
            return httpx.Response(
                200,
                json={
                    "presentationId": "deck-new-77",
                    "title": "Agents of Change Kickoff",
                    "slides": [{"objectId": "default_blank_slide"}],
                },
            )
        # 4. Slides batchUpdate (for create + add-slide + speaker notes)
        if request.method == "POST" and ":batchUpdate" in url:
            payload = json.loads(request.content.decode("utf-8"))
            for req in payload.get("requests") or []:
                if "createSlide" in req:
                    last_created_slide_ids.append(req["createSlide"]["objectId"])
            return httpx.Response(200, json={"replies": []})

        return httpx.Response(404, json={"error": f"Unexpected {request.method} {url}"})

    recorded = _install_mock_google_transport(monkeypatch, _handler)

    # 1. LIST
    list_resp = await client.get(
        "/api/v1/integrations/google/slides?q=Keynote",
        headers=admin_hdrs,
    )
    assert list_resp.status_code == 200, list_resp.text
    assert list_resp.json()["total"] == 1
    assert list_resp.json()["items"][0]["file_id"] == "deck-456"
    assert "application/vnd.google-apps.presentation" in recorded[-1]["query"]["q"]

    # 2. READ
    read_resp = await client.get(
        "/api/v1/integrations/google/slides/deck-456",
        headers=admin_hdrs,
    )
    assert read_resp.status_code == 200, read_resp.text
    deck = read_resp.json()
    assert deck["presentation_id"] == "deck-456"
    assert deck["slide_count"] == 1
    assert deck["slides"][0]["title"] == "Build, Secure, Scale"
    assert deck["slides"][0]["speaker_notes"] == "Welcome Builders and Developers!"
    assert "## Slide 1: Build, Secure, Scale" in deck["content_md"]
    assert "Welcome Builders and Developers!" in deck["content_md"]

    # 3. CREATE PRESENTATION WITH SLIDES & SPEAKER NOTES
    last_created_slide_ids.clear()
    create_resp = await client.post(
        "/api/v1/integrations/google/slides",
        headers=admin_hdrs,
        json={
            "title": "Agents of Change Kickoff",
            "slides": [
                {
                    "title": "Welcome to Kumari Hall",
                    "body": "Dec 5 · 10:00 AM Kickoff",
                    "notes": "Thank Niural AI, Red Bull, UBA Solutions, MLH & Google Gemini.",
                },
                {
                    "title": "Tracks & Brit Cafe",
                    "body": "LT-04 · LT-05 · LT-06 · Brit Cafe Builder Zone",
                    "notes": "Remind everyone Brit Cafe stays open 10:30 AM - 4:45 PM.",
                },
            ],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    assert created["presentation_id"] == "deck-new-77"
    assert created["slides_created"] == 2
    # Verify default blank slide was deleted and speaker notes batchUpdate ran
    batch_posts = [r for r in recorded if r["url"].endswith("/deck-new-77:batchUpdate")]
    assert len(batch_posts) == 2
    assert any("deleteObject" in req for req in batch_posts[0]["json"]["requests"])
    assert len(batch_posts[1]["json"]["requests"]) == 2

    # 4. ADD SLIDE WITH SPEAKER NOTES
    last_created_slide_ids.clear()
    add_resp = await client.post(
        "/api/v1/integrations/google/slides/deck-456/slides",
        headers=admin_hdrs,
        json={
            "title": "MLH Submission Cutoff",
            "body": "Submit on OrganizerHQ by 8:00 PM NPT with Gemini API integration.",
            "speaker_notes": "Emphasize OrganizerHQ is mandatory.",
        },
    )
    assert add_resp.status_code == 201, add_resp.text
    added = add_resp.json()
    assert added["added"] is True
    assert added["notes_added"] is True
    assert added["slide_object_id"].startswith("googly_slide_")

    # 5. IMPORT PRESENTATION TO KB
    import_resp = await client.post(
        "/api/v1/integrations/google/slides/deck-456/import",
        headers=admin_hdrs,
        json={
            "category": "Event Operations",
            "evidence_tag": "organizer_provided",
            "tags": ["keynote", "slides"],
        },
    )
    assert import_resp.status_code == 201, import_resp.text
    kb_doc = import_resp.json()
    assert kb_doc["title"] == "DevFest Nepal 2026 Keynote Deck"
    assert kb_doc["google_doc_id"] == "deck-456"
    assert "google-slides" in kb_doc["tags"]
    assert "Build, Secure, Scale" in kb_doc["content_md"]
