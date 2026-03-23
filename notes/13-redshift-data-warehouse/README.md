# Amazon Redshift Data Warehouse

This document covers Amazon Redshift in depth. Redshift is a fully managed, petabyte-scale data warehouse that you could add to your e-commerce data pipeline when you outgrow Athena. These notes are conceptual only: you do not need to provision Redshift to understand it. The goal is to know what Redshift is, how it compares to Athena, and when you might graduate from Athena to Redshift.

---

## 1. What is Amazon Redshift?

### Fully Managed, Petabyte-Scale Data Warehouse

Amazon Redshift is a **fully managed** data warehouse. "Fully managed" means AWS handles provisioning, patching, backups, and scaling. You create a cluster, load your data, and run SQL. AWS takes care of the rest.

"Petabyte-scale" means Redshift is designed to handle massive datasets. While Athena can query terabytes in S3, Redshift stores data internally and is optimized for sustained, high-performance analytics on very large datasets.

### Based on PostgreSQL (But Not Fully Compatible)

Redshift uses PostgreSQL 8.0.2 as its query engine foundation. If you know PostgreSQL, much of the SQL will feel familiar. However, Redshift is **not** a drop-in PostgreSQL replacement:

- Many PostgreSQL features are not supported (e.g., some JSON functions, certain data types)
- Redshift adds its own extensions (Spectrum, distribution styles, sort keys)
- Best practice: write Redshift-specific SQL, not generic PostgreSQL

### Columnar Storage

Redshift stores data **by columns**, not by rows. In a row-based database, one row might be stored as: `order_id, customer_id, order_date, total_amount, ...` all together. In Redshift, all `order_id` values are stored together, all `customer_id` values together, and so on.

Why this matters: analytics queries often need only a few columns (e.g., `SELECT category, SUM(line_total) FROM orders GROUP BY category`). With columnar storage, Redshift reads only the `category` and `line_total` columns. It skips the rest. Result: less I/O, faster queries, better compression.

### Massively Parallel Processing (MPP)

Redshift distributes queries across **multiple nodes**. When you run a query, the Leader Node breaks it into pieces and sends each piece to a Compute Node. Each node processes its slice of data in parallel. Results are aggregated and returned. This is MPP: many processors working at once.

### Designed for OLAP, NOT OLTP

- **OLAP (Online Analytical Processing):** Complex queries, aggregations, reporting, dashboards. "How much revenue did we make last month by category?" This is Redshift's strength.
- **OLTP (Online Transaction Processing):** Single-row inserts, updates, deletes. "Insert this order." "Update this customer." This is for RDS, Aurora, DynamoDB.

Redshift is built for analytics. Use it for reporting and analysis, not for transactional workloads.

### Think of It As

"A powerful database purpose-built for running analytics on huge datasets."

---

## 2. Redshift vs Athena (Deep Comparison)

### Architecture Differences

| Aspect | Athena | Redshift |
|--------|--------|----------|
| **Data location** | S3 (query in place) | Redshift cluster (data stored internally) |
| **Infrastructure** | Serverless (no servers) | Provisioned cluster or Serverless |
| **Data loading** | None (query S3 directly) | COPY from S3 into Redshift tables |
| **Storage** | S3 (you pay S3 rates) | Redshift managed storage (or S3 with RA3) |
| **Query engine** | Presto/Trino | PostgreSQL-based, columnar, MPP |

**Athena:** Reads S3 files on demand. No data loading. Pay per query based on bytes scanned.

**Redshift:** You load data into Redshift. Data lives on Redshift nodes (or in S3 with RA3 managed storage). Queries run against that internal data. Pay for cluster uptime (or RPU-hours with Serverless).

### Performance

| Scenario | Athena | Redshift |
|----------|--------|----------|
| Ad-hoc, occasional query | Good | Overkill (cluster may be idle) |
| Same query run 100x/day | Same cost each time | Much faster (data cached, optimized) |
| Complex multi-table joins | Slower (reads from S3 each time) | Faster (data local, optimized distribution) |
| Sub-second dashboards | Difficult | Achievable with proper design |
| Concurrent users (10+) | Can get expensive (each query scans) | Handles well (shared cluster) |

Redshift is faster for complex, frequent queries because:
- Data is already loaded and optimized (distribution, sort keys)
- No S3 round-trip for every query
- Columnar storage and compression reduce I/O
- MPP parallelism scales with cluster size

### Cost Model Comparison

**Athena:** $5 per TB of data scanned. No charge when idle. Example: 100 GB scanned = $0.50; 1 TB = $5.

