import hashlib
import hmac
import uuid

from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.webhooks import process_review


def test_webhook_rejects_bad_signature():
    with TestClient(app) as client:
        response = client.post(
            "/webhooks/github",
            content=b"{}",
            headers={
                "X-GitHub-Delivery": "d1",
                "X-GitHub-Event": "ping",
                "X-Hub-Signature-256": "sha256=nope",
            },
        )
        assert response.status_code == 401


def test_webhook_accepts_and_deduplicates_signed_ping(monkeypatch):
    secret = "test-webhook-secret"
    monkeypatch.setattr(get_settings(), "github_webhook_secret", secret)
    body = b'{"zen":"keep it logically awesome"}'
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    headers = {
        "X-GitHub-Delivery": f"ping-{uuid.uuid4()}",
        "X-GitHub-Event": "ping",
        "X-Hub-Signature-256": signature,
    }
    with TestClient(app) as client:
        assert (
            client.post("/webhooks/github", content=body, headers=headers).json()["duplicate"]
            is False
        )
        assert (
            client.post("/webhooks/github", content=body, headers=headers).json()["duplicate"]
            is True
        )


def test_pull_request_delivery_reuses_one_review_on_retry(monkeypatch):
    secret = "test-webhook-secret"
    monkeypatch.setattr(get_settings(), "github_webhook_secret", secret)
    queued: list[int] = []
    monkeypatch.setattr(process_review, "delay", lambda review_id: queued.append(review_id))
    repo_id = uuid.uuid4().int % 2_000_000_000
    delivery_id = f"pr-{uuid.uuid4()}"
    payload = {
        "action": "opened",
        "installation": {"id": repo_id + 1},
        "repository": {"id": repo_id, "full_name": f"codex-fixture/retry-{repo_id}"},
        "pull_request": {"number": 81, "head": {"sha": uuid.uuid4().hex + uuid.uuid4().hex[:8]}},
    }
    import json

    body = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    headers = {
        "X-GitHub-Delivery": delivery_id,
        "X-GitHub-Event": "pull_request",
        "X-Hub-Signature-256": signature,
    }
    with TestClient(app) as client:
        first = client.post("/webhooks/github", content=body, headers=headers)
        retry = client.post("/webhooks/github", content=body, headers=headers)
        assert first.status_code == 200
        assert retry.json()["duplicate"] is True
    assert len(queued) == 2  # Re-enqueue is safe; the worker claims the DB review atomically.
    assert queued[0] == queued[1]
