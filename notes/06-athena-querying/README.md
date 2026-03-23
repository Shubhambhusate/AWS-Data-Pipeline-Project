# Amazon Athena Querying

This document covers Amazon Athena in depth. Athena is the query layer in our e-commerce data pipeline: it lets you run SQL directly against your S3 data lake without provisioning servers or loading data into a database. With Glue Data Catalog tables pointing to our processed and analytics buckets, Athena is the primary tool for ad-hoc analysis, reporting, and exploration.

---

## 1. What is Amazon Athena?

### Serverless Interactive Query Service

Amazon Athena is a **serverless** interactive query service. You write SQL; Athena executes it against data stored in Amazon S3. There are no servers to provision, no clusters to manage, and no databases to load data into.

### Query S3 Data Using Standard SQL

Athena uses the **Presto/Trino** engine under the hood, which supports standard SQL (ANSI SQL). If you know SQL, you can query S3 immediately. Athena understands:

- SELECT, WHERE, JOIN, GROUP BY, ORDER BY
- Aggregations (SUM, AVG, COUNT, MIN, MAX)
- Window functions (ROW_NUMBER, RANK, LAG, LEAD)
- CTEs (WITH clauses)
- CREATE TABLE AS SELECT (CTAS)

### No Infrastructure to Manage

| Traditional Data Warehouse | Amazon Athena |
|---------------------------|---------------|
| Provision servers or clusters | No servers; fully serverless |
| Load data into database | Query data in place (S3) |
| Manage scaling and tuning | AWS handles scaling automatically |
| Pay for reserved capacity | Pay only for data scanned |

### Pay Only for Data Scanned

Athena pricing is **$5 per TB of data scanned**. You are not charged for:

- Idle time
- Failed queries
- Metadata operations (listing tables, etc.)

If you scan 100 GB, you pay about $0.50. If you scan 1 TB, you pay about $5. This makes cost predictable and encourages optimization (partitioning, columnar formats).

### Uses the Glue Data Catalog

Athena does not store table definitions itself. It uses the **AWS Glue Data Catalog** as its metastore. When you create databases and tables in Glue (via Crawlers or ETL jobs), Athena automatically sees them. No separate setup is required.

### Think of It As: "SQL on Top of Your S3 Files"

Your S3 buckets contain files (CSV, Parquet, JSON). Glue Catalog tells Athena where those files are and what columns they have. Athena reads the files, applies your SQL, and returns results. Your data stays in S3; Athena is a query engine on top of it.

---

## 2. How Athena Works

### High-Level Flow

```
You write SQL
    |
    v
Athena receives query
    |
    v
Athena looks up table metadata in Glue Data Catalog
    (Where are the files? What columns? What format?)
    |
    v
Athena reads files from S3 (only what's needed)
    |
    v
Athena executes query (filtering, aggregating, joining)
    |
    v
Results returned to you (and saved to S3 output location)
```

### Athena Uses Glue Data Catalog

For each table you query, Athena needs to know:

- **Location:** S3 path (e.g., `s3://shubham-ecommerce-analytics/orders/`)
- **Format:** CSV, Parquet, JSON, ORC, etc.
- **Schema:** Column names and types (order_id STRING, total_amount DOUBLE, etc.)
- **Partitions:** If partitioned, partition columns and values

All of this comes from the Glue Data Catalog. Our `ecommerce_db` database and its tables (`orders`, analytics tables) are already defined there by Glue Crawlers and ETL jobs.

### Execution Flow in Detail

1. **SQL query** — You submit a query in the Athena console or via API.
2. **Query planning** — Athena parses the SQL and builds an execution plan.
3. **Metadata lookup** — Athena fetches table metadata from Glue (location, schema, partitions).
4. **S3 scan** — Athena reads only the files and columns needed for the query.
5. **Compute** — Athena runs the query (filtering, joins, aggregations).
6. **Output** — Results are returned and saved to your configured S3 output location.

### Query Results Saved to S3

Every successful query produces a result set. Athena saves this to an S3 bucket you configure (e.g., `s3://shubham-ecommerce-athena-results/`). The result is a CSV file. You can:

- View results in the Athena console
- Download the CSV from S3
- Use the S3 path programmatically (e.g., with pandas)

### Athena is READ-ONLY

