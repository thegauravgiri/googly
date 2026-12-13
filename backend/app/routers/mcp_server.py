from __future__ import annotations

import json
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Header, Request, Response
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_mcp_pat_auth
from app.models import McpToken, User
from app.security import GooglyError
from app.services.app_mcp import (
    MCP_PROTOCOL_VERSION,
    MCP_SERVER_NAME,
    MCP_SERVER_VERSION,
    execute_mcp_tool,
    get_mcp_info_payload,
    get_mcp_tools_list_result,
    list_mcp_resources,
    read_mcp_resource,
)

router = APIRouter(tags=["mcp-server"])


def _jsonrpc_result(req_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_error(req_id: Any, code: int, message: str, data: Any = None) -> dict[str, Any]:
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": req_id, "error": err}


def _render_mcp_response(
    payload: dict[str, Any] | list[dict[str, Any]],
    *,
    accept_header: str | None,
    session_id: str | None,
) -> Response:
    headers: dict[str, str] = {}
    if session_id:
        headers["Mcp-Session-Id"] = session_id

    accept = (accept_header or "").lower()
    wants_sse_only = (
        "text/event-stream" in accept
        and "application/json" not in accept
        and "*/*" not in accept
    )
    if wants_sse_only:
        body = f"event: message\ndata: {json.dumps(payload, default=str, ensure_ascii=False)}\n\n"
        return Response(
            content=body,
            status_code=200,
            media_type="text/event-stream",
            headers={**headers, "Cache-Control": "no-cache"},
        )
    return JSONResponse(content=payload, status_code=200, headers=headers)


async def _handle_single_rpc(
    msg: dict[str, Any],
    *,
    db: AsyncSession,
    pat: McpToken,
    user: User,
    session_id: str | None,
) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _jsonrpc_error(msg.get("id") if isinstance(msg, dict) else None, -32600, "Invalid Request"), session_id

    req_id = msg.get("id")
    method = str(msg.get("method") or "")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    # Notifications have no id and require no JSON-RPC response body
    if method == "notifications/initialized" or (method.startswith("notifications/") and req_id is None):
        return None, session_id

    if method == "initialize":
        new_session = session_id or f"googly_mcp_{uuid.uuid4().hex}"
        return (
            _jsonrpc_result(
                req_id,
                {
                    "protocolVersion": MCP_PROTOCOL_VERSION,
                    "capabilities": {
                        "tools": {"listChanged": False},
                        "resources": {"subscribe": False, "listChanged": False},
                    },
                    "serverInfo": {
                        "name": MCP_SERVER_NAME,
                        "version": MCP_SERVER_VERSION,
                    },
                },
            ),
            new_session,
        )

    if method == "ping":
        return _jsonrpc_result(req_id, {}), session_id

    if method == "tools/list":
        return _jsonrpc_result(req_id, get_mcp_tools_list_result()), session_id

    if method == "tools/call":
        tool_name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        if not tool_name:
            return _jsonrpc_error(req_id, -32602, "Missing required parameter 'name'"), session_id
        try:
            structured = await execute_mcp_tool(
                db,
                pat=pat,
                user=user,
                name=tool_name,
                arguments=arguments if isinstance(arguments, dict) else {},
            )
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(structured, default=str, ensure_ascii=False),
                            }
                        ],
                        "structuredContent": structured,
                        "isError": False,
                    },
                ),
                session_id,
            )
        except GooglyError as exc:
            err_payload = {"error": exc.detail, "code": exc.code}
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(err_payload, ensure_ascii=False),
                            }
                        ],
                        "structuredContent": err_payload,
                        "isError": True,
                    },
                ),
                session_id,
            )
        except Exception as exc:
            err_payload = {"error": str(exc), "code": "INTERNAL_ERROR"}
            return (
                _jsonrpc_result(
                    req_id,
                    {
                        "content": [
                            {
                                "type": "text",
                                "text": json.dumps(err_payload, ensure_ascii=False),
                            }
                        ],
                        "structuredContent": err_payload,
                        "isError": True,
                    },
                ),
                session_id,
            )

    if method == "resources/list":
        try:
            res = await list_mcp_resources(db, pat=pat, user=user)
            return _jsonrpc_result(req_id, res), session_id
        except GooglyError as exc:
            return _jsonrpc_error(req_id, -32000, exc.detail, {"code": exc.code}), session_id

    if method == "resources/read":
        uri = str(params.get("uri") or "")
        if not uri:
            return _jsonrpc_error(req_id, -32602, "Missing required parameter 'uri'"), session_id
        try:
            res = await read_mcp_resource(db, pat=pat, user=user, uri=uri)
            return _jsonrpc_result(req_id, res), session_id
        except GooglyError as exc:
            return _jsonrpc_error(req_id, -32002, exc.detail, {"code": exc.code}), session_id

    return _jsonrpc_error(req_id, -32601, f"Method '{method}' not found"), session_id


@router.get("/mcp/info")
async def mcp_info() -> dict[str, Any]:
    """Unauthenticated MCP server discovery metadata & 13-tool catalog."""
    return get_mcp_info_payload()


@router.post("/mcp")
async def mcp_streamable_http(
    request: Request,
    accept: str | None = Header(default=None),
    mcp_session_id: str | None = Header(default=None, alias="Mcp-Session-Id"),
    pat_auth: tuple[McpToken, User] = Depends(get_mcp_pat_auth),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Standards-compliant Streamable HTTP JSON-RPC 2.0 Googly MCP Server."""
    pat, user = pat_auth
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content=_jsonrpc_error(None, -32700, "Parse error: invalid JSON body"),
        )

    session_id = mcp_session_id

    if isinstance(body, list):
        if not body:
            return JSONResponse(
                status_code=400,
                content=_jsonrpc_error(None, -32600, "Invalid Request: empty batch"),
            )
        responses: list[dict[str, Any]] = []
        for item in body:
            res_obj, session_id = await _handle_single_rpc(
                item, db=db, pat=pat, user=user, session_id=session_id
            )
            if res_obj is not None:
                responses.append(res_obj)
        if not responses:
            headers = {"Mcp-Session-Id": session_id} if session_id else {}
            return Response(status_code=202, headers=headers)
        return _render_mcp_response(responses, accept_header=accept, session_id=session_id)

    res_obj, session_id = await _handle_single_rpc(
        body, db=db, pat=pat, user=user, session_id=session_id
    )
    if res_obj is None:
        headers = {"Mcp-Session-Id": session_id} if session_id else {}
        return Response(status_code=202, headers=headers)
    return _render_mcp_response(res_obj, accept_header=accept, session_id=session_id)


@router.get("/mcp")
async def mcp_get_not_allowed() -> Response:
    return Response(
        status_code=405,
        headers={"Allow": "POST, DELETE"},
        content=json.dumps({"detail": "Use POST /mcp for Streamable HTTP JSON-RPC 2.0 requests."}),
        media_type="application/json",
    )


@router.delete("/mcp")
async def mcp_delete_session(
    _pat_auth: tuple[McpToken, User] = Depends(get_mcp_pat_auth),
) -> Response:
    return Response(status_code=204)
