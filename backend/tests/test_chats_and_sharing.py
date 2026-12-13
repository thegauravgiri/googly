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
async def test_chat_creation_share_modes_forking_and_promotions(client: AsyncClient) -> None:
    """Test chat CRUD, private/workspace_view/link_view/workspace_collab modes, fork, promote-kb, save-memory, and graceful SSE error."""
    admin_hdrs, _admin = await _login_admin(client)
    user_a_hdrs, _user_a = await _register_user(client, "chat.a@gdgkathmandu.org", "Organizer A")
    user_b_hdrs, user_b = await _register_user(client, "chat.b@gdgkathmandu.org", "Organizer B")

    # 1. User A creates a private chat
    create_resp = await client.post(
        "/api/v1/chats",
        headers=user_a_hdrs,
        json={"title": "Dec 5 Logistics Brainstorm", "model": "gemini-4-neon"},
    )
    assert create_resp.status_code == 201, create_resp.text
    chat = create_resp.json()
    chat_id = chat["id"]
    assert chat["share_mode"] == "private"
    assert chat["can_edit"] is True

    # 2. Stream with no Gemini API key configured -> emits user_message + actionable error SSE event
    stream_resp = await client.post(
        f"/api/v1/chats/{chat_id}/stream",
        headers=user_a_hdrs,
        json={"content": "Summarize Brit Cafe mentor triage desks for Dec 5."},
    )
    assert stream_resp.status_code == 200
    assert "text/event-stream" in stream_resp.headers["content-type"]
    sse_body = stream_resp.text
    assert "event: user_message" in sse_body
    assert "event: error" in sse_body
    assert "AI_KEY_NOT_CONFIGURED" in sse_body

    # Verify user message was saved
    detail_a = await client.get(f"/api/v1/chats/{chat_id}", headers=user_a_hdrs)
    assert detail_a.status_code == 200
    messages = detail_a.json()["messages"]
    assert len(messages) == 1
    msg_id = messages[0]["id"]

    # 3. Private share mode blocks User B completely
    assert (await client.get(f"/api/v1/chats/{chat_id}", headers=user_b_hdrs)).status_code == 403
    assert (
        await client.patch(f"/api/v1/chats/{chat_id}", headers=user_b_hdrs, json={"title": "Nope"})
    ).status_code == 403

    # 4. Share mode = workspace_view -> User B can read, CANNOT edit
    share_wv = await client.patch(
        f"/api/v1/chats/{chat_id}/share",
        headers=user_a_hdrs,
        json={"share_mode": "workspace_view"},
    )
    assert share_wv.status_code == 200
    slug = share_wv.json()["share_slug"]
    assert slug

    read_b = await client.get(f"/api/v1/chats/{chat_id}", headers=user_b_hdrs)
    assert read_b.status_code == 200
    assert read_b.json()["can_edit"] is False

    edit_b_denied = await client.patch(
        f"/api/v1/chats/{chat_id}",
        headers=user_b_hdrs,
        json={"title": "Should Fail"},
    )
    assert edit_b_denied.status_code == 403

    # 5. Share mode = link_view -> readable via /api/v1/shared/{slug} even unauthenticated
    share_lv = await client.patch(
        f"/api/v1/chats/{chat_id}/share",
        headers=user_a_hdrs,
        json={"share_mode": "link_view"},
    )
    assert share_lv.status_code == 200

    anon_read = await client.get(f"/api/v1/shared/{slug}")
    assert anon_read.status_code == 200
    assert anon_read.json()["id"] == chat_id
    assert anon_read.json()["can_edit"] is False
    assert len(anon_read.json()["messages"]) == 1

    # 6. Share mode = workspace_collab -> User B CAN read and edit
    share_wc = await client.patch(
        f"/api/v1/chats/{chat_id}/share",
        headers=user_a_hdrs,
        json={"share_mode": "workspace_collab"},
    )
    assert share_wc.status_code == 200

    collab_edit = await client.patch(
        f"/api/v1/chats/{chat_id}",
        headers=user_b_hdrs,
        json={"title": "Dec 5 Logistics — Co-edited by B"},
    )
    assert collab_edit.status_code == 200
    assert collab_edit.json()["title"] == "Dec 5 Logistics — Co-edited by B"
    assert collab_edit.json()["can_edit"] is True

    # 7. User B forks the shared chat into their own private chat
    fork_resp = await client.post(f"/api/v1/shared/{slug}/fork", headers=user_b_hdrs)
    assert fork_resp.status_code == 201, fork_resp.text
    forked = fork_resp.json()
    assert forked["id"] != chat_id
    assert forked["owner_id"] == user_b["id"]
    assert forked["share_mode"] == "private"
    assert len(forked["messages"]) == 1
    assert forked["messages"][0]["content"] == messages[0]["content"]

    # 8. Promote message to KB (non-admin -> pending_review; admin -> published)
    promo_org = await client.post(
        f"/api/v1/chats/{chat_id}/messages/{msg_id}/promote-kb",
        headers=user_a_hdrs,
        json={"title": "Brit Cafe Mentor Triage Proposal", "category": "Event Operations"},
    )
    assert promo_org.status_code == 201
    assert promo_org.json()["status"] == "pending_review"

    promo_admin = await client.post(
        f"/api/v1/chats/{chat_id}/messages/{msg_id}/promote-kb",
        headers=admin_hdrs,
        json={"title": "Brit Cafe Mentor Triage Official", "category": "Event Operations"},
    )
    assert promo_admin.status_code == 201
    assert promo_admin.json()["status"] == "published"

    # 9. Save message to user memory
    save_mem = await client.post(
        f"/api/v1/chats/{chat_id}/messages/{msg_id}/save-memory",
        headers=user_a_hdrs,
        json={"scope": "user", "category": "logistics", "pinned": True},
    )
    assert save_mem.status_code == 201
    mem_data = save_mem.json()
    assert mem_data["scope"] == "user"
    assert mem_data["source_chat_id"] == chat_id
    assert "Brit Cafe" in mem_data["content"]
