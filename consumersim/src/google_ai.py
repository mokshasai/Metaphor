"""Small Google Gemini API helper for optional generative features."""
from __future__ import annotations

import json
import re
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


class ProviderError(RuntimeError):
    """Actionable provider failure without credentials or raw provider response text."""

    def __init__(self, status_code=None, *, retry_after=60, quota_kind='rate'):
        self.status_code = status_code
        self.retry_after = retry_after
        self.quota_kind = quota_kind
        message = {
            400: 'Google rejected the AI request. Check the configured model and structured-output settings.',
            401: 'Google could not authenticate the configured API key.',
            403: 'Google denied this API key or project access. Check its API permissions and billing settings.',
            404: 'The configured Google model is not available. Select an available Gemini model.',
            429: 'Google AI quota or rate limit reached. Your completed batches are preserved; retry unfinished batches later.',
        }.get(status_code, (f'Google AI returned HTTP {status_code}. Retry unfinished batches; completed work is preserved.' if status_code else 'Google AI is temporarily unreachable or timed out. Completed batches are preserved; retry unfinished batches.'))
        if status_code == 429 and quota_kind == 'daily':
            message = 'Google AI daily quota is exhausted. Completed batches are preserved; retry after the provider quota resets.'
        super().__init__(message)


def _safe_http_error(exc):
    retry_after, quota_kind = 60, 'rate'
    if exc.code == 429:
        try:
            payload = json.loads(exc.read(20000).decode('utf-8'))
            for detail in payload.get('error', {}).get('details', []):
                delay = re.match(r'([0-9.]+)s$', str(detail.get('retryDelay', '')))
                if delay:
                    retry_after = max(5, min(120, int(float(delay.group(1))) + 2))
                for violation in detail.get('violations', []):
                    if 'perday' in str(violation.get('quotaId', '')).lower().replace('_',''):
                        quota_kind = 'daily'
        except (ValueError, TypeError, OSError, AttributeError):
            pass
    return ProviderError(exc.code, retry_after=retry_after, quota_kind=quota_kind)


@lru_cache(maxsize=2)
def available_text_models(api_key: str) -> tuple[str, ...]:
    """Discover supported text models without exposing credentials or response bodies."""
    request = Request('https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000',
                      headers={'x-goog-api-key': api_key}, method='GET')
    try:
        with urlopen(request, timeout=15) as response:
            data = json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:
        raise _safe_http_error(exc) from None
    except (URLError, TimeoutError):
        raise ProviderError() from None
    return tuple(m['name'].removeprefix('models/') for m in data.get('models', [])
                 if 'generateContent' in m.get('supportedGenerationMethods', []) and 'flash' in m.get('name','')
                 and not any(word in m['name'] for word in ('image', 'audio', 'tts', 'robotics', 'live')))


def generate(api_key: str, model: str, system_instruction: str, prompt: str, *,
             response_schema: dict | None = None, max_output_tokens: int = 260,
             temperature: float = 0) -> str:
    if not api_key:
        raise ValueError("A Google API key is required")
    if not model:
        raise ValueError("A Gemini model name is required")

    generation_config: dict = {
        "temperature": temperature,
        "maxOutputTokens": max_output_tokens,
    }
    if response_schema is not None:
        generation_config["responseMimeType"] = "application/json"
        generation_config["responseSchema"] = response_schema

    body = {
        "systemInstruction": {"parts": [{"text": system_instruction}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": generation_config,
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{quote(model, safe='')}:generateContent?key={quote(api_key, safe='')}"
    request = Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise _safe_http_error(exc) from None
    except (URLError, TimeoutError):
        raise ProviderError() from None

    parts = payload.get("candidates", [{}])[0].get("content", {}).get("parts", [])
    text = "".join(str(part.get("text", "")) for part in parts).strip()
    if not text:
        raise RuntimeError("Google Gemini API returned an empty response")
    return text
