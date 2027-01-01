from datetime import date
from typing import Protocol

from priceagents.schemas import DealPost, OfferItem, PricePoint, SaleEvent


class PriceHistoryVendor(Protocol):
    async def get_price_history(
        self,
        product_query: str,
        as_of_date: date,
        lookback_days: int = 365,
    ) -> list[PricePoint]: ...


class LiveShoppingVendor(Protocol):
    async def get_live_offers(
        self,
        product_query: str,
        region: str = "IN",
    ) -> list[OfferItem]: ...


class DealSentimentVendor(Protocol):
    async def get_deal_posts(
        self,
        product_query: str,
        as_of_date: date,
        limit: int = 10,
    ) -> list[DealPost]: ...


class SaleCalendarVendor(Protocol):
    async def get_upcoming_sales(
        self,
        as_of_date: date,
        horizon_days: int = 60,
    ) -> list[SaleEvent]: ...
