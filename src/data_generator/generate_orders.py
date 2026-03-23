"""
E-Commerce Order Data Generator

Generates realistic fake e-commerce order data for the AWS Data Pipeline project.
Supports CSV and JSON output formats. Data can be saved locally or uploaded
directly to an S3 bucket.

Usage:
    # Generate 100 orders as CSV to local file
    python generate_orders.py --count 100 --format csv --output ./output

    # Generate 500 orders as JSON and upload to S3
    python generate_orders.py --count 500 --format json --s3-bucket shubham-ecommerce-raw

    # Generate with a specific date range
    python generate_orders.py --count 200 --format csv --start-date 2024-01-01 --end-date 2024-12-31
"""

import argparse
import csv
import json
import os
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker

fake = Faker()

PRODUCT_CATALOG = [
    {"id": "PROD-001", "name": "Wireless Bluetooth Headphones", "category": "Electronics", "base_price": 79.99},
    {"id": "PROD-002", "name": "USB-C Charging Cable 6ft", "category": "Electronics", "base_price": 12.99},
    {"id": "PROD-003", "name": "Laptop Stand Adjustable", "category": "Electronics", "base_price": 45.99},
    {"id": "PROD-004", "name": "Mechanical Keyboard RGB", "category": "Electronics", "base_price": 129.99},
    {"id": "PROD-005", "name": "Wireless Mouse Ergonomic", "category": "Electronics", "base_price": 34.99},
    {"id": "PROD-006", "name": "Cotton T-Shirt Classic", "category": "Clothing", "base_price": 24.99},
    {"id": "PROD-007", "name": "Denim Jeans Slim Fit", "category": "Clothing", "base_price": 59.99},
    {"id": "PROD-008", "name": "Running Shoes Lightweight", "category": "Clothing", "base_price": 89.99},
    {"id": "PROD-009", "name": "Winter Jacket Waterproof", "category": "Clothing", "base_price": 149.99},
    {"id": "PROD-010", "name": "Baseball Cap Adjustable", "category": "Clothing", "base_price": 19.99},
    {"id": "PROD-011", "name": "Stainless Steel Water Bottle", "category": "Home", "base_price": 28.99},
    {"id": "PROD-012", "name": "Scented Candle Set 3-Pack", "category": "Home", "base_price": 22.99},
    {"id": "PROD-013", "name": "Throw Blanket Fleece", "category": "Home", "base_price": 39.99},
    {"id": "PROD-014", "name": "Coffee Maker Drip 12-Cup", "category": "Home", "base_price": 69.99},
    {"id": "PROD-015", "name": "Yoga Mat Non-Slip", "category": "Sports", "base_price": 29.99},
    {"id": "PROD-016", "name": "Resistance Bands Set", "category": "Sports", "base_price": 18.99},
    {"id": "PROD-017", "name": "Protein Powder Vanilla 2lb", "category": "Health", "base_price": 34.99},
    {"id": "PROD-018", "name": "Vitamin D3 Supplement 90ct", "category": "Health", "base_price": 14.99},
    {"id": "PROD-019", "name": "Bestseller Novel Paperback", "category": "Books", "base_price": 15.99},
    {"id": "PROD-020", "name": "Python Programming Guide", "category": "Books", "base_price": 44.99},
]

PAYMENT_METHODS = ["credit_card", "debit_card", "paypal", "apple_pay", "google_pay"]
ORDER_STATUSES = ["completed", "processing", "shipped", "delivered", "cancelled", "returned"]
STATUS_WEIGHTS = [0.35, 0.15, 0.15, 0.25, 0.07, 0.03]


def generate_order(order_date: datetime = None) -> dict:
    """Generate a single realistic e-commerce order."""
    if order_date is None:
        order_date = fake.date_time_between(start_date="-90d", end_date="now")

    num_items = random.choices([1, 2, 3, 4, 5], weights=[0.45, 0.30, 0.15, 0.07, 0.03])[0]
    items = random.sample(PRODUCT_CATALOG, num_items)

    order_items = []
    subtotal = 0.0
    for item in items:
        quantity = random.choices([1, 2, 3], weights=[0.7, 0.2, 0.1])[0]
        discount_pct = random.choices([0, 5, 10, 15, 20], weights=[0.5, 0.2, 0.15, 0.1, 0.05])[0]
        unit_price = item["base_price"]
        discount_amount = round(unit_price * discount_pct / 100, 2)
        line_total = round((unit_price - discount_amount) * quantity, 2)
        subtotal += line_total

        order_items.append({
            "product_id": item["id"],
            "product_name": item["name"],
            "category": item["category"],
            "quantity": quantity,
            "unit_price": unit_price,
            "discount_percent": discount_pct,
            "line_total": line_total,
        })

    tax_rate = round(random.uniform(0.05, 0.10), 4)
    tax_amount = round(subtotal * tax_rate, 2)
    shipping = round(random.choice([0.0, 4.99, 7.99, 12.99]), 2)
    total = round(subtotal + tax_amount + shipping, 2)

    status = random.choices(ORDER_STATUSES, weights=STATUS_WEIGHTS)[0]

    return {
        "order_id": str(uuid.uuid4()),
        "customer_id": f"CUST-{random.randint(10000, 99999)}",
        "customer_name": fake.name(),
        "customer_email": fake.email(),
        "customer_city": fake.city(),
        "customer_state": fake.state_abbr(),
        "customer_country": random.choices(["US", "CA", "UK", "DE", "IN"], weights=[0.6, 0.1, 0.1, 0.1, 0.1])[0],
        "order_date": order_date.strftime("%Y-%m-%d %H:%M:%S"),
        "order_status": status,
        "payment_method": random.choice(PAYMENT_METHODS),
        "num_items": num_items,
        "subtotal": subtotal,
        "tax_rate": tax_rate,
        "tax_amount": tax_amount,
        "shipping_cost": shipping,
        "total_amount": total,
        "items": order_items,
    }


