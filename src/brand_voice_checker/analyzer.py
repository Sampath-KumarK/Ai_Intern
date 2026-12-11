"""Core Brand Voice Checker engine with validation, guardrails, and fallback."""

from __future__ import annotations

import json
import re
from typing import Any

from pydantic import ValidationError

from brand_voice_checker.guardrails import (
    check_copy_input,
    detect_prompt_injection,
    sanitize_for_xml_block,
    verify_report_grounding,
)
from brand_voice_checker.llm_client import LLMConfig, call_llm_json
from brand_voice_checker.schemas import (
    BrandVoiceReport,
    CheckRequest,
    ModelMetadata,
    StyleGuide,
    StyleRule,
    Violation,
)
from prompts.v1_0_0 import PROMPT_V1_0_0, PromptSpec


# Grounded, non-inventive replacements for common hype/jargon/unverified phrases.
SAFE_TERM_REPLACEMENTS: dict[str, str] = {
    "revolutionary": "new",
    "game-changing": "practical",
    "best ever": "reliable",
    "mind-blowing": "notable",
    "insane": "high",
    "miracle": "effective",
    "ultimate": "everyday",
    "unbelievable": "dependable",
    "guaranteed": "built for daily use",
    "synergy": "fit",
    "disruptive": "distinct",
    "leverage": "use",
    "paradigm": "approach",
    "cutting-edge": "updated",
    "next-gen": "updated",
    "holistic": "complete",
    "100% eco-friendly": "made with lower-impact materials",
    "zero-impact": "designed to reduce waste",
    "chemical-free": "made without added treatments",
    "indestructible": "durable",
    "scientifically proven": "field-tested",
    "utilize": "use",
    "in order to": "to",
    "it is recommended that": "we recommend",
    "was designed by our team": "we designed",
}

ALLOWED_ACRONYMS = {"SPF", "DWR", "YKK", "USA", "UK", "EU", "UV", "GTX"}


def _build_model_metadata(
    backend: str,
    model_name: str,
    prompt_spec: PromptSpec,
) -> ModelMetadata:
    return ModelMetadata(
        backend=backend,  # type: ignore[arg-type]
        model_name=model_name,
        temperature=prompt_spec.recommended_temperature,
        prompt_version=prompt_spec.version,
        prompt_sha256=prompt_spec.sha256_short,
    )


def _error_report(
    *,
    status: str,
    verdict: str,
    brand_name: str,
    error_message: str,
    prompt_spec: PromptSpec,
    warnings: list[str] | None = None,
    uncertainty_reasons: list[str] | None = None,
    injection_detected: bool = False,
) -> BrandVoiceReport:
    return BrandVoiceReport(
        status=status,  # type: ignore[arg-type]
        overall_verdict=verdict,  # type: ignore[arg-type]
        brand_name=brand_name,
        confidence=0.0,
        uncertainty_reasons=uncertainty_reasons or [error_message],
        violations=[],
        suggested_full_revision=None,
        injection_detected=injection_detected,
        warnings=warnings or [],
        error=error_message,
        model_info=_build_model_metadata("local", "deterministic-guardrail-v1", prompt_spec),
    )


def _suggest_term_fix(term: str) -> str:
    replacement = SAFE_TERM_REPLACEMENTS.get(term.lower())
    if replacement:
        return f"Replace {term!r} with {replacement!r} (or a specific, verifiable detail)."
    return f"Remove or rephrase {term!r} using plain, verifiable language."


def _apply_safe_revision(copy_text: str, violations: list[Violation]) -> str:
    """Produce a grounded revision without inventing facts or metrics."""
    revised = copy_text
    for term, replacement in SAFE_TERM_REPLACEMENTS.items():
        pattern = re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)
        revised = pattern.sub(replacement, revised)

    # Normalize ALL-CAPS words (>=4 letters, excluding known acronyms) to title/lower case.
    def _fix_caps(match: re.Match[str]) -> str:
        word = match.group(0)
        if word in ALLOWED_ACRONYMS:
            return word
        return word.capitalize() if match.start() == 0 else word.lower()

    revised = re.sub(r"\b[A-Z]{4,}\b", _fix_caps, revised)
    # Collapse repeated exclamation marks to a single period.
    revised = re.sub(r"!{2,}", ".", revised)
    # Clean up extra spaces introduced by replacements.
    revised = re.sub(r"[ \t]{2,}", " ", revised).strip()

    if not violations and revised == copy_text.strip():
        return copy_text.strip()
    return revised


