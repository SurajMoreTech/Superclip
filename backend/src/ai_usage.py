"""Best-effort usage log for every AI model attempt.

One row per attempt (not per retry round) lands in ``ai_usage_events`` so the
admin AI usage page can show provider, model, latency, tokens and fallback
behaviour per task type. Recording must never break the pipeline: every
failure is swallowed and logged.
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from decimal import Decimal
from typing import Optional

from sqlalchemy import text

from .database import AsyncSessionLocal

logger = logging.getLogger(__name__)
_job = ContextVar("supoclip_ai_usage_scope", default=(None, None))


@contextmanager
def usage_scope(task_id, campaign_id=None):
    token = _job.set((str(task_id) if task_id else None, str(campaign_id) if campaign_id else None))
    try:
        yield
    finally:
        _job.reset(token)


async def record_attempt(
    *,
    task_type: str,
    provider: str,
    model: str,
    status: str,
    latency_ms: int = 0,
    http_status: Optional[int] = None,
    input_tokens: int = 0,
    output_tokens: int = 0,
    attempt: int = 1,
    is_fallback: bool = False,
    error_type: Optional[str] = None,
    task_id: Optional[str] = None,
    campaign_id: Optional[str] = None,
    requested_model: Optional[str] = None,
    actual_model: Optional[str] = None,
    fallback_reason: Optional[str] = None,
    estimated_cost: Optional[Decimal] = None,
) -> None:
    """Insert one usage row; never raises."""
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(
                text(
                    """
                    INSERT INTO ai_usage_events (
                        task_type, provider, model, status, http_status,
                        latency_ms, input_tokens, output_tokens,
                        attempt, is_fallback, error_type, task_id, campaign_id,
                        requested_model, actual_model, fallback_reason, estimated_cost
                    ) VALUES (
                        :task_type, :provider, :model, :status, :http_status,
                        :latency_ms, :input_tokens, :output_tokens,
                        :attempt, :is_fallback, :error_type, CAST(:task_id AS UUID), :campaign_id,
                        :requested_model, :actual_model, :fallback_reason, :estimated_cost
                    )
                    """
                ),
                {
                    "task_type": task_type[:40],
                    "provider": provider[:30],
                    "model": model[:120],
                    "status": status,
                    "http_status": http_status,
                    "latency_ms": max(0, int(latency_ms)),
                    "input_tokens": max(0, int(input_tokens)),
                    "output_tokens": max(0, int(output_tokens)),
                    "attempt": max(1, int(attempt)),
                    "is_fallback": bool(is_fallback),
                    "error_type": (error_type or "")[:120] or None,
                    "task_id": task_id or _job.get()[0],
                    "campaign_id": (campaign_id or _job.get()[1] or "")[:120] or None,
                    "requested_model": (requested_model or model)[:160],
                    "actual_model": (actual_model or (model if status == "ok" else ""))[:160] or None,
                    "fallback_reason": (fallback_reason or "")[:120] or None,
                    "estimated_cost": estimated_cost,
                },
            )
            await session.commit()
    except Exception as exc:
        logger.warning("Could not record AI usage event: %s", type(exc).__name__)