Athena does **not** modify your S3 data. It only reads. You cannot:

- UPDATE rows
- DELETE rows
- INSERT into existing tables (except via CTAS, which creates new tables)

To change data, you use Glue ETL, Lambda, or other tools. Athena is for querying and analysis only.

---

## 3. Key Concepts

### Workgroups

A **workgroup** is a way to isolate queries and control costs. You can:

- Create separate workgroups for dev, staging, and production
- Set different query result locations per workgroup
- Enforce per-query data scan limits (e.g., max 100 GB per query)
- Track costs by workgroup in CloudWatch

Default workgroup: `primary`. For our pipeline, you might create `ecommerce-dev` and `ecommerce-prod`.

### Query Result Location

Before running your first query, you must set an **S3 bucket** where Athena saves query results. If you do not, Athena returns an error. Typical path: `s3://shubham-ecommerce-athena-results/`.

### Databases

Databases in Athena are the same as Glue databases. They are **namespaces** for tables. Our database is `ecommerce_db`. You select it in the Athena console before querying.

### Tables

Tables in Athena are the same as Glue tables. A table has:

- **Schema:** Column names and types
- **Location:** S3 path where data files live
- **SerDe/Format:** How to read the files (e.g., Parquet, CSV)

Our tables: `orders` (processed bucket), and any analytics tables from Glue ETL (analytics bucket).

### Views

A **view** is a saved query that acts like a virtual table. You can:

```sql
CREATE VIEW revenue_by_category AS
SELECT category, SUM(line_total) AS total_revenue
FROM processed_orders
GROUP BY category;
```

Then query: `SELECT * FROM revenue_by_category;`. Views do not store data; they run the underlying query each time.

### CTAS (Create Table As Select)

CTAS creates a new table from the result of a query:

```sql
CREATE TABLE analytics.revenue_summary
WITH (
  format = 'PARQUET',
  parquet_compression = 'SNAPPY',
  external_location = 's3://shubham-ecommerce-analytics/revenue_summary/'
)
AS
SELECT category, SUM(line_total) AS total_revenue
FROM processed_orders
GROUP BY category;
```

Use CTAS to:

- Convert CSV to Parquet (cheaper future queries)
- Create aggregated/summary tables
- Persist expensive query results

### Prepared Statements

**Prepared statements** let you parameterize queries:

```sql
PREPARE daily_orders FROM
SELECT order_date, COUNT(*) AS order_count
FROM processed_orders
WHERE order_date = ?
GROUP BY order_date;
```

Then execute with: `EXECUTE daily_orders USING DATE '2026-03-01';`

Useful for programmatic queries (e.g., from Python) where you pass different dates.

---

## 4. Data Formats and Performance

### Athena Scans Data from S3

Athena reads files directly from S3. The **format** of those files directly affects:

- **Cost:** More data scanned = higher cost
- **Speed:** Less data to read = faster queries

### Format Comparison

| Format | Human Readable | Compression | Column Pruning | Typical Use |
|--------|----------------|-------------|----------------|-------------|
| **CSV** | Yes | No (unless gzipped) | No | Raw data, exploration |
| **JSON** | Yes | No | No | Semi-structured, APIs |
| **Parquet** | No (binary) | Yes (Snappy, Gzip) | Yes | Analytics, production |
| **ORC** | No (binary) | Yes | Yes | Hive workloads |

### Why Parquet Saves Money

Parquet is **columnar**. Data is stored by column, not by row. When you run:

```sql
SELECT category, SUM(line_total) FROM processed_orders GROUP BY category;
```

Athena only reads the `category` and `line_total` columns. With CSV, Athena must read **every column** of every row, even if you only use two. With 20 columns, that can mean 10x more data scanned.

### Cost Example

Assume 100 GB of data, $5/TB pricing:

- **CSV, SELECT \*:** Scans 100 GB = $0.50
- **Parquet, SELECT 3 columns:** Scans ~10 GB = $0.05

Same logical data, 10x cost difference. Our analytics bucket uses Parquet (from Glue ETL); our processed bucket may use CSV. Prefer querying Parquet tables when possible.

### Compression

Parquet and ORC support compression (Snappy, Gzip). Compressed data means:

- Less S3 storage
- Less data scanned by Athena
- Lower query cost

