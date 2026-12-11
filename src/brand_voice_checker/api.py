"""FastAPI web form and JSON API for Brand Voice Checker."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI
from fastapi.responses import HTMLResponse

from brand_voice_checker.analyzer import BrandVoiceAnalyzer
from brand_voice_checker.schemas import BrandVoiceReport, export_report_json_schema


DEFAULT_GUIDE_PATH = Path(__file__).resolve().parents[2] / "examples" / "kestrel_style_guide.json"

app = FastAPI(
    title="Brand Voice Checker",
    version="1.0.0",
    description="Standalone prototype for checking brand copy against a supplied style guide.",
)

_analyzer = BrandVoiceAnalyzer()


def _load_default_guide_text() -> str:
    if DEFAULT_GUIDE_PATH.exists():
        return DEFAULT_GUIDE_PATH.read_text(encoding="utf-8")
    return json.dumps(
        {
            "brand_name": "Kestrel Outdoor",
            "rules": [
                {
                    "rule_id": "KV-01",
                    "title": "No hype",
                    "severity": "high",
                    "description": "Avoid exaggerated buzzwords.",
                    "forbidden_terms": ["revolutionary", "guaranteed"],
                    "guidance": "Use concrete details.",
                }
            ],
        },
        indent=2,
    )


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Brand Voice Checker — Kestrel Outdoor</title>
  <style>
    :root { --bg: #0f172a; --card: #1e293b; --text: #f8fafc; --muted: #94a3b8; --accent: #38bdf8; --border: #334155; }
    body { font-family: system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--text); margin: 0; padding: 2rem; }
    .wrap { max-width: 960px; margin: 0 auto; }
    h1 { margin-top: 0; font-size: 1.75rem; }
    .subtitle { color: var(--muted); margin-bottom: 1.5rem; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 1.25rem; margin-bottom: 1.25rem; }
    label { display: block; font-weight: 600; margin-bottom: 0.4rem; }
    textarea, select { width: 100%; box-sizing: border-box; background: #0b1220; color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 0.75rem; font-family: ui-monospace, monospace; font-size: 0.9rem; }
    textarea { min-height: 110px; }
    .row { display: flex; gap: 1rem; align-items: center; margin-top: 1rem; }
    button { background: var(--accent); color: #0f172a; border: none; border-radius: 6px; padding: 0.65rem 1.25rem; font-weight: 700; cursor: pointer; }
    button:hover { opacity: 0.9; }
    pre { background: #0b1220; border: 1px solid var(--border); border-radius: 6px; padding: 1rem; overflow-x: auto; font-size: 0.85rem; }
  </style>
</head>
<body>
  <div class="wrap">
    <h1>Brand Voice Checker</h1>
    <p class="subtitle">Assessment GAI-042 Prototype &middot; Prompt v1.0.0 &middot; Structured Output + Guardrails</p>
    <div class="card">
      <label for="copy">Brand Copy (Untrusted Input)</label>
      <textarea id="copy">Meet the REVOLUTIONARY RidgeShell Jacket!! This game-changing, next-gen layer is 100% eco-friendly and indestructible for every trail.</textarea>
      <label for="guide" style="margin-top: 1rem;">Supplied Style Guide (JSON)</label>
      <textarea id="guide" style="min-height: 180px;">__DEFAULT_GUIDE__</textarea>
      <div class="row">
        <select id="backend" style="max-width: 220px;">
          <option value="local">Local Deterministic Engine</option>
          <option value="llm">LLM Backend (with fallback)</option>
        </select>
        <button onclick="runCheck()">Check Brand Voice</button>
      </div>
    </div>
    <div class="card">
      <label>Structured Output Report (JSON)</label>
      <pre id="output">Click "Check Brand Voice" to evaluate the copy.</pre>
    </div>
  </div>
  <script>
    async function runCheck() {
      const output = document.getElementById("output");
      output.textContent = "Evaluating...";
      let guideObj;
      try {
        guideObj = JSON.parse(document.getElementById("guide").value);
      } catch (e) {
        guideObj = document.getElementById("guide").value;
      }
      const res = await fetch("/api/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          copy_text: document.getElementById("copy").value,
          style_guide: guideObj,
          backend: document.getElementById("backend").value
        })
      });
      const data = await res.json();
      output.textContent = JSON.stringify(data, null, 2);
    }
  </script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    """Serve the interactive Brand Voice Checker web form."""
    guide_text = _load_default_guide_text().replace("</", "<\\/")
    return HTML_PAGE.replace("__DEFAULT_GUIDE__", guide_text)


@app.get("/health")
def health() -> dict[str, str]:
    """Simple healthcheck endpoint."""
    return {"status": "ok"}


@app.get("/api/schema")
def get_schema() -> dict[str, Any]:
    """Return the BrandVoiceReport JSON Schema."""
    return export_report_json_schema()


@app.post("/api/check", response_model=BrandVoiceReport)
def check_copy(payload: Any = Body(...)) -> BrandVoiceReport:
    """Evaluate copy against a supplied style guide; always returns BrandVoiceReport."""
    return _analyzer.check_raw_payload(payload)
