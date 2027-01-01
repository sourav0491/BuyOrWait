from datetime import date

import pytest
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from priceagents.config import RunSettings, get_run_settings, make_runnable_config
from priceagents.schemas import DebateSpeaker, DebateTurn
from priceagents.state import AgentState


def test_runnable_config_isolation_and_immutability() -> None:
    s1 = RunSettings(max_debate_rounds=1, interactive=True)
    s2 = RunSettings(max_debate_rounds=3, interactive=False)

    cfg1 = make_runnable_config(s1, thread_id="user-a")
    cfg2 = make_runnable_config(s2, thread_id="user-b")

    assert get_run_settings(cfg1).max_debate_rounds == 1
    assert get_run_settings(cfg2).max_debate_rounds == 3
    assert get_run_settings(cfg1).interactive is True
    assert get_run_settings(cfg2).interactive is False

    # Prove RunSettings is frozen (immutable)
    with pytest.raises(ValidationError):
        s1.max_debate_rounds = 99  # type: ignore[misc]


def test_missing_run_settings_raises() -> None:
    with pytest.raises(ValueError, match="RunSettings missing"):
        get_run_settings({})


async def test_debate_turns_reducer_appends_across_nodes() -> None:
    async def buy_now_node(state: AgentState) -> dict:
        return {
            "debate_turns": [
                DebateTurn(speaker=DebateSpeaker.BUY_NOW, round_num=1, claim="Near 90-day low.")
            ]
        }

    async def wait_node(state: AgentState) -> dict:
        return {
            "debate_turns": [
                DebateTurn(
                    speaker=DebateSpeaker.WAIT_FOR_DROP,
                    round_num=1,
                    claim="Big sale starts in 8 days.",
                )
            ]
        }

    builder = StateGraph(AgentState)
    builder.add_node("buy_now", buy_now_node)
    builder.add_node("wait_for_drop", wait_node)
    builder.add_edge(START, "buy_now")
    builder.add_edge("buy_now", "wait_for_drop")
    builder.add_edge("wait_for_drop", END)

    graph = builder.compile()
    result = await graph.ainvoke(
        {
            "product_query": "Sony WH-1000XM5",
            "region": "IN",
            "as_of_date": date(2026, 12, 27),
            "debate_turns": [],
            "risk_turns": [],
        }
    )

    assert len(result["debate_turns"]) == 2
    assert result["debate_turns"][0].speaker == DebateSpeaker.BUY_NOW
    assert result["debate_turns"][1].speaker == DebateSpeaker.WAIT_FOR_DROP
