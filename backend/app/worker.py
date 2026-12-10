import logging
import time
from datetime import UTC, datetime, timedelta

from celery import Celery
from sqlalchemy import delete, select, update

from app.config import get_settings
from app.database import SessionLocal
from app.diff import retain_changed_python_findings
from app.github import GitHubClient
from app.models import Review
from app.providers import get_provider

settings = get_settings()
celery_app = Celery("reviewer", broker=settings.redis_url, backend=settings.redis_url)
celery_app.conf.update(
    task_acks_late=True, worker_prefetch_multiplier=1, task_reject_on_worker_lost=True
)
celery_app.conf.beat_schedule = {
    "delete-expired-review-history-daily": {"task": "app.worker.prune_history", "schedule": 86400.0}
}
logger = logging.getLogger(__name__)


@celery_app.task(name="app.worker.process_review", bind=True, max_retries=2, default_retry_delay=20)
def process_review(self, review_id: int):
    db = SessionLocal()
    check_id = None
    token = None
    github = None
    provider = None
    review = None
    started = time.monotonic()
    try:
        review = db.scalar(select(Review).where(Review.id == review_id))
        if review is None or review.state == "completed":
            return
        claimed = db.execute(
            update(Review)
            .where(Review.id == review_id, Review.state.in_(["queued", "failed"]))
            .values(state="running", error_code="", updated_at=datetime.now(UTC))
        )
        if claimed.rowcount != 1:
            return
        db.commit()
        review = db.scalar(select(Review).where(Review.id == review_id))

        github = GitHubClient()
        token = github.installation_token(review.installation_id)
        diff = github.pull_request_diff(token, review.repository, review.pull_number)
        context = github.pull_request_context(token, review.repository, review.pull_number)
        provider = get_provider()
        result = provider.review(diff, context)
        findings = retain_changed_python_findings(result.findings, diff)
        serialized = [finding.model_dump(mode="json") for finding in findings[:50]]
        summary = (
            result.summary
            or f"Review complete. {len(serialized)} actionable finding(s). Findings are advisory."
        )
        check_id = github.get_or_create_check(token, review.repository, review.head_sha)
        github.complete_check(token, review.repository, check_id, summary, serialized)
        review.state = "completed"
        review.summary = summary
        review.findings = serialized
        db.commit()
        logger.info(
            "review_completed review_id=%s findings=%s latency_ms=%s input_tokens=%s output_tokens=%s",
            review.id,
            len(serialized),
            round((time.monotonic() - started) * 1000),
            provider.last_usage.get("input_tokens", 0),
            provider.last_usage.get("output_tokens", 0),
        )
    except Exception as exc:
        db.rollback()
        logger.exception("review_failed review_id=%s", review_id)
        if review is not None:
            review = db.scalar(select(Review).where(Review.id == review_id))
            if review:
                review.state = "failed"
                review.error_code = type(exc).__name__[:80]
                review.summary = (
                    "Review could not be completed. This advisory check does not block merging."
                )
                db.commit()
        retrying = self.request.retries < self.max_retries
        if token and check_id and not retrying:
            try:
                github.complete_check(
                    token,
                    review.repository,
                    check_id,
                    "Review could not be completed; retrying may resolve this transient error.",
                    [],
                    failed=True,
                )
            except Exception:
                logger.exception("check_update_failed review_id=%s", review_id)
        if retrying:
            raise self.retry(exc=exc)
        if token and not check_id and review is not None:
            try:
                check_id = github.get_or_create_check(token, review.repository, review.head_sha)
                github.complete_check(
                    token,
                    review.repository,
                    check_id,
                    "Review could not be completed after retries. This advisory check does not block merging.",
                    [],
                    failed=True,
                )
            except Exception:
                logger.exception("failure_check_publish_failed review_id=%s", review_id)
        logger.error(
            "review_retries_exhausted review_id=%s latency_ms=%s",
            review_id,
            round((time.monotonic() - started) * 1000),
        )
    finally:
        if github:
            github.close()
        if provider:
            provider.client.close()
        db.close()


@celery_app.task(name="app.worker.prune_history")
def prune_history():
    cutoff = datetime.now(UTC) - timedelta(days=30)
    with SessionLocal() as db:
        db.execute(delete(Review).where(Review.created_at < cutoff))
        from app.models import Delivery

        db.execute(delete(Delivery).where(Delivery.received_at < cutoff))
        db.commit()