**Redshift Provisioned:** Pay per node-hour (e.g., dc2.large ~$0.25/hour per node). Cluster runs 24/7 (or you pause it). Example: 2-node dc2.large cluster = ~$360/month if always on.

**Redshift Serverless:** Pay per RPU-hour. Scales to zero when idle. Example: Light workload might be $50–200/month.

**When Athena is cheaper:** Occasional queries, small/medium data, ad-hoc exploration.

**When Redshift can be cheaper:** Same queries run hundreds of times per day, large datasets with heavy joins, many concurrent users.

### When Athena is Better

Occasional or ad-hoc queries; data already in S3; small team, low query volume; want zero infrastructure; cost-sensitive and query volume is low.

### When Redshift is Better

Dashboards that refresh every few minutes; complex joins across large tables; many concurrent analysts or BI tools; need sub-second response; willing to load data and tune.

### Can They Work Together?

Yes. **Redshift Spectrum** lets you query S3 data directly from Redshift. Store hot data in Redshift; query cold data in S3 via Spectrum; join Redshift tables with S3 external tables in one query. Redshift + Spectrum can replace Athena for S3 queries if you already have Redshift.

### Decision Framework

| Factor | Favor Athena | Favor Redshift |
|--------|--------------|----------------|
| Query frequency | Low (few per day) | High (many per day) |
| Data size | Small to medium | Large (100s GB to PB) |
| Concurrency | Low (1–5 users) | High (10+ users) |
| Latency needs | Seconds OK | Sub-second preferred |
| Data loading | Prefer none | Willing to COPY |
| Budget | Minimize fixed cost | OK with cluster cost for performance |

---

## 3. Redshift Architecture

### Leader Node

The **Leader Node** is the single entry point for your cluster. It receives SQL queries, parses and optimizes them, distributes work to Compute Nodes, aggregates results, and returns the final result. The Leader Node does not store data; it only coordinates.

### Compute Nodes

**Compute Nodes** store data and execute queries. Each node holds a portion of the data (based on distribution style) and runs query fragments in parallel. More nodes means more parallelism.

### Node Types

| Type | Storage | Use Case |
|------|---------|----------|
| **RA3** | Managed storage (data in S3, cached on SSD) | Modern default; scale compute and storage independently |
| **DC2** | Local SSD | Dense compute; good for smaller datasets |
| **DS2** | HDD (legacy) | Older; generally avoid for new clusters |

### Slices

Each Compute Node is divided into **slices** (units of parallelism). A dc2.large node has 2 slices. A 4-node cluster has 8 slices. A full table scan can use all slices in parallel.

### Managed Storage (RA3)

With RA3 nodes, data is stored in S3 (managed by Redshift) and frequently accessed data is cached on local SSD. Storage scales automatically.

### Query Flow (Simple Diagram)

```
Client sends SQL
       |
       v
+------------------+
|   Leader Node    |  Parse, plan, distribute
+------------------+
       |
       v
+--------+  +--------+  +--------+  +--------+
| Node 1 |  | Node 2 |  | Node 3 |  | Node 4 |
| Slice1 |  | Slice1 |  | Slice1 |  | Slice1 |
| Slice2 |  | Slice2 |  | Slice2 |  | Slice2 |
+--------+  +--------+  +--------+  +--------+
       |         |         |         |
       +---------+---------+---------+
                    |
                    v
            Leader aggregates -> Result to client
```

---

## 4. Key Concepts

### Columnar Storage

**Row-based:** One row = one block. To get `category` and `line_total` for 1 million rows, you read 1 million rows (all columns).

**Columnar:** All `category` values stored together, all `line_total` values together. You read only those two column chunks. Same data type in a column compresses well (e.g., repeated category values).

### Distribution Styles

| Style | Behavior | When to Use |
|-------|----------|-------------|
| **KEY** | Rows with same key go to same node | Join key (e.g., distribute orders by customer_id) |
| **EVEN** | Round-robin across nodes | Default; no obvious join key |
| **ALL** | Full copy on every node | Small dimension tables (e.g., 50 rows) |
| **AUTO** | Redshift decides | Let Redshift optimize |

Avoid data skew: choose a key with relatively even distribution.

### Sort Keys

A **sort key** is the order in which data is physically stored. Like an index: sort by `order_date`, and date-range queries skip irrelevant blocks.

- **Compound:** Single column or ordered list (e.g., order_date, customer_id)
- **Interleaved:** Multiple columns with equal weight

Best practice: sort by your most common filter column (usually `order_date`).

### Compression Encodings

