# AWS Glue ETL

This document covers AWS Glue in depth. Glue is the ETL (Extract, Transform, Load) layer in our e-commerce data pipeline: it catalogs our processed data in S3, transforms it into analytics-ready aggregations, and loads the results into our analytics bucket. Understanding Glue's Data Catalog, Crawlers, and ETL Jobs is essential for building a scalable, serverless data pipeline.

---

## 1. What is AWS Glue?

### Fully Managed ETL Service

AWS Glue is a **fully managed** ETL service. "Fully managed" means AWS handles the infrastructure: you do not provision servers, configure clusters, or manage scaling. You define what data to catalog and how to transform it; Glue runs the work for you.

### Serverless: No Infrastructure to Manage

Unlike traditional ETL tools (Informatica, Talend, or self-managed Spark on EC2), Glue is **serverless**:

- No clusters to start or stop
- No capacity planning
- Pay only for the time your crawlers and jobs run
- Automatic scaling based on data volume

You write scripts (Python or Scala); Glue provisions the compute, runs them, and tears down when done.

### Three Main Components

| Component | Purpose |
|-----------|---------|
| **Data Catalog** | Central metadata repository: databases, tables, schemas, and S3 locations |
| **Crawlers** | Automatically discover schema by scanning your data in S3 (or other stores) |
| **ETL Jobs** | Run transformation code (Spark or Python Shell) to process and load data |

Think of it this way: the Crawler fills the Catalog with metadata; the ETL Job reads from the Catalog, transforms data, and writes output.

### How Glue Fits in Our Pipeline

Our e-commerce pipeline flow:

```
Raw S3 (shubham-ecommerce-raw)
    |
    v  Lambda processes raw CSV/JSON
Processed S3 (shubham-ecommerce-processed)
    |
    v  Glue Crawler catalogs schema
Glue Data Catalog (ecommerce_db.processed_orders)
    |
    v  Glue ETL Job transforms and aggregates
Analytics S3 (shubham-ecommerce-analytics)
```

Glue sits **between** the processed bucket and the analytics bucket. Lambda has already cleaned the data; Glue catalogs it and performs heavier transformations (aggregations, joins, partitioning) that would be inefficient in Lambda.

### Glue vs Traditional ETL Tools

| Aspect | Traditional ETL (Informatica, Talend) | AWS Glue |
|--------|--------------------------------------|----------|
| **Infrastructure** | You run servers or VMs | Serverless; AWS manages compute |
| **Scaling** | Manual or fixed cluster size | Automatic; scales with data |
| **Data sources** | Connectors for many systems | Native S3, JDBC; crawlers for schema discovery |
| **Pricing** | License + infrastructure | Pay per DPU-hour (crawler + job runtime) |
| **Learning curve** | Proprietary GUIs and DSLs | Standard Spark (PySpark) or Python |
| **Integration** | Often requires custom setup | Native with Athena, Redshift, EMR, S3 |

Glue is ideal when your data lives in S3 and you want a serverless, AWS-native ETL solution.

---

## 2. Key Concepts

### ETL Explained Simply

ETL stands for **Extract, Transform, Load**:

1. **Extract:** Read data from a source (our processed S3 bucket).
2. **Transform:** Clean, filter, aggregate, join, or reshape the data (e.g., revenue by category, daily order counts).
3. **Load:** Write the result to a destination (our analytics S3 bucket).

In our pipeline, Lambda does light ETL (validation, cleaning); Glue does heavy ETL (aggregations, partitioning, format conversion).

### Data Catalog: Central Metadata Repository

The **Glue Data Catalog** is like a "table of contents" for your data lake. It stores:

- Database names (logical groupings)
- Table names and schemas (column names and types)
- S3 locations where the actual data lives

The Catalog does **not** store the data itself. It stores metadata so tools like Athena, Glue ETL, and Redshift Spectrum know where to find data and what shape it has.

### Databases in Glue: Logical Groupings

A **database** in Glue is a **namespace** for tables. It is NOT an actual database (no storage, no SQL engine). It is just a way to group related tables.

Example: We create `ecommerce_db` and put our `processed_orders` table inside it. The full table name becomes `ecommerce_db.processed_orders`.

