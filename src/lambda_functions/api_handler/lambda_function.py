"""
E-Commerce Analytics API Handler (Lambda + API Gateway)

Serves pre-computed analytics from DynamoDB tables via REST API.

Endpoints:
  GET /analytics/revenue-by-category         → All categories with revenue
  GET /analytics/revenue-by-category/{name}   → Single category
  GET /analytics/top-products                 → Top products (optional ?category=Electronics)
  GET /analytics/daily-summary                → Daily order summaries (optional ?date=2026-03-07)

Environment Variables:
  REVENUE_TABLE:  DynamoDB table name (default: ecommerce-revenue-by-category)
  PRODUCTS_TABLE: DynamoDB table name (default: ecommerce-top-products)
  DAILY_TABLE:    DynamoDB table name (default: ecommerce-daily-summary)
"""

import json
import logging
import os
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb = boto3.resource("dynamodb")

REVENUE_TABLE = os.environ.get("REVENUE_TABLE", "ecommerce-revenue-by-category")
PRODUCTS_TABLE = os.environ.get("PRODUCTS_TABLE", "ecommerce-top-products")
DAILY_TABLE = os.environ.get("DAILY_TABLE", "ecommerce-daily-summary")


class DecimalEncoder(json.JSONEncoder):
    """DynamoDB returns Decimal types which json.dumps can't handle by default."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            if obj % 1 == 0:
                return int(obj)
            return float(obj)
        return super().default(obj)


def lambda_handler(event, context):
    """Route API Gateway requests to the appropriate handler."""
    logger.info("Event: %s", json.dumps(event))

    http_method = event.get("httpMethod", "GET")
    path = event.get("path", "/")
    path_params = event.get("pathParameters") or {}
    query_params = event.get("queryStringParameters") or {}

    try:
        if path.startswith("/analytics/revenue-by-category"):
            category_name = path_params.get("name")
            if category_name:
                result = get_revenue_by_category(category_name)
            else:
                result = get_all_revenue()

        elif path.startswith("/analytics/top-products"):
            category_filter = query_params.get("category")
            result = get_top_products(category_filter)

        elif path.startswith("/analytics/daily-summary"):
            date_filter = query_params.get("date")
            result = get_daily_summary(date_filter)

        else:
            return response(404, {"error": "Not found", "path": path})

        return response(200, result)

    except Exception:
        logger.exception("Error handling request")
        return response(500, {"error": "Internal server error"})


def get_all_revenue():
    """Get revenue for all categories."""
    table = dynamodb.Table(REVENUE_TABLE)
    result = table.scan()
    items = result.get("Items", [])
    items.sort(key=lambda x: float(x.get("total_revenue", 0)), reverse=True)
    return {"categories": items, "count": len(items)}


def get_revenue_by_category(category_name):
    """Get revenue for a specific category."""
    table = dynamodb.Table(REVENUE_TABLE)
    result = table.get_item(Key={"category": category_name})
    item = result.get("Item")
    if not item:
        return {"error": f"Category '{category_name}' not found"}
    return item


def get_top_products(category_filter=None):
    """Get top products, optionally filtered by category."""
    table = dynamodb.Table(PRODUCTS_TABLE)

    if category_filter:
        result = table.query(
            KeyConditionExpression=Key("category").eq(category_filter),
        )
    else:
        result = table.scan()

    items = result.get("Items", [])
    items.sort(key=lambda x: float(x.get("total_revenue", 0)), reverse=True)
    return {"products": items, "count": len(items)}


def get_daily_summary(date_filter=None):
    """Get daily order summaries, optionally filtered by date."""
    table = dynamodb.Table(DAILY_TABLE)

    if date_filter:
        result = table.get_item(Key={"date_str": date_filter})
        item = result.get("Item")
        if not item:
            return {"error": f"No data for date '{date_filter}'"}
        return item
    else:
        result = table.scan()
        items = result.get("Items", [])
        items.sort(key=lambda x: x.get("date_str", ""))
        return {"daily_summaries": items, "count": len(items)}


def response(status_code, body):
    """Build a properly formatted API Gateway response."""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "GET, OPTIONS",
            "Access-Control-Allow-Headers": "Content-Type",
        },
        "body": json.dumps(body, cls=DecimalEncoder),
    }