Redshift auto-compresses columns. Use `ANALYZE COMPRESSION` to get recommendations. Better compression = less I/O = faster queries.

---

## 5. Redshift Serverless vs Provisioned

**Provisioned:** Choose node type and count; pay per hour. Can pause when not in use. Predictable cost. Example: 2-node ra3.xlplus 24/7 = ~$2,500-3,000/month.

**Serverless:** No nodes; pay per RPU-hour. Auto-scales; can scale to zero. Simpler to start. Can be more expensive for sustained heavy workloads.

**When to use Provisioned:** Predictable workload; you can tune; need to minimize cost at scale.

**When to use Serverless:** Variable workload; want minimal setup; getting started.

---

## 6. How Data Gets Into Redshift

### COPY (Primary Method)

```sql
COPY orders
FROM 's3://shubham-ecommerce-analytics/enriched_orders/'
IAM_ROLE 'arn:aws:iam::123456789012:role/RedshiftLoadRole'
FORMAT AS PARQUET;
```

COPY is highly optimized for bulk loading. Use it for all bulk loads.

### INSERT (Avoid for Bulk)

INSERT is row-by-row; slow for large datasets. Use only for small inserts.

### Redshift Spectrum

Query S3 data directly from Redshift without loading. Create external schema and tables pointing to Glue Data Catalog.

### Glue, Data Pipeline, Firehose

Glue ETL can load into Redshift via JDBC or COPY. Data Pipeline orchestrates movement. Firehose can deliver streaming data.

---

## 7. How Our Pipeline Would Use Redshift

### Architecture

Current: S3 (analytics) -> Athena. With Redshift: S3 (analytics) -> COPY -> Redshift -> SQL. Alternative: S3 -> Redshift Spectrum (query without loading).

### Example Table

```sql
CREATE TABLE ecommerce.orders (
  order_id VARCHAR(50),
  customer_id VARCHAR(50),
  order_date DATE,
  total_amount DECIMAL(12,2),
  category VARCHAR(100),
  line_total DECIMAL(12,2),
  -- ... other columns
)
DISTKEY(customer_id)
SORTKEY(order_date);
```

### Example COPY

```sql
COPY ecommerce.orders
FROM 's3://shubham-ecommerce-analytics/enriched_orders/'
IAM_ROLE 'arn:aws:iam::ACCOUNT_ID:role/RedshiftLoadRole'
FORMAT AS PARQUET;
```

### Example Queries (same logic as Athena)

```sql
SELECT category, SUM(line_total) AS total_revenue
FROM ecommerce.orders
WHERE order_status NOT IN ('cancelled', 'returned')
GROUP BY category
ORDER BY total_revenue DESC;
```

### Redshift Spectrum (Query S3 Without Loading)

Create external schema pointing to Glue; query `spectrum_schema.enriched_orders` from Redshift.

---

## 8. Redshift Spectrum

**What it is:** Query S3 data directly from Redshift. No loading. Uses Glue Data Catalog for external tables.

**Combine Redshift and S3:** Join internal Redshift tables with external S3 tables in one query.

**When to use:** Already have Redshift; want to query S3 without loading; occasional or historical data. If you have Redshift, use Spectrum instead of Athena for S3 data.

---

## 9. Performance Tuning (Key Concepts)

- **Distribution key:** Avoid skew; use join columns
- **Sort key:** Sort by most common filter (usually date)
- **COPY not INSERT:** For bulk loads
- **VACUUM:** Reclaim space after deletes/updates
- **ANALYZE:** Update query planner statistics
- **WLM:** Query queues and priorities
- **Concurrency Scaling:** Handle burst query loads

### 9.1 Automatic Compaction (Auto VACUUM)

#### Why VACUUM Exists

Redshift does not physically remove rows when you DELETE or UPDATE. Instead, it marks rows as deleted (tombstones). An UPDATE is internally a DELETE followed by an INSERT of the new row. Over time, two problems accumulate:

1. **Dead rows:** Deleted rows still occupy disk space and get scanned during queries, wasting I/O.
2. **Unsorted rows:** New rows appended by COPY or INSERT land at the end of the table, outside the sort-key order. Queries that rely on the sort key (e.g., date-range filters) cannot skip blocks efficiently.

VACUUM fixes both: it reclaims space from dead rows and re-sorts data into sort-key order.

#### VACUUM Types

| Command | What It Does |
|---------|-------------|
| `VACUUM FULL table_name` | Re-sorts **and** reclaims space (most thorough) |
| `VACUUM DELETE ONLY table_name` | Reclaims space from deleted rows; does not re-sort |
| `VACUUM SORT ONLY table_name` | Re-sorts unsorted rows; does not reclaim space |
| `VACUUM REINDEX table_name` | Rebuilds interleaved sort-key indexes (only for interleaved sort keys) |

