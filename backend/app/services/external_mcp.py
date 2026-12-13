from __future__ import annotations

import asyncio
import json
import re
import time
from typing import Any
from urllib.parse import urljoin

import httpx

from app.models import McpServer
from app.security import (
    GooglyError,
    secret_vault,
    validate_outbound_url,
    validate_stdio_command,
)

MCP_PROTOCOL_VERSION = "2025-03-26"
MCP_CLIENT_INFO = {"name": "googly-mcp-client", "version": "1.0.0"}


def decrypt_server_headers(server: McpServer) -> dict[str, str]:
    if not server.headers_enc:
        return {}
    try:
        data = secret_vault.decrypt_json(server.headers_enc)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items() if k}
    except Exception:
        pass
    return {}


def _parse_sse_jsonrpc(raw_text: str) -> dict[str, Any]:
    """Extract the last JSON-RPC message payload from a text/event-stream body."""
    last_obj: dict[str, Any] | None = None
    data_lines: list[str] = []
    for line in raw_text.splitlines():
        if line.startswith("data:"):
            data_lines.append(line[5:].lstrip())
        elif line.strip() == "" and data_lines:
            chunk = "\n".join(data_lines).strip()
            data_lines = []
            if chunk:
                try:
                    parsed = json.loads(chunk)
                    if isinstance(parsed, dict):
                        last_obj = parsed
                except json.JSONDecodeError:
                    pass
    if data_lines:
        chunk = "\n".join(data_lines).strip()
        if chunk:
            try:
                parsed = json.loads(chunk)
                if isinstance(parsed, dict):
                    last_obj = parsed
            except json.JSONDecodeError:
                pass
    if last_obj is None:
        raise GooglyError(
            status_code=502,
            detail="External MCP server returned an empty or unparseable SSE response.",
            code="MCP_PROTOCOL_ERROR",
        )
    return last_obj


def _normalize_tool_descriptor(raw: dict[str, Any]) -> dict[str, Any]:
    input_schema = raw.get("inputSchema") or raw.get("input_schema") or {
        "type": "object",
        "properties": {},
    }
    return {
        "name": str(raw.get("name", "")),
        "description": str(raw.get("description") or ""),
        "input_schema": input_schema if isinstance(input_schema, dict) else {"type": "object", "properties": {}},
    }


async def _streamable_http_rpc(
    client: httpx.AsyncClient,
    url: str,
    headers: dict[str, str],
    payload: dict[str, Any],
    session_id: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    req_headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        **headers,
    }
    if session_id:
        req_headers["Mcp-Session-Id"] = session_id

    resp = await client.post(url, headers=req_headers, json=payload)
    new_session_id = resp.headers.get("Mcp-Session-Id") or resp.headers.get("mcp-session-id") or session_id

    if resp.status_code == 202:
        return None, new_session_id
    if resp.status_code >= 400:
        raise GooglyError(
            status_code=502,
            detail=f"External MCP HTTP error {resp.status_code}: {resp.text[:300]}",
            code="MCP_HTTP_ERROR",
        )

    content_type = (resp.headers.get("content-type") or "").lower()
    if "text/event-stream" in content_type:
        return _parse_sse_jsonrpc(resp.text), new_session_id
    if not resp.text.strip():
        return None, new_session_id
    try:
        data = resp.json()
    except Exception as exc:
        raise GooglyError(
            status_code=502,
            detail=f"External MCP returned non-JSON response: {exc}",
            code="MCP_PROTOCOL_ERROR",
        ) from exc
    if isinstance(data, list):
        data = data[0] if data else {}
    return data, new_session_id


async def _run_streamable_http_session(
    endpoint_url: str,
    headers: dict[str, str],
    *,
    method: str,
    params: dict[str, Any] | None = None,
    timeout_s: float = 15.0,
) -> dict[str, Any]:
    validated_url = validate_outbound_url(endpoint_url)
    async with httpx.AsyncClient(timeout=timeout_s, follow_redirects=False) as client:
        init_req = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": MCP_CLIENT_INFO,
            },
        }
        init_res, session_id = await _streamable_http_rpc(client, validated_url, headers, init_req)
        if init_res and "error" in init_res:
            err = init_res["error"]
            raise GooglyError(
                status_code=502,
                detail=f"MCP initialize failed: {err.get('message', err)}",
                code="MCP_INIT_ERROR",
            )

        # Best-effort initialized notification
        try:
            await _streamable_http_rpc(
                client,
                validated_url,
                headers,
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                session_id=session_id,
            )
        except Exception:
            pass

        call_req: dict[str, Any] = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": method,
            "params": params or {},
        }
        call_res, _ = await _streamable_http_rpc(
            client, validated_url, headers, call_req, session_id=session_id
        )
        if not call_res:
            return {}
        if "error" in call_res:
            err = call_res["error"]
            raise GooglyError(
                status_code=502,
                detail=f"MCP {method} failed: {err.get('message', err)}",
                code="MCP_CALL_ERROR",
            )
        return call_res.get("result") or {}


