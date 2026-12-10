from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Installation, RepositorySetting, Review

router = APIRouter(prefix="/api")


class RepositoryUpdate(BaseModel):
    enabled: bool


def require_user(request: Request) -> set[str]:
    user = request.session.get("github_login")
    if not user:
        raise HTTPException(401, "Sign in with GitHub to continue")
    return set(request.session.get("accounts", [user]))


@router.get("/installations")
def installations(accounts: set[str] = Depends(require_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Installation)
        .where(Installation.account_login.in_(accounts))
        .order_by(Installation.account_login)
    )
    return [
        {
            "installation_id": row.installation_id,
            "account_login": row.account_login,
            "account_type": row.account_type,
        }
        for row in rows
    ]


@router.get("/reviews")
def reviews(
    accounts: set[str] = Depends(require_user), db: Session = Depends(get_db), limit: int = 50
):
    limit = min(max(limit, 1), 100)
    rows = db.scalars(
        select(Review)
        .join(RepositorySetting, Review.repository_id == RepositorySetting.repository_id)
        .join(Installation, RepositorySetting.installation_id == Installation.installation_id)
        .where(Installation.account_login.in_(accounts))
        .order_by(desc(Review.created_at))
        .limit(limit)
    )
    return [
        {
            "id": row.id,
            "repository": row.repository,
            "pull_number": row.pull_number,
            "head_sha": row.head_sha[:12],
            "state": row.state,
            "summary": row.summary,
            "findings": row.findings,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@router.get("/repositories")
def repositories(accounts: set[str] = Depends(require_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(RepositorySetting)
        .join(Installation, RepositorySetting.installation_id == Installation.installation_id)
        .where(Installation.account_login.in_(accounts))
        .order_by(RepositorySetting.full_name)
    )
    return [
        {
            "repository_id": row.repository_id,
            "full_name": row.full_name,
            "installation_id": row.installation_id,
            "enabled": row.enabled,
        }
        for row in rows
    ]


@router.patch("/repositories/{repository_id}")
def update_repository(
    repository_id: int,
    change: RepositoryUpdate,
    accounts: set[str] = Depends(require_user),
    db: Session = Depends(get_db),
):
    row = db.scalar(
        select(RepositorySetting)
        .join(Installation, RepositorySetting.installation_id == Installation.installation_id)
        .where(
            RepositorySetting.repository_id == repository_id,
            Installation.account_login.in_(accounts),
        )
    )
    if row is None:
        raise HTTPException(404, "Repository is not connected")
    row.enabled = change.enabled
    db.commit()
    return {"repository_id": row.repository_id, "full_name": row.full_name, "enabled": row.enabled}
