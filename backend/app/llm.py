"""Thin wrapper around Gemini (google-genai SDK).

Development: set GEMINI_API_KEY (free key from Google AI Studio).
Production on Google Cloud: set GOOGLE_GENAI_USE_VERTEXAI=true and GOOGLE_CLOUD_PROJECT,
and the Cloud Run service account is used automatically (billed to your GCP credits).
"""
from __future__ import annotations

import json
import re
from functools import lru_cache

from .config import settings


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


def _config(system: str | None, json_mode: bool):
    from google.genai import types

    return types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json" if json_mode else None,
    )


def _parse_json(text: str) -> dict:
    text = (text or "").strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if fenced:
        text = fenced.group(1)
    return json.loads(text)


def generate_text(prompt: str, system: str | None = None) -> str:
    resp = _client().models.generate_content(model=settings.model, contents=prompt, config=_config(system, False))
    return (resp.text or "").strip()


def generate_json(prompt: str, system: str | None = None, image: tuple[bytes, str] | None = None) -> dict:
    from google.genai import types

    contents: list = [prompt]
    if image:
        data, mime = image
        contents = [types.Part.from_bytes(data=data, mime_type=mime), prompt]
    resp = _client().models.generate_content(model=settings.model, contents=contents, config=_config(system, True))
    return _parse_json(resp.text)
