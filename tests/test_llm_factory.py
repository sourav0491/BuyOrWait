from typing import Any

import pytest
from langchain_core.messages import HumanMessage

from priceagents.config import RunSettings
from priceagents.llm.factory import ainvoke_structured, create_llm
from priceagents.schemas import FinalVerdict


class _FakeStructuredLLM:
    def __init__(self, responses: list[Any]) -> None:
        self._responses = responses
        self.calls = 0

    async def ainvoke(self, messages: Any) -> Any:
        result = self._responses[self.calls]
        self.calls += 1
        if isinstance(result, Exception):
            raise result
        return result


class _FakeChatModel:
    def __init__(self, responses: list[Any]) -> None:
        self.structured = _FakeStructuredLLM(responses)

    def with_structured_output(self, schema: Any) -> _FakeStructuredLLM:
        return self.structured


SAMPLE_VERDICT = {
    "action": "BUY_NOW",
    "confidence": 0.9,
    "best_current_site": "Amazon.in",
    "best_current_price": 19999.0,
    "rationale": "Lowest price in 365 days.",
}


async def test_ainvoke_structured_retries_transient_errors() -> None:
    fake_llm = _FakeChatModel([TimeoutError("blip 1"), TimeoutError("blip 2"), SAMPLE_VERDICT])

    verdict = await ainvoke_structured(
        fake_llm,  # type: ignore[arg-type]
        FinalVerdict,
        [HumanMessage(content="Should I buy?")],
        max_attempts=3,
        min_wait_seconds=0.0,
    )

    assert isinstance(verdict, FinalVerdict)
    assert verdict.action == "BUY_NOW"
    assert fake_llm.structured.calls == 3


async def test_ainvoke_structured_fails_fast_on_non_transient_error() -> None:
    fake_llm = _FakeChatModel([ValueError("Invalid API key")])

    with pytest.raises(ValueError, match="Invalid API key"):
        await ainvoke_structured(
            fake_llm,  # type: ignore[arg-type]
            FinalVerdict,
            [HumanMessage(content="Should I buy?")],
            max_attempts=3,
            min_wait_seconds=0.0,
        )

    assert fake_llm.structured.calls == 1  # No wasted retries


async def test_ainvoke_structured_reraises_after_max_attempts() -> None:
    fake_llm = _FakeChatModel([TimeoutError("down"), TimeoutError("down"), TimeoutError("down")])

    with pytest.raises(TimeoutError, match="down"):
        await ainvoke_structured(
            fake_llm,  # type: ignore[arg-type]
            FinalVerdict,
            [HumanMessage(content="Should I buy?")],
            max_attempts=3,
            min_wait_seconds=0.0,
        )

    assert fake_llm.structured.calls == 3


def test_create_llm_rejects_unknown_provider() -> None:
    bad_settings = RunSettings.model_construct(llm_provider="unknown")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="Unsupported llm_provider"):
        create_llm(bad_settings, tier="quick")
