from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status
from pydantic import Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.deps import get_current_user, require_admin
from app.models import McpServer, McpToken, User, utcnow
from app.schemas import (
    GooglyBaseModel,
    McpServerCreateRequest,
    McpServerListOut,
    McpServerOut,
    McpServerTestResponse,
    McpServerUpdateRequest,
    McpTokenCreateRequest,
    McpTokenCreateResponse,
    McpTokenListOut,
    McpTokenOut,
    serialize_mcp_server,
    serialize_mcp_token,
)
from app.security import (
    DEFAULT_MCP_SCOPES,
    GooglyError,
    generate_pat,
    secret_vault,
    validate_outbound_url,
    validate_stdio_command,
)
from app.services.external_mcp import call_external_mcp_tool, test_external_mcp_server

router = APIRouter(tags=["mcp-integrations"])


class McpCallToolRequest(GooglyBaseModel):
    tool_name: str = Field(min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


class McpCallToolResponse(GooglyBaseModel):
    ok: bool
    server_id: str
    tool_name: str
    result: Any = None
    error: str | None = None


def _validate_server_transport(
    *,
    transport: str,
    endpoint_url: str | None,
    command: dict[str, Any] | None,
    is_admin: bool,
) -> tuple[str | None, dict[str, Any] | None]:
    t = transport.strip().lower()
    if t in ("streamable_http", "sse"):
        if not endpoint_url or not endpoint_url.strip():
            raise GooglyError(
                status_code=422,
                detail=f"Transport '{t}' requires a valid endpoint_url.",
                code="INVALID_MCP_CONFIG",
            )
        clean_url = validate_outbound_url(endpoint_url)
        return clean_url, None
    if t == "stdio":
        validated_cmd = validate_stdio_command(command, is_admin=is_admin)
        return None, validated_cmd
    raise GooglyError(
        status_code=422,
        detail=f"Unsupported MCP transport '{transport}'",
        code="INVALID_MCP_TRANSPORT",
    )


async def _get_server_or_404(db: AsyncSession, server_id: str) -> McpServer:
    res = await db.execute(select(McpServer).where(McpServer.id == server_id))
    srv = res.scalar_one_or_none()
    if srv is None:
        raise GooglyError(status_code=404, detail="MCP server not found", code="MCP_SERVER_NOT_FOUND")
    return srv


# ---------------------------------------------------------------------------
# External MCP Servers Handlers
# ---------------------------------------------------------------------------


async def _list_mcp_servers(db: AsyncSession) -> McpServerListOut:
    res = await db.execute(select(McpServer).order_by(McpServer.created_at.desc()))
    servers = list(res.scalars().all())
    return McpServerListOut(
        items=[serialize_mcp_server(s) for s in servers],
        total=len(servers),
    )


async def _create_mcp_server(
    payload: McpServerCreateRequest, admin: User, db: AsyncSession
) -> McpServerOut:
    endpoint_url, validated_cmd = _validate_server_transport(
        transport=payload.transport,
        endpoint_url=payload.endpoint_url,
        command=payload.command,
        is_admin=admin.is_admin,
    )
    srv = McpServer(
        name=payload.name.strip(),
        transport=payload.transport,
        endpoint_url=endpoint_url,
        headers_enc=secret_vault.encrypt_json(payload.headers) if payload.headers else None,
        enabled=payload.enabled,
        last_status="untested",
        created_by_id=admin.id,
        created_at=utcnow(),
    )
    srv.command = validated_cmd
    db.add(srv)
    await db.commit()
    await db.refresh(srv)
    return serialize_mcp_server(srv)


async def _update_mcp_server(
    server_id: str, payload: McpServerUpdateRequest, admin: User, db: AsyncSession
) -> McpServerOut:
    srv = await _get_server_or_404(db, server_id)
    new_transport = payload.transport or srv.transport
    new_endpoint = payload.endpoint_url if payload.endpoint_url is not None else srv.endpoint_url
    new_command = payload.command if payload.command is not None else srv.command

    if (
        payload.transport is not None
        or payload.endpoint_url is not None
        or payload.command is not None
    ):
        validated_url, validated_cmd = _validate_server_transport(
            transport=new_transport,
            endpoint_url=new_endpoint,
            command=new_command,
            is_admin=admin.is_admin,
        )
        srv.transport = new_transport
        srv.endpoint_url = validated_url
        srv.command = validated_cmd

    if payload.name is not None:
        srv.name = payload.name.strip()
    if payload.headers is not None:
        srv.headers_enc = secret_vault.encrypt_json(payload.headers) if payload.headers else None
    if payload.enabled is not None:
        srv.enabled = payload.enabled

    await db.commit()
    await db.refresh(srv)
    return serialize_mcp_server(srv)


async def _delete_mcp_server(server_id: str, db: AsyncSession) -> Response:
    srv = await _get_server_or_404(db, server_id)
    await db.delete(srv)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _test_mcp_server(server_id: str, db: AsyncSession) -> McpServerTestResponse:
    srv = await _get_server_or_404(db, server_id)
    result = await test_external_mcp_server(srv)
    srv.last_checked_at = utcnow()
    srv.last_status = result["status"]
    if result["ok"]:
        srv.tools_cache = result["tools"]
    await db.commit()
    return McpServerTestResponse(**result)


async def _call_mcp_server_tool(
    server_id: str, payload: McpCallToolRequest, db: AsyncSession
) -> McpCallToolResponse:
    srv = await _get_server_or_404(db, server_id)
    if not srv.enabled:
        raise GooglyError(status_code=400, detail="MCP server is disabled", code="MCP_SERVER_DISABLED")
    try:
        res = await call_external_mcp_tool(
            srv, tool_name=payload.tool_name, arguments=payload.arguments
        )
        return McpCallToolResponse(
            ok=True,
            server_id=srv.id,
            tool_name=payload.tool_name,
            result=res,
            error=None,
        )
    except GooglyError as exc:
        return McpCallToolResponse(
            ok=False,
            server_id=srv.id,
            tool_name=payload.tool_name,
            result=None,
            error=exc.detail,
        )


# Mount canonical /api/v1/integrations/mcp-servers (ARCHITECTURE.md §5.12)
@router.get("/api/v1/integrations/mcp-servers", response_model=McpServerListOut)
async def list_mcp_servers_v1(
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpServerListOut:
    return await _list_mcp_servers(db)


@router.post(
    "/api/v1/integrations/mcp-servers",
    response_model=McpServerOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_mcp_server_v1(
    payload: McpServerCreateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    return await _create_mcp_server(payload, admin, db)


@router.patch("/api/v1/integrations/mcp-servers/{server_id}", response_model=McpServerOut)
async def update_mcp_server_v1(
    server_id: str,
    payload: McpServerUpdateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    return await _update_mcp_server(server_id, payload, admin, db)


@router.delete(
    "/api/v1/integrations/mcp-servers/{server_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_mcp_server_v1(
    server_id: str,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    return await _delete_mcp_server(server_id, db)


@router.post(
    "/api/v1/integrations/mcp-servers/{server_id}/test",
    response_model=McpServerTestResponse,
)
async def test_mcp_server_v1(
    server_id: str,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerTestResponse:
    return await _test_mcp_server(server_id, db)


@router.post(
    "/api/v1/integrations/mcp-servers/{server_id}/call-tool",
    response_model=McpCallToolResponse,
)
async def call_mcp_server_tool_v1(
    server_id: str,
    payload: McpCallToolRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpCallToolResponse:
    return await _call_mcp_server_tool(server_id, payload, db)


# Alias routes at /api/v1/mcp-servers/*
@router.get("/api/v1/mcp-servers", response_model=McpServerListOut, include_in_schema=False)
async def list_mcp_servers_alias(
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpServerListOut:
    return await _list_mcp_servers(db)


@router.post(
    "/api/v1/mcp-servers",
    response_model=McpServerOut,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_mcp_server_alias(
    payload: McpServerCreateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    return await _create_mcp_server(payload, admin, db)


@router.patch(
    "/api/v1/mcp-servers/{server_id}",
    response_model=McpServerOut,
    include_in_schema=False,
)
async def update_mcp_server_alias(
    server_id: str,
    payload: McpServerUpdateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerOut:
    return await _update_mcp_server(server_id, payload, admin, db)


@router.delete(
    "/api/v1/mcp-servers/{server_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
)
async def delete_mcp_server_alias(
    server_id: str,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    return await _delete_mcp_server(server_id, db)


@router.post(
    "/api/v1/mcp-servers/{server_id}/test",
    response_model=McpServerTestResponse,
    include_in_schema=False,
)
async def test_mcp_server_alias(
    server_id: str,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> McpServerTestResponse:
    return await _test_mcp_server(server_id, db)


@router.post(
    "/api/v1/mcp-servers/{server_id}/call-tool",
    response_model=McpCallToolResponse,
    include_in_schema=False,
)
async def call_mcp_server_tool_alias(
    server_id: str,
    payload: McpCallToolRequest,
    _current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpCallToolResponse:
    return await _call_mcp_server_tool(server_id, payload, db)


# ---------------------------------------------------------------------------
# Googly App MCP Personal Access Tokens (PATs) + Ready-to-Copy Client Configs
# ---------------------------------------------------------------------------


def _build_mcp_client_configs(token_placeholder: str = "googly_pat_YOUR_TOKEN") -> dict[str, Any]:
    mcp_url = f"{settings.app_base_url.rstrip('/')}/mcp"
    auth_header = f"Bearer {token_placeholder}"
    return {
        "mcp_endpoint": mcp_url,
        "antigravity_cli": {
            "cli_command": (
                f'agy mcp add --transport http --header "Authorization: {auth_header}" '
                f"googly {mcp_url}"
            ),
            "config_path": "~/.gemini/config/mcp_config.json",
            "config_json": {
                "mcpServers": {
                    "googly": {
                        "serverUrl": mcp_url,
                        "headers": {"Authorization": auth_header},
                        "timeoutSeconds": 60,
                    }
                }
            },
        },
        "claude_code": {
            "cli_command": (
                f'claude mcp add --transport http googly {mcp_url} '
                f'--header "Authorization: {auth_header}"'
            ),
            "config_path": ".mcp.json",
            "config_json": {
                "mcpServers": {
                    "googly": {
                        "type": "http",
                        "url": mcp_url,
                        "headers": {"Authorization": auth_header},
                    }
                }
            },
        },
        "codex": {
            "cli_command": f"codex mcp add googly --url {mcp_url}",
            "config_path": "~/.codex/config.toml",
            "config_toml": (
                f'[mcp_servers.googly]\nurl = "{mcp_url}"\n'
                f'http_headers = {{ Authorization = "{auth_header}" }}'
            ),
        },
        "cursor": {
            "config_path": ".cursor/mcp.json",
            "config_json": {
                "mcpServers": {
                    "googly": {
                        "url": mcp_url,
                        "headers": {"Authorization": auth_header},
                    }
                }
            },
        },
    }


async def _list_mcp_tokens(current_user: User, db: AsyncSession) -> McpTokenListOut:
    res = await db.execute(
        select(McpToken)
        .where(McpToken.user_id == current_user.id)
        .order_by(McpToken.created_at.desc())
    )
    tokens = list(res.scalars().all())
    return McpTokenListOut(
        items=[serialize_mcp_token(t) for t in tokens],
        total=len(tokens),
    )


async def _create_mcp_token(
    payload: McpTokenCreateRequest, current_user: User, db: AsyncSession
) -> McpTokenCreateResponse:
    valid_scopes = set(DEFAULT_MCP_SCOPES)
    requested_scopes = payload.scopes if payload.scopes is not None else list(DEFAULT_MCP_SCOPES)
    cleaned_scopes = [s.strip() for s in requested_scopes if s.strip() in valid_scopes]
    if not cleaned_scopes:
        cleaned_scopes = list(DEFAULT_MCP_SCOPES)

    raw_token, token_prefix, token_hash = generate_pat()
    pat = McpToken(
        user_id=current_user.id,
        name=payload.name.strip(),
        token_prefix=token_prefix,
        token_hash=token_hash,
        created_at=utcnow(),
    )
    pat.scopes = cleaned_scopes
    db.add(pat)
    await db.commit()
    await db.refresh(pat)

    return McpTokenCreateResponse(
        token=serialize_mcp_token(pat),
        raw_token=raw_token,
    )


async def _revoke_mcp_token(
    token_id: str, current_user: User, db: AsyncSession
) -> Response:
    res = await db.execute(select(McpToken).where(McpToken.id == token_id))
    pat = res.scalar_one_or_none()
    if pat is None:
        raise GooglyError(status_code=404, detail="MCP token not found", code="MCP_TOKEN_NOT_FOUND")
    if pat.user_id != current_user.id and not current_user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Only the token owner or a workspace admin can revoke this token",
            code="FORBIDDEN",
        )
    if pat.revoked_at is None:
        pat.revoked_at = utcnow()
        await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# Canonical /api/v1/integrations/mcp-tokens (ARCHITECTURE.md §5.12)
@router.get("/api/v1/integrations/mcp-tokens/client-configs")
async def get_mcp_client_configs_v1(
    token: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return _build_mcp_client_configs(token or "googly_pat_YOUR_TOKEN")


@router.get("/api/v1/integrations/mcp-tokens", response_model=McpTokenListOut)
async def list_mcp_tokens_v1(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpTokenListOut:
    return await _list_mcp_tokens(current_user, db)


@router.post(
    "/api/v1/integrations/mcp-tokens",
    response_model=McpTokenCreateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_mcp_token_v1(
    payload: McpTokenCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpTokenCreateResponse:
    return await _create_mcp_token(payload, current_user, db)


@router.delete(
    "/api/v1/integrations/mcp-tokens/{token_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_mcp_token_v1(
    token_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    return await _revoke_mcp_token(token_id, current_user, db)


# Alias routes at /api/v1/mcp-tokens/*
@router.get("/api/v1/mcp-tokens/client-configs", include_in_schema=False)
async def get_mcp_client_configs_alias(
    token: str | None = Query(default=None),
    _current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    return _build_mcp_client_configs(token or "googly_pat_YOUR_TOKEN")


@router.get("/api/v1/mcp-tokens", response_model=McpTokenListOut, include_in_schema=False)
async def list_mcp_tokens_alias(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpTokenListOut:
    return await _list_mcp_tokens(current_user, db)


@router.post(
    "/api/v1/mcp-tokens",
    response_model=McpTokenCreateResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def create_mcp_token_alias(
    payload: McpTokenCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpTokenCreateResponse:
    return await _create_mcp_token(payload, current_user, db)


@router.delete(
    "/api/v1/mcp-tokens/{token_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    include_in_schema=False,
)
async def revoke_mcp_token_alias(
    token_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    return await _revoke_mcp_token(token_id, current_user, db)
