from datetime import date

import pytest
from pydantic import ValidationError

from priceagents.schemas import (
    BuyerContext,
    DebateSpeaker,
    DropForecast,
    FinalVerdict,
    PricePoint,
    RiskSpeaker,
)


def test_valid_final_verdict_and_enums() -> None:
    forecast = DropForecast(expected_price=21999.0, window_days=(7, 14), likely_site="Amazon.in")
    verdict = FinalVerdict(
        action="WAIT_FOR_DROP",
        confidence=0.82,
        best_current_site="Flipkart",
        best_current_price=24999.0,
        drop_forecast=forecast,
        rationale="Republic Day sale is 10 days away and 90-day low was ₹21,999.",
    )

    assert verdict.action == "WAIT_FOR_DROP"
    assert verdict.drop_forecast is not None
    assert verdict.drop_forecast.window_days == (7, 14)
    assert DebateSpeaker.BUY_NOW == "buy_now"
    assert RiskSpeaker.BALANCED == "balanced"


def test_valid_buyer_context_and_price_point() -> None:
    buyer = BuyerContext(urgency_days=14, max_budget=25000.0, memberships=["Amazon Prime"])
    point = PricePoint(
        product_id="sony-wh1000xm5",
        observed_date=date(2026, 12, 14),
        site="Amazon.in",
        price=24999.0,
    )

    assert buyer.preferred_sites == []
    assert point.currency == "INR"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"urgency_days": 0},
        {"urgency_days": -5},
        {"urgency_days": 7, "max_budget": -100.0},
    ],
)
def test_invalid_buyer_context_raises(kwargs: dict) -> None:
    with pytest.raises(ValidationError):
        BuyerContext(**kwargs)


def test_invalid_verdict_confidence_raises() -> None:
    with pytest.raises(ValidationError):
        FinalVerdict(
            action="BUY_NOW",
            confidence=1.5,  # must be <= 1.0
            best_current_site="Amazon.in",
            best_current_price=1999.0,
            rationale="At 365-day low.",
        )


@pytest.mark.parametrize("bad_window", [(14, 7), (0, 5), (-1, 3)])
def test_invalid_drop_window_raises(bad_window: tuple[int, int]) -> None:
    with pytest.raises(ValidationError):
        DropForecast(expected_price=1999.0, window_days=bad_window)