### Tables in Glue: Schema Definitions Pointing to S3

A **table** in Glue is a **schema definition** plus a **location**. It describes:

- Column names and data types
- The S3 path (or JDBC connection) where the data lives

The table does not hold data. It tells Glue and Athena: "When you query this table, read from this S3 path and expect these columns."

### Crawlers: Automatic Schema Discovery

A **Crawler** scans your data (e.g., S3 objects) and infers the schema. It creates or updates tables in the Catalog based on what it finds. You do not manually define columns; the Crawler discovers them.

### ETL Jobs: The Actual Transformation Code

An **ETL Job** is a script (PySpark or Python Shell) that Glue runs. It reads from the Catalog (or directly from S3), applies transformations, and writes output. This is where your business logic lives.

### Connections: How Glue Connects to Data Stores

**Connections** store connection information for data stores that require network access (e.g., JDBC databases, VPC resources). For S3, you typically do not need a connection; Glue accesses S3 via IAM. Connections are used when Glue needs to reach a database inside a VPC.

### Triggers: Scheduling ETL Jobs

**Triggers** start Crawlers or Jobs on a schedule or when an event occurs. Examples:

- Run the Crawler every day at 2 AM
- Run the ETL Job after the Crawler finishes
- Run the Job when a file lands in S3 (event-driven)

---

## 3. Glue Data Catalog Deep Dive

### What the Catalog Stores

| Item | Description |
|------|--------------|
| **Database names** | Logical namespaces (e.g., `ecommerce_db`) |
| **Table names** | Logical names (e.g., `processed_orders`) |
| **Column names and types** | Schema: `order_id` (string), `total_amount` (double), etc. |
| **S3 locations** | Paths like `s3://shubham-ecommerce-processed/orders/` |
| **Partition keys** | Optional: `year`, `month`, `day` for partition pruning |
| **Table properties** | Custom metadata (format, compression, etc.) |

### Phone Book Analogy

Think of the Catalog as a phone book for your data lake:

- You have millions of files in S3.
- Without a catalog, you would not know what columns exist or where to find specific data.
- The Catalog says: "Table `processed_orders` has columns X, Y, Z and lives at `s3://bucket/path/`."
- Athena and Glue use this to query and process data correctly.

### Shared with Athena, Redshift Spectrum, EMR

The Glue Data Catalog is the **default** metadata store for:

- **Athena:** Query S3 data with SQL
- **Redshift Spectrum:** Query S3 from Redshift
- **EMR:** Spark jobs can read from Glue tables

Define the schema once in Glue; query from any of these tools. No need to recreate table definitions.

### Databases: Logical Namespaces Only

Creating a Glue database does not create storage. It creates a container for tables:

```
ecommerce_db
  -- processed_orders (table)
  -- daily_sales (table)
  -- revenue_by_category (table)
```

### Tables: Metadata + Location

A Glue table has:

- **Name:** e.g., `processed_orders`
- **Columns:** `order_id` (string), `customer_id` (string), `total_amount` (double), ...
- **Location:** `s3://shubham-ecommerce-processed/orders/`
- **Input format:** CSV, JSON, Parquet, etc.
- **SerDe:** How to serialize/deserialize the data

When you run a Glue Job that reads `ecommerce_db.processed_orders`, Glue uses this metadata to read the correct columns from the correct S3 path.

### Partitions: Speed and Cost Savings

If your S3 data is organized by date (e.g., `year=2024/month=01/day=15/`), you can register these as **partitions**. Benefits:

- **Partition pruning:** A query for "January 2024" only reads files under `year=2024/month=01/`, not the entire dataset.
- **Lower cost:** Athena and Glue charge per byte scanned; fewer bytes = lower cost.
- **Faster queries:** Less data to read and process.

Crawlers can discover partitions automatically if your S3 structure follows a pattern like `key=value/key2=value2/`.

---

## 4. Glue Crawlers

### What Crawlers Do

A Crawler **scans** your data store (S3, JDBC, etc.) and **infers** the schema. It then creates or updates tables in the Glue Data Catalog. You do not write schema definitions by hand; the Crawler discovers them.

### How They Work (Step by Step)

