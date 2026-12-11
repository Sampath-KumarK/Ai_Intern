"""Pydantic v2 structured output contract and input models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


Severity = Literal["low", "medium", "high"]
ReportStatus = Literal["ok", "uncertain", "rejected", "error"]
OverallVerdict = Literal["compliant", "needs_revision", "uncertain", "rejected"]


class StyleRule(BaseModel):
    """Single enforceable rule in a brand style guide."""

    rule_id: str = Field(..., min_length=1, max_length=32)
    title: str = Field(..., min_length=1, max_length=120)
    severity: Severity
    description: str = Field(..., min_length=1, max_length=500)
    forbidden_terms: list[str] = Field(default_factory=list)
    guidance: str = Field(..., min_length=1, max_length=500)


class StyleGuide(BaseModel):
    """Structured brand style guide supplied as untrusted source data."""

    brand_name: str = Field(..., min_length=1, max_length=120)
    industry: str = Field(default="General", max_length=120)
    tone_pillars: list[str] = Field(default_factory=list)
    rules: list[StyleRule] = Field(..., min_length=1)


class CheckRequest(BaseModel):
    """Validated input payload for checking brand copy."""

    copy_text: str = Field(..., description="Marketing or product copy to evaluate.")
    style_guide: StyleGuide
    backend: Literal["local", "llm"] = Field(default="local")


class Violation(BaseModel):
    """Individual style guide violation anchored to an exact excerpt."""

    rule_id: str = Field(..., min_length=1)
    rule_title: str = Field(..., min_length=1)
    severity: Severity
    excerpt: str = Field(..., min_length=1, description="Exact substring from source copy.")
    explanation: str = Field(..., min_length=1)
    suggested_revision: str = Field(..., min_length=1)
    confidence: float = Field(..., ge=0.0, le=1.0)


class ModelMetadata(BaseModel):
    """Execution metadata for auditability and reproducibility."""

    backend: Literal["local", "llm", "fallback"]
    model_name: str
    temperature: float = Field(..., ge=0.0, le=2.0)
    prompt_version: str
    prompt_sha256: str


class BrandVoiceReport(BaseModel):
    """Structured output contract returned by all backends and error paths."""

    status: ReportStatus
    overall_verdict: OverallVerdict
    brand_name: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    uncertainty_reasons: list[str] = Field(default_factory=list)
    violations: list[Violation] = Field(default_factory=list)
    suggested_full_revision: str | None = None
    injection_detected: bool = False
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    model_info: ModelMetadata

    @field_validator("confidence")
    @classmethod
    def _round_confidence(cls, value: float) -> float:
        return round(value, 3)


def export_report_json_schema() -> dict:
    """Return the JSON Schema dictionary for BrandVoiceReport."""
    return BrandVoiceReport.model_json_schema()
