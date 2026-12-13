from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.config import settings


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
    assert resp.status_code == 201
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


@pytest.mark.asyncio
async def test_skills_crud_role_filter_and_markdown_export(client: AsyncClient) -> None:
    """Skills CRUD lifecycle, role tag filter, built-in protection, and SKILL.md export."""
    admin_hdrs, _admin = await _login_admin(client)
    member_hdrs, _member = await _register_user(client, "skills.user@gdgkathmandu.org", "Skills User")

    # Role filter returns role-specific skills
    partnerships = await client.get("/api/v1/skills?role=partnerships", headers=member_hdrs)
    assert partnerships.status_code == 200
    p_slugs = {s["slug"] for s in partnerships.json()["items"]}
    assert "sponsor-outreach" in p_slugs
    assert "logistics-runsheet" not in p_slugs

    # Create custom skill
    created = await client.post(
        "/api/v1/skills",
        headers=member_hdrs,
        json={
            "name": "DevFest Swag Checklist",
            "slug": "devfest-swag-checklist",
            "description": "Track badges, lanyards, and stickers at registration desks.",
            "role_tags": ["logistics", "volunteer"],
            "content_md": "# Swag Checklist\nVerify counts at 8:00 AM huddle.",
        },
    )
    assert created.status_code == 201, created.text
    skill = created.json()
    assert skill["slug"] == "devfest-swag-checklist"
    assert skill["is_builtin"] is False

    # Read & Update custom skill
    got = await client.get("/api/v1/skills/devfest-swag-checklist", headers=member_hdrs)
    assert got.status_code == 200
    assert got.json()["name"] == "DevFest Swag Checklist"

    updated = await client.patch(
        "/api/v1/skills/devfest-swag-checklist",
        headers=member_hdrs,
        json={
            "description": "Updated swag & lanyard inventory workflow.",
            "role_tags": ["logistics"],
        },
    )
    assert updated.status_code == 200
    assert updated.json()["description"] == "Updated swag & lanyard inventory workflow."
    assert updated.json()["role_tags"] == ["logistics"]

    # Export SKILL.md contains YAML frontmatter
    exported = await client.get("/api/v1/skills/devfest-swag-checklist/export", headers=member_hdrs)
    assert exported.status_code == 200
    assert "devfest-swag-checklist" in exported.text

    # Non-admin cannot delete built-in skill, CAN delete custom skill
    forbid_builtin = await client.delete("/api/v1/skills/public-copy", headers=member_hdrs)
    assert forbid_builtin.status_code == 403

    deleted = await client.delete("/api/v1/skills/devfest-swag-checklist", headers=member_hdrs)
    assert deleted.status_code == 204
    missing = await client.get("/api/v1/skills/devfest-swag-checklist", headers=admin_hdrs)
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_references_crud_and_promote_to_kb(client: AsyncClient) -> None:
    """References CRUD lifecycle and promotion to Global Knowledge Base."""
    admin_hdrs, _admin = await _login_admin(client)
    member_hdrs, _member = await _register_user(client, "refs.user@gdgkathmandu.org", "Refs User")

    # Create reference
    created = await client.post(
        "/api/v1/references",
        headers=admin_hdrs,
        json={
            "title": "DevFest Nepal 2026 Press Kit",
            "url": "https://drive.google.com/drive/folders/press-kit-2026",
            "summary": "Official logos, speaker headshots, and partner lockups.",
            "content_snippet": "Use Dark Blocky DevFest lockups for dark backgrounds.",
            "tags": ["press", "design"],
        },
    )
    assert created.status_code == 201, created.text
    ref = created.json()
    ref_id = ref["id"]
    assert ref["ref_type"] == "drive"

    # Read & Update reference
    fetched = await client.get(f"/api/v1/references/{ref_id}", headers=member_hdrs)
    assert fetched.status_code == 200
    assert fetched.json()["title"] == "DevFest Nepal 2026 Press Kit"

    patched = await client.patch(
        f"/api/v1/references/{ref_id}",
        headers=admin_hdrs,
        json={"summary": "Verified logos, speaker photos, and sponsor lockups."},
    )
    assert patched.status_code == 200
    assert patched.json()["summary"] == "Verified logos, speaker photos, and sponsor lockups."

    # Promote reference to Global KB (admin -> published directly)
    promoted = await client.post(
        f"/api/v1/references/{ref_id}/promote",
        headers=admin_hdrs,
        json={"category": "Deliverables & Runbooks", "evidence_tag": "organizer_provided"},
    )
    assert promoted.status_code == 201, promoted.text
    p_data = promoted.json()
    assert p_data["kb_document"]["status"] == "published"
    assert p_data["kb_document"]["evidence_tag"] == "organizer_provided"
    assert p_data["reference"]["promoted_kb_id"] == p_data["kb_document"]["id"]

    # Promoted KB document is searchable and retrievable
    kb_doc = await client.get(f"/api/v1/kb/{p_data['kb_document']['slug']}", headers=member_hdrs)
    assert kb_doc.status_code == 200
    assert "press-kit-2026" in kb_doc.json()["content_md"]

    # Delete reference
    deleted = await client.delete(f"/api/v1/references/{ref_id}", headers=admin_hdrs)
    assert deleted.status_code == 204
    not_found = await client.get(f"/api/v1/references/{ref_id}", headers=admin_hdrs)
    assert not_found.status_code == 404


