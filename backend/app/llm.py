"""Thin wrapper around Gemini (google-genai SDK).

Development: set GEMINI_API_KEY (free key from Google AI Studio).
Production on Google Cloud: the key is stored in Secret Manager and injected as GEMINI_API_KEY,
or set GOOGLE_GENAI_USE_VERTEXAI=true + GOOGLE_CLOUD_PROJECT to use Vertex AI instead.

AANKDO_MODEL can be a comma-separated list, e.g. "gemini-3.6-flash,gemini-3.5-flash".
If a model is overloaded (503) or rate-limited (429), the next one is tried, so a busy
free tier degrades gracefully instead of failing the owner's question.
"""
from __future__ import annotations

import json
import logging
import re
import time
from functools import lru_cache

from .config import settings

log = logging.getLogger("aankdo.llm")

RETRYABLE = {429, 500, 502, 503, 504}


class AIUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _client():
    if not settings.ai_enabled:
        raise AIUnavailable("AI is not configured. Set GEMINI_API_KEY (or Vertex AI settings) in backend/.env")
    from google import genai

    if settings.use_vertex:
        return genai.Client(vertexai=True, project=settings.gcp_project, location=settings.gcp_location)
    return genai.Client(api_key=settings.gemini_api_key)


def _models() -> list[str]:
    return [m.strip() for m in settings.model.split(",") if m.strip()]


def _config(system: str | None, json_mode: bool):
    from google.genai import types

    return types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json" if json_mode else None,
    )


def _generate(contents, config) -> str:
    """Call Gemini, retrying briefly and falling back across models on overload."""
    from google.genai import errors

    last_error: Exception | None = None
    for model in _models():
        for attempt in range(2):
            try:
                resp = _client().models.generate_content(model=model, contents=contents, config=config)
                return resp.text or ""
            except errors.APIError as e:
                last_error = e
                code = getattr(e, "code", None)
                log.warning("Gemini %s failed (attempt %s): %s %s", model, attempt + 1, code, str(e)[:200])
                if code not in RETRYABLE:
                    raise
                time.sleep(1.5 * (attempt + 1))
    raise last_error or RuntimeError("No Gemini model configured")


def _parse_json(text: str) -> dict:
    """Parse model JSON, tolerating the small mistakes LLMs make (code fences, \\' escapes, extra text)."""
    text = (text or "").strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1).strip()
    candidates = [text, text.replace("\\'", "'")]
    braces = re.search(r"\{.*\}", text, re.S)
    if braces:
        candidates += [braces.group(0), braces.group(0).replace("\\'", "'")]
    for c in candidates:
        try:
            return json.loads(c, strict=False)
        except json.JSONDecodeError:
            continue
    return json.loads(text, strict=False)  # raise the original error


def generate_text(prompt: str, system: str | None = None) -> str:
    return _generate(prompt, _config(system, False)).strip()


def generate_json(prompt: str, system: str | None = None, image: tuple[bytes, str] | None = None) -> dict:
    from google.genai import types

    contents: list = [prompt]
    if image:
        data, mime = image
        contents = [types.Part.from_bytes(data=data, mime_type=mime), prompt]
    return _parse_json(_generate(contents, _config(system, True)))
