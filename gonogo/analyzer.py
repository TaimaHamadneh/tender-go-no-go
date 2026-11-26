"""Sends the tender PDF + company knowledge to Gemini and returns the parsed JSON.

If the main model fails (busy, quota, not found), it tries the backup model,
which can use a second API key.
"""
from __future__ import annotations

import base64
import json
import logging
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from . import config

log = logging.getLogger(__name__)
PROMPT = (Path(__file__).parent / "prompt.txt").read_text(encoding="utf-8")
API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRY_STATUS = {429, 500, 502, 503, 504}


class AIError(Exception):
    pass


def build_prompt(knowledge: str, language: str, notes: str) -> str:
    today = datetime.now(ZoneInfo(config.TIMEZONE)).date().isoformat()
    return (PROMPT.replace("<<TODAY>>", today)
            .replace("<<LANGUAGE>>", language or "English")
            .replace("<<NOTES>>", notes.strip() or "none")
            .replace("<<KNOWLEDGE>>", knowledge))


def parse_json(text: str) -> dict:
    text = re.sub(r"```(?:json)?", "", text or "", flags=re.I).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise AIError("The AI response has no JSON.")
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError as e:
        raise AIError(f"The AI returned invalid JSON: {e}") from e


def _call(model: str, api_key: str, prompt: str, pdf_bytes: bytes, tries: int, wait: int) -> str:
    if not api_key:
        raise AIError("Missing Gemini API key – add GEMINI_API_KEY to .env")
    body = {
        "contents": [{"parts": [
            {"inline_data": {"mime_type": "application/pdf", "data": base64.b64encode(pdf_bytes).decode()}},
            {"text": prompt},
        ]}],
        "generationConfig": {"temperature": 0.1, "maxOutputTokens": 16000, "responseMimeType": "application/json"},
    }
    last = ""
    for attempt in range(1, tries + 1):
        try:
            r = requests.post(API.format(model=model), params={"key": api_key}, json=body, timeout=180)
        except requests.RequestException as e:
            last = f"network error: {e}"
        else:
            if r.ok:
                data = r.json()
                parts = (data.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts)
                if text:
                    return text
                last = f"empty response ({data.get('promptFeedback') or data.get('candidates')})"
            else:
                last = f"HTTP {r.status_code}: {r.text[:200]}"
                if r.status_code not in RETRY_STATUS:
                    break  # wrong key / model not found – retrying will not help
        log.warning("%s attempt %s/%s failed: %s", model, attempt, tries, last)
        if attempt < tries:
            time.sleep(wait)
    raise AIError(f"{model}: {last}")


def analyze(pdf_bytes: bytes, knowledge: str, language: str, notes: str = "") -> tuple[dict, str]:
    """Returns (ai_json, model_used)."""
    prompt = build_prompt(knowledge, language, notes)
    attempts = [
        (config.GEMINI_MODEL, config.GEMINI_API_KEY, 3, 5),
        (config.GEMINI_BACKUP_MODEL, config.GEMINI_BACKUP_API_KEY, 4, 15),
    ]
    errors = []
    for model, key, tries, wait in attempts:
        try:
            text = _call(model, key, prompt, pdf_bytes, tries, wait)
            return parse_json(text), model
        except AIError as e:
            errors.append(str(e))
            log.error("Model failed, trying next: %s", e)
    raise AIError("All AI models failed → " + " || ".join(errors))
