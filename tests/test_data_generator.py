"""Tests for the e-commerce order data generator."""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from data_generator.generate_orders import (
    flatten_order,
    generate_order,
    generate_orders,
    save_as_csv,
    save_as_json,
)


def test_generate_single_order():
    order = generate_order()
    assert "order_id" in order
    assert "customer_id" in order
    assert "order_date" in order
    assert "items" in order
    assert len(order["items"]) >= 1
    assert order["total_amount"] > 0


def test_generate_order_has_valid_status():
    valid_statuses = {"completed", "processing", "shipped", "delivered", "cancelled", "returned"}
    for _ in range(50):
        order = generate_order()
        assert order["order_status"] in valid_statuses


def test_generate_order_items_structure():
    order = generate_order()
    for item in order["items"]:
        assert "product_id" in item
        assert "product_name" in item
        assert "category" in item
        assert "quantity" in item
        assert item["quantity"] >= 1
        assert "unit_price" in item
        assert item["unit_price"] > 0
        assert "line_total" in item


def test_generate_multiple_orders():
    orders = generate_orders(10)
    assert len(orders) == 10
    order_ids = [o["order_id"] for o in orders]
    assert len(set(order_ids)) == 10, "All order IDs should be unique"


def test_generate_orders_with_date_range():
    orders = generate_orders(5, start_date="2024-01-01", end_date="2024-06-30")
    for order in orders:
        assert order["order_date"] >= "2024-01-01"
        assert order["order_date"] <= "2024-07-01"


def test_flatten_order():
    order = generate_order()
    rows = flatten_order(order)
    assert len(rows) == len(order["items"])
    for row in rows:
        assert row["order_id"] == order["order_id"]
        assert "product_id" in row
        assert "category" in row
        assert "total_amount" in row


def test_save_as_csv():
    orders = generate_orders(5)
    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = save_as_csv(orders, tmpdir)
        assert filepath.endswith(".csv")
        assert os.path.exists(filepath)
        with open(filepath) as f:
            lines = f.readlines()
        assert len(lines) > 1, "CSV should have header + data rows"


def test_save_as_json():
    orders = generate_orders(5)
    with tempfile.TemporaryDirectory() as tmpdir:
        filepath = save_as_json(orders, tmpdir)
        assert filepath.endswith(".jsonl")
        assert os.path.exists(filepath)
        with open(filepath) as f:
            lines = f.readlines()
        assert len(lines) == 5
        for line in lines:
            parsed = json.loads(line)
            assert "order_id" in parsed