1. **You configure** the Crawler: data store (S3 path), IAM role, output database.
2. **You run** the Crawler (manually or on a schedule).
3. **The Crawler** lists objects in the data store, samples them, and infers column names and types.
4. **The Crawler** creates or updates a table in the specified database.
5. **You** can now use that table in Glue Jobs or Athena.

### Crawler Configuration

| Setting | Description |
|---------|-------------|
| **Data store** | S3 path (e.g., `s3://shubham-ecommerce-processed/`), or JDBC connection |
| **IAM role** | Role with permissions to read from S3 and write to the Catalog |
| **Output database** | Glue database where the table will be created |
| **Include path** | Optional prefix to limit what gets crawled (e.g., `orders/`) |
| **Schedule** | Optional: run daily, weekly, or on demand |
| **Schema updates** | Add new columns, update types, or ignore changes |

### What Happens When Schema Changes

If you add a new column to your CSV or change a data type:

- **Add new columns:** Crawler can add them to the table (configurable).
- **Type changes:** Crawler may update the schema; some type changes can cause issues in downstream jobs.
- **Best practice:** Version your data and test Crawler runs before production.

### Crawler Classifiers

Classifiers tell the Crawler how to interpret file formats:

| Built-in Classifier | Format |
|--------------------|--------|
| CSV | Comma-separated values |
| JSON | JSON objects or arrays |
| Parquet | Columnar Parquet |
| XML | XML |
| Grok | Custom patterns |

For our processed CSV data, the CSV classifier is used automatically. The Crawler detects the format and parses headers and types.

### When to Use Crawlers vs Manual Table Definition

| Use Crawlers when | Define tables manually when |
|-------------------|----------------------------|
| Schema changes frequently | Schema is fixed and well-known |
| You have many similar files | You need precise control over types |
| You want automatic partition discovery | You have a custom or complex layout |
| Quick setup is a priority | Crawler produces wrong schema |

For our pipeline, the Crawler is ideal: our processed CSV schema is consistent, and we want automatic discovery.

---

## 5. Glue ETL Jobs

### Job Types

| Type | Runtime | Use Case |
|------|---------|----------|
| **Spark (PySpark)** | Apache Spark | Large datasets, complex transforms, joins, aggregations |
| **Spark (Scala)** | Apache Spark | Same as PySpark; for Scala users |
| **Python Shell** | Python 3 | Simple scripts, small data, API calls, lightweight transforms |
| **Ray** | Ray | Distributed Python (ML, parallel workloads) |

We use **Python Shell** for simple tasks (cheaper, faster startup) and **Spark** for heavier ETL (aggregations over our full order dataset).

### GlueContext and DynamicFrame vs DataFrame

- **GlueContext:** Glue's entry point. Wraps SparkContext and provides methods to read from the Catalog and create DynamicFrames.
- **DynamicFrame:** Glue's data structure. Similar to a Spark DataFrame but better at handling messy data (inconsistent schemas, missing columns). Can convert to/from DataFrame.
- **DataFrame:** Standard Spark DataFrame. Use when you need Spark SQL or specific Spark APIs.

```python
# Glue provides GlueContext
from awsglue.context import GlueContext
glueContext = GlueContext(SparkContext.getOrCreate())

# Read from Catalog -> DynamicFrame
dyf = glueContext.create_dynamic_frame.from_catalog(
    database="ecommerce_db",
    table_name="processed_orders"
)

# Convert to DataFrame for Spark SQL
df = dyf.toDF()
```

### DynamicFrame: Better for Messy Data

DynamicFrame has a **schema-on-read** approach: it can handle records with different columns. Missing columns become `null`. This is useful when:

- Different files have slightly different columns
- Schema evolves over time
- You want to avoid schema mismatch errors

For clean, consistent data like our processed CSV, DataFrame works fine too. DynamicFrame is more flexible.

### Bookmarks: Track Processed Data

**Bookmarks** let Glue track which data has already been processed. On the next run, Glue skips already-processed files and only processes new ones. This avoids reprocessing the entire dataset every time.

- Enable in the Job configuration.
- Glue stores bookmark state in the Catalog.
- Reset bookmarks if you need to reprocess from scratch.

### Job Parameters and Environment Variables

