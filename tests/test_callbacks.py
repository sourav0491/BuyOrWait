from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, LLMResult

from priceagents.config import RunSettings
from priceagents.llm.callbacks import (
    BudgetExceededError,
    CostGuardCallback,
    build_run_callbacks,
)


def _make_llm_result(input_tokens: int, output_tokens: int) -> LLMResult:
    msg = AIMessage(
        content="ok",
        usage_metadata={
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        },
    )
    return LLMResult(generations=[[ChatGeneration(message=msg)]])


async def test_cost_guard_accumulates_tokens_cost_and_latency() -> None:
    # Simple rates: $1.00 / 1M input, $2.00 / 1M output
    guard = CostGuardCallback(
        max_cost_usd=0.10,
        model_rates={"test-model": (1.0, 2.0)},
    )

    run_1 = uuid4()
    await guard.on_llm_start({}, ["prompt 1"], run_id=run_1, 
                             invocation_params={"model": "test-model"})
    await guard.on_llm_end(_make_llm_result(1_000, 500), run_id=run_1)

    # Expected cost: (1000 * 1.0 + 500 * 2.0) / 1_000_000 = $0.002
    assert guard.call_count == 1
    assert guard.total_input_tokens == 1_000
    assert guard.total_output_tokens == 500
    assert guard.total_cost_usd == pytest.approx(0.002)
    assert run_1 in guard.latencies_ms 


async def test_cost_guard_raises_when_budget_exceeded() -> None:
    # Rate: $10.00 / 1M input, $0 output -> each 400-token call costs $0.004
    # 3 calls = $0.012 > $0.01 cap
    guard = CostGuardCallback(
        max_cost_usd=0.01,
        model_rates={"expensive-model": (10.0, 0.0)},
    )

    for _ in range(2):
        rid = uuid4()
        await guard.on_llm_start({}, ["p"], run_id=rid, 
                                 invocation_params={"model": "expensive-model"})
        await guard.on_llm_end(_make_llm_result(400, 0), run_id=rid)

    assert guard.total_cost_usd == pytest.approx(0.008)

    rid_3 = uuid4()
    await guard.on_llm_start({}, ["p"], run_id=rid_3, 
                             invocation_params={"model": "expensive-model"})
    with pytest.raises(BudgetExceededError, match="exceeded cap"):
        await guard.on_llm_end(_make_llm_result(400, 0), run_id=rid_3)


def test_build_run_callbacks_includes_cost_guard() -> None:
    settings = RunSettings(max_run_cost_usd=0.05)
    guard, handlers = build_run_callbacks(settings)

    assert guard.max_cost_usd == 0.05
    assert guard in handlers