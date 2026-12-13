from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import require_admin
from app.models import ROLE_AVATAR_COLORS, Invite, User, WorkspaceSettings, ensure_utc, utcnow
from app.schemas import (
    AuthResponse,
    InviteCreateRequest,
    InviteListOut,
    InviteOut,
    InviteVerifyOut,
    serialize_invite,
    serialize_user,
)
from app.schemas.auth import InviteAcceptRequest
from app.security import GooglyError, create_access_token, hash_password_async

router = APIRouter(prefix="/api/v1/invites", tags=["invites"])


@router.get("", response_model=InviteListOut)
async def list_invites(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> InviteListOut:
    res = await db.execute(select(Invite).order_by(Invite.created_at.desc()))
    invites = list(res.scalars().all())
    items = [serialize_invite(inv) for inv in invites]
    return InviteListOut(items=items, total=len(items))


@router.post("", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
async def create_invite(
    payload: InviteCreateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> InviteOut:
    now = utcnow()
    invite = Invite(
        token=secrets.token_urlsafe(24),
        email=payload.email.strip().lower() if payload.email else None,
        community_role=payload.community_role,
        created_by_id=admin.id,
        expires_at=now + timedelta(days=payload.expires_in_days),
        created_at=now,
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)
    return serialize_invite(invite)


@router.get("/{token}/verify", response_model=InviteVerifyOut)
async def verify_invite(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> InviteVerifyOut:
    res = await db.execute(select(Invite).where(Invite.token == token.strip()))
    invite = res.scalar_one_or_none()
    if invite is None:
        raise GooglyError(
            status_code=404,
            detail="Invite link not found",
            code="INVITE_NOT_FOUND",
        )
    if invite.accepted_by_id is not None:
        raise GooglyError(
            status_code=410,
            detail="This invite link has already been used",
            code="INVITE_ALREADY_USED",
        )
    exp = ensure_utc(invite.expires_at)
    if exp is not None and exp <= utcnow():
        raise GooglyError(
            status_code=410,
            detail="This invite link has expired",
            code="INVITE_EXPIRED",
        )

    ws_res = await db.execute(select(WorkspaceSettings).where(WorkspaceSettings.id == 1))
    ws = ws_res.scalar_one_or_none()
    workspace_name = ws.workspace_name if ws else "GDG Kathmandu"

    invited_by_name: str | None = None
    if invite.created_by_id:
        creator_res = await db.execute(
            select(User.full_name).where(User.id == invite.created_by_id)
        )
        invited_by_name = creator_res.scalar_one_or_none()

    return InviteVerifyOut(
        valid=True,
        email=invite.email,
        community_role=invite.community_role,
        workspace_name=workspace_name,
        expires_at=exp,
        invited_by_name=invited_by_name,
    )


@router.get("/{token}", response_model=InviteVerifyOut, include_in_schema=False)
async def verify_invite_alias(
    token: str,
    db: AsyncSession = Depends(get_db),
) -> InviteVerifyOut:
    return await verify_invite(token=token, db=db)


@router.post(
    "/{token}/accept",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    include_in_schema=False,
)
async def accept_invite_endpoint(
    token: str,
    payload: InviteAcceptRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    email = payload.email.strip().lower()
    existing_res = await db.execute(select(User).where(User.email == email))
    if existing_res.scalar_one_or_none() is not None:
        raise GooglyError(
            status_code=409,
            detail="An account with this email already exists",
            code="EMAIL_ALREADY_REGISTERED",
        )

    inv_res = await db.execute(select(Invite).where(Invite.token == token.strip()))
    invite = inv_res.scalar_one_or_none()
    if invite is None:
        raise GooglyError(status_code=404, detail="Invite token is invalid", code="INVALID_INVITE")
    if invite.accepted_by_id is not None:
        raise GooglyError(
            status_code=410, detail="Invite token has already been redeemed", code="INVITE_ALREADY_USED"
        )
    exp = ensure_utc(invite.expires_at)
    if exp is not None and exp <= utcnow():
        raise GooglyError(status_code=410, detail="Invite token has expired", code="INVITE_EXPIRED")
    if invite.email and invite.email.strip().lower() != email:
        raise GooglyError(
            status_code=403,
            detail="This invite is restricted to a different email address",
            code="INVITE_EMAIL_MISMATCH",
        )

    community_role = invite.community_role
    is_admin = community_role == "community_lead"
    password_hash = await hash_password_async(payload.password)
    user = User(
        email=email,
        password_hash=password_hash,
        full_name=payload.full_name.strip(),
        community_role=community_role,
        avatar_color=ROLE_AVATAR_COLORS.get(community_role, "#4285F4"),
        is_admin=is_admin,
        created_at=utcnow(),
    )
    db.add(user)
    await db.flush()
    invite.accepted_by_id = user.id
    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(
        user_id=user.id, email=user.email, is_admin=user.is_admin
    )
    return AuthResponse(
        access_token=access_token,
        token_type="bearer",
        user=serialize_user(user),
    )


@router.delete("/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_invite(
    invite_id: str,
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> Response:
    res = await db.execute(select(Invite).where(Invite.id == invite_id))
    invite = res.scalar_one_or_none()
    if invite is None:
        raise GooglyError(
            status_code=404,
            detail="Invite not found",
            code="INVITE_NOT_FOUND",
        )
    await db.delete(invite)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
