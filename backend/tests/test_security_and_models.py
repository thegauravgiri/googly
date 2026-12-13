from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.config import settings
from app.models import User, WorkspaceSettings
from app.security import secret_vault


async def _login_admin(client: AsyncClient) -> tuple[dict[str, str], dict]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.googly_admin_email,
            "password": settings.googly_admin_password,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


@pytest.mark.asyncio
async def test_strict_gemini_model_allowlist_across_endpoints(client: AsyncClient) -> None:
    """gemini-4-neon & gemini-3.8-flash accepted; gemini-2.5-pro & gemini-2.5-flash rejected with 422."""
    admin_hdrs, _admin = await _login_admin(client)

    # Allowed models accepted on workspace settings & chat creation
    for ok_model in ("gemini-4-neon", "gemini-3.8-flash", "gemini-4-hydrogen"):
        ws_ok = await client.patch(
            "/api/v1/settings/workspace",
            headers=admin_hdrs,
            json={"default_model": ok_model},
        )
        assert ws_ok.status_code == 200, ws_ok.text
        assert ws_ok.json()["default_model"] == ok_model

        chat_ok = await client.post(
            "/api/v1/chats",
            headers=admin_hdrs,
            json={"title": f"Chat {ok_model}", "model": ok_model},
        )
        assert chat_ok.status_code == 201, chat_ok.text
        assert chat_ok.json()["model"] == ok_model

    # Prohibited Gemini 2.5 models return HTTP 422 everywhere
    valid_chat = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "Model Guard Chat", "model": "gemini-4-neon"},
    )
    chat_id = valid_chat.json()["id"]

    for bad_model in ("gemini-2.5-pro", "gemini-2.5-flash"):
        ws_bad = await client.patch(
            "/api/v1/settings/workspace",
            headers=admin_hdrs,
            json={"default_model": bad_model},
        )
        assert ws_bad.status_code == 422
        assert ws_bad.json()["code"] == "PROHIBITED_MODEL"

        chat_bad = await client.post(
            "/api/v1/chats",
            headers=admin_hdrs,
            json={"title": "Blocked", "model": bad_model},
        )
        assert chat_bad.status_code == 422
        assert chat_bad.json()["code"] == "PROHIBITED_MODEL"

        stream_bad = await client.post(
            f"/api/v1/chats/{chat_id}/stream",
            headers=admin_hdrs,
            json={"content": "Test", "model": bad_model},
        )
        assert stream_bad.status_code == 422
        assert stream_bad.json()["code"] == "PROHIBITED_MODEL"

        social_bad = await client.post(
            "/api/v1/social-designs/generate",
            headers=admin_hdrs,
            json={"prompt": "DevFest banner", "model": bad_model},
        )
        assert social_bad.status_code == 422
        assert social_bad.json()["code"] == "PROHIBITED_MODEL"


@pytest.mark.asyncio
async def test_workspace_and_byok_api_keys_encrypted_at_rest_and_never_leaked(
    client: AsyncClient, test_session_factory
) -> None:
    """Verify raw DB columns store ciphertext (!= plaintext) and API responses never leak plaintext."""
    admin_hdrs, admin = await _login_admin(client)

    ws_plaintext = "AIzaSyWorkspaceSuperSecretKey998877"
    byok_plaintext = "AIzaSyPersonalByokSecretKey112233"

    # Store workspace Gemini API key
    ws_resp = await client.patch(
        "/api/v1/settings/workspace",
        headers=admin_hdrs,
        json={"workspace_gemini_key": ws_plaintext},
    )
    assert ws_resp.status_code == 200
    assert ws_plaintext not in ws_resp.text
    assert ws_resp.json()["has_workspace_gemini_key"] is True
    assert ws_resp.json()["workspace_gemini_key_masked"] == "AIza••••8877"

    # Store personal BYOK Gemini API key
    byok_resp = await client.put(
        "/api/v1/settings/me/ai",
        headers=admin_hdrs,
        json={"byok_gemini_key": byok_plaintext},
    )
    assert byok_resp.status_code == 200
    assert byok_plaintext not in byok_resp.text
    assert byok_resp.json()["has_byok_key"] is True
    assert byok_resp.json()["byok_gemini_key_masked"] == "AIza••••2233"

    # Verify /me, /settings/workspace, and /team/members never leak plaintext keys
    for endpoint in ("/api/v1/auth/me", "/api/v1/settings/workspace", "/api/v1/team/members"):
        r = await client.get(endpoint, headers=admin_hdrs)
        assert r.status_code == 200
        assert ws_plaintext not in r.text
        assert byok_plaintext not in r.text

    # Directly inspect raw SQLite database columns to confirm encryption at rest
    async with test_session_factory() as session:
        ws_row = (
            await session.execute(select(WorkspaceSettings).where(WorkspaceSettings.id == 1))
        ).scalar_one()
        user_row = (
            await session.execute(select(User).where(User.id == admin["id"]))
        ).scalar_one()

        assert ws_row.workspace_gemini_key_enc is not None
        assert ws_row.workspace_gemini_key_enc != ws_plaintext
        assert ws_plaintext not in ws_row.workspace_gemini_key_enc
        assert secret_vault.decrypt(ws_row.workspace_gemini_key_enc) == ws_plaintext

        assert user_row.byok_gemini_key_enc is not None
        assert user_row.byok_gemini_key_enc != byok_plaintext
        assert byok_plaintext not in user_row.byok_gemini_key_enc
        assert secret_vault.decrypt(user_row.byok_gemini_key_enc) == byok_plaintext


@pytest.mark.asyncio
async def test_ssrf_blocking_for_external_mcp_servers(client: AsyncClient) -> None:
    """External MCP server registration blocks cloud metadata and loopback/private IPs."""
    admin_hdrs, _admin = await _login_admin(client)

    blocked_urls = [
        "http://169.254.169.254/latest/meta-data",
        "http://169.254.169.254/latest/meta-data/",
        "http://127.0.0.1:9999",
        "http://127.0.0.1:9999/mcp",
        "https://10.0.0.1/mcp",
        "http://metadata.google.internal/computeMetadata/v1/",
    ]
    for url in blocked_urls:
        resp = await client.post(
            "/api/v1/integrations/mcp-servers",
            headers=admin_hdrs,
            json={
                "name": "Blocked SSRF Server",
                "transport": "streamable_http",
                "endpoint_url": url,
            },
        )
        assert resp.status_code == 422, f"Expected 422 SSRF block for {url}, got {resp.status_code}: {resp.text}"
        assert resp.json()["code"] == "SSRF_BLOCKED"
