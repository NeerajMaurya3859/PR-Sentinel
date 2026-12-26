"""Private, read-only product-wide analytics endpoints."""
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from app.api.auth import CurrentUser, current_user
from app.api.errors import ApiError
from app.db.models import AnalysisRun, AppUser, AuditEvent, Installation
from app.db.session import new_session

router = APIRouter(prefix="/api/admin", tags=["admin-analytics"])

def require_admin(user: CurrentUser = Depends(current_user)) -> CurrentUser:
    from app.config import get_settings
    allowed = {int(x.strip()) for x in get_settings().admin_github_user_ids.split(",") if x.strip().isdigit()}
    if user.github_user_id not in allowed:
        raise ApiError(403, "admin_required", "Admin access is required")
    return user

class OverviewOut(BaseModel):
    total_users: int
    active_users_30d: int
    installations: int
    connected_repositories: int
    analyses: int
    completed_analyses: int
    failed_analyses: int

class UserOut(BaseModel):
    github_user_id: int
    login: str
    avatar_url: str | None
    first_seen_at: datetime
    last_seen_at: datetime
    repository_count: int

@router.get("/overview", response_model=OverviewOut)
def overview(_: CurrentUser = Depends(require_admin)):
    since = datetime.now(timezone.utc) - timedelta(days=30)
    with new_session() as db:
        users = db.scalars(select(AppUser)).all()
        repos = {int(rid) for u in users for rid in (u.repository_ids or [])}
        return OverviewOut(
            total_users=db.scalar(select(func.count()).select_from(AppUser)) or 0,
            active_users_30d=db.scalar(select(func.count()).select_from(AppUser).where(AppUser.last_seen_at >= since)) or 0,
            installations=db.scalar(select(func.count()).select_from(Installation)) or 0,
            connected_repositories=len(repos),
            analyses=db.scalar(select(func.count()).select_from(AnalysisRun)) or 0,
            completed_analyses=db.scalar(select(func.count()).select_from(AnalysisRun).where(AnalysisRun.status.in_(("completed", "partial")))) or 0,
            failed_analyses=db.scalar(select(func.count()).select_from(AnalysisRun).where(AnalysisRun.status == "failed")) or 0,
        )

@router.get("/users", response_model=list[UserOut])
def users(_: CurrentUser = Depends(require_admin), limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    with new_session() as db:
        rows = db.scalars(select(AppUser).order_by(AppUser.last_seen_at.desc()).limit(limit).offset(offset)).all()
        return [UserOut(github_user_id=u.github_user_id, login=u.login, avatar_url=u.avatar_url,
                        first_seen_at=u.first_seen_at, last_seen_at=u.last_seen_at,
                        repository_count=len(u.repository_ids or [])) for u in rows]
