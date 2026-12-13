from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.config import settings
from app.security import (
    GooglyError,
    SecretVault,
    generate_pat,
    parse_pat_prefix,
    validate_gemini_model,
    validate_outbound_url,
    verify_pat_hash,
)


async def _login(client: AsyncClient, email: str, password: str) -> dict:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_health_endpoints(client: AsyncClient):
    for path in ("/health", "/api/v1/health"):
        resp = await client.get(path)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["database"] == "sqlite"
        assert data["default_model"] == "gemini-4-hydrogen"


def test_secret_vault_encryption_and_rotation():
    v1 = SecretVault("old-secret-alpha-1234567890")
    ct = v1.encrypt("AIzaSySuperSecretGeminiKey9999")
    assert ct != "AIzaSySuperSecretGeminiKey9999"
    assert v1.decrypt(ct) == "AIzaSySuperSecretGeminiKey9999"

    # Zero-downtime rotation: prepend new secret before old secret
    v2 = SecretVault("new-secret-beta-0987654321,old-secret-alpha-1234567890")
    assert v2.decrypt(ct) == "AIzaSySuperSecretGeminiKey9999"
    rotated = v2.rotate(ct)
    assert v2.decrypt(rotated) == "AIzaSySuperSecretGeminiKey9999"


def test_pat_generation_and_verification():
    raw, prefix, hashed = generate_pat()
    assert raw.startswith(f"googly_pat_{prefix}_")
    assert parse_pat_prefix(raw) == prefix
    assert verify_pat_hash(raw, hashed) is True
    assert verify_pat_hash(raw + "tampered", hashed) is False


def test_strict_gemini_model_allowlist():
    for ok_model in (
        "gemini-4-neon",
        "gemini-4-hydrogen",
        "gemini-4-carbon",
        "gemini-4-argon",
        "gemini-3.8-flash",
    ):
        assert validate_gemini_model(ok_model) == ok_model

    for bad_model in ("gemini-2.5-pro", "gemini-2.5-flash", "gemini-2.5-flash-lite", "gpt-4o"):
        with pytest.raises(GooglyError) as exc_info:
            validate_gemini_model(bad_model)
        assert exc_info.value.status_code == 422
        assert exc_info.value.code == "PROHIBITED_MODEL"


def test_ssrf_validator_blocks_private_and_metadata_ips():
    for blocked in (
        "http://127.0.0.1:8000/mcp",
        "http://169.254.169.254/latest/meta-data/",
        "https://10.0.0.1/mcp",
        "https://192.168.1.10/mcp",
        "http://example.com/mcp",
    ):
        with pytest.raises(GooglyError) as exc_info:
            validate_outbound_url(blocked, allow_local_hosts=set())
        assert exc_info.value.status_code == 422
        assert exc_info.value.code == "SSRF_BLOCKED"

    # Explicit local allowlist permits http://localhost
    assert (
        validate_outbound_url("http://localhost:8000/mcp", allow_local_hosts={"localhost"})
        == "http://localhost:8000/mcp"
    )


