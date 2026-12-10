import pytest
from pydantic import ValidationError

from app.schemas import Finding, Severity


def test_rejects_parent_traversal_file_path():
    with pytest.raises(ValidationError):
        Finding(
            severity=Severity.low,
            confidence=0.5,
            file="../secret.py",
            line=2,
            title="x",
            rationale="y",
        )


def test_rejects_confidence_outside_range():
    with pytest.raises(ValidationError):
        Finding(
            severity=Severity.low,
            confidence=1.5,
            file="src/app.py",
            line=2,
            title="x",
            rationale="y",
        )
