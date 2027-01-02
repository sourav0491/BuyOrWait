import csv
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

PRODUCTS = [
    ("sony-wh1000xm5", "Sony WH-1000XM5 Headphones", "audio", 26990.0),
    ("bose-qc-ultra", "Bose QuietComfort Ultra", "audio", 34900.0),
    ("apple-airpods-pro-2", "Apple AirPods Pro 2", "audio", 24900.0),
    ("samsung-990-pro-2tb", "Samsung 990 Pro 2TB SSD", "storage", 18500.0),
    ("wd-sn850x-1tb", "WD Black SN850X 1TB SSD", "storage", 9800.0),
    ("lg-27gr75q", "LG UltraGear 27 QHD Monitor", "monitors", 24500.0),
    ("dell-u2723qe", "Dell UltraSharp 27 4K Monitor", "monitors", 54000.0),
    ("macbook-air-m3-16", "Apple MacBook Air M3 16GB", "laptops", 114900.0),
    ("thinkpad-e14-g6", "Lenovo ThinkPad E14 Gen 6", "laptops", 68990.0),
    ("iphone-16-128", "Apple iPhone 16 128GB", "phones", 79900.0),
    ("pixel-9-128", "Google Pixel 9 128GB", "phones", 74999.0),
    ("garmin-fr265", "Garmin Forerunner 265", "wearables", 44990.0),
    ("logitech-mx-master-3s", "Logitech MX Master 3S", "peripherals", 9995.0),
    ("keychron-k2-pro", "Keychron K2 Pro Keyboard", "peripherals", 10499.0),
    ("dyson-v12-slim", "Dyson V12 Detect Slim", "appliances", 55900.0),
]

SITES = ["Amazon.in", "Flipkart", "Croma"]
SALE_MONTHS = {1, 7, 10}  # Republic Day, Prime Day, Festive/Big Billion Days


def generate_seed_csv(csv_path: Path, end_date: date = date(2026, 12, 31)) -> None:
    # fixed seed for reproducibility
    rng = random.Random(42)
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    start_date = end_date - timedelta(days=364)

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["product_id", "product_name", "category", "site", "observed_date", "price", "in_stock"]
        )

        for prod_id, name, category, base_price in PRODUCTS:
            current = start_date
            while current <= end_date:
                for site in SITES:
                    noise = rng.uniform(-0.04, 0.04)
                    factor = 1.0 + noise
                    # Simulate deeper discounts during major sale months
                    if current.month in SALE_MONTHS and current.day in range(10, 22):
                        factor -= rng.uniform(0.10, 0.22)
                    # Simulate occasional fake pre-sale MRP spike
                    elif current.month in SALE_MONTHS and current.day in range(1, 9):
                        factor += rng.uniform(0.05, 0.10)

                    price = round((base_price * factor) / 10.0) * 10.0
                    in_stock = 0 if rng.random() < 0.04 else 1
                    writer.writerow(
                        [prod_id, name, category, site, current.isoformat(), price, in_stock]
                    )
                current += timedelta(days=7)


def load_csv_into_sqlite(csv_path: Path, db_path: Path) -> int:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("DROP TABLE IF EXISTS price_history")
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
        conn.execute(
            "CREATE INDEX idx_history_prod_date ON price_history (product_id, observed_date)"
        )
        with csv_path.open("r", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        conn.executemany(
            """
            INSERT INTO price_history
            (product_id, product_name, category, site, observed_date, price, in_stock)
            VALUES (:product_id, :product_name, :category, :site, :observed_date, :price, :in_stock)
            """,
            rows,
        )
        return len(rows)


if __name__ == "__main__":
    csv_file = Path("data/seed_prices.csv")
    db_file = Path("data/history.db")
    generate_seed_csv(csv_file)
    count = load_csv_into_sqlite(csv_file, db_file)
    print(f"Seeded {count} price rows into {db_file}")
