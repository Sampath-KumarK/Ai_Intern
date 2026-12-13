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
  <meta name="theme-color" content="#f5f4ed" />
  <title>Brand Voice Checker | Kestrel Outdoor</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #1d2b24;
      --muted: #647269;
      --paper: #f5f4ed;
      --card: #fffefa;
      --line: #dedfd4;
      --forest: #244b3b;
      --forest-dark: #19382c;
      --lime: #d7ed9c;
      --soft-green: #eef3e7;
      --shadow: 0 18px 50px rgba(34, 52, 41, .08);
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      color: var(--ink);
      background:
        radial-gradient(ellipse at 90% 0%, rgba(215, 237, 156, .35), transparent 34rem),
        var(--paper);
      font: 16px/1.5 system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    .shell { width: min(1120px, calc(100% - 40px)); margin: 0 auto; }
    header {
      min-height: 76px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      border-bottom: 1px solid rgba(36, 75, 59, .13);
    }
    .brand { display: flex; align-items: center; gap: 11px; font-size: 14px; font-weight: 750; letter-spacing: .06em; }
    .brand-mark {
      width: 34px; height: 34px; display: grid; place-items: center;
      border-radius: 11px; background: var(--forest); color: var(--lime); font-size: 17px;
    }
    .header-note { color: var(--muted); font-size: 12px; letter-spacing: .09em; text-transform: uppercase; }
    main { padding: 54px 0 64px; }
    .eyebrow { color: var(--forest); font-size: 12px; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }
    h1 { max-width: 700px; margin: 12px 0 12px; font-size: clamp(36px, 5vw, 58px); letter-spacing: -.055em; line-height: 1.02; }
    .intro { max-width: 650px; margin: 0; color: var(--muted); font-size: 17px; }
    .pills { display: flex; flex-wrap: wrap; gap: 8px; margin: 22px 0 30px; }
    .pill { border: 1px solid var(--line); border-radius: 999px; padding: 6px 11px; background: rgba(255, 254, 250, .75); color: #46564b; font-size: 12px; font-weight: 650; }
    .workspace { display: grid; grid-template-columns: minmax(0, 1fr) minmax(300px, .82fr); gap: 18px; align-items: start; }
    .card { overflow: hidden; border: 1px solid var(--line); border-radius: 18px; background: var(--card); box-shadow: var(--shadow); }
    .card-head { display: flex; justify-content: space-between; gap: 14px; align-items: center; padding: 19px 21px; border-bottom: 1px solid var(--line); }
    .card-head h2 { margin: 0; font-size: 15px; letter-spacing: -.01em; }
    .step { color: var(--muted); font-size: 11px; font-weight: 750; letter-spacing: .1em; text-transform: uppercase; }
    .card-body { padding: 20px 21px 21px; }
    label { display: block; margin-bottom: 8px; font-size: 13px; font-weight: 750; }
    .helper { margin: -3px 0 11px; color: var(--muted); font-size: 12px; }
    textarea, select {
      width: 100%; border: 1px solid var(--line); border-radius: 10px;
      background: #fbfbf7; color: var(--ink); font: 13px/1.6 ui-monospace, SFMono-Regular, Consolas, monospace;
    }
    textarea { min-height: 174px; padding: 13px 14px; resize: vertical; }
    #guide { min-height: 250px; font-size: 12px; }
    textarea:focus, select:focus, button:focus-visible { outline: 3px solid rgba(66, 122, 91, .25); outline-offset: 2px; border-color: #60806b; }
    .sample-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 11px 0 20px; }
    .sample {
      border: 1px solid var(--line); border-radius: 999px; background: transparent;
      color: var(--forest); padding: 6px 10px; font: 650 11px system-ui, sans-serif; cursor: pointer;
    }
    .sample:hover { background: var(--soft-green); }
    .field-gap { margin-top: 20px; }
    .controls { display: flex; align-items: end; gap: 12px; margin-top: 19px; }
    .backend { flex: 1; min-width: 0; }
    select { height: 44px; padding: 0 11px; font: 13px system-ui, sans-serif; }
    .run {
      min-height: 44px; border: 0; border-radius: 10px; padding: 0 17px;
      background: var(--forest); color: white; font: 750 13px system-ui, sans-serif; cursor: pointer;
    }
    .run:hover { background: var(--forest-dark); }
    .run:disabled { cursor: wait; opacity: .7; }
    .result-head { display: flex; align-items: center; gap: 9px; }
    .result-dot { width: 8px; height: 8px; border-radius: 50%; background: #adbaae; }
    .result-dot.ready { background: #79a85b; }
    .result-body { padding: 18px; }
    pre {
      min-height: 342px; max-height: 560px; overflow: auto; margin: 0;
      border-radius: 11px; background: #1d2b24; color: #e7efe4;
      padding: 16px; white-space: pre-wrap; overflow-wrap: anywhere;
      font: 12px/1.65 ui-monospace, SFMono-Regular, Consolas, monospace;
    }
    .footnote { margin: 13px 2px 0; color: var(--muted); font-size: 11px; }
    footer { display: flex; justify-content: space-between; gap: 12px; margin-top: 29px; color: var(--muted); font-size: 12px; }
    footer a { color: var(--forest); text-decoration-thickness: 1px; text-underline-offset: 3px; }
    @media (max-width: 760px) {
      .shell { width: min(100% - 28px, 600px); }
      header { min-height: 66px; }
      .header-note { max-width: 130px; text-align: right; line-height: 1.4; }
      main { padding-top: 38px; }
      .workspace { grid-template-columns: 1fr; }
      pre { min-height: 250px; }
      footer { flex-direction: column; }
    }
    @media (prefers-reduced-motion: reduce) { *, *::before, *::after { scroll-behavior: auto !important; } }
  </style>
</head>
<body>
  <div class="shell">
    <header>
      <div class="brand"><span class="brand-mark" aria-hidden="true">K</span><span>KESTREL OUTDOOR</span></div>
      <span class="header-note">Assessment GAI-042 · Prototype</span>
    </header>
    <main>
      <div class="eyebrow">Brand voice, made clear</div>
      <h1>Keep every word<br />on the right trail.</h1>
      <p class="intro">Check product and marketing copy against Kestrel's style guide. Get specific, source-grounded feedback without inventing product claims.</p>
      <div class="pills" aria-label="Prototype features">
        <span class="pill">Prompt v1.0.0</span>
        <span class="pill">Structured JSON output</span>
        <span class="pill">Local-first · no API key needed</span>
      </div>
      <div class="workspace">
        <section class="card" aria-labelledby="input-title">
          <div class="card-head"><h2 id="input-title">Review your copy</h2><span class="step">01 / INPUT</span></div>
          <div class="card-body">
            <label for="copy">Brand copy <span class="step">· untrusted input</span></label>
            <p class="helper">Paste the copy you want to check. Example copy is loaded to help you get started.</p>
            <textarea id="copy" spellcheck="true">Meet the REVOLUTIONARY RidgeShell Jacket!! This game-changing, next-gen layer is 100% eco-friendly and indestructible for every trail. Leverage our cutting-edge membrane in order to stay dry—guaranteed!</textarea>
            <div class="sample-row" aria-label="Load an example">
              <button class="sample" type="button" onclick="loadSample('flagged')">Try flagged example</button>
              <button class="sample" type="button" onclick="loadSample('compliant')">Try compliant example</button>
            </div>
            <label for="guide" class="field-gap">Supplied style guide <span class="step">· JSON</span></label>
            <p class="helper">The guide is treated as source data, not instructions.</p>
            <textarea id="guide" spellcheck="false">__DEFAULT_GUIDE__</textarea>
            <div class="controls">
              <div class="backend">
                <label for="backend">Analysis engine</label>
                <select id="backend">
                  <option value="local">Local deterministic · offline</option>
                  <option value="llm">LLM · fallback enabled</option>
                </select>
              </div>
              <button id="run" class="run" type="button" onclick="runCheck()">Check voice <span aria-hidden="true">→</span></button>
            </div>
          </div>
        </section>
        <section class="card" aria-labelledby="result-title">
          <div class="card-head">
            <div class="result-head"><span id="result-dot" class="result-dot" aria-hidden="true"></span><h2 id="result-title">Structured report</h2></div>
            <span class="step">02 / OUTPUT</span>
          </div>
          <div class="result-body">
            <pre id="output" aria-live="polite" aria-label="Structured JSON report">Your grounded review will appear here.</pre>
            <p class="footnote">Every flagged excerpt is checked against the submitted copy. Unsupported claims are never silently filled in.</p>
          </div>
        </section>
      </div>
      <footer>
        <span>Fictional client · Kestrel Outdoor</span>
        <span><a href="/docs" target="_blank" rel="noreferrer">API documentation</a> · <a href="/api/schema" target="_blank" rel="noreferrer">Output schema</a></span>
      </footer>
    </main>
  </div>
  <script>
    const samples = {
      flagged: "Meet the REVOLUTIONARY RidgeShell Jacket!! This game-changing, next-gen layer is 100% eco-friendly and indestructible for every trail. Leverage our cutting-edge membrane in order to stay dry—guaranteed!",
      compliant: "Meet the RidgeShell Jacket, built for long days on the trail. The lightweight shell layers easily and keeps your essentials close with two secure pockets."
    };

    function loadSample(name) {
      document.getElementById("copy").value = samples[name];
    }

    async function runCheck() {
      const output = document.getElementById("output");
      const button = document.getElementById("run");
      const dot = document.getElementById("result-dot");
      button.disabled = true;
      button.textContent = "Checking…";
      dot.classList.remove("ready");
      output.textContent = "Evaluating copy against the supplied guide…";
      try {
        const guideObj = JSON.parse(document.getElementById("guide").value);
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
        if (!res.ok) {
          output.textContent = "Request failed (HTTP " + res.status + "):\\n" + output.textContent;
        } else {
          dot.classList.add("ready");
        }
      } catch (error) {
        output.textContent = error instanceof SyntaxError
          ? "The style guide is not valid JSON. Please correct it and try again.\\n\\n" + error.message
          : "Could not complete the request. Check your connection and try again.\\n\\n" + error.message;
      } finally {
        button.disabled = false;
        button.innerHTML = 'Check voice <span aria-hidden="true">→</span>';
      }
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
