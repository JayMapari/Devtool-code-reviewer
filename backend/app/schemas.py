from enum import Enum

from pydantic import BaseModel, Field, field_validator


class Severity(str, Enum):
    high = "high"
    medium = "medium"
    low = "low"


class Finding(BaseModel):
    severity: Severity
    confidence: float = Field(ge=0, le=1)
    file: str = Field(min_length=1, max_length=500)
    line: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    rationale: str = Field(min_length=1, max_length=3000)
    suggested_fix: str = Field(default="", max_length=3000)

    @field_validator("file")
    @classmethod
    def reject_absolute_or_parent_paths(cls, value: str) -> str:
        normalized = value.replace("\\", "/")
        if normalized.startswith("/") or ".." in normalized.split("/"):
            raise ValueError("file must be a repository-relative path")
        return normalized


class ReviewResult(BaseModel):
    summary: str = Field(default="", max_length=1000)
    findings: list[Finding] = Field(default_factory=list, max_length=50)
