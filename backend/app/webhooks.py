import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Delivery, Installation, RepositorySetting, Review
from app.security import verify_github_signature
from app.worker import process_review

router = APIRouter()


@router.post("/webhooks/github")
async def github_webhook(
    request: Request,
    db: Session = Depends(get_db),
    signature: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    delivery_id: str | None = Header(default=None, alias="X-GitHub-Delivery"),
    event: str | None = Header(default=None, alias="X-GitHub-Event"),
):
    body = await request.body()
    settings = get_settings()
    if not verify_github_signature(body, signature, settings.github_webhook_secret):
        raise HTTPException(401, "Invalid webhook signature")
    if not delivery_id or not event:
        raise HTTPException(400, "Missing GitHub delivery headers")
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise HTTPException(400, "Webhook body must be JSON") from exc

    duplicate = db.scalar(select(Delivery).where(Delivery.delivery_id == delivery_id))
    if duplicate:
        if event == "pull_request" and payload.get("action") in {
            "opened",
            "reopened",
            "synchronize",
        }:
            pr = payload.get("pull_request") or {}
            repo = payload.get("repository") or {}
            if pr.get("head", {}).get("sha") and repo.get("full_name"):
                setting = db.scalar(
                    select(RepositorySetting).where(RepositorySetting.repository_id == repo["id"])
                )
                if setting and not setting.enabled:
                    return {"accepted": True, "duplicate": True, "skipped": "repository_disabled"}
                pending = db.scalar(
                    select(Review).where(
                        Review.repository == repo["full_name"],
                        Review.pull_number == pr.get("number"),
                        Review.head_sha == pr["head"]["sha"],
                        Review.state.in_(["queued", "failed"]),
                    )
                )
                if pending:
                    process_review.delay(pending.id)
        return {"accepted": True, "duplicate": True}
    db.add(Delivery(delivery_id=delivery_id, event_name=event))
    try:
        if event == "installation" and payload.get("installation"):
            data = payload["installation"]
            installation_id = data["id"]
            row = db.scalar(
                select(Installation).where(Installation.installation_id == installation_id)
            )
            if payload.get("action") == "deleted":
                if row:
                    db.delete(row)
                for setting in db.scalars(
                    select(RepositorySetting).where(
                        RepositorySetting.installation_id == installation_id
                    )
                ):
                    db.delete(setting)
            else:
                account = data.get("account") or {}
                if row is None:
                    row = Installation(installation_id=installation_id)
                    db.add(row)
                row.account_login = account.get("login", "").lower()
                row.account_type = account.get("type", "")

        if event == "installation_repositories" and payload.get("installation"):
            installation_id = payload["installation"]["id"]
            for removed in payload.get("repositories_removed") or []:
                setting = db.scalar(
                    select(RepositorySetting).where(
                        RepositorySetting.repository_id == removed["id"]
                    )
                )
                if setting:
                    db.delete(setting)
            for added in payload.get("repositories_added") or []:
                setting = db.scalar(
                    select(RepositorySetting).where(RepositorySetting.repository_id == added["id"])
                )
                if setting is None:
                    db.add(
                        RepositorySetting(
                            repository_id=added["id"],
                            full_name=added["full_name"],
                            installation_id=installation_id,
                            enabled=True,
                        )
                    )
                else:
                    setting.full_name = added["full_name"]
                    setting.installation_id = installation_id

        if event == "pull_request" and payload.get("action") in {
            "opened",
            "reopened",
            "synchronize",
        }:
            pr = payload.get("pull_request") or {}
            repo = payload.get("repository") or {}
            installation = payload.get("installation") or {}
            if pr.get("head", {}).get("sha") and repo.get("full_name") and installation.get("id"):
                setting = db.scalar(
                    select(RepositorySetting).where(RepositorySetting.repository_id == repo["id"])
                )
                if setting is None:
                    setting = RepositorySetting(
                        repository_id=repo["id"],
                        full_name=repo["full_name"],
                        installation_id=installation["id"],
                        enabled=True,
                    )
                    db.add(setting)
                    db.flush()
                if not setting.enabled:
                    db.commit()
                    return {"accepted": True, "duplicate": False, "skipped": "repository_disabled"}
                review = db.scalar(
                    select(Review).where(
                        Review.repository == repo["full_name"],
                        Review.pull_number == pr["number"],
                        Review.head_sha == pr["head"]["sha"],
                    )
                )
                if review is None:
                    review = Review(
                        repository=repo["full_name"],
                        repository_id=repo["id"],
                        installation_id=installation["id"],
                        pull_number=pr["number"],
                        head_sha=pr["head"]["sha"],
                        state="queued",
                    )
                    db.add(review)
                    db.flush()
                    review_id = review.id
                else:
                    review_id = review.id if review.state in {"queued", "failed"} else None
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"accepted": True, "duplicate": True}
    except Exception:
        db.rollback()
        raise

    if event == "pull_request" and "review_id" in locals() and review_id is not None:
        process_review.delay(review_id)
    return {"accepted": True, "duplicate": False}
