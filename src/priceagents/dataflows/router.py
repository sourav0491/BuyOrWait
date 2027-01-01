from datetime import date

from priceagents.dataflows.protocols import (
    DealSentimentVendor,
    LiveShoppingVendor,
    PriceHistoryVendor,
    SaleCalendarVendor,
)
from priceagents.schemas import DealPost, OfferItem, PricePoint, SaleEvent
from priceagents.storage.protocols import CacheStore


class DataRouter:
    """Single entry point for all vendor data with strict as_of_date enforcement."""

    def __init__(
        self,
        history_vendor: PriceHistoryVendor,
        shopping_vendor: LiveShoppingVendor | None = None,
        sentiment_vendor: DealSentimentVendor | None = None,
        calendar_vendor: SaleCalendarVendor | None = None,
        cache: CacheStore | None = None,
    ) -> None:
        self._history = history_vendor
        self._shopping = shopping_vendor
        self._sentiment = sentiment_vendor
        self._calendar = calendar_vendor
        self._cache = cache

    async def get_price_history(
        self,
        product_query: str,
        as_of_date: date,
        lookback_days: int = 365,
    ) -> list[PricePoint]:
        points = await self._history.get_price_history(product_query, as_of_date, lookback_days)
        # Hard point-in-time guard: never leak future price points
        return [p for p in points if p.observed_date <= as_of_date]

    async def get_offers(
        self,
        product_query: str,
        as_of_date: date,
        region: str = "IN",
        today: date | None = None,
    ) -> list[OfferItem]:
        """Return live offers for today, or historical snapshot offers for past dates."""
        reference_today = today or date.today()
        is_historical = as_of_date < reference_today

        if not is_historical and self._shopping is not None:
            return await self._shopping.get_live_offers(product_query, region=region)

        # Backtest / offline mode: derive latest offer per site from price history <= as_of_date
        history = await self.get_price_history(product_query, as_of_date, lookback_days=30)
        latest_by_site: dict[str, PricePoint] = {}
        for pt in sorted(history, key=lambda p: p.observed_date):
            latest_by_site[pt.site] = pt

        return [
            OfferItem(
                site=pt.site,
                title=product_query,
                base_price=pt.price,
                landed_price=pt.price,
                in_stock=pt.in_stock,
                url=f"snapshot://{pt.site}/{pt.product_id}",
            )
            for pt in latest_by_site.values()
        ]

    async def get_deal_posts(
        self,
        product_query: str,
        as_of_date: date,
        limit: int = 10,
    ) -> list[DealPost]:
        if self._sentiment is None:
            return []
        posts = await self._sentiment.get_deal_posts(product_query, as_of_date, limit=limit)
        # Hard point-in-time guard: never leak future forum posts
        return [p for p in posts if p.posted_date <= as_of_date]

    async def get_upcoming_sales(
        self,
        as_of_date: date,
        horizon_days: int = 60,
    ) -> list[SaleEvent]:
        if self._calendar is None:
            return []
        return await self._calendar.get_upcoming_sales(as_of_date, horizon_days=horizon_days)
