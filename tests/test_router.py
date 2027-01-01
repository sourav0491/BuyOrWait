from datetime import date

from priceagents.dataflows.router import DataRouter
from priceagents.schemas import DealPost, OfferItem, PricePoint


class _LeakyHistoryVendor:
    """Deliberately returns a future price point to verify DataRouter strips it."""

    async def get_price_history(
        self,
        product_query: str,
        as_of_date: date,
        lookback_days: int = 365,
    ) -> list[PricePoint]:
        return [
            PricePoint(
                product_id="sony-xm5",
                observed_date=date(2026, 12, 1),
                site="Amazon.in",
                price=24999.0,
            ),
            PricePoint(
                product_id="sony-xm5",
                observed_date=date(2026, 12, 10),
                site="Amazon.in",
                price=22999.0,
            ),
            PricePoint(
                product_id="sony-xm5",
                observed_date=date(2026, 12, 15),  # Future date!
                site="Amazon.in",
                price=18999.0,
            ),
        ]


class _FakeShoppingVendor:
    def __init__(self) -> None:
        self.called = False

    async def get_live_offers(
        self,
        product_query: str,
        region: str = "IN",
    ) -> list[OfferItem]:
        self.called = True
        return [
            OfferItem(
                site="Flipkart",
                title=product_query,
                base_price=21999.0,
                landed_price=21999.0,
                url="https://flipkart.com/sony-xm5",
            )
        ]


class _LeakySentimentVendor:
    async def get_deal_posts(
        self,
        product_query: str,
        as_of_date: date,
        limit: int = 10,
    ) -> list[DealPost]:
        return [
            DealPost(
                title="Past deal",
                source="reddit",
                posted_date=date(2026, 12, 8),
                url="https://reddit.com/r/deals/1",
            ),
            DealPost(
                title="Future deal leak",
                source="reddit",
                posted_date=date(2026, 12, 20),  # Future date!
                url="https://reddit.com/r/deals/2",
            ),
        ]


async def test_price_history_strips_future_points() -> None:
    router = DataRouter(history_vendor=_LeakyHistoryVendor())

    points = await router.get_price_history("Sony XM5", as_of_date=date(2026, 12, 10))

    assert len(points) == 2
    assert all(p.observed_date <= date(2026, 12, 10) for p in points)


async def test_deal_posts_strip_future_posts() -> None:
    router = DataRouter(
        history_vendor=_LeakyHistoryVendor(),
        sentiment_vendor=_LeakySentimentVendor(),
    )

    posts = await router.get_deal_posts("Sony XM5", as_of_date=date(2026, 12, 10))

    assert len(posts) == 1
    assert posts[0].title == "Past deal"


async def test_get_offers_uses_live_vendor_on_today() -> None:
    shopping = _FakeShoppingVendor()
    router = DataRouter(history_vendor=_LeakyHistoryVendor(), shopping_vendor=shopping)

    offers = await router.get_offers(
        "Sony XM5",
        as_of_date=date(2026, 12, 10),
        today=date(2026, 12, 10),
    )

    assert shopping.called is True
    assert offers[0].site == "Flipkart"
    assert offers[0].url.startswith("https://")


async def test_get_offers_blocks_live_vendor_on_historical_date() -> None:
    shopping = _FakeShoppingVendor()
    router = DataRouter(history_vendor=_LeakyHistoryVendor(), shopping_vendor=shopping)

    offers = await router.get_offers(
        "Sony XM5",
        as_of_date=date(2026, 12, 10),
        today=date(2026, 12, 25),  # Backtesting a past date
    )

    assert shopping.called is False  # Never calls live web API for historical dates!
    assert len(offers) == 1
    assert offers[0].landed_price == 22999.0  # Latest price <= Dec 10 (not Dec 15's 18999!)
    assert offers[0].url.startswith("snapshot://")
