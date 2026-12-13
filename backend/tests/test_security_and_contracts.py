from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.config import settings
from app.security import (
    GooglyError,
    scrub_secret_from_text,
    validate_outbound_url,
    validate_reference_url,
)
from app.seed import KB_SEED_SPECS


async def _login_admin(client: AsyncClient) -> tuple[dict[str, str], dict]:
    resp = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.googly_admin_email,
            "password": settings.googly_admin_password,
        },
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


async def _register_user(
    client: AsyncClient, email: str, full_name: str
) -> tuple[dict[str, str], dict]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "secure-password-2026",
            "full_name": full_name,
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


def test_ssrf_hardening_metadata_and_ipv4_mapped_ipv6():
    # Cloud metadata must be blocked even when allow_local_hosts=True
    for meta_url in (
        "http://169.254.169.254/latest/meta-data/",
        "https://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "https://[::ffff:127.0.0.1]/mcp",
        "https://[::ffff:169.254.169.254]/latest/meta-data/",
    ):
        with pytest.raises(GooglyError) as exc_info:
            validate_outbound_url(meta_url, allow_local_hosts=True)
        assert exc_info.value.status_code == 422
        assert exc_info.value.code == "SSRF_BLOCKED"

    # Localhost still permitted when explicitly opted in
    assert (
        validate_outbound_url("http://localhost:8000/mcp", allow_local_hosts=True)
        == "http://localhost:8000/mcp"
    )


def test_reference_url_blocks_xss_and_ssrf():
    for bad in (
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///etc/passwd",
        "http://127.0.0.1:8000/admin",
        "http://169.254.169.254/latest/meta-data/",
        "https://10.0.0.5/internal",
        "http://localhost:3000/secret",
        "http://metadata.google.internal/computeMetadata/v1/",
    ):
        with pytest.raises(GooglyError) as exc_info:
            validate_reference_url(bad)
        assert exc_info.value.status_code == 422

    assert (
        validate_reference_url("https://gdg.community.dev/gdg-kathmandu/")
        == "https://gdg.community.dev/gdg-kathmandu/"
    )


def test_secret_scrubbing_and_no_pii_csv_in_seed():
    secret = "AIzaSyVerySecretKey987654321"
    scrubbed = scrub_secret_from_text(
        f"Request to https://generativelanguage.googleapis.com?key={secret} failed",
        secret,
    )
    assert secret not in scrubbed
    assert "[REDACTED]" in scrubbed

    for spec in KB_SEED_SPECS:
        lower = spec.rel_path.lower()
        assert not lower.endswith(".csv"), f"PII CSV must never be seeded: {spec.rel_path}"
        assert not lower.endswith(".xlsx"), f"PII XLSX must never be seeded: {spec.rel_path}"


@pytest.mark.asyncio
async def test_private_chat_isolation_and_view_only_immutability(client: AsyncClient):
    admin_hdrs, _admin = await _login_admin(client)
    alice_hdrs, _alice = await _register_user(client, "alice@gdgkathmandu.org", "Alice Dev")
    bob_hdrs, _bob = await _register_user(client, "bob@gdgkathmandu.org", "Bob Ops")

    # Alice creates a private chat
    create_resp = await client.post(
        "/api/v1/chats",
        headers=alice_hdrs,
        json={"title": "Alice Private Notes", "model": "gemini-4-hydrogen"},
    )
    assert create_resp.status_code == 201
    chat_id = create_resp.json()["id"]

    # Neither Bob nor Admin can read, patch, stream, share, or delete Alice's private chat
    for other_hdrs in (bob_hdrs, admin_hdrs):
        assert (await client.get(f"/api/v1/chats/{chat_id}", headers=other_hdrs)).status_code == 403
        assert (
            await client.patch(f"/api/v1/chats/{chat_id}", headers=other_hdrs, json={"title": "Hijacked"})
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/chats/{chat_id}/stream", headers=other_hdrs, json={"content": "Sneak in"}
            )
        ).status_code == 403
        assert (
            await client.patch(
                f"/api/v1/chats/{chat_id}/share",
                headers=other_hdrs,
                json={"share_mode": "workspace_collab"},
            )
        ).status_code == 403
        assert (await client.delete(f"/api/v1/chats/{chat_id}", headers=other_hdrs)).status_code == 403

    # Admin PAT also cannot read Alice's private chat via /mcp get_chat_transcript
    pat_resp = await client.post("/api/v1/integrations/mcp-tokens", headers=admin_hdrs, json={"name": "audit"})
    admin_mcp = {"Authorization": f"Bearer {pat_resp.json()['raw_token']}"}
    mcp_call = await client.post(
        "/mcp",
        headers=admin_mcp,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": "get_chat_transcript", "arguments": {"chat_id_or_slug": chat_id}},
        },
    )
    assert mcp_call.status_code == 200
    assert mcp_call.json()["result"]["isError"] is True

    # Alice shares as workspace_view -> Bob and Admin can READ & FORK, but CANNOT mutate or stream!
    share_resp = await client.patch(
        f"/api/v1/chats/{chat_id}/share",
        headers=alice_hdrs,
        json={"share_mode": "workspace_view"},
    )
    assert share_resp.status_code == 200
    slug = share_resp.json()["share_slug"]

    for viewer_hdrs in (bob_hdrs, admin_hdrs):
        view_res = await client.get(f"/api/v1/chats/{chat_id}", headers=viewer_hdrs)
        assert view_res.status_code == 200
        assert view_res.json()["can_edit"] is False

        assert (
            await client.patch(f"/api/v1/chats/{chat_id}", headers=viewer_hdrs, json={"title": "Mutated"})
        ).status_code == 403
        assert (
            await client.post(
                f"/api/v1/chats/{chat_id}/stream", headers=viewer_hdrs, json={"content": "Mutate"}
            )
        ).status_code == 403

    # Alice switches to link_view -> Bob still cannot mutate
    await client.patch(
        f"/api/v1/chats/{chat_id}/share",
        headers=alice_hdrs,
        json={"share_mode": "link_view"},
    )
    assert (await client.get(f"/api/v1/shared/{slug}")).status_code == 200
    assert (
        await client.patch(f"/api/v1/chats/{chat_id}", headers=bob_hdrs, json={"title": "Mutated"})
    ).status_code == 403


