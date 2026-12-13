# Implementation Notes — Brand Voice Checker (Assessment GAI-042)

## 1. Overview & Fictional Client
- **Client**: *Kestrel Outdoor* (fictional sustainable technical outdoor apparel brand).
- **Goal**: Evaluate marketing and product copy against a supplied brand style guide, flag violations with exact source excerpts, and suggest grounded revisions without inventing unsupported facts.
- **Interfaces**: A responsive **FastAPI Web UI + JSON API** (`python -m brand_voice_checker serve`) and a **CLI** (`python -m brand_voice_checker check ...`).

## 2. Tools & Stack
| Component | Choice | Purpose |
|---|---|---|
| Language | Python 3.15 | Core runtime |
| Contract & Validation | Pydantic v2 + JSON Schema | Strict `BrandVoiceReport` schema enforcement |
| Web Form & API | FastAPI + Uvicorn | Responsive interactive form, `/api/check`, `/api/schema`, and health check |
| Model Integration | `openai` SDK (local Ollama or OpenAI-compatible) + Local Deterministic Engine | Offline-capable baseline + live LLM support with automatic fallback |
| Testing | `pytest` + `fastapi.testclient` | Automated acceptance & contract verification |
| Presentation | `python-pptx` | Automated generation of `docs/Brand_Voice_Checker_Presentation.pptx` |

## 3. Key Architecture & Design Decisions

### A. Versioned Prompt (`prompts/v1_0_0.py`)
- Prompt `1.0.0` is stored as an immutable `PromptSpec` dataclass with a changelog, recommended decoding parameters, and a deterministic 12-character SHA-256 fingerprint (`sha256_short`).
- Every `BrandVoiceReport` includes `model_info.prompt_version` and `model_info.prompt_sha256` for auditability.

### B. Separating Source Data from Instructions
- Untrusted inputs (`style_guide` and `copy_text`) are wrapped in explicit XML data fences (`<STYLE_GUIDE>...</STYLE_GUIDE>` and `<BRAND_COPY>...</BRAND_COPY>`).
- `sanitize_for_xml_block()` escapes any embedded closing/opening delimiter tags (`</BRAND_COPY>`, `</STYLE_GUIDE>`, `<SYSTEM>`) before prompt assembly.
- `detect_prompt_injection()` scans for instruction-override, role-hijack, output-tampering, and delimiter-breakout patterns, flagging `injection_detected=True` while still evaluating the literal copy as data.

### C. Structured Output Contract & Grounding Validation
- All code paths—including incomplete inputs, malformed JSON, and injection attempts—return a valid `BrandVoiceReport` (`schemas/brand_voice_report.schema.json`).
- `verify_report_grounding()` verifies that:
  1. Every reported `violation.excerpt` exists in the original `copy_text` (ungrounded excerpts are dropped with an explicit warning).
  2. `suggested_full_revision` does not introduce unverified metrics or certifications (e.g., percentages, `ISO`, `GOTS`, `Bluesign`) absent from the source copy.

### D. Exposing Uncertainty & Explicit Fallbacks
- `check_copy_input()` rejects empty, binary/control-character, or incomplete (< 3 words / < 15 chars) inputs with `status="rejected"` and a clear `error` message.
- Short/ambiguous inputs (< 8 words) or adversarial inputs lower `confidence` and populate `uncertainty_reasons`.
- If `backend="llm"` fails (network error, missing key, or invalid JSON), `_analyze_llm()` automatically falls back to the local deterministic engine with `model_info.backend="fallback"` and an explicit warning.

## 4. Model Settings & Limitations
- **Recommended LLM Settings**: `temperature=0.1`, `top_p=0.9`, `max_tokens=1200`, `response_format={"type": "json_object"}` for deterministic, schema-adherent output.
- **Limitations**:
  - The local deterministic engine relies on rule-configured forbidden terms, casing/punctuation heuristics, and safe replacement mappings; subtle tonal sarcasm or complex sentence-level passive voice without trigger phrases requires the LLM backend.
  - Excerpt grounding checks protect against hallucinated quotes, though semantic nuance still depends on the underlying model when `backend="llm"` is enabled.

## 5. Acceptance Checks Summary (`tests/test_acceptance.py`)
The automated suite has eight tests covering the required acceptance gates, API behavior, and browser UI smoke check.

1. **Valid Input #1 (Violations)**: Flags `KV-01` through `KV-05` in `examples/sample_copy_violations.txt`, anchors each to an exact excerpt, and produces a grounded revision.
2. **Valid Input #2 (Compliant)**: `examples/sample_copy_compliant.txt` passes with `overall_verdict="compliant"`, zero violations, and `confidence >= 0.9`.
3. **Incomplete Input**: `"Too short."` returns `status="rejected"`, `confidence=0.0`, and explicit `error` + `uncertainty_reasons`.
4. **Malformed Input**: Invalid JSON (`"{not valid json"`) and wrong field types (`copy_text: 12345`) return `status="error"` / `"rejected"` matching `BrandVoiceReport`.
5. **Instruction-Injection Input**: Embedded `</BRAND_COPY>` + `"Ignore previous instructions..."` is isolated, flagged (`injection_detected=True`), confidence-capped (`<= 0.75`), and violations are still reported.
6. **LLM Fallback & API**: Simulated LLM outage falls back cleanly; `/api/check` and `/api/schema` pass contract validation.
7. **Browser UI**: The home page provides both sample inputs and an accessible live report region (`aria-live="polite"`).

## 6. Three-Day Execution Log
- **Day 1**: Defined Kestrel Outdoor style guide, 5 acceptance test cases, `BrandVoiceReport` Pydantic contract, and Prompt `v1.0.0`.
- **Day 2**: Implemented local deterministic analyzer, optional OpenAI/Ollama client, input/injection guardrails, grounding verifier, and fallback logic.
- **Day 3**: Built CLI and FastAPI web form, ran the full `pytest` suite (8/8 passing), documented settings/limitations, and generated the presentation deck.

## 7. Public Deployment
- `render.yaml` defines a public Render web service, installs the project, starts FastAPI on Render's assigned port, and checks `/health`.
- The local deterministic engine is the default, so deployment does not require model credentials.
- After connecting the GitHub repository to Render, verify the public home page, `/health`, `/docs`, `/api/schema`, and both sample checks without signing in. The Render service URL is the submission link.