Glue ETL typically writes Parquet with Snappy compression by default.

---

## 5. Partitioning

### What is Partitioning?

**Partitioning** means organizing data into subfolders by column values. Instead of one flat folder of files:

```
s3://bucket/orders/data1.parquet
s3://bucket/orders/data2.parquet
```

You structure by date:

```
s3://bucket/orders/year=2026/month=03/day=07/data.parquet
s3://bucket/orders/year=2026/month=03/day=06/data.parquet
```

### Why It Matters

When you query:

```sql
SELECT * FROM orders WHERE order_date = DATE '2026-03-07';
```

Athena can **skip** all partitions except `year=2026/month=03/day=07`. It does not scan March 6, February, or any other month. This is called **partition pruning**.

Without partitioning, Athena scans every file. With partitioning, it scans only the relevant partition. Result: faster queries, lower cost.

### Hive-Style Partitions

Athena uses **Hive-style** partition naming: `key=value` folders.

```
s3://shubham-ecommerce-analytics/orders/
  year=2026/
    month=01/
      day=01/
        part-00000.parquet
      day=02/
        part-00000.parquet
    month=02/
      ...
    month=03/
      ...
```

Partition columns: `year`, `month`, `day`. These become virtual columns in the table; you can filter on them.

### How Partitions Show Up in Glue Catalog

When Glue Crawler or ETL job creates a partitioned table, the partition columns appear in the table schema. You query them like regular columns:

```sql
SELECT * FROM orders
WHERE year = 2026 AND month = 3 AND day = 7;
```

### Adding Partitions

**Option 1: MSCK REPAIR TABLE**

If data is already in S3 with correct folder structure, run:

```sql
MSCK REPAIR TABLE orders;
```

Athena scans the S3 prefix and adds any new partitions to the catalog. Use this when you add new partition folders (e.g., new day of data).

**Option 2: ALTER TABLE ADD PARTITION**

For explicit control:

```sql
ALTER TABLE orders ADD PARTITION (year=2026, month=3, day=7)
LOCATION 's3://shubham-ecommerce-analytics/orders/year=2026/month=03/day=07/';
```

### Best Partitioning Strategy for Our Pipeline

For order data with `order_date`:

- **Partition by:** `year`, `month`, `day` (or `year`, `month` if daily granularity is not needed)
- **Write pattern:** Glue ETL job writes to `year=YYYY/month=MM/day=DD/` based on `order_date`
- **After new data:** Run `MSCK REPAIR TABLE` or have Glue Crawler update partitions

Avoid over-partitioning (e.g., by hour) unless you have very high volume; too many small partitions can hurt performance.

---

## 6. Console Walkthrough: First Athena Query

### Step 1: Go to Athena Console

1. Open AWS Console
2. Search for "Athena" or go to Analytics > Athena
3. You will see the query editor

### Step 2: Set Up Query Result Location (First Time Only)

1. Click **Settings** (or the gear icon)
2. Click **Manage**
3. Under "Query result location", click **Browse S3**
4. Select or create a bucket, e.g. `s3://shubham-ecommerce-athena-results/`
5. Optionally add a folder: `s3://shubham-ecommerce-athena-results/query-results/`
6. Click **Save**

If you skip this, your first query will fail with an error about missing result location.

### Step 3: Select Database

1. In the left panel, find the database dropdown
2. Select **ecommerce_db**
3. The tables in this database will appear in the left panel

### Step 4: See Your Tables

You should see tables such as:

- `orders` — points to `shubham-ecommerce-processed`
- Analytics tables (if Glue ETL has created them) — point to `shubham-ecommerce-analytics`

### Step 5: Run Your First Query

In the query editor, enter:

```sql
SELECT * FROM processed_orders LIMIT 10;
```

Click **Run** (or press Ctrl+Enter).

### Step 6: View Results

- Results appear in the bottom panel
- You see 10 rows with all columns: order_id, customer_id, customer_name, order_date, order_status, payment_method, subtotal, tax_amount, shipping_cost, total_amount, product_id, product_name, category, quantity, unit_price, discount_percent, line_total, etc.

### Step 7: Find the Result CSV in S3

1. Go to S3 console
2. Open `shubham-ecommerce-athena-results`
3. Navigate to the folder you configured
4. You will see a CSV file (e.g., `abc123.csv`) containing the query results

