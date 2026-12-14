from __future__ import annotations

import json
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
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


async def _register_member(client: AsyncClient, email: str, full_name: str) -> tuple[dict[str, str], dict]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "member-password-2026",
            "full_name": full_name,
            "community_role": "technical",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["user"]


@pytest.mark.asyncio
async def test_chats_models_streaming_sharing_and_forking(client: AsyncClient) -> None:
    admin_hdrs = await _login_admin(client)
    member_hdrs, member_user = await _register_member(client, "gaurav@gdgkathmandu.org", "Gaurav Giri")

    # Reject prohibited gemini-2.5-* models on chat creation
    bad = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "Bad Model", "model": "gemini-2.5-pro"},
    )
    assert bad.status_code == 422
    assert bad.json()["code"] == "PROHIBITED_MODEL"

    # Create valid chat with gemini-4-neon
    created = await client.post(
        "/api/v1/chats",
        headers=admin_hdrs,
        json={"title": "New Chat", "model": "gemini-4-neon"},
    )
    assert created.status_code == 201
    chat = created.json()
    chat_id = chat["id"]
    assert chat["model"] == "gemini-4-neon"
    assert chat["can_edit"] is True

    # Streaming with prohibited model rejected immediately with 422
    bad_stream = await client.post(
        f"/api/v1/chats/{chat_id}/stream",
        headers=admin_hdrs,
        json={"content": "Hello", "model": "gemini-2.5-flash"},
    )
    assert bad_stream.status_code == 422

    # Streaming without Gemini key configured emits user_message + actionable error SSE (no fake AI text!)
    stream_resp = await client.post(
        f"/api/v1/chats/{chat_id}/stream",
        headers=admin_hdrs,
        json={"content": "What is the Dec 5 Buildathon schedule?"},
    )
    assert stream_resp.status_code == 200
    assert "text/event-stream" in stream_resp.headers["content-type"]
    body = stream_resp.text
    assert "event: user_message" in body
    assert "event: error" in body
    assert "AI_KEY_NOT_CONFIGURED" in body

    # Verify user message was persisted and chat was auto-titled
    detail = await client.get(f"/api/v1/chats/{chat_id}", headers=admin_hdrs)
    assert detail.status_code == 200
    detail_data = detail.json()
    assert detail_data["title"].startswith("What is the Dec 5 Buildathon")
    assert len(detail_data["messages"]) == 1
    msg_id = detail_data["messages"][0]["id"]

    # Promote message to KB and save to memory
    promoted = await client.post(
        f"/api/v1/chats/{chat_id}/messages/{msg_id}/promote-kb",
        headers=admin_hdrs,
        json={"title": "Dec 5 Schedule Inquiry", "category": "Event Operations"},
    )
    assert promoted.status_code == 201
    assert promoted.json()["status"] == "published"

    saved_mem = await client.post(
        f"/api/v1/chats/{chat_id}/messages/{msg_id}/save-memory",
        headers=admin_hdrs,
        json={"scope": "user", "category": "preference", "pinned": True},
    )
    assert saved_mem.status_code == 201
    assert saved_mem.json()["source_chat_id"] == chat_id

    # Share chat as workspace_collab + add collaborator
    shared = await client.patch(
        f"/api/v1/chats/{chat_id}/share",
        headers=admin_hdrs,
        json={"share_mode": "workspace_collab"},
    )
    assert shared.status_code == 200
    slug = shared.json()["share_slug"]
    assert slug

    add_collab = await client.post(
        f"/api/v1/chats/{chat_id}/collaborators",
        headers=admin_hdrs,
        json={"user_id": member_user["id"], "permission": "edit"},
    )
    assert add_collab.status_code == 201

    # Member sees chat in /api/v1/chats/shared and via /api/v1/shared/{slug}
    shared_list = await client.get("/api/v1/chats/shared", headers=member_hdrs)
    assert shared_list.status_code == 200
    assert any(c["id"] == chat_id for c in shared_list.json()["items"])

    by_slug = await client.get(f"/api/v1/shared/{slug}", headers=member_hdrs)
    assert by_slug.status_code == 200
    assert by_slug.json()["can_edit"] is True

    # Member forks shared chat into their own private chat
    forked = await client.post(f"/api/v1/shared/{slug}/fork", headers=member_hdrs)
    assert forked.status_code == 201
    fork_data = forked.json()
    assert fork_data["owner_id"] == member_user["id"]
    assert fork_data["share_mode"] == "private"
    assert len(fork_data["messages"]) == 1

    # Unauthenticated access rejected for workspace_collab, allowed for link_view
    unauth_ws = await client.get(f"/api/v1/shared/{slug}")
    assert unauth_ws.status_code == 401

    await client.patch(
        f"/api/v1/chats/{chat_id}/share",
        headers=admin_hdrs,
        json={"share_mode": "link_view"},
    )
    unauth_link = await client.get(f"/api/v1/shared/{slug}")
    assert unauth_link.status_code == 200
    assert unauth_link.json()["can_edit"] is False


