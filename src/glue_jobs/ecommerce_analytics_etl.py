"""
E-Commerce Analytics ETL Job (AWS Glue)

This Glue job reads processed order data from the Glue Data Catalog,
performs aggregations, and writes analytics-ready Parquet files to S3.

It creates three output datasets:
  1. revenue_by_category   - Total revenue and order count per product category
  2. daily_order_summary   - Daily aggregated metrics (orders, revenue, avg order value)
  3. top_products          - Top products by revenue with quantity sold

Glue Job Parameters:
  --database_name       : Glue catalog database (default: ecommerce_db)
  --table_name          : Source table name (default: processed_orders)
  --output_bucket       : S3 bucket for analytics output (default: shubham-ecommerce-analytics)

How to run:
  1. Upload this script to S3 (e.g., s3://shubham-ecommerce-analytics/scripts/ecommerce_analytics_etl.py)
  2. Create a Glue Job in the console pointing to this script
  3. Set the IAM role to ecommerce-glue-role
  4. Run the job
"""

import sys
from datetime import datetime

from awsglue.context import GlueContext
from awsglue.job import Job
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from pyspark.sql import functions as F

# Only JOB_NAME is strictly required by Glue; other params use defaults if missing
args = getResolvedOptions(sys.argv, ["JOB_NAME"])

# Parse optional parameters from sys.argv manually (fallback to defaults)
def get_param(argv, key, default):
    """Get a --key value from sys.argv, return default if not found."""
    flag = f"--{key}"
    if flag in argv:
        idx = argv.index(flag)
        if idx + 1 < len(argv):
            return argv[idx + 1]
    return default

DATABASE_NAME = get_param(sys.argv, "database_name", "ecommerce_db")
TABLE_NAME = get_param(sys.argv, "table_name", "orders")
OUTPUT_BUCKET = get_param(sys.argv, "output_bucket", "shubham-ecommerce-analytics")

sc = SparkContext()
glue_context = GlueContext(sc)
spark = glue_context.spark_session
job = Job(glue_context)
job.init(args["JOB_NAME"], args)

print(f"Starting ETL job: {args['JOB_NAME']}")
print(f"Source: {DATABASE_NAME}.{TABLE_NAME}")
print(f"Output: s3://{OUTPUT_BUCKET}/")

# --- EXTRACT ---
# Read from Glue Data Catalog (which points to our processed S3 data)
dynamic_frame = glue_context.create_dynamic_frame.from_catalog(
    database=DATABASE_NAME,
    table_name=TABLE_NAME,
    transformation_ctx="source_data",
)

df = dynamic_frame.toDF()

print(f"Total records read: {df.count()}")
print(f"Schema:")
df.printSchema()

# --- TRANSFORM ---
# Cast columns to proper types (Glue sometimes infers them as strings)
df = df.withColumn("total_amount", F.col("total_amount").cast("double")) \
       .withColumn("unit_price", F.col("unit_price").cast("double")) \
       .withColumn("quantity", F.col("quantity").cast("int")) \
       .withColumn("line_total", F.col("line_total").cast("double")) \
       .withColumn("subtotal", F.col("subtotal").cast("double")) \
       .withColumn("tax_amount", F.col("tax_amount").cast("double")) \
       .withColumn("shipping_cost", F.col("shipping_cost").cast("double")) \
       .withColumn("discount_percent", F.col("discount_percent").cast("int"))

# Parse order_date into proper date/timestamp
df = df.withColumn("order_timestamp", F.to_timestamp("order_date", "yyyy-MM-dd HH:mm:ss")) \
       .withColumn("order_date_only", F.to_date("order_timestamp")) \
       .withColumn("order_year", F.year("order_timestamp")) \
       .withColumn("order_month", F.month("order_timestamp"))

# Filter out cancelled/returned orders for revenue calculations
active_orders = df.filter(~F.col("order_status").isin("cancelled", "returned"))

# ---- AGGREGATION 1: Revenue by Category ----
revenue_by_category = active_orders.groupBy("category").agg(
    F.sum("line_total").alias("total_revenue"),
    F.sum("quantity").alias("total_quantity_sold"),
    F.countDistinct("order_id").alias("total_orders"),
    F.avg("line_total").alias("avg_line_total"),
).orderBy(F.desc("total_revenue"))

print("\n--- Revenue by Category ---")
revenue_by_category.show(truncate=False)

# ---- AGGREGATION 2: Daily Order Summary ----
daily_summary = active_orders.groupBy("order_date_only").agg(
    F.countDistinct("order_id").alias("total_orders"),
    F.sum("total_amount").alias("total_revenue"),
    F.avg("total_amount").alias("avg_order_value"),
    F.sum("quantity").alias("total_items_sold"),
    F.countDistinct("customer_id").alias("unique_customers"),
).orderBy("order_date_only")

print("\n--- Daily Order Summary ---")
daily_summary.show(truncate=False)

# ---- AGGREGATION 3: Top Products ----
top_products = active_orders.groupBy("product_id", "product_name", "category").agg(
    F.sum("line_total").alias("total_revenue"),
    F.sum("quantity").alias("total_quantity_sold"),
    F.countDistinct("order_id").alias("order_count"),
    F.avg("unit_price").alias("avg_unit_price"),
    F.avg("discount_percent").alias("avg_discount_percent"),
).orderBy(F.desc("total_revenue"))

print("\n--- Top Products ---")
top_products.show(20, truncate=False)

# --- LOAD ---
# Write aggregated data to the analytics bucket in Parquet format
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

OUTPUT_BASE = f"s3://{OUTPUT_BUCKET}"

revenue_by_category.write \
    .mode("overwrite") \
    .parquet(f"{OUTPUT_BASE}/revenue_by_category/")

print(f"Wrote revenue_by_category to {OUTPUT_BASE}/revenue_by_category/")

daily_summary.write \
    .mode("overwrite") \
    .partitionBy("order_date_only") \
    .parquet(f"{OUTPUT_BASE}/daily_order_summary/")

print(f"Wrote daily_order_summary to {OUTPUT_BASE}/daily_order_summary/")

top_products.write \
    .mode("overwrite") \
    .parquet(f"{OUTPUT_BASE}/top_products/")

print(f"Wrote top_products to {OUTPUT_BASE}/top_products/")

# Also write the full enriched dataset (with proper types and date columns) for Athena
active_orders.write \
    .mode("overwrite") \
    .partitionBy("order_year", "order_month") \
    .parquet(f"{OUTPUT_BASE}/enriched_orders/")

print(f"Wrote enriched_orders to {OUTPUT_BASE}/enriched_orders/")

job.commit()
print("ETL job completed successfully!")
