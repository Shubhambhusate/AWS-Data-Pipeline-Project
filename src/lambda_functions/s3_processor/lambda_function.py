"""
S3 Processor Lambda Function

Triggered when a new file is uploaded to the raw S3 bucket.
This function:
  1. Reads the raw file (CSV or JSON Lines) from the raw bucket
  2. Validates and cleans the data
  3. Converts it to a standardized JSON Lines format
  4. Writes the processed output to the processed bucket

Environment Variables:
  PROCESSED_BUCKET: Name of the S3 bucket for processed data
"""

import csv
import io
import json
import logging
import os
import urllib.parse
from datetime import datetime

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3 = boto3.client("s3")

PROCESSED_BUCKET = os.environ.get("PROCESSED_BUCKET", "shubham-ecommerce-processed")

REQUIRED_FIELDS = [
    "order_id", "customer_id", "order_date", "order_status",
    "total_amount", "product_id", "quantity", "unit_price",
]

VALID_STATUSES = {"completed", "processing", "shipped", "delivered", "cancelled", "returned"}


def lambda_handler(event, context):
    """Entry point for the Lambda function."""
    logger.info("Received event: %s", json.dumps(event, indent=2))

    for record in event["Records"]:
        source_bucket = record["s3"]["bucket"]["name"]
        source_key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        file_size = record["s3"]["object"].get("size", 0)

        logger.info("Processing file: s3://%s/%s (size: %d bytes)", source_bucket, source_key, file_size)

        if file_size == 0:
            logger.warning("Skipping empty file: %s", source_key)
            continue

        try:
            response = s3.get_object(Bucket=source_bucket, Key=source_key)
            raw_content = response["Body"].read().decode("utf-8")
        except Exception:
            logger.exception("Failed to read s3://%s/%s", source_bucket, source_key)
            raise

        if source_key.endswith(".csv"):
            records = parse_csv(raw_content)
        elif source_key.endswith(".jsonl") or source_key.endswith(".json"):
            records = parse_jsonl(raw_content)
        else:
            logger.warning("Unsupported file format: %s. Skipping.", source_key)
            continue

        logger.info("Parsed %d records from %s", len(records), source_key)

        valid_records, invalid_count = validate_records(records)
        logger.info("Validation complete: %d valid, %d invalid", len(valid_records), invalid_count)

        if not valid_records:
            logger.warning("No valid records to write. Skipping.")
            continue

        enriched = [enrich_record(r) for r in valid_records]

        dest_key = build_destination_key(source_key)
        write_processed(enriched, dest_key)

        logger.info(
            "Processed %s -> s3://%s/%s (%d records)",
            source_key, PROCESSED_BUCKET, dest_key, len(enriched),
        )

    return {
        "statusCode": 200,
        "body": json.dumps({"message": "Processing complete"}),
    }


def parse_csv(content: str) -> list[dict]:
    """Parse CSV content into a list of dictionaries."""
    reader = csv.DictReader(io.StringIO(content))
    return [dict(row) for row in reader]


def parse_jsonl(content: str) -> list[dict]:
    """Parse JSON Lines content (one JSON object per line)."""
    records = []
    for line_num, line in enumerate(content.strip().split("\n"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            logger.warning("Malformed JSON on line %d, skipping", line_num)
    return records


def validate_records(records: list[dict]) -> tuple[list[dict], int]:
    """Validate records and return (valid_records, invalid_count)."""
    valid = []
    invalid_count = 0

    for record in records:
        missing = [f for f in REQUIRED_FIELDS if f not in record or not str(record[f]).strip()]
        if missing:
            logger.debug("Record missing fields %s: %s", missing, record.get("order_id", "unknown"))
            invalid_count += 1
            continue

        try:
            record["total_amount"] = float(record["total_amount"])
            record["unit_price"] = float(record["unit_price"])
            record["quantity"] = int(record["quantity"])
        except (ValueError, TypeError):
            logger.debug("Record has invalid numeric fields: %s", record.get("order_id", "unknown"))
            invalid_count += 1
            continue

        if record["total_amount"] < 0:
            invalid_count += 1
            continue

        status = record.get("order_status", "").lower()
        if status not in VALID_STATUSES:
            logger.debug("Invalid status '%s' for order %s", status, record.get("order_id"))
            invalid_count += 1
            continue

        record["order_status"] = status
        valid.append(record)

    return valid, invalid_count


def enrich_record(record: dict) -> dict:
    """Add metadata fields to a validated record."""
    record["processed_at"] = datetime.utcnow().isoformat() + "Z"
    record["pipeline_version"] = "1.0"

    try:
        order_date = record["order_date"]
        if "T" in order_date:
            dt = datetime.fromisoformat(order_date.replace("Z", ""))
        else:
            dt = datetime.strptime(order_date, "%Y-%m-%d %H:%M:%S")
        record["order_year"] = dt.year
        record["order_month"] = dt.month
        record["order_day"] = dt.day
    except (ValueError, KeyError):
        pass

    return record


def build_destination_key(source_key: str) -> str:
    """
    Build a Hive-style partitioned destination key.
    Input:  raw/year=2024/month=06/day=15/orders_20240615_120000.csv
    Output: processed/year=2024/month=06/day=15/orders_20240615_120000.jsonl
    """
    filename = os.path.basename(source_key)
    name_without_ext = os.path.splitext(filename)[0]

    parts = source_key.split("/")
    partition_parts = [p for p in parts if "=" in p]

    if partition_parts:
        partition_path = "/".join(partition_parts)
        return f"processed/{partition_path}/{name_without_ext}.jsonl"

    now = datetime.utcnow()
    return f"processed/year={now.year}/month={now.month:02d}/day={now.day:02d}/{name_without_ext}.jsonl"


def write_processed(records: list[dict], dest_key: str) -> None:
    """Write processed records as JSON Lines to the processed S3 bucket."""
    body = "\n".join(json.dumps(r) for r in records)
    s3.put_object(
        Bucket=PROCESSED_BUCKET,
        Key=dest_key,
        Body=body.encode("utf-8"),
        ContentType="application/jsonl",
    )