async def _run_sse_mcp_session(
    endpoint_url: str,
    headers: dict[str, str],
    *,
    method: str,
    params: dict[str, Any] | None = None,
    timeout_s: float = 15.0,
) -> dict[str, Any]:
    """Connect to a legacy MCP SSE server (GET SSE -> endpoint event -> POST JSON-RPC)."""
    validated_url = validate_outbound_url(endpoint_url)

    async def _execute() -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=timeout_s, follow_redirects=False) as client:
            sse_headers = {"Accept": "text/event-stream", **headers}
            async with client.stream("GET", validated_url, headers=sse_headers) as stream:
                if stream.status_code >= 400:
                    raise GooglyError(
                        status_code=502,
                        detail=f"External MCP SSE endpoint returned HTTP {stream.status_code}",
                        code="MCP_HTTP_ERROR",
                    )

                post_url: str | None = None
                event_name: str | None = None
                responses: dict[int, dict[str, Any]] = {}
                sent_init = False
                sent_method = False

                async for raw_line in stream.aiter_lines():
                    line = raw_line.strip()
                    if line.startswith("event:"):
                        event_name = line[6:].strip()
                    elif line.startswith("data:"):
                        data_str = line[5:].strip()
                        if event_name == "endpoint" and not post_url:
                            candidate_post = urljoin(validated_url, data_str)
                            post_url = validate_outbound_url(candidate_post)
                            await client.post(
                                post_url,
                                headers={"Content-Type": "application/json", **headers},
                                json={
                                    "jsonrpc": "2.0",
                                    "id": 1,
                                    "method": "initialize",
                                    "params": {
                                        "protocolVersion": MCP_PROTOCOL_VERSION,
                                        "capabilities": {},
                                        "clientInfo": MCP_CLIENT_INFO,
                                    },
                                },
                            )
                            sent_init = True
                        elif data_str.startswith("{"):
                            try:
                                msg = json.loads(data_str)
                            except json.JSONDecodeError:
                                continue
                            msg_id = msg.get("id")
                            if msg_id is not None:
                                responses[int(msg_id)] = msg
                            if sent_init and 1 in responses and not sent_method and post_url:
                                if "error" in responses[1]:
                                    raise GooglyError(
                                        status_code=502,
                                        detail=f"MCP SSE initialize failed: {responses[1]['error']}",
                                        code="MCP_INIT_ERROR",
                                    )
                                await client.post(
                                    post_url,
                                    headers={"Content-Type": "application/json", **headers},
                                    json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                                )
                                await client.post(
                                    post_url,
                                    headers={"Content-Type": "application/json", **headers},
                                    json={
                                        "jsonrpc": "2.0",
                                        "id": 2,
                                        "method": method,
                                        "params": params or {},
                                    },
                                )
                                sent_method = True
                            if 2 in responses:
                                res_msg = responses[2]
                                if "error" in res_msg:
                                    raise GooglyError(
                                        status_code=502,
                                        detail=f"MCP SSE {method} failed: {res_msg['error']}",
                                        code="MCP_CALL_ERROR",
                                    )
                                return res_msg.get("result") or {}
        raise GooglyError(
            status_code=502,
            detail="External MCP SSE stream closed before returning a response.",
            code="MCP_PROTOCOL_ERROR",
        )

    try:
        return await asyncio.wait_for(_execute(), timeout=timeout_s)
    except asyncio.TimeoutError as exc:
        raise GooglyError(
            status_code=504,
            detail=f"External MCP SSE request timed out after {int(timeout_s)}s.",
            code="MCP_TIMEOUT",
        ) from exc