@pytest.mark.asyncio
async def test_user_memory_isolation_and_team_secret_privacy(client: AsyncClient):
    admin_hdrs, _admin = await _login_admin(client)
    alice_hdrs, alice = await _register_user(client, "alice-mem@gdgkathmandu.org", "Alice Mem")
    bob_hdrs, _bob = await _register_user(client, "bob-mem@gdgkathmandu.org", "Bob Mem")

    # Alice saves a private memory & personal BYOK key
    m_resp = await client.post(
        "/api/v1/memories",
        headers=alice_hdrs,
        json={"scope": "user", "category": "preference", "content": "ALICE_PRIVATE_MEM_001"},
    )
    assert m_resp.status_code == 201
    mem_id = m_resp.json()["id"]

    await client.put(
        "/api/v1/settings/me/ai",
        headers=alice_hdrs,
        json={"byok_gemini_key": "AIzaSyAlicePersonalKey12345"},
    )

    # Bob and Admin cannot edit, delete, or promote Alice's private memory
    for other_hdrs in (bob_hdrs, admin_hdrs):
        assert (
            await client.patch(
                f"/api/v1/memories/{mem_id}", headers=other_hdrs, json={"content": "Tampered"}
            )
        ).status_code == 403
        assert (await client.delete(f"/api/v1/memories/{mem_id}", headers=other_hdrs)).status_code == 403

    assert (
        await client.post(f"/api/v1/memories/{mem_id}/promote", headers=admin_hdrs, json={})
    ).status_code == 403

    # Team directory does NOT leak Alice's masked BYOK key to Bob
    team_res = await client.get("/api/v1/team/members", headers=bob_hdrs)
    assert team_res.status_code == 200
    alice_entry = next(u for u in team_res.json()["items"] if u["id"] == alice["id"])
    assert alice_entry["byok_gemini_key_masked"] is None
    assert alice_entry["has_byok_key"] is False


@pytest.mark.asyncio
async def test_contract_alignments_and_cors(client: AsyncClient):
    admin_hdrs, admin = await _login_admin(client)

    # CORS preflight allows http://localhost:3000 cleanly
    cors_resp = await client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert cors_resp.status_code == 200
    assert cors_resp.headers.get("access-control-allow-origin") == "http://localhost:3000"

    # Invites verify returns invited_by_name + /invites/{token}/accept works
    inv = await client.post(
        "/api/v1/invites",
        headers=admin_hdrs,
        json={"email": "new-org@gdgkathmandu.org", "community_role": "design"},
    )
    assert inv.status_code == 201
    token = inv.json()["token"]

    ver = await client.get(f"/api/v1/invites/{token}/verify")
    assert ver.status_code == 200
    assert ver.json()["invited_by_name"] == admin["full_name"]

    ver_alias = await client.get(f"/api/v1/invites/{token}")
    assert ver_alias.status_code == 200
    assert ver_alias.json()["community_role"] == "design"

    acc = await client.post(
        f"/api/v1/invites/{token}/accept",
        json={
            "email": "new-org@gdgkathmandu.org",
            "password": "design-password-2026",
            "full_name": "Design Organizer",
        },
    )
    assert acc.status_code == 201
    assert acc.json()["user"]["community_role"] == "design"

    # Auth /profile alias
    prof = await client.get("/api/v1/auth/profile", headers=admin_hdrs)
    assert prof.status_code == 200
    assert prof.json()["id"] == admin["id"]

    # Social /templates alias
    tpl = await client.get("/api/v1/social/templates", headers=admin_hdrs)
    assert tpl.status_code == 200
    assert len(tpl.json()["templates"]) == 6

    # Reference XSS/SSRF rejected via REST
    bad_ref = await client.post(
        "/api/v1/references",
        headers=admin_hdrs,
        json={"title": "XSS Attempt", "url": "javascript:alert(1)"},
    )
    assert bad_ref.status_code == 422

    bad_ref_ssrf = await client.post(
        "/api/v1/references",
        headers=admin_hdrs,
        json={"title": "Metadata Attempt", "url": "http://169.254.169.254/latest/meta-data/"},
    )
    assert bad_ref_ssrf.status_code == 422
