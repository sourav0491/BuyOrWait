import sqlite3
from datetime import date
from pathlib import Path

from priceagents.dataflows.vendors.local_history import (
    LocalHistoryVendor,
    compute_history_stats,
)
from priceagents.schemas import PricePoint


def _seed_temp_db(db_path: Path) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE price_history (
                product_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                category TEXT NOT NULL,
                site TEXT NOT NULL,
                observed_date TEXT NOT NULL,
                price REAL NOT NULL,
                in_stock INTEGER NOT NULL
            )
            """
        )
        conn.executemany(
            "INSERT INTO price_history VALUES (?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    "sony-wh1000xm5",
                    "Sony WH-1000XM5",
                    "audio",
                    "Amazon.in",
                    "2026-06-01",
                    26990.0,
                    1,
                ),
                (
                    "sony-wh1000xm5",
                    "Sony WH-1000XM5",
                    "audio",
                    "Flipkart",
                    "2026-07-15",
                    22990.0,
                    1,
                ),
                (
                    "sony-wh1000xm5",
                    "Sony WH-1000XM5",
                    "audio",
                    "Amazon.in",
                    "2026-10-15",
                    19990.0,
                    1,
                ),
                (
                    "sony-wh1000xm5",
                    "Sony WH-1000XM5",
                    "audio",
                    "Amazon.in",
                    "2026-12-20",
                    24990.0,
                    1,
                ),
            ],
        )


async def test_local_history_enforces_point_in_time(tmp_path: Path) -> None:
    db_path = tmp_path / "test_history.db"
    _seed_temp_db(db_path)
    vendor = LocalHistoryVendor(db_path)

    july_points = await vendor.get_price_history("sony", as_of_date=date(2026, 7, 31))
    dec_points = await vendor.get_price_history("sony", as_of_date=date(2026, 12, 31))

    assert len(july_points) == 2
    assert all(p.observed_date <= date(2026, 7, 31) for p in july_points)
    assert len(dec_points) == 4


def test_compute_history_stats() -> None:
    points = [
        PricePoint(product_id="p1", observed_date=date(2026, 3, 1), site="A", price=30000.0),
        PricePoint(product_id="p1", observed_date=date(2026, 10, 1), site="A", price=20000.0),
        PricePoint(product_id="p1", observed_date=date(2026, 11, 20), site="A", price=24000.0),
        PricePoint(product_id="p1", observed_date=date(2026, 12, 10), site="A", price=22000.0),
    ]

    stats = compute_history_stats(points, as_of_date=date(2026, 12, 15))

    assert stats["latest_recorded_price"] == 22000.0
    assert stats["low_30d"] == 22000.0
    assert stats["low_90d"] == 20000.0
    assert stats["low_365d"] == 20000.0
    assert stats["percentile_rank"] == 50.0  # 2 of 4 prices (20k, 22k) <= 22k
