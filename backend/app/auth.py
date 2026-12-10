import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from app.config import get_settings
from app.github import GitHubClient

router = APIRouter(prefix="/auth")


@router.get("/github")
def login(request: Request):
    settings = get_settings()
    if not settings.github_client_id:
        raise HTTPException(503, "GitHub OAuth is not configured")
    state = secrets.token_urlsafe(32)
    request.session["oauth_state"] = state
    query = urlencode(
        {
            "client_id": settings.github_client_id,
            "redirect_uri": settings.github_oauth_callback_url,
            "scope": "read:user read:org",
            "state": state,
        }
    )
    return RedirectResponse(f"https://github.com/login/oauth/authorize?{query}")


@router.get("/callback")
def callback(request: Request, code: str, state: str):
    settings = get_settings()
    expected_state = request.session.pop("oauth_state", None)
    if not expected_state or not secrets.compare_digest(expected_state, state):
        raise HTTPException(400, "Invalid OAuth state")
    github = GitHubClient()
    try:
        token = github.user_access_token(
            code, settings.github_client_id, settings.github_client_secret
        )
        login_name = github.user_login(token).lower()
        organizations = github.user_organizations(token)
    finally:
        github.close()
    request.session.clear()
    request.session["github_login"] = login_name
    request.session["accounts"] = sorted({login_name, *organizations})
    return RedirectResponse(settings.frontend_origin)


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return {"ok": True}