@pytest.mark.asyncio
async def test_user_memory_isolation_and_promote_to_global(client: AsyncClient) -> None:
    """Strict User A vs User B personal memory isolation + promoting user memory to Global Memory."""
    admin_hdrs, _admin = await _login_admin(client)
    user_a_hdrs, _user_a = await _register_user(client, "user.a@gdgkathmandu.org", "User Alpha")
    user_b_hdrs, _user_b = await _register_user(client, "user.b@gdgkathmandu.org", "User Beta")

    # User A creates a private user memory
    a_mem_resp = await client.post(
        "/api/v1/memories",
        headers=user_a_hdrs,
        json={
            "scope": "user",
            "category": "preference",
            "content": "USER_A_ONLY_PRIVATE_MEMORY_ALPHA",
            "pinned": True,
        },
    )
    assert a_mem_resp.status_code == 201
    a_mem_id = a_mem_resp.json()["id"]

    # User B creates their own private user memory
    b_mem_resp = await client.post(
        "/api/v1/memories",
        headers=user_b_hdrs,
        json={
            "scope": "user",
            "category": "preference",
            "content": "USER_B_ONLY_PRIVATE_MEMORY_BETA",
        },
    )
    assert b_mem_resp.status_code == 201
    b_mem_id = b_mem_resp.json()["id"]

    # User B NEVER sees User A's private memory (in scope=user or scope=all)
    b_all = await client.get("/api/v1/memories?scope=all", headers=user_b_hdrs)
    assert b_all.status_code == 200
    b_contents = [m["content"] for m in b_all.json()["items"]]
    assert "USER_B_ONLY_PRIVATE_MEMORY_BETA" in b_contents
    assert "USER_A_ONLY_PRIVATE_MEMORY_ALPHA" not in b_contents

    # User A NEVER sees User B's private memory
    a_user = await client.get("/api/v1/memories?scope=user", headers=user_a_hdrs)
    assert a_user.status_code == 200
    a_contents = [m["content"] for m in a_user.json()["items"]]
    assert a_contents == ["USER_A_ONLY_PRIVATE_MEMORY_ALPHA"]

    # User B cannot update or delete User A's memory
    assert (
        await client.patch(
            f"/api/v1/memories/{a_mem_id}",
            headers=user_b_hdrs,
            json={"content": "Tampered"},
        )
    ).status_code == 403
    assert (await client.delete(f"/api/v1/memories/{a_mem_id}", headers=user_b_hdrs)).status_code == 403

    # Non-admin cannot promote a memory to Global Memory
    non_admin_promote = await client.post(
        f"/api/v1/memories/{a_mem_id}/promote",
        headers=user_a_hdrs,
        json={"category": "decision", "pinned": True},
    )
    assert non_admin_promote.status_code == 403

    # Admin cannot promote another user's private memory
    cross_user_promote = await client.post(
        f"/api/v1/memories/{b_mem_id}/promote",
        headers=admin_hdrs,
        json={"category": "decision", "pinned": True},
    )
    assert cross_user_promote.status_code == 403

    # Admin creates a personal user memory and promotes it to Global Memory
    admin_personal = await client.post(
        "/api/v1/memories",
        headers=admin_hdrs,
        json={
            "scope": "user",
            "category": "decision",
            "content": "DECISION: All speaker slides must use 16:9 ratio and Neo-Tactile footer.",
            "pinned": False,
        },
    )
    assert admin_personal.status_code == 201
    admin_mem_id = admin_personal.json()["id"]

    promoted = await client.post(
        f"/api/v1/memories/{admin_mem_id}/promote",
        headers=admin_hdrs,
        json={"category": "guardrail", "pinned": True},
    )
    assert promoted.status_code == 201, promoted.text
    g_mem = promoted.json()
    assert g_mem["scope"] == "global"
    assert g_mem["category"] == "guardrail"
    assert g_mem["pinned"] is True

    # Both User A and User B now see the promoted Global Memory
    for hdrs in (user_a_hdrs, user_b_hdrs):
        g_list = await client.get("/api/v1/memories?scope=global", headers=hdrs)
        assert g_list.status_code == 200
        assert any(
            "All speaker slides must use 16:9 ratio" in m["content"]
            for m in g_list.json()["items"]
        )
