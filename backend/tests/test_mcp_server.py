from __future__ import annotations

import pytest
from httpx import AsyncClient

from app.config import settings

EXPECTED_MCP_TOOLS = {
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
    assert len(info["tools"]) == 24
    assert {t["name"] for t in info["tools"]} == EXPECTED_MCP_TOOLS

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
    assert len(tools) == 24
    assert {t["name"] for t in tools} == EXPECTED_MCP_TOOLS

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


@pytest.mark.asyncio
async def test_mcp_google_docs_and_sheets_write_and_scope_guard(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Antigravity/MCP can write Google Docs & Sheets (via ID or URL) and read-only PATs are blocked."""
    import app.services.app_mcp as app_mcp_mod

    admin_hdrs = await _login_admin(client)

    rw_pat_resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=admin_hdrs,
        json={"name": "Antigravity RW", "scopes": ["kb:read", "kb:write"]},
    )
    assert rw_pat_resp.status_code == 201
    rw_hdrs = {"Authorization": f"Bearer {rw_pat_resp.json()['raw_token']}"}

    ro_pat_resp = await client.post(
        "/api/v1/mcp-tokens",
        headers=admin_hdrs,
        json={"name": "ReadOnly Client", "scopes": ["kb:read"]},
    )
    assert ro_pat_resp.status_code == 201
    ro_hdrs = {"Authorization": f"Bearer {ro_pat_resp.json()['raw_token']}"}

    recorded: list[tuple] = []

    async def fake_append_doc(db, user, file_id: str, text: str):
        recorded.append(("append_doc", file_id, text))
        return {"file_id": file_id, "appended_chars": len(text)}

    async def fake_append_sheet(db, user, spreadsheet_id: str, range_a1: str, rows: list):
        recorded.append(("append_sheet", spreadsheet_id, range_a1, rows))
        return {"spreadsheet_id": spreadsheet_id, "updated_rows": len(rows)}

    monkeypatch.setattr(app_mcp_mod, "append_text_to_google_doc", fake_append_doc)
    monkeypatch.setattr(app_mcp_mod, "append_google_sheet_rows", fake_append_sheet)

    # 1. Append to Google Doc via full URL
    doc_resp = await client.post(
        "/mcp",
        headers=rw_hdrs,
        json={
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {
                "name": "append_google_doc",
                "arguments": {
                    "file_id": "https://docs.google.com/document/d/1ld1Qx0g7f9TWyWHLWOVJExZ-hZsYjv_6np__WAx6pAM/edit?tab=t.0",
                    "text": "Added via Antigravity MCP",
                },
            },
        },
    )
    assert doc_resp.status_code == 200
    assert doc_resp.json()["result"]["isError"] is False
    assert recorded[0] == (
        "append_doc",
        "1ld1Qx0g7f9TWyWHLWOVJExZ-hZsYjv_6np__WAx6pAM",
        "Added via Antigravity MCP",
    )

    # 2. Append rows to Google Sheet via ID
    sheet_resp = await client.post(
        "/mcp",
        headers=rw_hdrs,
        json={
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {
                "name": "append_google_sheet_rows",
                "arguments": {
                    "spreadsheet_id": "sheet-abc-12345",
                    "range_a1": "Speakers!A:C",
                    "rows": [["Sita", "Gemini", "Confirmed"]],
                },
            },
        },
    )
    assert sheet_resp.status_code == 200
    assert sheet_resp.json()["result"]["isError"] is False
    assert recorded[1] == (
        "append_sheet",
        "sheet-abc-12345",
        "Speakers!A:C",
        [["Sita", "Gemini", "Confirmed"]],
    )

    # 3. Read-only PAT cannot invoke write tools on Google Docs or Sheets
    denied_doc = await client.post(
        "/mcp",
        headers=ro_hdrs,
        json={
            "jsonrpc": "2.0",
            "id": 12,
            "method": "tools/call",
            "params": {
                "name": "append_google_doc",
                "arguments": {"file_id": "doc-1234567890", "text": "Blocked"},
            },
        },
    )
    assert denied_doc.status_code == 200
    assert denied_doc.json()["result"]["isError"] is True
    assert "scope" in denied_doc.json()["result"]["structuredContent"]["error"].lower()

    denied_sheet = await client.post(
        "/mcp",
        headers=ro_hdrs,
        json={
            "jsonrpc": "2.0",
            "id": 13,
            "method": "tools/call",
            "params": {
                "name": "update_google_sheet_values",
                "arguments": {"spreadsheet_id": "sheet-1234567890", "range_a1": "A1", "values": [["x"]]},
            },
        },
    )
    assert denied_sheet.status_code == 200
    assert denied_sheet.json()["result"]["isError"] is True
    assert "scope" in denied_sheet.json()["result"]["structuredContent"]["error"].lower()
