from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import McpToken, User
from app.security import (
    GooglyError,
    decode_access_token,
    parse_pat_prefix,
    verify_pat_hash,
)


def _extract_bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        return None
    return parts[1].strip() or None


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),
) -> User:
    token = _extract_bearer_token(authorization)
    if not token:
        raise GooglyError(
            status_code=401,
            detail="Missing Bearer authentication token",
            code="AUTH_REQUIRED",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise GooglyError(
            status_code=401,
            detail="Invalid authentication token payload",
            code="INVALID_TOKEN",
            headers={"WWW-Authenticate": "Bearer"},
        )
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise GooglyError(
            status_code=401,
            detail="Authenticated user account no longer exists",
            code="USER_NOT_FOUND",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def get_optional_user(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),
) -> User | None:
    token = _extract_bearer_token(authorization)
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except GooglyError:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_admin:
        raise GooglyError(
            status_code=403,
            detail="Admin or Community Lead privileges are required for this action",
            code="ADMIN_REQUIRED",
        )
    return current_user


async def verify_pat_token(
    raw_token: str,
    db: AsyncSession,
) -> tuple[McpToken, User] | None:
    """Validate a `googly_pat_<prefix>_<secret>` token against hashed DB records."""
    prefix = parse_pat_prefix(raw_token)
    if not prefix:
        return None
    result = await db.execute(
        select(McpToken).where(
            McpToken.token_prefix == prefix,
            McpToken.revoked_at.is_(None),
        )
    )
    candidates = result.scalars().all()
    matched_pat: McpToken | None = None
    for pat in candidates:
        if verify_pat_hash(raw_token, pat.token_hash):
            matched_pat = pat
            break
    if matched_pat is None:
        return None

    user_res = await db.execute(select(User).where(User.id == matched_pat.user_id))
    user = user_res.scalar_one_or_none()
    if user is None:
        return None

    matched_pat.last_used_at = datetime.now(timezone.utc)
    await db.commit()
    return matched_pat, user


async def get_mcp_pat_auth(
    authorization: Annotated[str | None, Header()] = None,
    db: AsyncSession = Depends(get_db),
) -> tuple[McpToken, User]:
    raw_token = _extract_bearer_token(authorization)
    if not raw_token:
        raise GooglyError(
            status_code=401,
            detail="Missing Googly Personal Access Token (Authorization: Bearer googly_pat_...)",
            code="MCP_AUTH_REQUIRED",
            headers={"WWW-Authenticate": 'Bearer realm="googly-mcp"'},
        )
    verified = await verify_pat_token(raw_token, db)
    if verified is None:
        raise GooglyError(
            status_code=401,
            detail="Invalid or revoked Googly Personal Access Token",
            code="MCP_INVALID_TOKEN",
            headers={"WWW-Authenticate": 'Bearer realm="googly-mcp"'},
        )
    return verified


def require_mcp_scope(pat: McpToken, required_scope: str) -> None:
    scopes = pat.scopes
    if required_scope not in scopes and "admin" not in scopes:
        raise GooglyError(
            status_code=403,
            detail=f"Personal Access Token lacks required scope '{required_scope}'",
            code="MCP_SCOPE_FORBIDDEN",
        )
