import uuid

from app import worker
from app.database import Base, SessionLocal, engine
from app.models import Review
from app.schemas import Finding, ReviewResult, Severity

DIFF = """diff --git a/src/app.py b/src/app.py
--- a/src/app.py
+++ b/src/app.py
@@ -0,0 +1,1 @@
+return user.name
"""


class FakeGitHub:
    def __init__(self):
        self.completed = None

    def installation_token(self, _installation_id):
        return "installation-token"

    def pull_request_diff(self, *_args):
        return DIFF

    def pull_request_context(self, *_args):
        return "title: sample change"

    def get_or_create_check(self, *_args):
        return 5001

    def complete_check(self, _token, _repository, check_id, summary, findings, failed=False):
        self.completed = (check_id, summary, findings, failed)

    def close(self):
        pass


class FakeProvider:
    def __init__(self):
        self.last_usage = {"input_tokens": 100, "output_tokens": 30}
        self.client = type("Client", (), {"close": lambda _self: None})()

    def review(self, _diff, _context):
        return ReviewResult(
            summary="Null guard recommended",
            findings=[
                Finding(
                    severity=Severity.medium,
                    confidence=0.88,
                    file="src/app.py",
                    line=1,
                    title="Guard nullable user",
                    rationale="The user can be missing before this attribute access.",
                )
            ],
        )


def test_worker_publishes_validated_findings_and_saves_summary(monkeypatch):
    Base.metadata.create_all(engine)
    key = uuid.uuid4().hex
    db = SessionLocal()
    review = Review(
        repository=f"fixture/{key}",
        repository_id=uuid.uuid4().int % 2_000_000_000,
        installation_id=uuid.uuid4().int % 2_000_000_000,
        pull_number=14,
        head_sha=uuid.uuid4().hex + uuid.uuid4().hex[:8],
        state="queued",
    )
    db.add(review)
    db.commit()
    review_id = review.id
    db.close()

    github = FakeGitHub()
    monkeypatch.setattr(worker, "GitHubClient", lambda: github)
    monkeypatch.setattr(worker, "get_provider", FakeProvider)
    worker.process_review.run(review_id)

    with SessionLocal() as db:
        saved = db.get(Review, review_id)
        assert saved.state == "completed"
        assert saved.summary == "Null guard recommended"
        assert saved.findings[0]["line"] == 1
    assert github.completed[0] == 5001
    assert github.completed[2][0]["file"] == "src/app.py"
    assert github.completed[3] is False
