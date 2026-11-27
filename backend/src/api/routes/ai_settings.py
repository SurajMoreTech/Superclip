"""Admin-only AI configuration, discovery, connection testing and attempt history."""

from time import monotonic
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ...admin_auth import require_admin_user
from ...ai_catalog import CatalogError, KEYS, MODEL_ID, Provider, discover_models, model_capabilities, qualify, safe_base_url
from ...config import get_config
from ...database import get_db
from ...runtime_settings import encrypt_setting_value, load_runtime_settings_cache

router = APIRouter(prefix="/api/ai", tags=["AI settings"])
CHAIN_KEYS = {"main_models": "AI_MAIN_MODELS", "cheap_models": "AI_CHEAP_MODELS", "audio_models": "AI_AUDIO_MODELS"}


class SettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    provider: Provider
    api_key: SecretStr | None = None
    base_url: str | None = Field(default=None, max_length=2048)
    main_models: list[str] | None = Field(default=None, min_length=1, max_length=5)
    cheap_models: list[str] | None = Field(default=None, max_length=5)
    audio_models: list[str] | None = Field(default=None, max_length=5)


class ConnectionReply(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ok: Literal[True]


async def admin(request: Request, db: AsyncSession = Depends(get_db)) -> str:
    return await require_admin_user(request, db, get_config())


def active_provider(cfg) -> str:
    name = (cfg.ai_main_models or [cfg.llm])[0].partition(":")[0]
    return "gemini" if name in {"google", "google-gla"} else name


def settings_view(provider: str, cfg) -> dict:
    prefix = qualify(provider, "")
    def ids(chain):
        return [v.partition(":")[2] for v in chain if v.startswith(prefix) or
                (provider == "gemini" and v.startswith("google:"))]
    main = ids(cfg.ai_main_models or [cfg.llm])
    if not main and provider == "gemini":
        main = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]
    key = cfg._get_runtime_setting(KEYS.get(provider, "OPENROUTER_API_KEY"))
    base = cfg.resolve_ollama_base_url() if provider == "ollama" else cfg.custom_base_url if provider == "custom" else None
    # A legacy environment URL may include userinfo. Never echo it to a browser.
    try:
        base = safe_base_url(base) if base else None
    except CatalogError:
        base = None
    return dict(provider=provider, main_models=main, cheap_models=ids(cfg.ai_cheap_models),
                audio_models=ids(cfg.ai_audio_models), has_key=bool(key),
                key_hint=("••••" + key[-4:] if len(key or "") > 4 else "••••" if key else None),
                base_url=base, last_tested_at=None, last_error=None)


async def stored_view(provider: str, db: AsyncSession):
    view = settings_view(provider, get_config())
    if view["main_models"]:
        row = (await db.execute(text("""
            SELECT created_at, status, http_status, error_type FROM ai_usage_events
            WHERE task_type='connection_test' AND model=:model AND created_at >= COALESCE(
                (SELECT max(updated_at) FROM app_settings WHERE setting_key IN (:key, 'AI_MAIN_MODELS', 'CUSTOM_AI_BASE_URL', 'OLLAMA_BASE_URL')),
                '-infinity'::timestamptz)
            ORDER BY id DESC LIMIT 1
        """), {"model": qualify(provider, view["main_models"][0]), "key": KEYS.get(provider, "OPENROUTER_API_KEY")})).mappings().first()
        if row:
            view["last_tested_at"] = row["created_at"]
            view["last_error"] = None if row["status"] == "ok" else f"Connection failed ({row['http_status'] or row['error_type'] or 'provider error'})."
    return view


@router.get("/settings")
async def get_settings(provider: Provider | None = None, db: AsyncSession = Depends(get_db), _: str = Depends(admin)):
    return await stored_view(provider or active_provider(get_config()), db)