Running `VACUUM` without a qualifier defaults to `VACUUM FULL`.

#### What is Automatic VACUUM (Auto Compaction)?

Redshift runs VACUUM **automatically in the background** during periods of low cluster activity. This feature is called Auto Compaction and is **enabled by default** on all clusters. You do not need to schedule or trigger it manually for most workloads.

How it works:

1. Redshift continuously monitors every table's **unsorted percentage** and **deleted-row percentage**.
2. When either metric crosses an internal threshold, the table is queued for background vacuum.
3. Tables are prioritised: those with the most impact on query performance are vacuumed first.
4. The background vacuum runs at **lower priority** than user queries, so it does not block or slow down your workloads.

#### When You Still Need Manual VACUUM

Auto vacuum handles routine maintenance, but there are cases where running VACUUM manually is better:

- **After a very large bulk delete or update** (e.g., purging a year of old orders). The auto vacuum may take a long time to catch up; a manual `VACUUM DELETE ONLY` is faster.
- **When the unsorted percentage is very high** and you need immediate query performance (e.g., before a scheduled dashboard refresh).
- **Before time-sensitive reports** where you want to ensure data is fully sorted and compacted.

```sql
-- Manual vacuum on the orders table
VACUUM FULL ecommerce.orders;

-- Check how much work is left
SELECT * FROM SVV_VACUUM_PROGRESS;
```

#### Monitoring VACUUM

| View / Table | What It Shows |
|-------------|--------------|
| `SVV_TABLE_INFO` | Unsorted %, row count, deleted-row count per table |
| `STL_VACUUM` | History of vacuum operations (start time, duration, rows reclaimed) |
| `SVV_VACUUM_PROGRESS` | Status of any currently running vacuum |

```sql
-- Check which tables need vacuuming
SELECT "table", unsorted, empty, tbl_rows
FROM SVV_TABLE_INFO
WHERE schema = 'ecommerce'
ORDER BY unsorted DESC;
```

#### E-Commerce Pipeline Example

Your enriched orders table receives a daily COPY append from S3. Each load adds unsorted rows at the end. With auto compaction enabled (the default), Redshift detects the growing unsorted percentage overnight and re-sorts the table in the background. By morning, your dashboard queries on `WHERE order_date BETWEEN ...` hit properly sorted blocks and skip irrelevant data efficiently, with zero manual effort.

### 9.2 Optimized Writes

#### The Problem Without Optimized Writes

When you COPY data into a table with a sort key, the new rows are appended **unsorted** to the end of the table. Redshift then needs VACUUM SORT to merge those rows into the correct sort-key order. Until that happens, queries cannot fully benefit from the sort key.

```
Before VACUUM:
  [sorted region: blocks 1-100] [unsorted region: blocks 101-110]
     ^^ sort key works here          ^^ must be scanned fully
```

#### What Optimized Writes Does

Optimized Writes is a Redshift feature (available on **RA3 node types** and **Redshift Serverless**) that automatically organises data **during the write operation itself**. Instead of appending unsorted rows, Redshift sorts and places the data into the correct sort-key position as it writes.

Applies to these write operations:

- `COPY`
- `INSERT INTO ... SELECT`
- `CREATE TABLE AS (CTAS)`

After the write completes, the data is already in sort-key order. There is little or no unsorted region, so VACUUM SORT has minimal work (or none).

#### How to Enable

For **new RA3 and Serverless clusters**, optimized writes are enabled by default when a table uses `SORTKEY AUTO`.

To check whether a table uses optimized writes:

```sql
SELECT "table", sortkey1, sortkey_type
FROM SVV_TABLE_INFO
WHERE schema = 'ecommerce';
```

`sortkey_type` values:
- `AUTO` -- Redshift manages sort key and optimized writes
- `COMPOUND` -- User-defined compound sort key
- `NONE` -- No sort key

To enable on an existing table:

```sql
ALTER TABLE ecommerce.orders ALTER SORTKEY AUTO;
```

To create a new table with optimized writes:

```sql
CREATE TABLE ecommerce.orders (
  order_id VARCHAR(50),
  customer_id VARCHAR(50),
  order_date DATE,
  total_amount DECIMAL(12,2),
  category VARCHAR(100),
  line_total DECIMAL(12,2)
)
SORTKEY AUTO;
```

#### Benefits