@pytest.mark.asyncio
async def test_auth_invites_team_and_settings_flow(client: AsyncClient):
    # Admin login (seeded default admin)
    admin_auth = await _login(client, settings.googly_admin_email, settings.googly_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    assert admin_auth["user"]["is_admin"] is True

    # Create an invite for technical member
    inv_resp = await client.post(
        "/api/v1/invites",
        headers=admin_headers,
        json={"email": "gaurav@gdgkathmandu.org", "community_role": "technical", "expires_in_days": 7},
    )
    assert inv_resp.status_code == 201
    invite = inv_resp.json()
    assert invite["status"] == "pending"

    # Public verify invite
    ver_resp = await client.get(f"/api/v1/invites/{invite['token']}/verify")
    assert ver_resp.status_code == 200
    assert ver_resp.json()["valid"] is True
    assert ver_resp.json()["community_role"] == "technical"

    # Register via invite
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "gaurav@gdgkathmandu.org",
            "password": "securepassword123",
            "full_name": "Gaurav Giri",
            "invite_token": invite["token"],
        },
    )
    assert reg_resp.status_code == 201
    member_auth = reg_resp.json()
    assert member_auth["user"]["community_role"] == "technical"
    assert member_auth["user"]["is_admin"] is False
    member_headers = {"Authorization": f"Bearer {member_auth['access_token']}"}

    # Re-verifying used invite returns 410
    reverify = await client.get(f"/api/v1/invites/{invite['token']}/verify")
    assert reverify.status_code == 410

    # Last admin cannot be demoted
    demote_resp = await client.patch(
        f"/api/v1/team/members/{admin_auth['user']['id']}",
        headers=admin_headers,
        json={"is_admin": False},
    )
    assert demote_resp.status_code == 400

    # Workspace settings: reject gemini-2.5-pro with HTTP 422 + PROHIBITED_MODEL
    bad_model_resp = await client.patch(
        "/api/v1/settings/workspace",
        headers=admin_headers,
        json={"default_model": "gemini-2.5-pro"},
    )
    assert bad_model_resp.status_code == 422
    assert bad_model_resp.json()["code"] == "PROHIBITED_MODEL"

    # Admin stores workspace Gemini key (never returned in plaintext)
    ws_upd = await client.patch(
        "/api/v1/settings/workspace",
        headers=admin_headers,
        json={"workspace_gemini_key": "AIzaSyExampleKey1234567890", "default_model": "gemini-4-neon"},
    )
    assert ws_upd.status_code == 200
    ws_data = ws_upd.json()
    assert ws_data["has_workspace_gemini_key"] is True
    assert ws_data["workspace_gemini_key_masked"] == "AIza••••7890"
    assert "AIzaSyExampleKey1234567890" not in ws_upd.text
    assert ws_data["active_credential_source"] == "workspace_key"

    # Member sets personal BYOK key -> active_credential_source becomes "byok"
    byok_resp = await client.put(
        "/api/v1/settings/me/ai",
        headers=member_headers,
        json={"byok_gemini_key": "AIzaSyMemberKeyABCDEF"},
    )
    assert byok_resp.status_code == 200
    assert byok_resp.json()["has_byok_key"] is True
    ws_member = await client.get("/api/v1/settings/workspace", headers=member_headers)
    assert ws_member.json()["active_credential_source"] == "byok"

    # Non-admin cannot modify workspace settings
    forbid_ws = await client.patch(
        "/api/v1/settings/workspace",
        headers=member_headers,
        json={"workspace_name": "Hacked"},
    )
    assert forbid_ws.status_code == 403


