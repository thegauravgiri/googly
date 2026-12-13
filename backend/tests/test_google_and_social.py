from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.config import settings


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


async def _register_member(client: AsyncClient, email: str, full_name: str) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "member-password-2026",
            "full_name": full_name,
        },
    )
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.mark.asyncio
async def test_google_docs_integration_status_and_oauth_url(client: AsyncClient) -> None:
    """Verify Google Docs integration status and OAuth2 PKCE authorization URL generation."""
    admin_hdrs = await _login_admin(client)

    # Initially disconnected and unconfigured
    status_resp = await client.get("/api/v1/integrations/google/status", headers=admin_hdrs)
    assert status_resp.status_code == 200
    st = status_resp.json()
    assert st["connected"] is False
    assert st["oauth_configured"] is False

    # Requesting authorize URL before configuring OAuth returns 400 GOOGLE_OAUTH_NOT_CONFIGURED
    unconf = await client.post(
        "/api/v1/integrations/google/authorize",
        headers=admin_hdrs,
        json={"include_vertex_scope": False},
    )
    assert unconf.status_code == 400
    assert unconf.json()["code"] == "GOOGLE_OAUTH_NOT_CONFIGURED"

    # Configure Google OAuth Client ID & Secret in workspace settings
    cfg = await client.patch(
        "/api/v1/settings/workspace",
        headers=admin_hdrs,
        json={
            "google_client_id": "gdg-ktm-test-client.apps.googleusercontent.com",
            "google_client_secret": "gdg-ktm-test-secret-xyz",
            "google_redirect_uri": "http://localhost:8000/api/v1/integrations/google/callback",
        },
    )
    assert cfg.status_code == 200
    assert "gdg-ktm-test-secret-xyz" not in cfg.text

    # Status now reports oauth_configured=True
    status_after = await client.get("/api/v1/integrations/google/status", headers=admin_hdrs)
    assert status_after.status_code == 200
    assert status_after.json()["oauth_configured"] is True

    # Authorize URL includes Google OAuth endpoint, PKCE S256 challenge, and Docs/Drive scopes
    auth_resp = await client.post(
        "/api/v1/integrations/google/authorize",
        headers=admin_hdrs,
        json={"include_vertex_scope": False},
    )
    assert auth_resp.status_code == 200, auth_resp.text
    auth_data = auth_resp.json()
    auth_url = auth_data["authorize_url"]
    assert auth_url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert "code_challenge=" in auth_url
    assert "code_challenge_method=S256" in auth_url
    assert "gdg-ktm-test-client.apps.googleusercontent.com" in auth_url
    assert "documents" in auth_url or "drive" in auth_url


@pytest.mark.asyncio
async def test_social_studio_templates_speaker_assets_and_crud(client: AsyncClient) -> None:
    """Verify Social Studio templates/presets, DevFest speaker assets listing, and CRUD for designs."""
    admin_hdrs = await _login_admin(client)
    member_hdrs = await _register_member(client, "designer@gdgkathmandu.org", "GDG Designer")

    # 1. Templates & presets via both canonical and alias routes
    for path in ("/api/v1/social-designs/presets", "/api/v1/social/templates"):
        tpl_resp = await client.get(path, headers=member_hdrs)
        assert tpl_resp.status_code == 200
        tpl_data = tpl_resp.json()
        assert len(tpl_data["templates"]) == 6
        assert len(tpl_data["themes"]) == 2
        assert len(tpl_data["aspect_ratios"]) == 5
        assert {t["id"] for t in tpl_data["themes"]} == {
            "dark_blocky_devfest",
            "neo_tactile_blueprint",
        }

    # 2. DevFest speaker assets listing + image serving + path traversal protection
    assets_resp = await client.get("/api/v1/social/assets", headers=member_hdrs)
    assert assets_resp.status_code == 200
    assets_data = assets_resp.json()
    assert assets_data["total"] >= 1
    first_asset = assets_data["items"][0]
    assert first_asset["filename"]
    assert first_asset["url"].startswith("/api/v1/social/assets/")

    img_resp = await client.get(first_asset["url"])
    assert img_resp.status_code == 200
    assert img_resp.headers["content-type"].startswith("image/")
    assert len(img_resp.content) > 0

    traversal_resp = await client.get("/api/v1/social/assets/..%2F..%2Fetc%2Fpasswd")
    assert traversal_resp.status_code in (400, 404)

    # 3. Full CRUD for social designs (via /api/v1/social/designs & /api/v1/social-designs)
    list_initial = await client.get("/api/v1/social/designs", headers=member_hdrs)
    assert list_initial.status_code == 200
    assert list_initial.json()["total"] == 2  # 2 seeded DevFest presets

    created = await client.post(
        "/api/v1/social/designs",
        headers=member_hdrs,
        json={
            "title": "Vo Tu Duc — LT-05 Speaker Card",
            "template_id": "speaker_spotlight",
            "aspect_ratio": "4:5",
            "theme_id": "dark_blocky_devfest",
            "config": {
                "headline": "Vo Tu Duc",
                "room_code": "LT-05",
                "venue_text": "Islington College",
            },
            "generated_copy": {
                "caption_en": "Build a production RAG agent with Google ADK & Cloud Run!",
                "hashtags": ["#DevFestNepal2026", "#GDGKathmandu"],
            },
        },
    )
    assert created.status_code == 201, created.text
    design = created.json()
    design_id = design["id"]
    assert design["title"] == "Vo Tu Duc — LT-05 Speaker Card"
    assert design["config"]["room_code"] == "LT-05"

    # Read single design
    fetched = await client.get(f"/api/v1/social-designs/{design_id}", headers=member_hdrs)
    assert fetched.status_code == 200
    assert fetched.json()["id"] == design_id

    # Update design
    updated = await client.patch(
        f"/api/v1/social-designs/{design_id}",
        headers=member_hdrs,
        json={
            "title": "Vo Tu Duc — LT-05 RAG Agent Spotlight",
            "aspect_ratio": "1:1",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Vo Tu Duc — LT-05 RAG Agent Spotlight"
    assert updated.json()["aspect_ratio"] == "1:1"

    # Delete design (creator can delete; admin can also delete; verify gone)
    deleted = await client.delete(f"/api/v1/social-designs/{design_id}", headers=member_hdrs)
    assert deleted.status_code == 204
    gone = await client.get(f"/api/v1/social-designs/{design_id}", headers=admin_hdrs)
    assert gone.status_code == 404