- **Faster queries immediately after load:** No waiting for VACUUM SORT to run before sort-key optimizations take effect.
- **Less background vacuum work:** Auto VACUUM has fewer unsorted rows to process, freeing cluster resources.
- **Lower maintenance overhead:** Less manual intervention and fewer surprises from unsorted data.

#### How Optimized Writes and Auto Compaction Work Together

These two features are complementary:

| Feature | Handles | When |
|---------|---------|------|
| **Optimized Writes** | Sorts data at write time | During COPY / INSERT / CTAS |
| **Auto Compaction** | Reclaims dead rows, fixes residual unsorted data | Background, during low activity |

Optimized writes reduce the sorting work that auto vacuum would otherwise need to do. Auto vacuum still handles delete-reclamation and any residual unsorted rows. Together, they keep your tables healthy with minimal manual effort.

#### E-Commerce Pipeline Example

Your pipeline runs a daily COPY of enriched Parquet files from S3 into Redshift:

```sql
COPY ecommerce.orders
FROM 's3://shubham-ecommerce-analytics/enriched_orders/'
IAM_ROLE 'arn:aws:iam::ACCOUNT_ID:role/RedshiftLoadRole'
FORMAT AS PARQUET;
```

With `SORTKEY AUTO` (and optimized writes enabled), the data lands already sorted by the key Redshift selected (likely `order_date`). Your dashboard query `WHERE order_date BETWEEN '2026-03-01' AND '2026-03-10'` immediately skips irrelevant blocks, without waiting for a vacuum pass. Auto compaction handles any residual cleanup overnight.

---

## 10. Redshift Pricing Deep Dive

**Provisioned:** On-demand (per node-hour) or reserved (1-3 year discount). **Serverless:** RPU-hours. **Spectrum:** $5 per TB scanned (same as Athena).

**Cost comparison (approximate):** Small workload (10 GB, 10 queries/day): Athena ~$1.50/mo, Serverless ~$30-50/mo, Provisioned ~$360/mo. Large (1 TB, 1000 queries/day): Athena ~$150-500/mo, Serverless ~$300-600/mo, Provisioned ~$500-1000/mo.

**Control costs:** Start with Serverless; use Concurrency Scaling; pause provisioned when idle; optimize queries. **Free trial:** $300 credit for 2 months (Serverless).

---

## 11. Redshift vs Other Data Warehouses

| Aspect | Redshift | Snowflake | BigQuery | Databricks |
|--------|----------|-----------|----------|------------|
| Cost model | Node/RPU-hour | Credit-based | Per query | DBU-based |
| Ease of use | Good | Excellent | Excellent | Good |
| Ecosystem | AWS-native | Multi-cloud | GCP | Multi-cloud, Spark |

Redshift: AWS-centric, good price/performance. Snowflake: flexibility, ease. BigQuery: serverless on GCP. Databricks: ML + analytics, Spark.

---

## 12. When to Graduate from Athena to Redshift

**Signs you need Redshift:** Athena costs growing fast; need sub-second response; many concurrent users; frequent joins of large tables; need materialized views.

**Signs Athena is still fine:** Occasional queries; small/medium data; simple aggregations; cost is low.

Stay with Athena while it meets your needs. Move to Redshift when you hit performance, concurrency, or cost limits.

---

## 13. Key Terminology

| Term | Definition |
|------|------------|
| OLAP | Online Analytical Processing; analytics, reporting |
| OLTP | Online Transaction Processing; transactions |
| MPP | Massively Parallel Processing |
| Columnar Storage | Store by column, not row |
| Distribution Key | Column for KEY distribution |
| Sort Key | Physical sort order |
| Leader Node | Coordinates; no data storage |
| Compute Node | Stores data, executes queries |
| Slice | Unit of parallelism per node |
| Spectrum | Query S3 from Redshift |
| WLM | Workload Management |
| VACUUM | Reclaim space after deletes |
| Auto VACUUM | Background compaction; reclaims space and re-sorts automatically |
| Optimized Writes | Sorts data at write time to reduce VACUUM need |
| COPY | Bulk load from S3 |
| RPU | Redshift Processing Unit |

---

## Summary

Redshift is a fully managed, petabyte-scale data warehouse for OLAP. It uses columnar storage and MPP. Compared to Athena, Redshift stores data internally and excels at frequent, complex queries. Athena is better for occasional, ad-hoc queries on S3. For our e-commerce pipeline, Athena is right today. When you need faster dashboards, more users, or lower per-query cost at scale, Redshift (with COPY or Spectrum) is the next step. These notes are conceptual; no provisioning required.
