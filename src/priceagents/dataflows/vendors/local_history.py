import asyncio
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from statistics import median

from priceagents.schemas import PricePoint


class LocalHistoryVendor:
    """SQLite-backed PriceHistoryVendor enforcing strict as_of_date SQL filtering."""

    def __init__(self, db_path: Path) -> None:
        self._db_path = db_path

    def _query_sync(
        self,
        product_query: str,
        as_of_date: date,
        lookback_days: int,
    ) -> list[PricePoint]:
        start_date = as_of_date - timedelta(days=lookback_days)
        pattern = f"%{product_query.strip().lower()}%"

        with sqlite3.connect(self._db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                """
                SELECT product_id, observed_date, site, price, in_stock
                FROM price_history
                WHERE (LOWER(product_id) LIKE ? OR LOWER(product_name) LIKE ?)
                  AND observed_date >= ?
                  AND observed_date <= ?
                ORDER BY observed_date ASC
                """,
                (pattern, pattern, start_date.isoformat(), as_of_date.isoformat()),
            ).fetchall()

        return [
            PricePoint(
                product_id=row["product_id"],
                observed_date=date.fromisoformat(row["observed_date"]),
                site=row["site"],
                price=float(row["price"]),
                in_stock=bool(row["in_stock"]),
            )
            for row in rows
        ]

    async def get_price_history(
        self,
        product_query: str,
        as_of_date: date,
        lookback_days: int = 365,
    ) -> list[PricePoint]:
        return await asyncio.to_thread(self._query_sync, product_query, as_of_date, lookback_days)


def compute_history_stats(points: list[PricePoint], as_of_date: date) -> dict[str, float | None]:
    """Deterministic summary stats for the Price-History Analyst (zero LLM math)."""
    if not points:
        return {}

    prices = [p.price for p in points]
    latest_price = max(points, key=lambda p: p.observed_date).price

    def _window_low(days: int) -> float | None:
        cutoff = as_of_date - timedelta(days=days)
        window = [p.price for p in points if p.observed_date >= cutoff]
        return min(window) if window else None

    below_or_equal = sum(1 for p in prices if p <= latest_price)
    percentile = round((below_or_equal / len(prices)) * 100.0, 1)

    return {
        "latest_recorded_price": latest_price,
        "median_price": round(median(prices), 2),
        "low_30d": _window_low(30),
        "low_90d": _window_low(90),
        "low_365d": _window_low(365),
        "percentile_rank": percentile,
    }