async def _run_stdio_mcp_session(
    command_config: dict[str, Any],
    env_vars: dict[str, str],
    *,
    method: str,
    params: dict[str, Any] | None = None,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    """Run an admin-gated stdio MCP server subprocess with sanitized env and 30s timeout."""
    validated = validate_stdio_command(command_config, is_admin=True)
    executable = validated["command"]
    args = validated["args"]

    # Strictly sanitized environment (never leak host os.environ secrets)
    sanitized_env = {
        "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
        "HOME": "/tmp",
        **{k: v for k, v in env_vars.items() if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", k)},
    }

    proc = await asyncio.create_subprocess_exec(
        executable,
        *args,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env=sanitized_env,
    )

    async def _send(msg: dict[str, Any]) -> None:
        assert proc.stdin is not None
        proc.stdin.write((json.dumps(msg) + "\n").encode("utf-8"))
        await proc.stdin.drain()

    async def _read_for_id(expected_id: int) -> dict[str, Any]:
        assert proc.stdout is not None
        while True:
            line = await proc.stdout.readline()
            if not line:
                err_out = ""
                if proc.stderr:
                    err_out = (await proc.stderr.read()).decode("utf-8", errors="ignore")[:300]
                raise GooglyError(
                    status_code=502,
                    detail=f"Stdio MCP process exited unexpectedly. {err_out}".strip(),
                    code="MCP_STDIO_ERROR",
                )
            text = line.decode("utf-8", errors="ignore").strip()
            if not text.startswith("{"):
                continue
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                continue
            if parsed.get("id") == expected_id:
                return parsed

    try:
        async def _exchange() -> dict[str, Any]:
            await _send(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": MCP_PROTOCOL_VERSION,
                        "capabilities": {},
                        "clientInfo": MCP_CLIENT_INFO,
                    },
                }
            )
            init_resp = await _read_for_id(1)
            if "error" in init_resp:
                raise GooglyError(
                    status_code=502,
                    detail=f"Stdio MCP initialize failed: {init_resp['error']}",
                    code="MCP_INIT_ERROR",
                )
            await _send({"jsonrpc": "2.0", "method": "notifications/initialized"})
            await _send(
                {
                    "jsonrpc": "2.0",
                    "id": 2,
                    "method": method,
                    "params": params or {},
                }
            )
            call_resp = await _read_for_id(2)
            if "error" in call_resp:
                raise GooglyError(
                    status_code=502,
                    detail=f"Stdio MCP {method} failed: {call_resp['error']}",
                    code="MCP_CALL_ERROR",
                )
            return call_resp.get("result") or {}

        return await asyncio.wait_for(_exchange(), timeout=timeout_s)
    except asyncio.TimeoutError as exc:
        raise GooglyError(
            status_code=504,
            detail=f"Stdio MCP server timed out after {int(timeout_s)}s.",
            code="MCP_TIMEOUT",
        ) from exc
    finally:
        try:
            proc.terminate()
            await asyncio.wait_for(proc.wait(), timeout=2.0)
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass


async def _dispatch_server_rpc(
    server: McpServer,
    *,
    method: str,
    params: dict[str, Any] | None = None,
    timeout_s: float = 15.0,
) -> dict[str, Any]:
    headers = decrypt_server_headers(server)
    transport = (server.transport or "streamable_http").lower()

    if transport == "streamable_http":
        if not server.endpoint_url:
            raise GooglyError(status_code=422, detail="endpoint_url is required", code="INVALID_MCP_CONFIG")
        return await _run_streamable_http_session(
            server.endpoint_url, headers, method=method, params=params, timeout_s=timeout_s
        )
    if transport == "sse":
        if not server.endpoint_url:
            raise GooglyError(status_code=422, detail="endpoint_url is required", code="INVALID_MCP_CONFIG")
        return await _run_sse_mcp_session(
            server.endpoint_url, headers, method=method, params=params, timeout_s=timeout_s
        )
    if transport == "stdio":
        if not server.command:
            raise GooglyError(status_code=422, detail="command is required for stdio transport", code="INVALID_MCP_CONFIG")
        return await _run_stdio_mcp_session(
            server.command, headers, method=method, params=params, timeout_s=min(timeout_s, 30.0)
        )
    raise GooglyError(
        status_code=422,
        detail=f"Unsupported MCP transport '{server.transport}'",
        code="INVALID_MCP_TRANSPORT",
    )


async def test_external_mcp_server(server: McpServer) -> dict[str, Any]:
    """Run live MCP initialize + tools/list handshake against an external MCP server."""
    started = time.perf_counter()
    try:
        result = await _dispatch_server_rpc(server, method="tools/list", params={}, timeout_s=15.0)
        raw_tools = result.get("tools", []) if isinstance(result, dict) else []
        normalized = [_normalize_tool_descriptor(t) for t in raw_tools if isinstance(t, dict) and t.get("name")]
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "ok": True,
            "latency_ms": elapsed_ms,
            "status": "connected",
            "tools": normalized,
            "error": None,
        }
    except GooglyError as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "ok": False,
            "latency_ms": elapsed_ms,
            "status": f"error: {exc.code or 'failed'}"[:64],
            "tools": [],
            "error": exc.detail,
        }
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            "ok": False,
            "latency_ms": elapsed_ms,
            "status": "error: connection"[:64],
            "tools": [],
            "error": str(exc),
        }


async def call_external_mcp_tool(
    server: McpServer,
    *,
    tool_name: str,
    arguments: dict[str, Any] | None = None,
    timeout_s: float = 30.0,
) -> dict[str, Any]:
    """Invoke a tool on an external MCP server with SSRF enforcement."""
    result = await _dispatch_server_rpc(
        server,
        method="tools/call",
        params={"name": tool_name, "arguments": arguments or {}},
        timeout_s=timeout_s,
    )
    return result if isinstance(result, dict) else {"result": result}
