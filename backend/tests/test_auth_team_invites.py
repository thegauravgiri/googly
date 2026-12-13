from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.config import settings


@pytest.mark.asyncio
async def test_bootstrap_first_admin_login_and_me(unseeded_client: AsyncClient) -> None:
    """First user registered on an empty database becomes workspace admin (community_lead)."""
    reg_resp = await unseeded_client.post(
        "/api/v1/auth/register",
        json={
            "email": "founder@gdgkathmandu.org",
            "password": "super-secure-password-2026",
            "full_name": "GDG Lead Founder",
        },
    )
    assert reg_resp.status_code == 201, reg_resp.text
    reg_data = reg_resp.json()
    assert reg_data["token_type"] == "bearer"
    assert reg_data["access_token"]
    assert reg_data["user"]["email"] == "founder@gdgkathmandu.org"
    assert reg_data["user"]["is_admin"] is True
    assert reg_data["user"]["community_role"] == "community_lead"

    # Login with valid credentials succeeds; wrong password returns 401
    bad_login = await unseeded_client.post(
        "/api/v1/auth/login",
        json={"email": "founder@gdgkathmandu.org", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401

    login_resp = await unseeded_client.post(
        "/api/v1/auth/login",
        json={
            "email": "founder@gdgkathmandu.org",
            "password": "super-secure-password-2026",
        },
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Verify /me returns bootstrapped admin profile
    me_resp = await unseeded_client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["id"] == reg_data["user"]["id"]
    assert me_data["is_admin"] is True
    assert me_data["community_role"] == "community_lead"

    # Unauthenticated /me returns 401
    unauth_me = await unseeded_client.get("/api/v1/auth/me")
    assert unauth_me.status_code == 401


@pytest.mark.asyncio
async def test_invite_lifecycle_and_rbac_enforcement(client: AsyncClient) -> None:
    """Admin creates invite -> organizer validates & accepts -> RBAC blocks admin-only actions."""
    admin_login = await client.post(
        "/api/v1/auth/login",
        json={
            "email": settings.googly_admin_email,
            "password": settings.googly_admin_password,
        },
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    admin_user = admin_login.json()["user"]

    # Admin creates an invite for a non-admin organizer (media role)
    inv_create = await client.post(
        "/api/v1/invites",
        headers=admin_headers,
        json={
            "email": "organizer.media@gdgkathmandu.org",
            "community_role": "media",
            "expires_in_days": 5,
        },
    )
    assert inv_create.status_code == 201, inv_create.text
    invite = inv_create.json()
    assert invite["status"] == "pending"
    assert invite["community_role"] == "media"
    assert invite["email"] == "organizer.media@gdgkathmandu.org"
    invite_token = invite["token"]

    # Public invite verification succeeds
    verify_resp = await client.get(f"/api/v1/invites/{invite_token}/verify")
    assert verify_resp.status_code == 200
    verify_data = verify_resp.json()
    assert verify_data["valid"] is True
    assert verify_data["community_role"] == "media"
    assert verify_data["invited_by_name"] == admin_user["full_name"]

    # Wrong email cannot redeem email-locked invite
    mismatch_resp = await client.post(
        f"/api/v1/invites/{invite_token}/accept",
        json={
            "email": "someone.else@gdgkathmandu.org",
            "password": "organizer-password-2026",
            "full_name": "Wrong Email User",
        },
    )
    assert mismatch_resp.status_code == 403

    # Organizer accepts invite -> created as non-admin with assigned role
    accept_resp = await client.post(
        f"/api/v1/invites/{invite_token}/accept",
        json={
            "email": "organizer.media@gdgkathmandu.org",
            "password": "organizer-password-2026",
            "full_name": "Riya Media Organizer",
        },
    )
    assert accept_resp.status_code == 201, accept_resp.text
    org_data = accept_resp.json()
    assert org_data["user"]["is_admin"] is False
    assert org_data["user"]["community_role"] == "media"
    org_headers = {"Authorization": f"Bearer {org_data['access_token']}"}

    # Re-verifying redeemed invite returns 410 Gone
    used_verify = await client.get(f"/api/v1/invites/{invite_token}/verify")
    assert used_verify.status_code == 410

    # Organizer /me works
    org_me = await client.get("/api/v1/auth/me", headers=org_headers)
    assert org_me.status_code == 200
    assert org_me.json()["email"] == "organizer.media@gdgkathmandu.org"

    # RBAC: Non-admin CANNOT update workspace settings
    ws_patch = await client.patch(
        "/api/v1/settings/workspace",
        headers=org_headers,
        json={"workspace_name": "Unauthorized Rename"},
    )
    assert ws_patch.status_code == 403

    # RBAC: Non-admin CANNOT create invites
    inv_forbid = await client.post(
        "/api/v1/invites",
        headers=org_headers,
        json={"community_role": "volunteer"},
    )
    assert inv_forbid.status_code == 403

    # RBAC: Non-admin creates a KB doc (forced pending_review) and CANNOT approve it
    kb_create = await client.post(
        "/api/v1/kb",
        headers=org_headers,
        json={
            "title": "Media Social Posting Cadence",
            "category": "Event Operations",
            "evidence_tag": "published",
            "status": "published",
            "content_md": "# Posting Schedule\nDaily countdown posts at 6 PM NPT.",
            "tags": ["media", "social"],
        },
    )
    assert kb_create.status_code == 201
    doc = kb_create.json()
    assert doc["status"] == "pending_review"
    assert doc["evidence_tag"] == "draft"

    approve_forbid = await client.post(
        f"/api/v1/kb/{doc['slug']}/approve",
        headers=org_headers,
        json={"evidence_tag": "organizer_provided"},
    )
    assert approve_forbid.status_code == 403

    # Admin CAN approve the KB doc to published
    approve_ok = await client.post(
        f"/api/v1/kb/{doc['slug']}/approve",
        headers=admin_headers,
        json={"evidence_tag": "organizer_provided", "change_note": "Approved by admin"},
    )
    assert approve_ok.status_code == 200
    assert approve_ok.json()["status"] == "published"

    # Team directory lists both admin and organizer; non-admin cannot mutate roles
    team_list = await client.get("/api/v1/team/members", headers=org_headers)
    assert team_list.status_code == 200
    emails = {m["email"] for m in team_list.json()["items"]}
    assert {settings.googly_admin_email.lower(), "organizer.media@gdgkathmandu.org"}.issubset(emails)

    role_forbid = await client.patch(
        f"/api/v1/team/members/{org_data['user']['id']}",
        headers=org_headers,
        json={"is_admin": True},
    )
    assert role_forbid.status_code == 403
