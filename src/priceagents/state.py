import operator
from datetime import date
from typing import Annotated, NotRequired, TypedDict

from priceagents.schemas import (
    BuyerContext,
    BuyingPlan,
    CrossRetailerReport,
    DealSentimentReport,
    DealThesis,
    DebateTurn,
    FinalVerdict,
    PriceHistoryReport,
    RiskTurn,
    SaleCalendarReport,
)


class AgentState(TypedDict):
    # --- Inputs ---
    product_query: str
    region: str
    as_of_date: date

    # --- Shared Product Intel (user-agnostic & cacheable across mobile users) ---
    resolved_product: NotRequired[str]
    price_history_report: NotRequired[PriceHistoryReport]
    cross_retailer_report: NotRequired[CrossRetailerReport]
    sale_calendar_report: NotRequired[SaleCalendarReport]
    deal_sentiment_report: NotRequired[DealSentimentReport]
    debate_turns: Annotated[list[DebateTurn], operator.add]
    deal_thesis: NotRequired[DealThesis]

    # --- User Personalization & Final Output (starts at Purchase Strategist) ---
    buyer_context: NotRequired[BuyerContext]
    past_lessons: NotRequired[list[str]]
    buying_plan: NotRequired[BuyingPlan]
    risk_turns: Annotated[list[RiskTurn], operator.add]
    final_verdict: NotRequired[FinalVerdict]
