"""Optional OpenAI-compatible / Ollama LLM client for Brand Voice Checker."""

from __future__ import annotations

import os
from dataclasses import dataclass

from openai import OpenAI

from prompts.v1_0_0 import PromptSpec


@dataclass(frozen=True)
class LLMConfig:
    """Configuration for connecting to local Ollama or an OpenAI-compatible API."""

    base_url: str
    api_key: str
    model: str
    timeout_seconds: float = 20.0

    @classmethod
    def from_env(cls) -> LLMConfig | None:
        """Build LLMConfig from environment variables if configured."""
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        ollama_url = os.getenv("OLLAMA_BASE_URL", "").strip()
        model = os.getenv("BRAND_VOICE_MODEL", "").strip()

        if ollama_url:
            return cls(
                base_url=ollama_url,
                api_key=api_key or "ollama",
                model=model or "llama3.1:8b",
            )
        if api_key:
            return cls(
                base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
                api_key=api_key,
                model=model or "gpt-4o-mini",
            )
        return None


def call_llm_json(
    config: LLMConfig,
    prompt_spec: PromptSpec,
    style_guide_json: str,
    sanitized_copy: str,
) -> str:
    """Call an OpenAI-compatible chat completion endpoint and return raw JSON text."""
    client = OpenAI(
        base_url=config.base_url,
        api_key=config.api_key,
        timeout=config.timeout_seconds,
    )
    user_message = prompt_spec.user_template.format(
        style_guide_json=style_guide_json,
        brand_copy=sanitized_copy,
    )
    response = client.chat.completions.create(
        model=config.model,
        temperature=prompt_spec.recommended_temperature,
        top_p=prompt_spec.recommended_top_p,
        max_tokens=prompt_spec.recommended_max_tokens,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": prompt_spec.system_prompt},
            {"role": "user", "content": user_message},
        ],
    )
    content = response.choices[0].message.content
    if not content:
        raise ValueError("LLM returned an empty response body.")
    return content