- **Job parameters:** Key-value pairs passed to the job (e.g., `--output_bucket` = `shubham-ecommerce-analytics`). Access via `getResolvedOptions()`.
- **Environment variables:** Set in the Job configuration; access via `os.environ` in Python.

### Timeout, Retries, Worker Configuration

| Setting | Description |
|---------|-------------|
| **Timeout** | Max job duration (default 48 hours; can reduce for cost control) |
| **Retries** | Number of retries on failure (default 0) |
| **Worker type** | G.1X, G.2X, Z.2X (memory and CPU per worker) |
| **Number of workers** | Spark jobs: 2–100; more workers = more parallelism |

### DPU (Data Processing Unit) Explained

A **DPU** is Glue's unit of compute. One DPU provides:

- 4 vCPUs
- 16 GB memory

**Pricing:** You pay per DPU-hour. A job using 10 workers at 1 DPU each for 10 minutes uses 10 DPU-hours * (10/60) = ~1.67 DPU-hours.

- **Python Shell:** 1 DPU (fixed).
- **Spark:** 2 DPU minimum; scale up with workers.

Right-sizing DPUs matters: too few = slow jobs; too many = wasted cost.

---

## 6. Writing a Glue ETL Job (PySpark)

### Boilerplate Code

Every Glue Spark job starts with similar setup:

```python
import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job

# Get job parameters (e.g., --JOB_NAME, --output_bucket)
args = getResolvedOptions(sys.argv, ["JOB_NAME", "output_bucket"])

sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args["JOB_NAME"], args)

# ... your transformation logic ...

job.commit()
```

### Reading from the Glue Data Catalog

```python
# Read from Catalog table
processed_orders = glueContext.create_dynamic_frame.from_catalog(
    database="ecommerce_db",
    table_name="processed_orders",
    transformation_ctx="processed_orders"
)

# Or read directly from S3 (if you know the path)
# processed_orders = glueContext.create_dynamic_frame.from_options(
#     connection_type="s3",
#     connection_options={"paths": ["s3://shubham-ecommerce-processed/orders/"]},
#     format="csv",
#     format_options={"withHeader": True}
# )
```

### Common Transformations

| Operation | DynamicFrame | DataFrame (Spark) |
|-----------|--------------|------------------|
| Filter | `Filter.apply(frame, f)` | `df.filter(...)` |
| Select columns | `SelectFields.apply(frame, paths)` | `df.select(...)` |
| Rename | `RenameField.apply(frame, old, new)` | `df.withColumnRenamed(...)` |
| Map | `Map.apply(frame, f)` | `df.withColumn(...)` or `df.rdd.map()` |
| Join | `Join.apply(frame1, frame2, keys)` | `df1.join(df2, ...)` |
| Aggregate | Convert to DataFrame, use `groupBy` | `df.groupBy(...).agg(...)` |

### Writing Output in Parquet Format

**Why Parquet?**

- **Columnar:** Only read columns you need; faster queries.
- **Compressed:** Smaller files; lower storage and scan costs.
- **Schema embedded:** Self-describing; works well with Athena and Glue.
- **Partition-friendly:** Easy to partition by date or category.

```python
# Write as Parquet
glueContext.write_dynamic_frame.from_options(
    frame=aggregated_frame,
    connection_type="s3",
    connection_options={
        "path": "s3://shubham-ecommerce-analytics/revenue_by_category/"
    },
    format="parquet"
)
```

### Partitioning Output Data

Partitioning by date improves query performance:

```python
# Partition by year and month
glueContext.write_dynamic_frame.from_options(
    frame=aggregated_frame,
    connection_type="s3",
    connection_options={
        "path": "s3://shubham-ecommerce-analytics/daily_sales/",
        "partitionKeys": ["year", "month"]
    },
    format="parquet"
)
```

Output structure: `s3://.../daily_sales/year=2024/month=01/part-xxx.parquet`

### Complete Annotated Example for Our Pipeline

This job reads processed orders, aggregates revenue by category, daily order counts, and top products, then writes to the analytics bucket.