@pytest.mark.asyncio
async def test_mcp_server_all_12_tools_rbac_and_isolation(client: AsyncClient) -> None:
    admin_hdrs = await _login_admin(client)
    member_hdrs, _member = await _register_member(client, "member-mcp@gdgkathmandu.org", "Member One")

    # 1. Public discovery GET /mcp/info
    info_resp = await client.get("/mcp/info")
    assert info_resp.status_code == 200
    info = info_resp.json()
    assert info["name"] == "googly-workspace"
    assert len(info["tools"]) == 24
    expected_tools = {
        "list_spaces",
        "search_knowledge_base",
        "get_kb_document",
        "upsert_kb_document",
        "list_skills",
        "get_skill",
        "upsert_skill",
        "list_memories",
        "save_memory",
        "add_reference",
        "list_references",
        "list_shared_chats",
        "get_chat_transcript",
        "list_google_docs",
        "read_google_doc",
        "append_google_doc",
        "update_google_doc",
        "list_google_sheets",
        "read_google_sheet",
        "append_google_sheet_rows",
        "update_google_sheet_values",
        "list_google_slides",
        "read_google_presentation",
        "add_google_slide",
    }
    assert {t["name"] for t in info["tools"]} == expected_tools

    # 2. Unauthenticated /mcp returns 401
    unauth = await client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "ping"})
    assert unauth.status_code == 401

    # 3. Create PATs (test both canonical /api/v1/integrations/mcp-tokens and alias /api/v1/mcp-tokens)
    admin_pat_resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=admin_hdrs,
        json={"name": "admin-agy-cli"},
    )
    assert admin_pat_resp.status_code == 201
    admin_raw = admin_pat_resp.json()["raw_token"]
    assert admin_raw.startswith("googly_pat_")

    member_pat_resp = await client.post(
        "/api/v1/integrations/mcp-tokens",
        headers=member_hdrs,
        json={"name": "member-cursor"},
    )
    assert member_pat_resp.status_code == 201
    member_raw = member_pat_resp.json()["raw_token"]
    member_token_id = member_pat_resp.json()["token"]["id"]

    # Check ready-to-copy client configs endpoint
    cfg_resp = await client.get("/api/v1/mcp-tokens/client-configs", headers=admin_hdrs)
    assert cfg_resp.status_code == 200
    cfgs = cfg_resp.json()
    assert "antigravity_cli" in cfgs and "claude_code" in cfgs and "cursor" in cfgs

    admin_mcp_hdrs = {"Authorization": f"Bearer {admin_raw}"}
    member_mcp_hdrs = {"Authorization": f"Bearer {member_raw}"}

    # 4. Full MCP lifecycle: initialize -> notifications/initialized -> ping -> tools/list
    init = await client.post(
        "/mcp",
        headers=admin_mcp_hdrs,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "pytest"}},
        },
    )
    assert init.status_code == 200
    assert init.headers.get("mcp-session-id")
    assert init.json()["result"]["protocolVersion"] == "2025-03-26"

    notif = await client.post(
        "/mcp",
        headers=admin_mcp_hdrs,
        json={"jsonrpc": "2.0", "method": "notifications/initialized"},
    )
    assert notif.status_code == 202

    ping = await client.post(
        "/mcp",
        headers=admin_mcp_hdrs,
        json={"jsonrpc": "2.0", "id": 2, "method": "ping"},
    )
    assert ping.status_code == 200
    assert ping.json()["result"] == {}

    tlist = await client.post(
        "/mcp",
        headers=admin_mcp_hdrs,
        json={"jsonrpc": "2.0", "id": 3, "method": "tools/list"},
    )
    assert tlist.status_code == 200
    assert {t["name"] for t in tlist.json()["result"]["tools"]} == expected_tools

    async def call_tool(hdrs: dict[str, str], tool_name: str, arguments: dict) -> dict:
        r = await client.post(
            "/mcp",
            headers=hdrs,
            json={
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {"name": tool_name, "arguments": arguments},
            },
        )
        assert r.status_code == 200, r.text
        return r.json()["result"]

    # 5. Exercise all 12 tools + RBAC + personal memory isolation
    kb_search = await call_tool(admin_mcp_hdrs, "search_knowledge_base", {"query": "Siman Giri"})
    assert kb_search["isError"] is False
    assert kb_search["structuredContent"]["total"] >= 1
    first_slug = kb_search["structuredContent"]["hits"][0]["slug"]

    kb_get = await call_tool(admin_mcp_hdrs, "get_kb_document", {"id_or_slug": first_slug})
    assert kb_get["isError"] is False
    assert kb_get["structuredContent"]["slug"] == first_slug

    # Member upsert_kb_document forces pending_review!
    member_kb = await call_tool(
        member_mcp_hdrs,
        "upsert_kb_document",
        {
            "slug": "mcp-member-proposal",
            "title": "Member MCP Proposal",
            "content_md": "# Draft proposal from MCP",
            "evidence_tag": "published",
        },
    )
    assert member_kb["isError"] is False
    assert member_kb["structuredContent"]["review_required"] is True
    assert member_kb["structuredContent"]["document"]["status"] == "pending_review"
    assert member_kb["structuredContent"]["document"]["evidence_tag"] == "draft"

    skills_res = await call_tool(admin_mcp_hdrs, "list_skills", {})
    assert skills_res["isError"] is False
    assert skills_res["structuredContent"]["total"] >= 6

    skill_one = await call_tool(admin_mcp_hdrs, "get_skill", {"slug_or_id": "public-copy"})
    assert skill_one["isError"] is False
    assert skill_one["structuredContent"]["slug"] == "public-copy"

    skill_up = await call_tool(
        admin_mcp_hdrs,
        "upsert_skill",
        {
            "slug": "mcp-custom-skill",
            "name": "MCP Custom Skill",
            "description": "Created via MCP",
            "content_md": "# Instructions\nFollow GDG style.",
            "role_tags": ["technical"],
        },
    )
    assert skill_up["isError"] is False
    assert skill_up["structuredContent"]["action"] == "created"

    # Memory isolation: admin saves private user memory; member must NOT see it!
    await call_tool(
        admin_mcp_hdrs,
        "save_memory",
        {"content": "ADMIN_SECRET_PREF_XYZ", "scope": "user", "category": "preference"},
    )
    # Member cannot save global memory
    member_global_err = await call_tool(
        member_mcp_hdrs,
        "save_memory",
        {"content": "Unauthorized global rule", "scope": "global"},
    )
    assert member_global_err["isError"] is True

    member_mems = await call_tool(member_mcp_hdrs, "list_memories", {"scope": "user"})
    assert member_mems["isError"] is False
    assert all("ADMIN_SECRET_PREF_XYZ" not in m["content"] for m in member_mems["structuredContent"]["memories"])

    # References
    ref_add = await call_tool(
        admin_mcp_hdrs,
        "add_reference",
        {"title": "GDG MCP Test Ref", "url": "https://gdg.community.dev/gdg-kathmandu/", "tags": ["test"]},
    )
    assert ref_add["isError"] is False

    ref_list = await call_tool(admin_mcp_hdrs, "list_references", {"query": "GDG MCP Test Ref"})
    assert ref_list["isError"] is False
    assert ref_list["structuredContent"]["total"] >= 1

    # Shared chats & transcript
    chat_c = await client.post("/api/v1/chats", headers=admin_hdrs, json={"title": "MCP Visible Chat"})
    chat_id = chat_c.json()["id"]
    chats_res = await call_tool(admin_mcp_hdrs, "list_shared_chats", {"query": "MCP Visible"})
    assert chats_res["isError"] is False
    assert any(c["id"] == chat_id for c in chats_res["structuredContent"]["chats"])

    transcript = await call_tool(admin_mcp_hdrs, "get_chat_transcript", {"chat_id_or_slug": chat_id})
    assert transcript["isError"] is False
    assert transcript["structuredContent"]["chat"]["id"] == chat_id

    # Resources list & read
    res_list = await client.post(
        "/mcp",
        headers=admin_mcp_hdrs,
        json={"jsonrpc": "2.0", "id": 20, "method": "resources/list"},
    )
    assert res_list.status_code == 200
    assert len(res_list.json()["result"]["resources"]) >= 1

    res_read = await client.post(
        "/mcp",
        headers=admin_mcp_hdrs,
        json={"jsonrpc": "2.0", "id": 21, "method": "resources/read", "params": {"uri": "googly://memory/me"}},
    )
    assert res_read.status_code == 200
    assert "ADMIN_SECRET_PREF_XYZ" in res_read.json()["result"]["contents"][0]["text"]

    # Revoke member PAT -> immediately rejected with 401
    rev = await client.delete(f"/api/v1/integrations/mcp-tokens/{member_token_id}", headers=member_hdrs)
    assert rev.status_code == 204
    revoked_call = await client.post(
        "/mcp",
        headers=member_mcp_hdrs,
        json={"jsonrpc": "2.0", "id": 99, "method": "ping"},
    )
    assert revoked_call.status_code == 401


