from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user, require_admin
from app.models import ROLE_AVATAR_COLORS, User
from app.schemas import TeamListOut, TeamMemberUpdateRequest, UserOut, serialize_user
from app.security import GooglyError

router = APIRouter(prefix="/api/v1/team", tags=["team"])


@router.get("", response_model=TeamListOut, include_in_schema=False)
@router.get("/members", response_model=TeamListOut)
async def list_team_members(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> TeamListOut:
    res = await db.execute(
        select(User).order_by(User.is_admin.desc(), User.created_at.asc())
    )
    users = list(res.scalars().all())
    items = [serialize_user(u, include_private=(u.id == current_user.id)) for u in users]
    return TeamListOut(items=items, total=len(items))


@router.patch("/members/{member_id}", response_model=UserOut)
async def update_team_member(
    member_id: str,
    payload: TeamMemberUpdateRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    res = await db.execute(select(User).where(User.id == member_id))
    target = res.scalar_one_or_none()
    if target is None:
        raise GooglyError(
            status_code=404,
            detail="Team member not found",
            code="USER_NOT_FOUND",
        )

    if payload.is_admin is False and target.is_admin:
        admin_count_res = await db.execute(
            select(func.count(User.id)).where(User.is_admin.is_(True))
        )
        admin_count = int(admin_count_res.scalar() or 0)
        if admin_count <= 1:
            raise GooglyError(
                status_code=400,
                detail="Cannot remove admin privileges from the last remaining workspace admin",
                code="LAST_ADMIN_PROTECTED",
            )

    if payload.community_role is not None:
        target.community_role = payload.community_role
        if target.avatar_color in ROLE_AVATAR_COLORS.values():
            target.avatar_color = ROLE_AVATAR_COLORS.get(payload.community_role, target.avatar_color)
    if payload.is_admin is not None:
        target.is_admin = payload.is_admin

    await db.commit()
    await db.refresh(target)
    return serialize_user(target, include_private=(target.id == admin.id))