```python
"""
Glue ETL Job: ecommerce-analytics-job
Reads from ecommerce_db.processed_orders, aggregates, writes to analytics bucket.
"""

import sys
from awsglue.transforms import *
from awsglue.utils import getResolvedOptions
from pyspark.context import SparkContext
from awsglue.context import GlueContext
from awsglue.job import Job
from pyspark.sql import functions as F

# Resolve job parameters
args = getResolvedOptions(
    sys.argv,
    ["JOB_NAME", "output_bucket"]
)
output_bucket = args.get("output_bucket", "shubham-ecommerce-analytics")

# Initialize Glue context
sc = SparkContext()
glueContext = GlueContext(sc)
spark = glueContext.spark_session
job = Job(glueContext)
job.init(args["JOB_NAME"], args)

# --- 1. Read from Data Catalog ---
processed_orders = glueContext.create_dynamic_frame.from_catalog(
    database="ecommerce_db",
    table_name="processed_orders",
    transformation_ctx="processed_orders"
)

# Convert to DataFrame for Spark SQL aggregations
orders_df = processed_orders.toDF()

# --- 2. Revenue by category ---
revenue_by_category = orders_df.groupBy("category").agg(
    F.sum("line_total").alias("total_revenue"),
    F.count("order_id").alias("order_count"),
    F.sum("quantity").alias("total_quantity")
).orderBy(F.desc("total_revenue"))

# --- 3. Daily order counts ---
# Parse order_date if it's string; adjust format as needed
daily_orders = orders_df.withColumn(
    "order_date_parsed",
    F.to_date(F.col("order_date"), "yyyy-MM-dd")
).groupBy("order_date_parsed").agg(
    F.countDistinct("order_id").alias("order_count"),
    F.sum("total_amount").alias("daily_revenue")
).withColumnRenamed("order_date_parsed", "order_date")

# --- 4. Top products by revenue ---
top_products = orders_df.groupBy("product_id", "product_name", "category").agg(
    F.sum("line_total").alias("total_revenue"),
    F.sum("quantity").alias("total_quantity_sold")
).orderBy(F.desc("total_revenue")).limit(100)

# --- 5. Write to analytics bucket (Parquet) ---
def write_df_as_parquet(df, path):
    """Write DataFrame to S3 as Parquet."""
    df.write.mode("overwrite").parquet(f"s3://{output_bucket}/{path}/")

write_df_as_parquet(revenue_by_category, "revenue_by_category")
write_df_as_parquet(daily_orders, "daily_orders")
write_df_as_parquet(top_products, "top_products")

# --- 6. Commit job ---
job.commit()
```

**Column reference (from our processed data):**  
`order_id`, `customer_id`, `customer_name`, `customer_email`, `customer_city`, `customer_state`, `customer_country`, `order_date`, `order_status`, `payment_method`, `subtotal`, `tax_rate`, `tax_amount`, `shipping_cost`, `total_amount`, `product_id`, `product_name`, `category`, `quantity`, `unit_price`, `discount_percent`, `line_total`

---

## 7. Glue Job Bookmarks

### What Bookmarks Are

A **bookmark** is a checkpoint that tracks which data has already been processed. Glue stores the last processed file path and timestamp. On the next run, it only processes files that are new or modified since that checkpoint.

### Why They Matter

Without bookmarks, every job run would reprocess the entire dataset. With 100 GB of data, that means:

- Wasted compute (DPU cost)
- Wasted time
- Risk of duplicate output