@pytest.mark.asyncio
async def test_external_mcp_ssrf_google_oauth_and_social_studio(client: AsyncClient) -> None:
    admin_hdrs = await _login_admin(client)

    # SSRF private IP blocked on External MCP server creation
    ssrf_block = await client.post(
        "/api/v1/integrations/mcp-servers",
        headers=admin_hdrs,
        json={
            "name": "Metadata Leak",
            "transport": "streamable_http",
            "endpoint_url": "https://169.254.169.254/latest/meta-data/",
        },
    )
    assert ssrf_block.status_code == 422
    assert ssrf_block.json()["code"] == "SSRF_BLOCKED"

    # Stdio blocked when ENABLE_LOCAL_STDIO_MCP=false
    stdio_block = await client.post(
        "/api/v1/integrations/mcp-servers",
        headers=admin_hdrs,
        json={
            "name": "Local Stdio",
            "transport": "stdio",
            "command": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-memory"]},
        },
    )
    assert stdio_block.status_code == 403
    assert stdio_block.json()["code"] == "STDIO_MCP_DISABLED"

    # Google OAuth status & unconfigured authorize error
    g_status = await client.get("/api/v1/integrations/google/status", headers=admin_hdrs)
    assert g_status.status_code == 200
    assert g_status.json()["connected"] is False

    g_auth_err = await client.post(
        "/api/v1/integrations/google/authorize",
        headers=admin_hdrs,
        json={"include_vertex_scope": False},
    )
    assert g_auth_err.status_code == 400
    assert g_auth_err.json()["code"] == "GOOGLE_OAUTH_NOT_CONFIGURED"

    # Configure Google OAuth in workspace settings -> authorize URL returns real PKCE URL
    await client.patch(
        "/api/v1/settings/workspace",
        headers=admin_hdrs,
        json={
            "google_client_id": "test-client-id.apps.googleusercontent.com",
            "google_client_secret": "test-client-secret",
        },
    )
    g_auth_ok = await client.post(
        "/api/v1/integrations/google/authorize",
        headers=admin_hdrs,
        json={"include_vertex_scope": True},
    )
    assert g_auth_ok.status_code == 200
    auth_url = g_auth_ok.json()["authorize_url"]
    assert "accounts.google.com/o/oauth2/v2/auth" in auth_url
    assert "code_challenge=" in auth_url
    assert "cloud-platform" in auth_url

    # Social Studio: seeded designs, CRUD, presets, speaker assets, generate error when no AI key
    designs = await client.get("/api/v1/social-designs", headers=admin_hdrs)
    assert designs.status_code == 200
    assert designs.json()["total"] >= 2

    presets = await client.get("/api/v1/social-designs/presets", headers=admin_hdrs)
    assert presets.status_code == 200
    assert len(presets.json()["templates"]) == 6
    assert len(presets.json()["themes"]) == 2

    assets = await client.get("/api/v1/social/assets", headers=admin_hdrs)
    assert assets.status_code == 200
    asset_items = assets.json()["items"]
    assert len(asset_items) >= 1
    first_img = await client.get(asset_items[0]["url"])
    assert first_img.status_code == 200
    assert first_img.headers["content-type"].startswith("image/")

    # Social generate rejects prohibited gemini-2.5-* with 422
    bad_gen = await client.post(
        "/api/v1/social-designs/generate",
        headers=admin_hdrs,
        json={"prompt": "Speaker card for Siman Giri", "model": "gemini-2.5-pro"},
    )
    assert bad_gen.status_code == 422

    # Social generate without API key returns 400 AI_KEY_NOT_CONFIGURED (never fake AI text)
    no_key_gen = await client.post(
        "/api/v1/social-designs/generate",
        headers=admin_hdrs,
        json={"prompt": "Speaker card for Siman Giri", "model": "gemini-4-carbon"},
    )
    assert no_key_gen.status_code == 400
    assert no_key_gen.json()["code"] == "AI_KEY_NOT_CONFIGURED"
