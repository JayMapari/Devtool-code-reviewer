import pytest

from app.providers import OpenAIReviewProvider
from app.schemas import ReviewResult


class FakeResponses:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error

    def parse(self, **_kwargs):
        if self.error:
            raise self.error
        return self.response


class FakeOpenAI:
    def __init__(self, *, response=None, error=None):
        self.responses = FakeResponses(response, error)


def test_provider_rejects_missing_structured_output(monkeypatch):
    monkeypatch.setattr(
        "app.providers.OpenAI",
        lambda **_kwargs: FakeOpenAI(response=type("Response", (), {"output_parsed": None})()),
    )
    provider = OpenAIReviewProvider(api_key="test", model="test")
    with pytest.raises(ValueError, match="no structured review result"):
        provider.review("diff", "context")


def test_provider_surfaces_timeout_for_worker_retry(monkeypatch):
    monkeypatch.setattr(
        "app.providers.OpenAI", lambda **_kwargs: FakeOpenAI(error=TimeoutError("provider timeout"))
    )
    provider = OpenAIReviewProvider(api_key="test", model="test")
    with pytest.raises(TimeoutError, match="provider timeout"):
        provider.review("diff", "context")


def test_provider_returns_parsed_result(monkeypatch):
    expected = ReviewResult(summary="No issues", findings=[])
    monkeypatch.setattr(
        "app.providers.OpenAI",
        lambda **_kwargs: FakeOpenAI(
            response=type("Response", (), {"output_parsed": expected, "usage": None})()
        ),
    )
    provider = OpenAIReviewProvider(api_key="test", model="test")
    assert provider.review("diff", "context") == expected
