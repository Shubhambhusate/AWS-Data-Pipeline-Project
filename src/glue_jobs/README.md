# Glue ETL Jobs

## ecommerce_analytics_etl.py

Main ETL job that reads processed order data and creates analytics-ready datasets.

### How to Deploy

1. Upload the script to S3:
   ```bash
   aws s3 cp src/glue_jobs/ecommerce_analytics_etl.py s3://shubham-ecommerce-analytics/scripts/
   ```

2. Create the Glue Job in the console:
   - Job name: `ecommerce-analytics-job`
   - IAM Role: `ecommerce-glue-role`
   - Type: Spark
   - Glue version: Glue 4.0 (Python 3, Spark 3.3)
   - Script path: `s3://shubham-ecommerce-analytics/scripts/ecommerce_analytics_etl.py`
   - Worker type: G.1X (smallest)
   - Number of workers: 2 (minimum)
   - Job parameters:
     - `--database_name` = `ecommerce_db`
     - `--table_name` = `processed_orders`
     - `--output_bucket` = `shubham-ecommerce-analytics`

3. Run the job and monitor in the Glue console.

### Output Datasets

| Dataset | S3 Path | Format | Description |
|---------|---------|--------|-------------|
| revenue_by_category | s3://shubham-ecommerce-analytics/revenue_by_category/ | Parquet | Revenue and counts per category |
| daily_order_summary | s3://shubham-ecommerce-analytics/daily_order_summary/ | Parquet (partitioned by date) | Daily order metrics |
| top_products | s3://shubham-ecommerce-analytics/top_products/ | Parquet | Product performance rankings |
| enriched_orders | s3://shubham-ecommerce-analytics/enriched_orders/ | Parquet (partitioned by year/month) | Full cleaned dataset with proper types |

### After Running

Run a Glue Crawler on the analytics bucket to add these tables to the Data Catalog,
then query them with Athena.
