from __future__ import annotations

import asyncio
import os
import secrets

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.models import ROLE_AVATAR_COLORS, Invite, User, ensure_utc, utcnow
from app.schemas import (
    AuthResponse,
    LoginRequest,
    RegisterRequest,
    UpdateMeRequest,
    UserOut,
    serialize_user,
)
from app.security import (
    GooglyError,
    create_access_token,
    hash_password_async,
    secret_vault,
    verify_password_async,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class GoogleSignInRequest(BaseModel):
    id_token: str


def _verify_firebase_token(token: str) -> dict:
    from google.auth.transport import requests as g_requests
    from google.oauth2 import id_token as g_id_token

    project_id = (
        os.getenv("FIREBASE_PROJECT_ID")
        or os.getenv("FIRESTORE_PROJECT_ID")
        or os.getenv("GOOGLE_CLOUD_PROJECT")
        or ""
    )
    return g_id_token.verify_firebase_token(
        token, g_requests.Request(), audience=project_id
    )


@router.post("/google", response_model=AuthResponse)
async def google_sign_in(
    payload: GoogleSignInRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    """Invite-only sign-in with a Firebase (Google) ID token."""
    try:
        claims = await asyncio.to_thread(_verify_firebase_token, payload.id_token)
    except Exception:
        claims = None
    if not claims or not claims.get("email"):
        raise GooglyError(
            status_code=401, detail="Google sign-in could not be verified", code="INVALID_GOOGLE_TOKEN"
        )
    if claims.get("email_verified") is False:
        raise GooglyError(
            status_code=403, detail="Google email is not verified", code="EMAIL_NOT_VERIFIED"
        )
    email = str(claims["email"]).strip().lower()
    full_name = (claims.get("name") or email.split("@")[0]).strip()[:120]

    res = await db.execute(select(User).where(User.email == email))
    user = res.scalar_one_or_none()

    if user is None:
        count = int((await db.execute(select(func.count(User.id)))).scalar() or 0)
        invite: Invite | None = None
        if count == 0:
            role, is_admin = "community_lead", True
        else:
            inv_res = await db.execute(
                select(Invite).where(
                    func.lower(Invite.email) == email, Invite.accepted_by_id.is_(None)
                )
            )
            for cand in inv_res.scalars():
                exp = ensure_utc(cand.expires_at)
                if exp is None or exp > utcnow():
                    invite = cand
                    break
            if invite is None:
                raise GooglyError(
                    status_code=403,
                    detail="Access restricted: ask a GDG lead to invite this email.",
                    code="NOT_INVITED",
                )
            role = invite.community_role
            is_admin = role == "community_lead"
        user = User(
            email=email,
            password_hash=await hash_password_async(secrets.token_urlsafe(32)),
            full_name=full_name,
            community_role=role,
            avatar_color=ROLE_AVATAR_COLORS.get(role, "#4285F4"),
            is_admin=is_admin,
            created_at=utcnow(),
        )
        db.add(user)
        await db.flush()
        if invite is not None:
            invite.accepted_by_id = user.id
        await db.commit()
        await db.refresh(user)

    token = create_access_token(user_id=user.id, email=user.email, is_admin=user.is_admin)
    return AuthResponse(access_token=token, token_type="bearer", user=serialize_user(user))


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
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

    user_count_res = await db.execute(select(func.count(User.id)))
    user_count = int(user_count_res.scalar() or 0)

    invite: Invite | None = None
    if user_count == 0:
        is_admin = True
        community_role = "community_lead"
    elif payload.invite_token:
        inv_res = await db.execute(
            select(Invite).where(Invite.token == payload.invite_token.strip())
        )
        invite = inv_res.scalar_one_or_none()
        if invite is None:
            raise GooglyError(
                status_code=404,
                detail="Invite token is invalid",
                code="INVALID_INVITE",
            )
        if invite.accepted_by_id is not None:
            raise GooglyError(
                status_code=410,
                detail="Invite token has already been redeemed",
                code="INVITE_ALREADY_USED",
            )
        exp = ensure_utc(invite.expires_at)
        if exp is not None and exp <= utcnow():
            raise GooglyError(
                status_code=410,
                detail="Invite token has expired",
                code="INVITE_EXPIRED",
            )
        if invite.email and invite.email.strip().lower() != email:
            raise GooglyError(
                status_code=403,
                detail="This invite is restricted to a different email address",
                code="INVITE_EMAIL_MISMATCH",
            )
        community_role = invite.community_role
        is_admin = community_role == "community_lead"
    else:
        is_admin = False
        community_role = "volunteer"

    password_hash = await hash_password_async(payload.password)
    avatar_color = ROLE_AVATAR_COLORS.get(community_role, "#4285F4")

    user = User(
        email=email,
        password_hash=password_hash,
        full_name=payload.full_name.strip(),
        community_role=community_role,
        avatar_color=avatar_color,
        is_admin=is_admin,
        created_at=utcnow(),
    )
    db.add(user)
    await db.flush()

    if invite is not None:
        invite.accepted_by_id = user.id

    await db.commit()
    await db.refresh(user)

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        is_admin=user.is_admin,
    )
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        user=serialize_user(user),
    )


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    email = payload.email.strip().lower()
    res = await db.execute(select(User).where(User.email == email))
    user = res.scalar_one_or_none()
    if user is None or not await verify_password_async(payload.password, user.password_hash):
        raise GooglyError(
            status_code=401,
            detail="Invalid email or password",
            code="INVALID_CREDENTIALS",
        )
    token = create_access_token(
        user_id=user.id,
        email=user.email,
        is_admin=user.is_admin,
    )
    return AuthResponse(
        access_token=token,
        token_type="bearer",
        user=serialize_user(user),
    )


@router.get("/me", response_model=UserOut)
async def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return serialize_user(current_user)


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: UpdateMeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.avatar_color is not None:
        current_user.avatar_color = payload.avatar_color.strip()
    if payload.byok_gemini_key is not None:
        cleaned_key = payload.byok_gemini_key.strip()
        current_user.byok_gemini_key_enc = (
            secret_vault.encrypt(cleaned_key) if cleaned_key else None
        )
    if payload.vertex_enabled is not None and current_user.google_oauth_tokens_enc:
        oauth = current_user.get_google_oauth_payload()
        if oauth is not None:
            oauth["vertex_enabled"] = bool(payload.vertex_enabled)
            current_user.google_oauth_tokens_enc = secret_vault.encrypt_json(oauth)

    await db.commit()
    await db.refresh(current_user)
    return serialize_user(current_user)


@router.get("/profile", response_model=UserOut, include_in_schema=False)
async def get_profile_alias(current_user: User = Depends(get_current_user)) -> UserOut:
    return serialize_user(current_user)


@router.patch("/profile", response_model=UserOut, include_in_schema=False)
async def update_profile_alias(
    payload: UpdateMeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    return await update_me(payload=payload, current_user=current_user, db=db)
