"""Creates a fictional online-store sales dataset (sample_data/store_sales.csv)."""
import random
import datetime as dt
from pathlib import Path

import pandas as pd

random.seed(42)
PRODUCTS = {  # product: (category, price, popularity)
    "Wireless Earbuds": ("Electronics", 59, 9), "Smart Watch": ("Electronics", 149, 5),
    "Phone Case": ("Accessories", 19, 10), "Laptop Sleeve": ("Accessories", 29, 6),
    "Yoga Mat": ("Fitness", 35, 7), "Dumbbell Set": ("Fitness", 89, 3),
    "Water Bottle": ("Fitness", 24, 8), "Desk Lamp": ("Home", 45, 5), "Throw Pillow": ("Home", 27, 4),
}
REGIONS = {"North America": 0.45, "Europe": 0.30, "Asia Pacific": 0.18, "Latin America": 0.07}
CHANNELS = {"Website": 0.55, "Mobile App": 0.30, "Marketplace": 0.15}

rows, order_id = [], 10000
start = dt.date(2025, 1, 1)
for day in range(365):
    d = start + dt.timedelta(days=day)
    season = 1.6 if d.month in (11, 12) else 1.25 if d.month in (6, 7) else 1.0
    for _ in range(int(random.gauss(14, 3) * season * (1 + day / 900))):
        p = random.choices(list(PRODUCTS), weights=[v[2] for v in PRODUCTS.values()])[0]
        cat, price, _ = PRODUCTS[p]
        qty = random.choices([1, 2, 3], weights=[75, 20, 5])[0]
        disc = random.choices([0, 0.1, 0.2], weights=[70, 20, 10])[0]
        order_id += 1
        rows.append({
            "order_id": order_id, "date": d.isoformat(), "product": p, "category": cat,
            "region": random.choices(list(REGIONS), weights=list(REGIONS.values()))[0],
            "channel": random.choices(list(CHANNELS), weights=list(CHANNELS.values()))[0],
            "quantity": qty, "unit_price": price, "discount": disc,
            "revenue": round(qty * price * (1 - disc), 2),
            "returned": random.random() < (0.09 if cat == "Electronics" else 0.04),
        })

out = Path(__file__).parent / "sample_data" / "store_sales.csv"
out.parent.mkdir(exist_ok=True)
pd.DataFrame(rows).to_csv(out, index=False)
print(f"saved {out} ({len(rows)} orders)")