---

## 7. SQL Queries for Our E-Commerce Pipeline

Our tables have these columns: `order_id`, `customer_id`, `customer_name`, `customer_email`, `customer_city`, `customer_state`, `customer_country`, `order_date`, `order_status`, `payment_method`, `subtotal`, `tax_rate`, `tax_amount`, `shipping_cost`, `total_amount`, `product_id`, `product_name`, `category`, `quantity`, `unit_price`, `discount_percent`, `line_total`.

Below are practical queries with explanations. Adjust table names if your analytics tables differ (e.g., use `processed_orders` or the Parquet analytics table).

### Basic Queries

**Preview data**

```sql
SELECT * FROM processed_orders LIMIT 10;
```

Returns the first 10 rows. Use during exploration. Avoid `SELECT *` without LIMIT on large datasets.

**Count total orders**

```sql
SELECT COUNT(DISTINCT order_id) AS total_orders
FROM processed_orders;
```

Returns a single number: total unique orders. Use `DISTINCT` because one order can have multiple rows (one per product line).

**Date range filter**

```sql
SELECT *
FROM processed_orders
WHERE order_date BETWEEN DATE '2026-01-01' AND DATE '2026-03-31'
LIMIT 100;
```

Returns orders in Q1 2026. Use date filters to limit scans and cost.

### Business Analytics

**Revenue by category**

```sql
SELECT
  category,
  SUM(line_total) AS total_revenue,
  COUNT(DISTINCT order_id) AS order_count
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY category
ORDER BY total_revenue DESC;
```

Expected: One row per category with total revenue and order count. Categories sorted by revenue descending.

**Top 10 products by revenue**

```sql
SELECT
  product_name,
  category,
  SUM(line_total) AS total_revenue,
  SUM(quantity) AS total_quantity_sold
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY product_name, category
ORDER BY total_revenue DESC
LIMIT 10;
```

Expected: Top 10 products by revenue with name, category, revenue, and quantity sold.

**Daily order count trend**

```sql
SELECT
  order_date,
  COUNT(DISTINCT order_id) AS order_count
FROM processed_orders
GROUP BY order_date
ORDER BY order_date;
```

Expected: One row per date with order count. Use for trend charts.

**Average order value**

```sql
SELECT
  AVG(order_total) AS avg_order_value
FROM (
  SELECT order_id, SUM(line_total) AS order_total
  FROM processed_orders
  WHERE order_status = 'completed'
  GROUP BY order_id
) t;
```

Expected: Single value, average order value. Subquery sums line_total per order first.

**Orders by status**

```sql
SELECT
  order_status,
  COUNT(DISTINCT order_id) AS order_count,
  ROUND(100.0 * COUNT(DISTINCT order_id) / SUM(COUNT(DISTINCT order_id)) OVER (), 2) AS pct
FROM processed_orders
GROUP BY order_status
ORDER BY order_count DESC;
```

Expected: One row per status (completed, cancelled, pending, etc.) with count and percentage.

**Revenue by payment method**

```sql
SELECT
  payment_method,
  SUM(line_total) AS total_revenue,
  COUNT(DISTINCT order_id) AS order_count
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY payment_method
ORDER BY total_revenue DESC;
```

Expected: One row per payment method (credit_card, paypal, etc.) with revenue and order count.

**Customer geography: orders by country**

```sql
SELECT
  customer_country,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(line_total) AS total_revenue
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY customer_country
ORDER BY total_revenue DESC;
```

Expected: One row per country with order count and revenue.

**Customer geography: orders by state (within a country)**

```sql
SELECT
  customer_country,
  customer_state,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(line_total) AS total_revenue
FROM processed_orders
WHERE order_status = 'completed'
  AND customer_country = 'USA'
GROUP BY customer_country, customer_state
ORDER BY total_revenue DESC;
```

Expected: One row per state in USA with order count and revenue.

**Cancelled order rate**

```sql
SELECT
  ROUND(100.0 * SUM(CASE WHEN order_status = 'cancelled' THEN 1 ELSE 0 END) / COUNT(DISTINCT order_id), 2) AS cancelled_pct
FROM processed_orders;
```

Expected: Single percentage value. Use a subquery if you need to count distinct order_id per status first:

