# Brand Voice Checker Prototype

A standalone Generative AI prototype built for **Assessment GAI-042** for a fictional client (**Kestrel Outdoor** — sustainable technical outdoor apparel). It evaluates marketing and product copy against a supplied brand style guide, flags violations, suggests grounded revisions, validates structured outputs, and explicitly exposes uncertainty and failures.

## Features
- **Versioned Prompt (`prompts/v1_0_0.py`)**: Semantic-versioned system prompt with strict data-vs-instruction separation using XML delimiters (`<STYLE_GUIDE>`, `<BRAND_COPY>`), changelog, and deterministic SHA-256 prompt fingerprint.
- **Structured Output Contract (`src/brand_voice_checker/schemas.py`)**: Pydantic v2 + JSON Schema contract (`BrandVoiceReport`) enforcing `status`, `overall_verdict`, `confidence`, `uncertainty_reasons`, `violations`, `suggested_full_revision`, and `error`.
- **Dual Backend (`src/brand_voice_checker/analyzer.py`)**:
  - **Local Deterministic Engine (`local`)**: Works offline with zero API keys; evaluates style rules, detects prompt injection, checks groundedness, and exposes uncertainty.
  - **LLM Backend (`ollama` / `openai`)**: Connects to local Ollama or any OpenAI-compatible free API with `temperature=0.1`, JSON schema enforcement, Pydantic validation, excerpt-grounding verification, and automatic fallback.
- **CLI & Web Form**:
  - CLI: `python -m brand_voice_checker check --copy "..." --guide examples/kestrel_style_guide.json`
  - Web UI & REST API (FastAPI): `uvicorn brand_voice_checker.api:app --reload`
- **Acceptance Test Suite (`tests/test_acceptance.py`)**: Covers the 5 required gates (2 valid inputs, 1 incomplete, 1 malformed, 1 instruction-injection).

## Quickstart

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run the 5 acceptance checks + unit tests
pytest -v

# 3. Run via CLI (using built-in Kestrel Outdoor style guide)
python -m brand_voice_checker check --copy-file examples/sample_copy_violations.txt

# 4. Run the Web UI + API
python -m brand_voice_checker serve --port 8000
# Open http://127.0.0.1:8000 in your browser
```

## Project Structure

```text
brand-voice-checker/
├── docs/
│   ├── IMPLEMENTATION_NOTES.md
│   └── Brand_Voice_Checker_Presentation.pptx
├── examples/
│   ├── kestrel_style_guide.json
│   ├── sample_copy_violations.txt
│   └── sample_copy_compliant.txt
├── prompts/
│   └── v1_0_0.py
├── schemas/
│   └── brand_voice_report.schema.json
├── src/
│   └── brand_voice_checker/
│       ├── __init__.py
│       ├── __main__.py
│       ├── analyzer.py
│       ├── api.py
│       ├── cli.py
│       ├── guardrails.py
│       ├── llm_client.py
│       └── schemas.py
├── tests/
│   └── test_acceptance.py
├── .gitignore
├── pyproject.toml
└── requirements.txt
```
