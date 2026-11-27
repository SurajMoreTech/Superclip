from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from src import ai


@pytest.mark.asyncio
async def test_timeout_advances_once_and_stops_at_valid_result(monkeypatch):
    events = AsyncMock()
    monkeypatch.setattr(ai, "record_attempt", events)
    outcome = SimpleNamespace(usage=None, response=None)
    ask = AsyncMock(side_effect=[TimeoutError(), outcome])
    models = ["openai:first", "openai:second", "openai:third"]
    assert await ai._run_with_model_fallback("clip_selection", ask, models=models) is outcome
    assert [call.args[0] for call in ask.await_args_list] == models[:2]
    assert [call.kwargs["status"] for call in events.await_args_list] == ["error", "ok"]


@pytest.mark.asyncio
async def test_permanent_error_stops_and_redacts_body(monkeypatch):
    monkeypatch.setattr(ai, "record_attempt", AsyncMock())
    ask = AsyncMock(side_effect=ai.ModelHTTPError(401, "first", "private-test-payload"))
    with pytest.raises(ai.AIRoutingError) as exc:
        await ai._run_with_model_fallback("clip_selection", ask, models=["openai:first","openai:second"])
    assert ask.await_count == 1
    assert "401" in str(exc.value) and "private-test-payload" not in str(exc.value)
