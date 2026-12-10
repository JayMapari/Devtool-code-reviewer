import httpx

from app.github import GitHubClient


def test_get_or_create_check_reuses_existing_app_check():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return httpx.Response(200, json={"check_runs": [{"id": 912, "app": {"id": 77}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    github = GitHubClient(app_id="77", private_key="unused", http=client)
    assert github.get_or_create_check("token", "org/repo", "a" * 40) == 912
    assert calls == ["GET"]


def test_check_run_conclusion_is_advisory_even_with_high_findings():
    bodies = []

    def handler(request: httpx.Request) -> httpx.Response:
        bodies.append(request.read())
        return httpx.Response(200, json={"id": 912})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    github = GitHubClient(app_id="77", private_key="unused", http=client)
    finding = {
        "severity": "high",
        "file": "src/main.py",
        "line": 4,
        "title": "Bug",
        "rationale": "Reason",
        "suggested_fix": "Fix",
    }
    github.complete_check("token", "org/repo", 912, "Review findings", [finding])
    assert b'"conclusion":"success"' in bodies[0]
    assert b'"start_line":4' in bodies[0]