```sql
SELECT
  ROUND(100.0 * cancelled / total, 2) AS cancelled_pct
FROM (
  SELECT
    COUNT(DISTINCT CASE WHEN order_status = 'cancelled' THEN order_id END) AS cancelled,
    COUNT(DISTINCT order_id) AS total
  FROM processed_orders
) t;
```

**Revenue by month trend**

```sql
SELECT
  DATE_TRUNC('month', order_date) AS month,
  SUM(line_total) AS total_revenue,
  COUNT(DISTINCT order_id) AS order_count
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY DATE_TRUNC('month', order_date)
ORDER BY month;
```

Expected: One row per month with revenue and order count. Use for monthly trend charts.

### Advanced Queries

**7-day moving average of daily revenue**

```sql
SELECT
  order_date,
  daily_revenue,
  AVG(daily_revenue) OVER (
    ORDER BY order_date
    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
  ) AS moving_avg_7d
FROM (
  SELECT
    order_date,
    SUM(line_total) AS daily_revenue
  FROM processed_orders
  WHERE order_status = 'completed'
  GROUP BY order_date
) t
ORDER BY order_date;
```

Expected: One row per date with daily revenue and 7-day moving average.

**Year-over-year comparison (if data spans multiple years)**

```sql
SELECT
  EXTRACT(YEAR FROM order_date) AS year,
  EXTRACT(MONTH FROM order_date) AS month,
  SUM(line_total) AS revenue,
  LAG(SUM(line_total)) OVER (PARTITION BY EXTRACT(MONTH FROM order_date) ORDER BY EXTRACT(YEAR FROM order_date)) AS revenue_prev_year,
  ROUND(100.0 * (SUM(line_total) - LAG(SUM(line_total)) OVER (PARTITION BY EXTRACT(MONTH FROM order_date) ORDER BY EXTRACT(YEAR FROM order_date))) / LAG(SUM(line_total)) OVER (PARTITION BY EXTRACT(MONTH FROM order_date) ORDER BY EXTRACT(YEAR FROM order_date)), 2) AS yoy_pct_change
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY EXTRACT(YEAR FROM order_date), EXTRACT(MONTH FROM order_date)
ORDER BY year, month;
```

Expected: One row per year-month with revenue, prior year same month, and YoY percent change.

**CTAS: Create aggregated revenue summary table**

```sql
CREATE TABLE ecommerce_db.revenue_by_category
WITH (
  format = 'PARQUET',
  parquet_compression = 'SNAPPY',
  external_location = 's3://shubham-ecommerce-analytics/revenue_by_category/'
)
AS
SELECT
  category,
  SUM(line_total) AS total_revenue,
  COUNT(DISTINCT order_id) AS order_count,
  SUM(quantity) AS total_quantity
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY category;
```

Expected: Creates a new Parquet table in the analytics bucket. Future queries against `revenue_by_category` are fast and cheap.

---

## 8. Athena + Python (boto3)

### Running Athena Queries Programmatically

Athena queries are **asynchronous**. You start a query, get a query execution ID, then poll until it completes. Finally, you fetch results from S3 or via the API.

### The Async Pattern

1. **Start query** — `start_query_execution`
2. **Poll for completion** — `get_query_execution` until status is SUCCEEDED or FAILED
3. **Get results** — `get_query_results` or read the result file from S3

### Complete Python Example

