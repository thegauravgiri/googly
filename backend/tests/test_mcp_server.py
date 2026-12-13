from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.config import settings

EXPECTED_13_MCP_TOOLS = {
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
}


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
async def test_mcp_server_pat_auth_jsonrpc_tools_and_client_configs(client: AsyncClient) -> None:
    """Verify PAT auth, /mcp/info, JSON-RPC 2.0 initialize/tools/list/tools/call, RBAC, revocation, and client-configs."""
    admin_hdrs = await _login_admin(client)
    member_hdrs = await _register_member(client, "mcp.organizer@gdgkathmandu.org", "MCP Organizer")

    # 1. GET /mcp/info returns metadata and all 13 tools
    info_resp = await client.get("/mcp/info")
    assert info_resp.status_code == 200
    info = info_resp.json()
    assert info["name"] == "googly-workspace"
    assert len(info["tools"]) == 13
    assert {t["name"] for t in info["tools"]} == EXPECTED_13_MCP_TOOLS

    # 2. Create PATs (googly_pat_...) for admin and non-admin organizer
    admin_pat_resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=admin_hdrs,
        json={"name": "Admin Antigravity CLI"},
    )
    assert admin_pat_resp.status_code == 201, admin_pat_resp.text
    admin_raw_pat = admin_pat_resp.json()["raw_token"]
    assert admin_raw_pat.startswith("googly_pat_")

    member_pat_resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=member_hdrs,
        json={"name": "Organizer Cursor"},
    )
    assert member_pat_resp.status_code == 201
    member_raw_pat = member_pat_resp.json()["raw_token"]
    member_pat_id = member_pat_resp.json()["token"]["id"]
    assert member_raw_pat.startswith("googly_pat_")

    # 3. Missing or invalid PAT returns 401
    missing_auth = await client.post(
        "/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    )
    assert missing_auth.status_code == 401

    invalid_auth = await client.post(
        "/mcp",
        headers={"Authorization": "Bearer googly_pat_deadbeef_invalidtokenvalue"},
        json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    )
    assert invalid_auth.status_code == 401

    admin_mcp = {"Authorization": f"Bearer {admin_raw_pat}"}
    member_mcp = {"Authorization": f"Bearer {member_raw_pat}"}

    # 4. JSON-RPC 2.0 initialize
    init_resp = await client.post(
        "/mcp",
        headers=admin_mcp,
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "pytest-mcp-client", "version": "1.0.0"},
            },
        },
    )
    assert init_resp.status_code == 200
    init_json = init_resp.json()
    assert init_json["jsonrpc"] == "2.0"
    assert init_json["id"] == 1
    assert init_json["result"]["protocolVersion"] == "2025-03-26"
    assert init_json["result"]["serverInfo"]["name"] == "googly-workspace"

    # 5. JSON-RPC 2.0 tools/list returns all 13 tools
    list_resp = await client.post(
        "/mcp",
        headers=admin_mcp,
        json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    )
    assert list_resp.status_code == 200
    tools = list_resp.json()["result"]["tools"]
    assert len(tools) == 13
    assert {t["name"] for t in tools} == EXPECTED_13_MCP_TOOLS

    async def rpc_call(hdrs: dict[str, str], name: str, arguments: dict) -> dict:
        r = await client.post(
            "/mcp",
            headers=hdrs,
            json={
                "jsonrpc": "2.0",
                "id": 42,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            },
        )
        assert r.status_code == 200, r.text
        return r.json()["result"]

    # 6. tools/call exercises: search_knowledge_base, list_skills, save_memory, list_memories, add_reference
    kb_res = await rpc_call(admin_mcp, "search_knowledge_base", {"query": "Islington College"})
    assert kb_res["isError"] is False
    assert kb_res["structuredContent"]["total"] >= 1

    skills_res = await rpc_call(admin_mcp, "list_skills", {})
    assert skills_res["isError"] is False
    assert skills_res["structuredContent"]["total"] == 6

    mem_save = await rpc_call(
        member_mcp,
        "save_memory",
        {"content": "MCP_ORGANIZER_PERSONAL_NOTE", "scope": "user", "category": "preference"},
    )
    assert mem_save["isError"] is False

    mem_list_member = await rpc_call(member_mcp, "list_memories", {"scope": "user"})
    assert mem_list_member["isError"] is False
    assert any(
        "MCP_ORGANIZER_PERSONAL_NOTE" in m["content"]
        for m in mem_list_member["structuredContent"]["memories"]
    )

    # Admin does NOT see organizer's private memory via list_memories
    mem_list_admin = await rpc_call(admin_mcp, "list_memories", {"scope": "all"})
    assert mem_list_admin["isError"] is False
    assert all(
        "MCP_ORGANIZER_PERSONAL_NOTE" not in m["content"]
        for m in mem_list_admin["structuredContent"]["memories"]
    )

    ref_res = await rpc_call(
        admin_mcp,
        "add_reference",
        {
            "title": "DevFest MCP Added Link",
            "url": "https://gdg.community.dev/gdg-kathmandu/",
            "summary": "Added via MCP tools/call",
            "tags": ["mcp", "devfest"],
        },
    )
    assert ref_res["isError"] is False
    assert ref_res["structuredContent"]["reference"]["title"] == "DevFest MCP Added Link"

    # 7. upsert_kb_document RBAC: non-admin -> pending_review; admin -> published
    org_upsert = await rpc_call(
        member_mcp,
        "upsert_kb_document",
        {
            "slug": "mcp-nonadmin-draft",
            "title": "Organizer MCP Draft Doc",
            "content_md": "# Draft\nSubmitted via Cursor MCP.",
            "evidence_tag": "published",
        },
    )
    assert org_upsert["isError"] is False
    assert org_upsert["structuredContent"]["document"]["status"] == "pending_review"
    assert org_upsert["structuredContent"]["document"]["evidence_tag"] == "draft"
    assert org_upsert["structuredContent"]["review_required"] is True

    admin_upsert = await rpc_call(
        admin_mcp,
        "upsert_kb_document",
        {
            "slug": "mcp-admin-official",
            "title": "Admin MCP Official Doc",
            "content_md": "# Official\nPublished directly via Antigravity CLI MCP.",
            "evidence_tag": "organizer_provided",
        },
    )
    assert admin_upsert["isError"] is False
    assert admin_upsert["structuredContent"]["document"]["status"] == "published"
    assert admin_upsert["structuredContent"]["document"]["evidence_tag"] == "organizer_provided"
    assert admin_upsert["structuredContent"]["review_required"] is False

    # 8. /api/v1/mcp-tokens/client-configs returns Antigravity CLI, Claude Code, and Cursor snippets
    cfg_resp = await client.get(
        f"/api/v1/mcp-tokens/client-configs?token={admin_raw_pat}",
        headers=admin_hdrs,
    )
    assert cfg_resp.status_code == 200
    cfgs = cfg_resp.json()
    assert "antigravity_cli" in cfgs
    assert "claude_code" in cfgs
    assert "cursor" in cfgs
    assert admin_raw_pat in str(cfgs["antigravity_cli"])
    assert admin_raw_pat in str(cfgs["claude_code"])
    assert admin_raw_pat in str(cfgs["cursor"])

    # 9. Revoking PAT immediately returns 401 on subsequent /mcp requests
    revoke_resp = await client.delete(
        f"/api/v1/mcp-tokens/{member_pat_id}", headers=member_hdrs
    )
    assert revoke_resp.status_code == 204

    revoked_call = await client.post(
        "/mcp",
        headers=member_mcp,
        json={"jsonrpc": "2.0", "id": 99, "method": "tools/list"},
    )
    assert revoked_call.status_code == 401
