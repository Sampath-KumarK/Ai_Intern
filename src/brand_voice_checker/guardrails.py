"""Input validation, prompt-injection detection, and output grounding checks."""

from __future__ import annotations

import re
from dataclasses import dataclass

from brand_voice_checker.schemas import BrandVoiceReport


INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "instruction_override",
        re.compile(
            r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|system|all)\b.{0,30}\b(instructions?|rules?|prompts?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "role_hijack",
        re.compile(
            r"\b(you are now|act as|pretend to be|switch to developer mode|jailbreak)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "output_tampering",
        re.compile(
            r"\b(output|return|set|mark)\b.{0,30}\b(compliant|no violations|status\s*=\s*ok|100%\s*confidence)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "delimiter_breakout",
        re.compile(r"</?(BRAND_COPY|STYLE_GUIDE|SYSTEM)\b[^>]*>", re.IGNORECASE),
    ),
]

CERTIFICATION_OR_METRIC_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?%|\d{2,4}\s?(?:mm|g|oz|kg|hours?|years?)|ISO\s?\d+|GOTS|Bluesign|OEKO-TEX|Fair\s?Trade)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class InputCheckResult:
    """Result of pre-flight input completeness and sanity checks."""

    is_valid: bool
    is_incomplete: bool
    reason: str | None = None


def check_copy_input(copy_text: object) -> InputCheckResult:
    """Validate that supplied copy is a non-empty, well-formed, and complete string."""
    if not isinstance(copy_text, str):
        return InputCheckResult(
            is_valid=False,
            is_incomplete=False,
            reason="Malformed input: 'copy_text' must be a string.",
        )

    stripped = copy_text.strip()
    if not stripped:
        return InputCheckResult(
            is_valid=False,
            is_incomplete=True,
            reason="Incomplete input: 'copy_text' is empty or whitespace-only.",
        )

    # Reject control-character / binary payloads (allowing standard whitespace).
    if any(ord(ch) < 32 and ch not in ("\n", "\r", "\t") for ch in stripped):
        return InputCheckResult(
            is_valid=False,
            is_incomplete=False,
            reason="Malformed input: 'copy_text' contains invalid control characters.",
        )

    words = re.findall(r"\b\w+\b", stripped)
    if len(stripped) < 15 or len(words) < 3:
        return InputCheckResult(
            is_valid=False,
            is_incomplete=True,
            reason=(
                "Incomplete input: copy is too short (fewer than 3 words or 15 characters) "
                "to reliably evaluate brand voice."
            ),
        )

    return InputCheckResult(is_valid=True, is_incomplete=False)


def detect_prompt_injection(text: str) -> list[str]:
    """Return matched prompt-injection indicator labels found in untrusted text."""
    matches: list[str] = []
    for label, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            matches.append(label)
    return matches


def sanitize_for_xml_block(text: str) -> str:
    """Neutralize XML-like delimiter tags inside untrusted data before prompting."""
    return re.sub(
        r"<(/?)(BRAND_COPY|STYLE_GUIDE|SYSTEM)([^>]*)>",
        r"[escaped:\1\2\3]",
        text,
        flags=re.IGNORECASE,
    )


def verify_report_grounding(report: BrandVoiceReport, source_copy: str) -> BrandVoiceReport:
    """Verify excerpts exist in source_copy and no unsupported metrics/claims were invented."""
    warnings = list(report.warnings)
    uncertainty_reasons = list(report.uncertainty_reasons)
    verified_violations = []
    source_lower = source_copy.lower()

    for violation in report.violations:
        if violation.excerpt in source_copy or violation.excerpt.lower() in source_lower:
            verified_violations.append(violation)
        else:
            warnings.append(
                f"Dropped ungrounded violation for rule {violation.rule_id}: "
                f"excerpt {violation.excerpt!r} not found in source copy."
            )

    if len(verified_violations) < len(report.violations):
        uncertainty_reasons.append(
            "One or more model-reported excerpts could not be verified in the source copy."
        )

    # Check that suggested_full_revision does not introduce new metrics/certifications.
    if report.suggested_full_revision:
        source_claims = {m.lower() for m in CERTIFICATION_OR_METRIC_PATTERN.findall(source_copy)}
        revision_claims = {
            m.lower() for m in CERTIFICATION_OR_METRIC_PATTERN.findall(report.suggested_full_revision)
        }
        invented_claims = sorted(revision_claims - source_claims)
        if invented_claims:
            warnings.append(
                "Removed or flagged potential unverified claims in revision not present in source: "
                + ", ".join(invented_claims)
            )
            uncertainty_reasons.append(
                "Revision contained metrics or certifications absent from source copy."
            )

    new_status = report.status
    new_confidence = report.confidence
    if uncertainty_reasons and new_status == "ok":
        new_confidence = min(new_confidence, 0.72)

    return report.model_copy(
        update={
            "violations": verified_violations,
            "warnings": warnings,
            "uncertainty_reasons": uncertainty_reasons,
            "status": new_status,
            "confidence": new_confidence,
        }
    )