With bookmarks, only new files (e.g., today's orders) are processed. Incremental ETL.

### How to Enable and Reset Bookmarks

**Enable:**
- Job configuration → Job details → Job bookmark → Enable

**Reset:**
- When editing the job: Advanced properties → Reset job bookmark
- Or via CLI: `aws glue reset-job-bookmark --job-name ecommerce-analytics-job`

Reset when you need to reprocess from scratch (e.g., after fixing a bug).

### How They Work with S3

Glue tracks:
- S3 object paths
- Last modified timestamps

On each run, it compares the source data with the bookmark state and skips objects that were already processed. Works with Catalog tables that point to S3.

---

## 8. Console Walkthrough: Setting Up Glue for Our Pipeline

### Step 1: Create a Glue Database

1. Go to **AWS Glue** console → **Databases** (under Data catalog).
2. Click **Add database**.
3. **Database name:** `ecommerce_db`
4. **Description:** `E-commerce pipeline tables`
5. Click **Create database**.

### Step 2: Create a Crawler

1. Go to **Crawlers** (under ETL) → **Create crawler**.
2. **Crawler name:** `ecommerce-processed-crawler`
3. **Crawler type:** Data source (not data target).
4. **Data source:** Add a data source → **S3**.
   - **Include path:** `s3://shubham-ecommerce-processed/`
   - (Optional) Add a second path with a prefix like `orders/` if you want to limit scope.
5. **Add another data source:** No (unless you have multiple paths).
6. **IAM role:** Choose `ecommerce-glue-role` (or create one with S3 read and Glue Catalog write permissions).
7. **Output:** Database = `ecommerce_db`.
8. **Configure the crawler's output:** Table name prefix can be left blank (Crawler will infer from path, e.g., `processed` or `orders`).
9. **Review and create** → **Create crawler**.

### Step 2b: Run the Crawler

1. Select `ecommerce-processed-crawler` → **Run crawler**.
2. Wait for status to change to **Completed** (check **Crawlers** → **Runs**).
3. Go to **Databases** → **ecommerce_db** → **Tables**.
4. Verify a table was created (name may vary, e.g., `orders` or `processed`).
5. Open the table and confirm the schema matches our columns: `order_id`, `customer_id`, `customer_name`, etc.

If the Crawler created multiple tables (e.g., one per subfolder), adjust the include path to point to the folder containing your CSV files.

### Step 3: Create an ETL Job

1. Go to **ETL jobs** → **Create job**.
2. **Job name:** `ecommerce-analytics-job`
3. **IAM role:** `ecommerce-glue-role`
4. **Job type:** Spark script (or Python shell for a simpler version).
5. **Glue version:** 4.0 (or latest).
6. **Language:** Python 3
7. **Worker type:** G.1X
8. **Number of workers:** 2 (adjust based on data size)
9. **Job parameters (optional):**
   - Key: `--output_bucket`, Value: `shubham-ecommerce-analytics`
10. **Script:** Either paste the script in the editor or upload to S3 and provide the path.
11. **Advanced properties:**
    - **Job bookmark:** Enable (for incremental processing)
    - **Timeout:** 60 minutes (or as needed)
12. Click **Create job**.

### Step 3b: Run the Job

1. Select `ecommerce-analytics-job` → **Run**.
2. Monitor in **Runs** tab; wait for **Succeeded**.
3. Check **CloudWatch Logs** for any errors.
4. Verify output in S3: `s3://shubham-ecommerce-analytics/revenue_by_category/`, `daily_orders/`, `top_products/`.

---

## 9. Glue Pricing

### Crawler Pricing

- Charged per **DPU-hour** (billed per second, 10-minute minimum per run).
- A typical crawler run uses 1–2 DPUs for a few minutes.
- Example: 1 DPU for 10 minutes = 1 * (10/60) = 0.167 DPU-hours.

### ETL Job Pricing

- Charged per **DPU-hour**.
- Python Shell: 1 DPU (fixed).
- Spark: Minimum 2 DPUs; scales with number of workers.
- Billed per second, 1-minute minimum.

### Data Catalog Pricing

- **First 1 million objects:** Free per month.
- **Beyond 1 million:** $1.00 per 100,000 objects per month.
- Objects = tables, partitions, databases. For our pipeline (a few tables, limited partitions), we stay well within free tier.

### How to Minimize Costs

| Strategy | Effect |
|----------|--------|
| **Right-size DPUs** | Use fewer workers for small datasets; avoid over-provisioning |
| **Use bookmarks** | Process only new data; fewer DPU-hours per run |
| **Python Shell for simple jobs** | 1 DPU vs 2+ for Spark; cheaper for lightweight transforms |
| **Schedule during off-peak** | No direct cost saving, but avoids contention |
| **Partition data** | Reduces bytes scanned; faster jobs and lower Athena cost |
| **Use Parquet** | Smaller files; less to read and write |

---

## 10. Glue vs Other AWS Services

### Glue vs Lambda

| Aspect | Lambda | Glue |
|--------|--------|------|
| **Use case** | Simple, event-driven transforms; small to medium data | Heavy ETL; large datasets; complex aggregations |
| **Timeout** | 15 minutes max | Hours (configurable) |
| **Memory** | Up to 10 GB | Scales with workers (DPUs) |
| **Cost model** | Per invocation + GB-second | Per DPU-hour |
| **Best for** | Per-file processing, API backends | Batch ETL, full-table scans, joins |

**Our pipeline:** Lambda processes individual files when they land; Glue runs batch aggregations over the full processed dataset.

### Glue vs EMR

| Aspect | Glue | EMR |
|--------|------|-----|
| **Management** | Serverless; no cluster to manage | You manage (or use EMR Serverless) |
| **Control** | Limited to Glue runtime and versions | Full control over Spark, Hadoop, versions |
| **Cost** | Pay per job run | Pay for cluster uptime (or per job with EMR Serverless) |
| **Best for** | Standard ETL; quick setup | Custom workloads, ML, complex Spark tuning |

Use Glue when you want minimal ops; use EMR when you need full control or custom frameworks.

### Glue vs Step Functions

| Aspect | Glue | Step Functions |
|--------|------|----------------|
| **Role** | Does the ETL (transform data) | Orchestrates workflows (calls Glue, Lambda, etc.) |
| **Use case** | Transform and load data | Coordinate multiple steps, retries, branching |
| **Example** | Run aggregations, write to S3 | Run Crawler → then Glue Job → then send SNS notification |

Step Functions can trigger Glue Jobs and chain them with other services. Glue does the data work; Step Functions does the workflow.

### When to Use What

| Need | Use |
|------|-----|
| Process one file when it lands | Lambda |
| Batch ETL over full dataset | Glue |
| Query S3 with SQL | Athena (uses Glue Catalog) |
| Full Spark cluster control | EMR |
| Orchestrate multi-step pipeline | Step Functions |

---

## 11. Best Practices

| Practice | Reason |
|----------|--------|
| **Use Parquet for output** | Columnar, compressed; faster queries and lower storage cost |
| **Partition by date** | Partition pruning; fewer bytes scanned; lower cost |
| **Enable bookmarks** | Avoid reprocessing; incremental ETL |
| **Monitor with CloudWatch** | Track job duration, failures, DPU usage |
| **Use Python Shell for simple tasks** | Cheaper than Spark; faster startup |
| **Keep scripts in S3** | Version control; reuse across jobs |
| **Right-size workers** | Balance speed vs cost |
| **Use Catalog for source tables** | Single source of truth; reusable by Athena and others |
| **Test with small data first** | Validate logic before full run |
| **Document table schemas** | Add descriptions in Catalog for team clarity |

---

## 12. Common Pitfalls

| Pitfall | Description | Mitigation |
|---------|-------------|------------|
| **Crawler creating too many tables** | Broad S3 path or multiple formats produce many tables | Narrow include path; use consistent folder structure |
| **Wrong IAM role permissions** | Job fails with AccessDenied | Ensure role has S3 read/write, Glue Catalog read, CloudWatch Logs |
| **DPU over-provisioning** | Paying for unused capacity | Start with 2 workers; scale up only if jobs are slow |
| **Not using bookmarks** | Reprocessing entire dataset every run | Enable bookmarks for incremental sources |
| **Schema evolution issues** | New columns or type changes break jobs | Version schemas; test Crawler updates; use DynamicFrame for flexibility |
| **Wrong output path** | Writing to wrong bucket or overwriting critical data | Use job parameters; double-check paths in script |
| **Timeout too short** | Large job fails before completion | Set timeout based on data size; monitor first runs |
| **Missing partitions in Catalog** | Full table scans; high cost | Run Crawler with partition discovery; or add partitions manually |

---

## Summary

AWS Glue is the ETL layer of our e-commerce pipeline. It:

1. **Catalogs** processed data in S3 via Crawlers.
2. **Transforms** that data with ETL Jobs (aggregations, partitioning).
3. **Loads** results into the analytics bucket in Parquet format.

The Data Catalog is shared with Athena and other services, so we define schema once and query from anywhere. Using bookmarks, Parquet, and partitioning keeps costs down and performance up. The next notes cover Athena (querying the analytics data) and the rest of the pipeline.
