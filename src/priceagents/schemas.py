from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, model_validator

# trivial schemas


class DebateSpeaker(StrEnum):
    BUY_NOW = "buy_now"
    WAIT_FOR_DROP = "wait_for_drop"


class RiskSpeaker(StrEnum):
    UTILITY_FIRST = "utility_first"
    BALANCED = "balanced"
    MAX_SAVINGS = "max_savings"


class BuyerContext(BaseModel):
    urgency_days: int = Field(gt=0, description="How soon the buyer needs the product")
    max_budget: float | None = Field(default=None, gt=0)
    preferred_sites: list[str] = Field(default_factory=list)
    memberships: list[str] = Field(default_factory=list)  # e.g., ["Amazon Prime", "Flipkart Plus"]


class PricePoint(BaseModel):
    product_id: str
    observed_date: date
    site: str
    price: float = Field(gt=0)
    currency: str = "INR"
    in_stock: bool = True


# shared schemas


class DropForecast(BaseModel):
    expected_price: float | None = Field(default=None, gt=0)
    window_days: tuple[int, int] | None = None  # (min_days, max_days), e.g., (7, 14)
    likely_site: str | None = None

    @model_validator(mode="after")
    def _validate_window(self) -> "DropForecast":
        if self.window_days is not None:
            low, high = self.window_days
            if low < 1 or high < low:
                raise ValueError(
                    "window_days must be (min_days, max_days)  1 <= min_days <= max_days"
                )
        return self


# Analyst report related schemas


class OfferItem(BaseModel):
    site: str
    title: str
    base_price: float = Field(gt=0)
    shipping_fee: float = Field(default=0.0, ge=0)
    public_coupon_discount: float = Field(default=0.0, ge=0)
    landed_price: float = Field(gt=0)
    in_stock: bool = True
    seller_rating: float | None = Field(default=None, ge=0, le=5)
    membership_promos: list[str] = Field(default_factory=list)  # e.g., ["Prime: ₹500 off"]
    url: str


class PriceHistoryReport(BaseModel):
    product_id: str
    latest_recorded_price: float = Field(gt=0)
    low_30d: float = Field(gt=0)
    low_90d: float = Field(gt=0)
    low_365d: float | None = Field(default=None, gt=0)
    percentile_rank: float = Field(ge=0.0, le=100.0)
    typical_drop_cadence_days: int | None = Field(default=None, gt=0)
    fake_mrp_hike_detected: bool = False
    summary: str


class CrossRetailerReport(BaseModel):
    offers: list[OfferItem] = Field(min_length=1)
    best_site: str
    best_landed_price: float = Field(gt=0)
    summary: str


class SaleEvent(BaseModel):
    name: str
    site: str
    days_until_start: int = Field(ge=0)
    expected_discount_pct: float | None = Field(default=None, ge=0, le=100)


class SaleCalendarReport(BaseModel):
    upcoming_sales: list[SaleEvent] = Field(default_factory=list)
    successor_announced: bool = False
    successor_notes: str | None = None
    summary: str


class DealSentimentReport(BaseModel):
    community_verdict: Literal["HOT_DEAL", "FAIR", "OVERPRICED", "UNCLEAR"]
    fake_discount_warnings: list[str] = Field(default_factory=list)
    source_urls: list[str] = Field(default_factory=list)
    summary: str


# Debate related schemas


class DebateTurn(BaseModel):
    speaker: DebateSpeaker
    round_num: int = Field(ge=1)
    claim: str
    evidence_refs: list[str] = Field(default_factory=list)


class DealThesis(BaseModel):
    is_near_floor: bool
    expected_drop_probability: float = Field(ge=0.0, le=1.0)
    drop_forecast: DropForecast | None = None
    key_drivers: list[str] = Field(default_factory=list)
    summary: str


# Personalized risk assessment schemas

BuyAction = Literal["BUY_NOW", "BUY_ELSEWHERE", "WAIT_FOR_DROP"]


class BuyingPlan(BaseModel):
    recommended_action: BuyAction
    best_current_site: str
    best_current_price: float = Field(gt=0)
    drop_forecast: DropForecast | None = None
    rationale: str


class RiskTurn(BaseModel):
    speaker: RiskSpeaker
    round_num: int = Field(ge=1)
    critique: str


class FinalVerdict(BaseModel):
    action: BuyAction
    confidence: float = Field(ge=0.0, le=1.0)
    best_current_site: str
    best_current_price: float = Field(gt=0)
    drop_forecast: DropForecast | None = None
    rationale: str


# Daily price monitoring report schemas


class DailyLowDeal(BaseModel):
    product_id: str
    title: str
    category: str
    site: str
    current_price: float = Field(gt=0)
    previous_365d_low: float = Field(gt=0)
    discount_vs_median_pct: float = Field(ge=0.0, le=100.0)
    url: str


class DealPost(BaseModel):
    """A single deal/forum post fetched by a sentiment vendor."""

    title: str
    source: str  # e.g., "reddit", "slickdeals"
    posted_date: date
    url: str
    snippet: str = ""