@pytest.mark.asyncio
async def test_kb_rbac_search_revisions_and_skills_references_memories(client: AsyncClient):
    admin_auth = await _login(client, settings.googly_admin_email, settings.googly_admin_password)
    admin_headers = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    # Register a non-admin volunteer
    vol_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "volunteer@gdgkathmandu.org",
            "password": "volpassword123",
            "full_name": "Anish Volunteer",
        },
    )
    assert vol_resp.status_code == 201
    vol_headers = {"Authorization": f"Bearer {vol_resp.json()['access_token']}"}

    # Seeded KB search finds Siman Giri & Thug Check
    kb_search = await client.get("/api/v1/kb?q=Siman+Giri", headers=vol_headers)
    assert kb_search.status_code == 200
    assert kb_search.json()["total"] >= 1
    assert kb_search.json()["items"][0]["slug"] == "dec5-speakers"

    # Non-admin creates KB doc attempting status="published", evidence_tag="published" -> forced pending_review + draft
    prop_resp = await client.post(
        "/api/v1/kb",
        headers=vol_headers,
        json={
            "title": "Dec 18 Room Signage Notes",
            "category": "Event Operations",
            "evidence_tag": "published",
            "status": "published",
            "content_md": "# Signage\nPlace directional boards at Kamal Margha gate.",
            "tags": ["dec18", "logistics"],
            "change_note": "Initial proposal",
        },
    )
    assert prop_resp.status_code == 201
    doc = prop_resp.json()
    assert doc["status"] == "pending_review"
    assert doc["evidence_tag"] == "draft"

    # Non-admin cannot approve
    bad_approve = await client.post(
        f"/api/v1/kb/{doc['slug']}/approve",
        headers=vol_headers,
        json={"evidence_tag": "organizer_provided"},
    )
    assert bad_approve.status_code == 403

    # Admin approves -> published + revision v2
    ok_approve = await client.post(
        f"/api/v1/kb/{doc['slug']}/approve",
        headers=admin_headers,
        json={"evidence_tag": "organizer_provided", "change_note": "Verified by lead"},
    )
    assert ok_approve.status_code == 200
    assert ok_approve.json()["status"] == "published"
    assert ok_approve.json()["evidence_tag"] == "organizer_provided"
    assert ok_approve.json()["version"] == 2

    revs = await client.get(f"/api/v1/kb/{doc['id']}/revisions", headers=admin_headers)
    assert revs.status_code == 200
    assert revs.json()["total"] == 2

    # Skills: 6 seeded built-ins + role filter + builtin delete protection
    skills_all = await client.get("/api/v1/skills", headers=vol_headers)
    assert skills_all.status_code == 200
    assert skills_all.json()["total"] == 6

    media_skills = await client.get("/api/v1/skills?role=media", headers=vol_headers)
    assert media_skills.status_code == 200
    assert {s["slug"] for s in media_skills.json()["items"]} >= {"public-copy", "social-media-designer"}

    del_builtin = await client.delete("/api/v1/skills/public-copy", headers=vol_headers)
    assert del_builtin.status_code == 403

    # Export SKILL.md
    exp_skill = await client.get("/api/v1/skills/public-copy/export", headers=vol_headers)
    assert exp_skill.status_code == 200
    assert "10:30 AM – 4:45 PM" in exp_skill.text

    # References: auto-detect google_doc + promote to KB
    ref_resp = await client.post(
        "/api/v1/references",
        headers=vol_headers,
        json={
            "title": "Dec 19 Catering Sheet",
            "url": "https://docs.google.com/document/d/abc123/edit",
            "summary": "Menu notes for 350 attendees",
            "tags": ["dec19", "logistics"],
        },
    )
    assert ref_resp.status_code == 201
    ref = ref_resp.json()
    assert ref["ref_type"] == "google_doc"

    prom_ref = await client.post(
        f"/api/v1/references/{ref['id']}/promote",
        headers=vol_headers,
        json={"category": "Event Operations", "evidence_tag": "published"},
    )
    assert prom_ref.status_code == 201
    assert prom_ref.json()["kb_document"]["status"] == "pending_review"
    assert prom_ref.json()["reference"]["promoted_kb_id"] == prom_ref.json()["kb_document"]["id"]

    # Memories: strict user isolation + global RBAC + promote
    vol_mem = await client.post(
        "/api/v1/memories",
        headers=vol_headers,
        json={"scope": "user", "category": "preference", "content": "Always show NPT timestamps.", "pinned": True},
    )
    assert vol_mem.status_code == 201

    # Non-admin cannot create global memory
    bad_global = await client.post(
        "/api/v1/memories",
        headers=vol_headers,
        json={"scope": "global", "category": "guardrail", "content": "Unauthorized global"},
    )
    assert bad_global.status_code == 403

    # Admin does NOT see volunteer's private memory
    admin_mems = await client.get("/api/v1/memories?scope=all", headers=admin_headers)
    assert admin_mems.status_code == 200
    admin_contents = [m["content"] for m in admin_mems.json()["items"]]
    assert "Always show NPT timestamps." not in admin_contents
    assert len(admin_contents) == 26  # 10 guardrails + 6 open decisions + 10 resolved decisions

    # Global command palette search across KB, Skills, References, Designs, Memories
    search_resp = await client.get("/api/v1/search?q=Siman", headers=admin_headers)
    assert search_resp.status_code == 200
    sdata = search_resp.json()
    assert len(sdata["kb"]) >= 1
    assert len(sdata["designs"]) >= 1
    assert len(sdata["memories"]) >= 1