```python
import boto3
import time

athena = boto3.client('athena')
s3 = boto3.client('s3')

DATABASE = 'ecommerce_db'
OUTPUT_LOCATION = 's3://shubham-ecommerce-athena-results/'

def run_athena_query(query: str) -> str:
    """Start an Athena query and return the execution ID."""
    response = athena.start_query_execution(
        QueryString=query,
        QueryExecutionContext={'Database': DATABASE},
        ResultConfiguration={'OutputLocation': OUTPUT_LOCATION}
    )
    return response['QueryExecutionId']

def wait_for_query(execution_id: str, max_wait: int = 60) -> bool:
    """Poll until query completes. Returns True if succeeded."""
    for _ in range(max_wait):
        response = athena.get_query_execution(QueryExecutionId=execution_id)
        status = response['QueryExecution']['Status']['State']
        if status == 'SUCCEEDED':
            return True
        if status == 'FAILED':
            reason = response['QueryExecution']['Status'].get('StateChangeReason', 'Unknown')
            raise RuntimeError(f'Query failed: {reason}')
        time.sleep(1)
    raise TimeoutError('Query did not complete in time')

def get_query_results(execution_id: str) -> list:
    """Fetch query results (paginated)."""
    results = []
    paginator = athena.get_paginator('get_query_results')
    for page in paginator.paginate(QueryExecutionId=execution_id):
        rows = page.get('ResultSet', {}).get('Rows', [])
        results.extend(rows)
    return results

# Example usage
query = """
SELECT category, SUM(line_total) AS total_revenue
FROM processed_orders
WHERE order_status = 'completed'
GROUP BY category
ORDER BY total_revenue DESC
"""

execution_id = run_athena_query(query)
wait_for_query(execution_id)
rows = get_query_results(execution_id)

# First row is header
header = [col['VarCharValue'] for col in rows[0]['Data']]
for row in rows[1:]:
    data = [col.get('VarCharValue', '') for col in row['Data']]
    print(dict(zip(header, data)))
```

### Using Pandas to Read Athena Results from S3

Athena saves results to S3 as CSV. You can read them with pandas:

```python
import boto3
import pandas as pd

athena = boto3.client('athena')

# Run query and get result location
response = athena.start_query_execution(
    QueryString='SELECT * FROM processed_orders LIMIT 100',
    QueryExecutionContext={'Database': 'ecommerce_db'},
    ResultConfiguration={'OutputLocation': 's3://shubham-ecommerce-athena-results/'}
)
execution_id = response['QueryExecutionId']

# Wait for completion (use wait_for_query from above)
# ...

# Get result file path
exec_response = athena.get_query_execution(QueryExecutionId=execution_id)
result_path = exec_response['QueryExecution']['ResultConfiguration']['OutputLocation'] + execution_id + '.csv'

# Read with pandas
df = pd.read_csv(result_path)
print(df.head())
```

Alternatively, use **pyathena** or **awswrangler** for a simpler interface that handles polling and result fetching for you.

---

## 9. Cost Optimization

### Use Parquet/ORC Instead of CSV

Parquet can be 10x cheaper than CSV for typical analytical queries due to column pruning and compression. Prefer querying Parquet tables (e.g., from Glue ETL) over raw CSV when possible.

### Partition Your Data

Partitioning reduces data scanned. Querying one month of partitioned data scans only that month's files, not the entire dataset.

### Use LIMIT During Exploration

When exploring, always use `LIMIT`:

```sql
SELECT * FROM processed_orders LIMIT 100;
```

Avoid running `SELECT *` without LIMIT on large tables.

### Use Columnar SELECT Instead of SELECT *

Only select columns you need:

```sql
-- Expensive
SELECT * FROM processed_orders WHERE order_date > '2026-01-01';

-- Cheaper (with Parquet)
SELECT order_id, order_date, total_amount
FROM processed_orders
WHERE order_date > '2026-01-01';
```

With Parquet, the second query scans only three columns.

### Compress Your Data

Use Snappy or Gzip compression for Parquet/ORC. Smaller files mean less data scanned.

### Use CTAS to Convert CSV to Parquet

If you have CSV in S3 and query it often, create a Parquet copy:

```sql
CREATE TABLE processed_orders_parquet
WITH (
  format = 'PARQUET',
  parquet_compression = 'SNAPPY',
  external_location = 's3://shubham-ecommerce-analytics/processed_orders_parquet/'
)
AS SELECT * FROM processed_orders;
```

Then query `processed_orders_parquet` for cheaper scans.

### Set Per-Query Data Scan Limits in Workgroups

In workgroup settings, set a maximum data scanned per query (e.g., 100 GB). Queries that would exceed this fail, preventing accidental large scans.

### Athena Pricing Calculator Examples

At $5/TB:

| Data Scanned | Cost |
|--------------|------|
| 1 GB | $0.005 |
| 10 GB | $0.05 |
| 100 GB | $0.50 |
| 1 TB | $5.00 |

Optimize to keep scans in the GB range for ad-hoc work.

---

## 10. Best Practices

### Always Set a Query Result Location

Without it, queries fail. Set it once in Settings or per workgroup.

