"""Image description via Groq's OpenAI-compatible vision endpoint. No audio."""
from __future__ import annotations

import base64
from pathlib import Path

import httpx

from app.config import get_settings
from app.security.injection import wrap_untrusted

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MAX_IMAGE_BYTES = 4 * 1024 * 1024
_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp",
         ".gif": "image/gif"}


class MultimodalUnavailable(RuntimeError):
    """Raised when no vision provider key is configured."""


def _client(timeout: float) -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=timeout)


async def describe_image(path: Path, prompt: str) -> str:
    """Return the model's description, fenced as untrusted text."""
    settings = get_settings()
    if not settings.llm_enabled or settings.groq_api_key is None:
        raise MultimodalUnavailable("vision requires GROQ_API_KEY")
    path = Path(path)
    mime = _MIME.get(path.suffix.lower())
    if mime is None:
        raise ValueError("unsupported image type")
    if path.stat().st_size > MAX_IMAGE_BYTES:
        raise ValueError("image larger than 4 MB")
    url = f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}"
    body = {"model": settings.vision_model, "max_tokens": 700, "messages": [{"role": "user", "content": [
        {"type": "text", "text": prompt[:1000]}, {"type": "image_url", "image_url": {"url": url}}]}]}
    headers = {"Authorization": f"Bearer {settings.groq_api_key.get_secret_value()}"}
    async with _client(30) as client:
        resp = await client.post(GROQ_URL, json=body, headers=headers)
    if resp.status_code != 200:
        raise RuntimeError(f"vision request failed ({resp.status_code})")
    text = resp.json()["choices"][0]["message"]["content"] or ""
    return wrap_untrusted("image", text, 4000)
