"""Server-side provider model catalogs. Discovery sends credentials only to the saved provider."""

import re
from typing import Literal
from urllib.parse import urlsplit

import httpx

Provider = Literal["gemini", "openai", "anthropic", "groq", "ollama", "custom"]
KEYS = {
    "gemini": "GOOGLE_API_KEY", "openai": "OPENAI_API_KEY", "anthropic": "ANTHROPIC_API_KEY",
    "groq": "GROQ_API_KEY", "ollama": "OLLAMA_API_KEY", "custom": "CUSTOM_AI_API_KEY",
}
MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,109}")
_SPECIALIZED = re.compile(
    r"(?:^|[-/._])(?:embed(?:ding|dings)?|tts|image|imagen|veo|lyria|music|"
    r"aqa|safety|guard|shieldgemma|moderation|whisper|transcribe|transcription|"
    r"native-audio|live|realtime|robotics|computer-use|deep-research|"
    r"dall-e|sora|orpheus|vocoder|nano-banana)(?:[-/._]|$)", re.I,
)


class CatalogError(ValueError):
    """Safe public errors containing neither provider bodies nor credentials."""


def qualify(provider: str, model: str) -> str:
    return f"{'google-gla' if provider == 'gemini' else provider}:{model}"


def safe_base_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        parsed.port  # validate malformed ports before they reach the HTTP client
    except ValueError:
        raise CatalogError("Invalid provider base URL.") from None
    local = hostname in {"localhost", "127.0.0.1", "::1", "host.docker.internal"}
    if (not hostname or parsed.username is not None or parsed.password is not None or parsed.query
            or parsed.fragment or any(ord(ch) <= 32 or ch == "\\" for ch in value)
            or (parsed.scheme != "https" and not (local and parsed.scheme == "http"))):
        raise CatalogError("Use an HTTPS API base URL without credentials, query or fragment. Localhost also accepts HTTP.")
    return value.rstrip("/")


def model_capabilities(qualified_name: str, metadata: dict | None = None) -> dict:
    """Catalogs may omit modalities. Only enable media routing for known families or explicit metadata."""
    row = metadata or {}
    provider, _, model = qualified_name.lower().partition(":")
    gemini_general = provider in {"google", "google-gla", "gemini"} and bool(
        re.fullmatch(r"gemini-(?:[123](?:\.\d+)?-(?:flash|pro)(?:-lite)?|4-(?:carbon|neon|argon|hydrogen))(?:-(?:preview|latest|exp|[\d-]+))*", model)
    )
    image_family = provider == "anthropic" and model.startswith("claude-")
    image_family |= provider == "openai" and model.startswith(("gpt-4o", "gpt-4.1", "gpt-5", "gpt-6"))
    mods = row.get("inputModalities") or row.get("input_modalities") or []
    modalities = {s.upper() for s in mods if isinstance(s, str)}
    limit = row.get("inputTokenLimit") or row.get("context_window") or 0
    return {
        "text": "TEXT" in modalities if modalities else True,
        "image_input": "IMAGE" in modalities if modalities else bool(gemini_general or image_family),
        "audio_input": "AUDIO" in modalities if modalities else gemini_general,
        "structured_output": bool(gemini_general or image_family or row.get("supports_structured_output")),
        "long_context": isinstance(limit, int) and limit >= 128_000,
        "fast_cheap": any(x in model for x in ("flash", "lite", "mini", "nano", "haiku", "instant")),
    }


def catalog_model(provider: str, row: dict):
    model = row.get("name") if provider == "gemini" else row.get("id")
    if not isinstance(model, str):
        return None
    model = model.removeprefix("models/")
    if not MODEL_ID.fullmatch(model) or _SPECIALIZED.search(model):
        return None
    methods = row.get("supportedGenerationMethods", [])
    if provider == "gemini" and "generateContent" not in methods:
        return None
    caps = model_capabilities(qualify(provider, model), row)
    if not caps["text"] or row.get("active") is False:
        return None
    return {"id": model, "display_name": str(row.get("displayName") or row.get("display_name") or model)[:128],
            "supported_methods": methods or ["messages" if provider == "anthropic" else "chat.completions"],
            "capabilities": caps}


async def discover_models(provider: Provider, cfg) -> list[dict]:
    key = cfg._get_runtime_setting(KEYS[provider])
    if not key and provider not in {"ollama", "custom"}:
        raise CatalogError("Save an API key for this provider before finding models.")
    params = {}
    if provider == "gemini":
        url = "https://generativelanguage.googleapis.com/v1beta/models"
        headers = {"x-goog-api-key": key}
        params["pageSize"] = "100"
    elif provider == "anthropic":
        url = "https://api.anthropic.com/v1/models"
        headers = {"x-api-key": key, "anthropic-version": "2023-06-01"}
        params["limit"] = "100"
    else:
        bases = {"openai": "https://api.openai.com/v1", "groq": "https://api.groq.com/openai/v1",
                 "ollama": cfg.resolve_ollama_base_url(), "custom": cfg.custom_base_url or ""}
        url = safe_base_url(bases[provider]) + "/models"
        headers = {"Authorization": f"Bearer {key}"} if key else {}
    found = {}
    seen_pages = set()
    try:
        async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
            for _ in range(100):
                response = await client.get(url, params=params, headers=headers)
                if response.status_code != 200:
                    raise CatalogError(f"Model discovery failed (HTTP {response.status_code}). Check provider settings and quota.")
                body = response.json()
                rows = body.get("models" if provider == "gemini" else "data")
                if not isinstance(rows, list):
                    raise CatalogError("The provider returned an invalid model list.")
                for row in rows:
                    if isinstance(row, dict) and (entry := catalog_model(provider, row)):
                        found[entry["id"]] = entry
                token = body.get("nextPageToken") if provider == "gemini" else (
                    body.get("last_id") if provider == "anthropic" and body.get("has_more") else None)
                if not token:
                    return list(found.values())
                if not isinstance(token, str) or token in seen_pages:
                    break
                seen_pages.add(token)
                params["pageToken" if provider == "gemini" else "after_id"] = token
    except (httpx.HTTPError, ValueError, AttributeError) as exc:
        if isinstance(exc, CatalogError):
            raise
        raise CatalogError("Could not read the provider catalog. Check the connection and base URL.") from None
    raise CatalogError("Provider catalog pagination did not finish.")
