"""
One-time script to trigger the dynamodb_loader Lambda for all existing
parquet files in the analytics bucket. Use this when the S3 event
notification was created after data already existed in the bucket.

Usage:
    python trigger_existing_files.py
"""

import boto3
import json
import time

s3 = boto3.client('s3')
lambda_client = boto3.client('lambda')

BUCKET = 'shubham-ecommerce-analytics'
FUNCTION_NAME = 'dynamodb_loader'
PREFIXES = ['revenue_by_category/', 'top_products/', 'enriched_orders/', 'daily_order_summary/']


def trigger_lambda_for_existing_files():
    total_triggered = 0
    total_skipped = 0

    for prefix in PREFIXES:
        print(f"\n--- Processing prefix: {prefix} ---")

        paginator = s3.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=BUCKET, Prefix=prefix):
            for obj in page.get('Contents', []):
                key = obj['Key']

                if not key.endswith('.parquet'):
                    print(f"  Skipped (not parquet): {key}")
                    total_skipped += 1
                    continue

                event = {
                    "Records": [{
                        "s3": {
                            "bucket": {"name": BUCKET},
                            "object": {"key": key}
                        }
                    }]
                }

                response = lambda_client.invoke(
                    FunctionName=FUNCTION_NAME,
                    InvocationType='Event',
                    Payload=json.dumps(event),
                )

                status = response['StatusCode']
                if status == 202:
                    print(f"  Triggered: {key}")
                    total_triggered += 1
                else:
                    print(f"  FAILED ({status}): {key}")

                time.sleep(0.1)

    print(f"\n=== Done ===")
    print(f"Triggered: {total_triggered}")
    print(f"Skipped:   {total_skipped}")


if __name__ == '__main__':
    trigger_lambda_for_existing_files()