def generate_orders(count: int, start_date: str = None, end_date: str = None) -> list[dict]:
    """Generate multiple orders within an optional date range."""
    orders = []
    for _ in range(count):
        if start_date and end_date:
            sd = datetime.strptime(start_date, "%Y-%m-%d")
            ed = datetime.strptime(end_date, "%Y-%m-%d")
            order_date = fake.date_time_between(start_date=sd, end_date=ed)
        else:
            order_date = None
        orders.append(generate_order(order_date))
    return orders


def flatten_order(order: dict) -> list[dict]:
    """
    Flatten a nested order into one row per order-item.
    Useful for CSV output where nested structures aren't practical.
    """
    rows = []
    for item in order["items"]:
        row = {
            "order_id": order["order_id"],
            "customer_id": order["customer_id"],
            "customer_name": order["customer_name"],
            "customer_email": order["customer_email"],
            "customer_city": order["customer_city"],
            "customer_state": order["customer_state"],
            "customer_country": order["customer_country"],
            "order_date": order["order_date"],
            "order_status": order["order_status"],
            "payment_method": order["payment_method"],
            "subtotal": order["subtotal"],
            "tax_rate": order["tax_rate"],
            "tax_amount": order["tax_amount"],
            "shipping_cost": order["shipping_cost"],
            "total_amount": order["total_amount"],
            "product_id": item["product_id"],
            "product_name": item["product_name"],
            "category": item["category"],
            "quantity": item["quantity"],
            "unit_price": item["unit_price"],
            "discount_percent": item["discount_percent"],
            "line_total": item["line_total"],
        }
        rows.append(row)
    return rows


def save_as_csv(orders: list[dict], output_dir: str) -> str:
    """Save flattened orders to a CSV file with a timestamped filename."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(output_dir, f"orders_{timestamp}.csv")

    all_rows = []
    for order in orders:
        all_rows.extend(flatten_order(order))

    if not all_rows:
        print("No orders to write.")
        return ""

    fieldnames = all_rows[0].keys()
    with open(filepath, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"Saved {len(all_rows)} rows ({len(orders)} orders) to {filepath}")
    return filepath


def save_as_json(orders: list[dict], output_dir: str) -> str:
    """Save orders as a JSON Lines file (one JSON object per line)."""
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(output_dir, f"orders_{timestamp}.jsonl")

    with open(filepath, "w") as f:
        for order in orders:
            f.write(json.dumps(order) + "\n")

    print(f"Saved {len(orders)} orders to {filepath}")
    return filepath


def upload_to_s3(filepath: str, bucket: str, prefix: str = "raw") -> None:
    """Upload a local file to S3 with a Hive-style partitioned key."""
    try:
        import boto3
    except ImportError:
        print("boto3 is required for S3 upload. Install it: pip install boto3")
        return

    s3 = boto3.client("s3")
    filename = os.path.basename(filepath)

    now = datetime.now()
    s3_key = f"{prefix}/year={now.year}/month={now.month:02d}/day={now.day:02d}/{filename}"

    print(f"Uploading {filename} to s3://{bucket}/{s3_key} ...")
    s3.upload_file(filepath, bucket, s3_key)
    print(f"Upload complete: s3://{bucket}/{s3_key}")


def main():
    parser = argparse.ArgumentParser(description="Generate fake e-commerce order data")
    parser.add_argument("--count", type=int, default=100, help="Number of orders to generate (default: 100)")
    parser.add_argument("--format", choices=["csv", "json"], default="csv", help="Output format (default: csv)")
    parser.add_argument("--output", type=str, default="./output", help="Local output directory (default: ./output)")
    parser.add_argument("--s3-bucket", type=str, help="S3 bucket name to upload to (optional)")
    parser.add_argument("--s3-prefix", type=str, default="raw", help="S3 key prefix (default: raw)")
    parser.add_argument("--start-date", type=str, help="Start date for orders (YYYY-MM-DD)")
    parser.add_argument("--end-date", type=str, help="End date for orders (YYYY-MM-DD)")
    args = parser.parse_args()

    print(f"Generating {args.count} orders...")
    orders = generate_orders(args.count, args.start_date, args.end_date)

    if args.format == "csv":
        filepath = save_as_csv(orders, args.output)
    else:
        filepath = save_as_json(orders, args.output)

    if args.s3_bucket and filepath:
        upload_to_s3(filepath, args.s3_bucket, args.s3_prefix)

    print("Done!")


if __name__ == "__main__":
    main()
