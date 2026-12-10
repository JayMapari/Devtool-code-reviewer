import time
from datetime import UTC, datetime

import httpx
import jwt

from app.config import get_settings

API = "https://api.github.com"


class GitHubClient:
    def __init__(
        self,
        app_id: str | None = None,
        private_key: str | None = None,
        http: httpx.Client | None = None,
    ):
        settings = get_settings()
        self.app_id = app_id or settings.github_app_id
        self.private_key = (private_key or settings.github_app_private_key).replace("\\n", "\n")
        self.http = http or httpx.Client(timeout=30)

    def close(self) -> None:
        self.http.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def app_token(self) -> str:
        now = int(time.time())
        return jwt.encode(
            {"iat": now - 30, "exp": now + 540, "iss": self.app_id},
            self.private_key,
            algorithm="RS256",
        )

    def installation_token(self, installation_id: int) -> str:
        response = self.http.post(
            f"{API}/app/installations/{installation_id}/access_tokens",
            headers={
                "Authorization": f"Bearer {self.app_token()}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        response.raise_for_status()
        return response.json()["token"]

    def _headers(self, token: str, accept: str = "application/vnd.github+json") -> dict[str, str]:
        return {
            "Authorization": f"Bearer {token}",
            "Accept": accept,
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def pull_request_diff(self, token: str, repository: str, number: int) -> str:
        response = self.http.get(
            f"{API}/repos/{repository}/pulls/{number}",
            headers=self._headers(token, "application/vnd.github.diff"),
        )
        response.raise_for_status()
        return response.text

    def pull_request_context(self, token: str, repository: str, number: int) -> str:
        response = self.http.get(
            f"{API}/repos/{repository}/pulls/{number}", headers=self._headers(token)
        )
        response.raise_for_status()
        pr = response.json()
        return f"Title: {pr.get('title', '')}\nDescription: {(pr.get('body') or '')[:4000]}"

    def create_check(
        self, token: str, repository: str, head_sha: str, name: str = "AI Python Review"
    ) -> int:
        response = self.http.post(
            f"{API}/repos/{repository}/check-runs",
            headers=self._headers(token),
            json={
                "name": name,
                "head_sha": head_sha,
                "status": "in_progress",
                "started_at": datetime.now(UTC).isoformat(),
            },
        )
        response.raise_for_status()
        return response.json()["id"]

    def get_or_create_check(
        self, token: str, repository: str, head_sha: str, name: str = "AI Python Review"
    ) -> int:
        response = self.http.get(
            f"{API}/repos/{repository}/commits/{head_sha}/check-runs",
            headers=self._headers(token),
            params={"check_name": name, "per_page": 100},
        )
        response.raise_for_status()
        runs = response.json().get("check_runs", [])
        if self.app_id.isdigit():
            runs = [run for run in runs if (run.get("app") or {}).get("id") == int(self.app_id)]
        if runs:
            return runs[0]["id"]
        return self.create_check(token, repository, head_sha, name)

    def complete_check(
        self,
        token: str,
        repository: str,
        check_id: int,
        summary: str,
        findings: list[dict],
        failed: bool = False,
    ) -> None:
        annotations = [
            {
                "path": finding["file"],
                "start_line": finding["line"],
                "end_line": finding["line"],
                "annotation_level": {"high": "failure", "medium": "warning", "low": "notice"}[
                    finding["severity"]
                ],
                "title": f"{finding['severity'].upper()}: {finding['title']}",
                "message": finding["rationale"]
                + (
                    f"\nSuggested fix: {finding['suggested_fix']}"
                    if finding.get("suggested_fix")
                    else ""
                ),
            }
            for finding in findings[:50]
        ]
        title = (
            "Review could not be completed"
            if failed
            else ("Review findings" if findings else "No actionable findings")
        )
        body = {
            "status": "completed",
            "conclusion": "success",  # Advisory in every outcome; never a merge gate.
            "completed_at": datetime.now(UTC).isoformat(),
            "output": {
                "title": title,
                "summary": summary or "Review complete. Findings are advisory.",
                "annotations": annotations,
            },
        }
        response = self.http.patch(
            f"{API}/repos/{repository}/check-runs/{check_id}",
            headers=self._headers(token),
            json=body,
        )
        response.raise_for_status()

    def user_access_token(self, code: str, client_id: str, client_secret: str) -> str:
        response = self.http.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            json={"client_id": client_id, "client_secret": client_secret, "code": code},
        )
        response.raise_for_status()
        token = response.json().get("access_token")
        if not token:
            raise ValueError("GitHub OAuth did not return an access token")
        return token

    def user_login(self, token: str) -> str:
        response = self.http.get("https://api.github.com/user", headers=self._headers(token))
        response.raise_for_status()
        return response.json()["login"]

    def user_organizations(self, token: str) -> list[str]:
        organizations: list[str] = []
        page = 1
        while True:
            response = self.http.get(
                "https://api.github.com/user/orgs",
                headers=self._headers(token),
                params={"per_page": 100, "page": page},
            )
            response.raise_for_status()
            batch = response.json()
            organizations.extend(org["login"].lower() for org in batch if org.get("login"))
            if len(batch) < 100:
                return organizations
            page += 1