### Use Parquet + Partitioning for Production Workloads

For tables queried frequently, use Parquet and partition by date (year/month/day). This minimizes cost and improves speed.

### Use Workgroups to Separate Dev/Prod and Control Costs

Create `ecommerce-dev` and `ecommerce-prod`. Use dev for exploration; use prod for production reports. Set scan limits on dev.

### Use Views for Commonly Repeated Queries

If you often run the same complex query, create a view:

```sql
CREATE VIEW completed_orders AS
SELECT * FROM processed_orders WHERE order_status = 'completed';
```

### Use CTAS for Creating Optimized Copies

Use CTAS to convert CSV to Parquet, create summary tables, or persist expensive aggregations.

### Monitor with CloudWatch

Enable query metrics in CloudWatch. Track:

- Data scanned per query
- Query duration
- Failed queries

Use this to find expensive queries and optimize them.

---

## 11. Common Pitfalls

### Forgetting to Set Query Result Location

**Error:** "Query result location is not set"

**Fix:** Settings > Manage > set S3 bucket for query results.

### Querying CSV with SELECT * on Large Datasets

**Problem:** Scans every column of every row. Expensive and slow.

**Fix:** Use Parquet when possible. If stuck with CSV, select only needed columns and use WHERE to filter.

### Not Adding New Partitions After Uploading New Data

**Problem:** New data in S3 (e.g., new day folder) is not visible to Athena.

**Fix:** Run `MSCK REPAIR TABLE table_name` or add partitions manually with `ALTER TABLE ADD PARTITION`.

### Column Name Case Sensitivity

**Problem:** Athena is case-sensitive for column names. `Order_Date` and `order_date` are different.

**Fix:** Use exact column names from the Glue Catalog. Use double quotes for mixed case: `"Order_Date"`.

### SerDe Errors When Table Schema Doesn't Match File Format

**Problem:** Table expects CSV but files are JSON, or column types don't match.

**Fix:** Re-crawl with Glue Crawler or update table definition to match actual file format and schema.

### Querying the Wrong Database

**Problem:** Table not found, or wrong table.

**Fix:** Always select the correct database (`ecommerce_db`) in the Athena console before running queries.

---

## 12. Athena vs Other Query Services

### Athena vs Redshift

| Aspect | Athena | Redshift |
|--------|--------|----------|
| **Use case** | Ad-hoc, occasional queries | Heavy, frequent analytics |
| **Data location** | S3 (query in place) | Loaded into Redshift cluster |
| **Infrastructure** | Serverless | Provisioned cluster |
| **Best for** | Exploratory analysis, ETL output validation | Dashboards, BI tools, complex joins |
| **Cost model** | Pay per TB scanned | Pay for cluster (or Redshift Serverless) |

**When to use Athena:** You have data in S3, query occasionally, want no infrastructure. Our pipeline fits this: Glue writes to S3; Athena queries for ad-hoc analysis.

**When to graduate to Redshift:** You need sub-second dashboards, complex multi-table joins, or heavy concurrent workloads. Load data into Redshift and use it as your analytics warehouse.

### Athena vs RDS/Aurora

| Aspect | Athena | RDS/Aurora |
|--------|--------|------------|
| **Data type** | Data lake (S3 files) | Transactional database |
| **Use case** | Analytics on historical/batch data | OLTP, real-time queries |
| **Schema** | Often schema-on-read (Glue) | Schema-on-write |
| **Best for** | Logs, events, analytics Parquet | Orders, users, inventory |

**When to use Athena:** Your data lives in S3 (e.g., from Glue ETL, Kinesis Firehose). You want SQL without loading into a database.

**When to use RDS/Aurora:** You have transactional data (orders, users) that needs ACID, indexes, and real-time queries. Our pipeline: Lambda/Glue write to S3; Athena queries the data lake. RDS would be for the operational database, not the analytics layer.

### Summary

- **Athena:** S3 data lake, ad-hoc SQL, serverless, pay per scan.
- **Redshift:** Dedicated analytics warehouse for heavy, frequent queries.
- **RDS/Aurora:** Transactional database for operational workloads.

For our e-commerce pipeline, Athena is the right choice for querying processed and analytics data in S3. As usage grows, consider Redshift for production dashboards and BI.