def settings_changes(payload, cfg):
    provider = payload.provider
    key = payload.api_key.get_secret_value().strip() if payload.api_key else None
    changes = {}
    if key:
        if len(key) > 4096 or any(ord(ch) < 32 for ch in key):
            raise HTTPException(400, "Invalid API key format.")
        changes[KEYS[provider]] = key
    if payload.base_url is not None:
        if provider not in {"custom", "ollama"}:
            raise HTTPException(400, "This provider uses a fixed endpoint.")
        try:
            url = safe_base_url(payload.base_url)
        except CatalogError as exc:
            raise HTTPException(400, str(exc)) from None
        current = cfg.custom_base_url if provider == "custom" else cfg.resolve_ollama_base_url()
        if current and current.rstrip("/") == url:
            pass
        elif cfg._get_runtime_setting(KEYS[provider]) and not key:
            raise HTTPException(400, "Enter a key for the new provider endpoint.")
        else:
            changes["CUSTOM_AI_BASE_URL" if provider == "custom" else "OLLAMA_BASE_URL"] = url
    if provider == "custom" and (payload.main_models or key) and not (cfg.custom_base_url or changes.get("CUSTOM_AI_BASE_URL")):
        raise HTTPException(400, "Set the custom provider base URL first.")
    switching = provider != active_provider(cfg)
    if switching and payload.main_models is None and (payload.cheap_models is not None or payload.audio_models is not None):
        raise HTTPException(400, "Choose a main model before activating a provider.")
    for field, setting in CHAIN_KEYS.items():
        models = getattr(payload, field)
        if models is None:
            if switching and payload.main_models and field != "main_models":
                changes[setting] = ""
            continue
        if len(set(models)) != len(models) or any(not MODEL_ID.fullmatch(v) for v in models):
            raise HTTPException(400, "Use unique model IDs from the provider catalog.")
        names = [qualify(provider, v) for v in models]
        if field == "audio_models" and any(not model_capabilities(v)["audio_input"] for v in names):
            raise HTTPException(400, "Select models with supported audio input for transcript timing.")
        changes[setting] = ",".join(names)
        if field == "main_models":
            changes["LLM"] = names[0]
    return changes


@router.patch("/settings")
async def save_settings(payload: SettingsUpdate, db: AsyncSession = Depends(get_db), user_id: str = Depends(admin)):
    # Serialize endpoint/key rotation across processes as one atomic configuration change.
    await db.execute(text("SELECT pg_advisory_xact_lock(71006439)"))
    await load_runtime_settings_cache(db)
    changes = settings_changes(payload, get_config())
    for name, value in changes.items():
        await db.execute(text("""
            INSERT INTO app_settings (setting_key, encrypted_value, prefer_admin_value, updated_by)
            VALUES (:name, :value, true, :user_id)
            ON CONFLICT (setting_key) DO UPDATE SET encrypted_value=EXCLUDED.encrypted_value,
                prefer_admin_value=true, updated_at=CURRENT_TIMESTAMP, updated_by=EXCLUDED.updated_by
        """), {"name": name, "value": encrypt_setting_value(value), "user_id": user_id})
    await db.commit()
    await load_runtime_settings_cache(db)
    return await stored_view(payload.provider, db)


@router.get("/models")
async def get_models(provider: Provider | None = None, _: str = Depends(admin)):
    cfg = get_config()
    name = provider or active_provider(cfg)
    if name not in KEYS:
        raise HTTPException(400, "Select a supported provider before discovery.")
    try:
        return {"models": await discover_models(name, cfg)}
    except CatalogError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/test")
async def test_connection(_: str = Depends(admin)):
    from ...ai import run_ai_task
    cfg = get_config()
    model = (cfg.ai_main_models or [cfg.llm])[0]
    started = monotonic()
    error = None
    try:
        await run_ai_task("connection_test", 'Return {"ok": true}.', ConnectionReply)
    except Exception as exc:
        code = getattr(exc, "status_code", None)
        error = f"Provider test failed (HTTP {code})." if isinstance(code, int) else "Provider test failed. Check the saved key, model, quota and connection."
    return {"ok": error is None, "model": model, "latency_ms": round((monotonic() - started) * 1000), "error": error}


@router.get("/usage")
async def usage(task_id: UUID | None = None, campaign_id: str | None = Query(None, max_length=120),
                limit: int = Query(100, ge=1, le=500), db: AsyncSession = Depends(get_db), _: str = Depends(admin)):
    filters = []
    args = {}
    if task_id:
        filters.append("task_id = :task_id")
        args["task_id"] = task_id
    if campaign_id:
        filters.append("campaign_id = :campaign_id")
        args["campaign_id"] = campaign_id
    where = (" WHERE " + " AND ".join(filters)) if filters else ""
    events = (await db.execute(text("""
        SELECT id, created_at, task_type, provider, model, requested_model, actual_model, task_id, campaign_id,
               status, http_status, latency_ms, input_tokens, output_tokens, attempt, is_fallback,
               error_type, fallback_reason, estimated_cost
        FROM ai_usage_events
    """ + where + " ORDER BY id DESC LIMIT :limit"), {**args, "limit": limit})).mappings().all()
    totals = (await db.execute(text("""
        SELECT count(*) AS attempts, coalesce(sum(input_tokens), 0) AS input_tokens,
               coalesce(sum(output_tokens),0) AS output_tokens,
               CASE WHEN count(estimated_cost)=count(*) THEN sum(estimated_cost) END AS estimated_cost
          FROM ai_usage_events
    """ + where), args)).mappings().one()
    return {"events": [dict(row) for row in events], "totals": dict(totals)}