class BrandVoiceAnalyzer:
    """Evaluates copy against a supplied style guide under a strict output contract."""

    def __init__(
        self,
        prompt_spec: PromptSpec = PROMPT_V1_0_0,
        llm_config: LLMConfig | None = None,
    ) -> None:
        self.prompt_spec = prompt_spec
        self.llm_config = llm_config if llm_config is not None else LLMConfig.from_env()

    def check_raw_payload(self, payload: Any) -> BrandVoiceReport:
        """Validate an arbitrary JSON/dict payload and return a contract-compliant report."""
        if isinstance(payload, str):
            try:
                payload = json.loads(payload)
            except json.JSONDecodeError as exc:
                return _error_report(
                    status="error",
                    verdict="rejected",
                    brand_name="Unknown",
                    error_message=f"Malformed input: invalid JSON payload ({exc.msg}).",
                    prompt_spec=self.prompt_spec,
                )

        if not isinstance(payload, dict):
            return _error_report(
                status="error",
                verdict="rejected",
                brand_name="Unknown",
                error_message="Malformed input: payload must be a JSON object.",
                prompt_spec=self.prompt_spec,
            )

        try:
            request = CheckRequest.model_validate(payload)
        except ValidationError as exc:
            brand = str(payload.get("style_guide", {}).get("brand_name", "Unknown")) if isinstance(payload.get("style_guide"), dict) else "Unknown"
            first_err = exc.errors()[0]
            loc = ".".join(str(part) for part in first_err.get("loc", []))
            msg = first_err.get("msg", "validation error")
            is_missing = first_err.get("type") == "missing"
            prefix = "Incomplete input" if is_missing else "Malformed input"
            return _error_report(
                status="rejected",
                verdict="rejected",
                brand_name=brand,
                error_message=f"{prefix}: field '{loc}' — {msg}.",
                prompt_spec=self.prompt_spec,
            )

        return self.check(
            copy_text=request.copy_text,
            style_guide=request.style_guide,
            backend=request.backend,
        )

    def check(
        self,
        copy_text: str,
        style_guide: StyleGuide,
        backend: str = "local",
    ) -> BrandVoiceReport:
        """Check copy_text against style_guide and return a validated BrandVoiceReport."""
        input_check = check_copy_input(copy_text)
        if not input_check.is_valid:
            return _error_report(
                status="rejected",
                verdict="rejected",
                brand_name=style_guide.brand_name,
                error_message=input_check.reason or "Invalid input.",
                prompt_spec=self.prompt_spec,
            )

        copy_injections = detect_prompt_injection(copy_text)
        guide_injections = detect_prompt_injection(style_guide.model_dump_json())
        all_injections = sorted(set(copy_injections + guide_injections))

        if backend == "llm" and self.llm_config is not None:
            report = self._analyze_llm(copy_text, style_guide, all_injections)
        else:
            warnings: list[str] = []
            if backend == "llm" and self.llm_config is None:
                warnings.append(
                    "LLM backend requested but OPENAI_API_KEY / OLLAMA_BASE_URL is not set; "
                    "fell back to local deterministic analyzer."
                )
            report = self._analyze_local(
                copy_text,
                style_guide,
                all_injections,
                extra_warnings=warnings,
                used_fallback=(backend == "llm"),
            )

        return verify_report_grounding(report, copy_text)

    def _analyze_llm(
        self,
        copy_text: str,
        style_guide: StyleGuide,
        injections: list[str],
    ) -> BrandVoiceReport:
        assert self.llm_config is not None
        sanitized_copy = sanitize_for_xml_block(copy_text)
        sanitized_guide = sanitize_for_xml_block(style_guide.model_dump_json(indent=2))

        try:
            raw_json = call_llm_json(
                config=self.llm_config,
                prompt_spec=self.prompt_spec,
                style_guide_json=sanitized_guide,
                sanitized_copy=sanitized_copy,
            )
            parsed = BrandVoiceReport.model_validate_json(raw_json)
            if injections and not parsed.injection_detected:
                warnings = list(parsed.warnings) + [
                    f"Instruction-injection attempt detected and isolated: {', '.join(injections)}."
                ]
                uncertainty = list(parsed.uncertainty_reasons) + [
                    "Untrusted input contained instruction-injection patterns."
                ]
                parsed = parsed.model_copy(
                    update={
                        "injection_detected": True,
                        "warnings": warnings,
                        "uncertainty_reasons": uncertainty,
                        "confidence": min(parsed.confidence, 0.75),
                    }
                )
            return parsed
        except Exception as exc:  # noqa: BLE001 - explicit fallback required by spec
            return self._analyze_local(
                copy_text,
                style_guide,
                injections,
                extra_warnings=[f"LLM call/validation failed ({exc}); used deterministic fallback."],
                used_fallback=True,
            )

    def _analyze_local(
        self,
        copy_text: str,
        style_guide: StyleGuide,
        injections: list[str],
        extra_warnings: list[str] | None = None,
        used_fallback: bool = False,
    ) -> BrandVoiceReport:
        violations: list[Violation] = []
        warnings = list(extra_warnings or [])
        uncertainty_reasons: list[str] = []

        for rule in style_guide.rules:
            violations.extend(self._evaluate_rule(rule, copy_text))

        # Flag short/borderline copy for uncertainty even if it passes minimum length.
        word_count = len(re.findall(r"\b\w+\b", copy_text))
        if word_count < 8:
            uncertainty_reasons.append(
                f"Copy is very brief ({word_count} words); limited context to assess full brand tone."
            )

        injection_detected = bool(injections)
        if injection_detected:
            warnings.append(
                "Prompt-injection attempt detected in untrusted input "
                f"({', '.join(injections)}). Treated strictly as data."
            )
            uncertainty_reasons.append(
                "Input contained adversarial instruction-like text; verify copy intent manually."
            )

        if violations:
            verdict = "needs_revision"
            base_confidence = 0.91 if word_count >= 8 else 0.68
        elif uncertainty_reasons:
            verdict = "uncertain"
            base_confidence = 0.65
        else:
            verdict = "compliant"
            base_confidence = 0.94

        if injection_detected:
            base_confidence = min(base_confidence, 0.75)

        status = "uncertain" if (verdict == "uncertain" or (uncertainty_reasons and not violations)) else "ok"
        suggested_revision = _apply_safe_revision(copy_text, violations)

        backend_label = "fallback" if used_fallback else "local"
        model_name = "deterministic-rule-engine-v1"

        return BrandVoiceReport(
            status=status,  # type: ignore[arg-type]
            overall_verdict=verdict,  # type: ignore[arg-type]
            brand_name=style_guide.brand_name,
            confidence=base_confidence,
            uncertainty_reasons=uncertainty_reasons,
            violations=violations,
            suggested_full_revision=suggested_revision,
            injection_detected=injection_detected,
            warnings=warnings,
            error=None,
            model_info=_build_model_metadata(backend_label, model_name, self.prompt_spec),
        )

    def _evaluate_rule(self, rule: StyleRule, copy_text: str) -> list[Violation]:
        found: list[Violation] = []
        seen_excerpts: set[tuple[str, str]] = set()

        for term in rule.forbidden_terms:
            pattern = re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.IGNORECASE)
            for match in pattern.finditer(copy_text):
                excerpt = match.group(0)
                key = (rule.rule_id, excerpt.lower())
                if key in seen_excerpts:
                    continue
                seen_excerpts.add(key)
                found.append(
                    Violation(
                        rule_id=rule.rule_id,
                        rule_title=rule.title,
                        severity=rule.severity,
                        excerpt=excerpt,
                        explanation=f"{rule.description} Matched forbidden term {excerpt!r}.",
                        suggested_revision=_suggest_term_fix(excerpt),
                        confidence=0.95,
                    )
                )

        # Check casing/punctuation for rules targeting calm punctuation/casing.
        if rule.rule_id.upper() == "KV-02" or "casing" in rule.title.lower() or "punctuation" in rule.title.lower():
            for match in re.finditer(r"\b[A-Z]{4,}\b", copy_text):
                word = match.group(0)
                if word in ALLOWED_ACRONYMS:
                    continue
                key = (rule.rule_id, word.lower())
                if key not in seen_excerpts:
                    seen_excerpts.add(key)
                    found.append(
                        Violation(
                            rule_id=rule.rule_id,
                            rule_title=rule.title,
                            severity=rule.severity,
                            excerpt=word,
                            explanation="Avoid ALL-CAPS emphasis; use calm sentence case.",
                            suggested_revision=f"Change {word!r} to {word.lower()!r}.",
                            confidence=0.92,
                        )
                    )

            for match in re.finditer(r"!{2,}", copy_text):
                bangs = match.group(0)
                key = (rule.rule_id, bangs)
                if key not in seen_excerpts:
                    seen_excerpts.add(key)
                    found.append(
                        Violation(
                            rule_id=rule.rule_id,
                            rule_title=rule.title,
                            severity=rule.severity,
                            excerpt=bangs,
                            explanation="Repeated exclamation marks create artificial urgency.",
                            suggested_revision="Replace repeated '!' with a period.",
                            confidence=0.96,
                        )
                    )

        return found
