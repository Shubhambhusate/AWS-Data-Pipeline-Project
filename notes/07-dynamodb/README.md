# Amazon DynamoDB

This document covers Amazon DynamoDB in depth. DynamoDB is the storage layer for pre-computed analytics in our e-commerce data pipeline. We use it to store revenue by category, top products, and daily summaries so they can be served quickly via API Gateway and Lambda. Athena and Glue produce analytics; DynamoDB stores them for fast, low-latency API access.

---

## 1. What is DynamoDB?

### Fully Managed NoSQL Database

Amazon DynamoDB is a **fully managed** NoSQL database. "Fully managed" means AWS handles servers, patching, backups, and scaling. You create tables, define keys, and read/write data. No servers to provision or maintain.

### Key-Value and Document Store

DynamoDB supports two data models:

- **Key-value:** Each item is identified by a primary key. You fetch items by key.
- **Document:** Items can have nested structures (maps, lists). JSON-like flexibility.

In practice, DynamoDB items are JSON-like documents with a required primary key. You can store simple key-value pairs or complex nested objects.

### Single-Digit Millisecond Performance at Any Scale

DynamoDB is designed for **low latency** and **high throughput**:

- Reads and writes typically complete in single-digit milliseconds
- Performance stays consistent as your data grows (from GB to TB)
- No degradation when traffic spikes; it scales automatically

This makes it ideal for serving API responses where speed matters.

### Serverless: No Servers to Manage, Auto-Scales

DynamoDB is **serverless**:

- No clusters, no instances, no connection pools
- You do not configure CPU, memory, or disk
- Capacity scales automatically based on traffic (On-Demand mode) or your settings (Provisioned mode)

You pay for what you use: storage and read/write requests.

### SQL Databases vs NoSQL Databases

| SQL (Relational) | NoSQL (DynamoDB) |
|------------------|------------------|
| Tables, rows, columns | Tables, items, attributes |
| Fixed schema (all rows have same columns) | Flexible schema (each item can have different attributes) |
| JOINs across tables | No JOINs; design for single-table access |
| ACID transactions | Single-item transactions; multi-item transactions limited |
| Optimized for complex queries | Optimized for key-based lookups and simple queries |
| Examples: PostgreSQL, MySQL, Aurora | Examples: DynamoDB, MongoDB, Cassandra |

### Think of It As: "A Giant Hash Map in the Cloud"

Conceptually, DynamoDB is like a distributed hash map:

- You put in a key (primary key) and get back a value (the item)
- Keys are hashed and distributed across partitions
- Lookup by key is O(1)-like: very fast, regardless of table size

You do not run arbitrary SQL. You access data by primary key (and optionally sort key). Design your keys to match how you will query.

---

## 2. SQL vs NoSQL (Simple Comparison)

### When to Use SQL (Relational Databases)

Use SQL databases (RDS, Aurora) when you need:

- **Relational data:** Many tables with foreign keys; complex relationships
- **Complex joins:** Query across multiple tables in one statement
- **ACID transactions:** Multiple operations must succeed or fail together
- **Ad-hoc queries:** Users run unpredictable SQL; schema is normalized
- **Reporting and analytics:** Complex aggregations, window functions, subqueries

Examples: order management, inventory with relationships, financial ledgers.

### When to Use NoSQL (DynamoDB)

Use DynamoDB when you need:

- **High throughput:** Millions of reads/writes per second
- **Low latency:** Single-digit millisecond response times
- **Flexible schema:** Items can have different attributes; schema evolves
- **Key-based access patterns:** You know how you will query (by key) in advance
- **Serverless:** No capacity planning; auto-scaling

Examples: session storage, user profiles, pre-computed analytics, real-time leaderboards.

### DynamoDB is NOT a Replacement for RDS/Aurora

DynamoDB and RDS serve **different use cases**:

| Need | Use |
|------|-----|
| Complex JOINs, ad-hoc SQL | RDS, Aurora |
| Key-based lookups, high throughput | DynamoDB |
| ACID across many rows | RDS, Aurora |
| Flexible schema, auto-scaling | DynamoDB |
| Full-text search | Use Elasticsearch or OpenSearch |
| Analytics on large datasets | Athena, Redshift |

In our pipeline: Athena and Glue do the heavy analytics. DynamoDB stores the **results** for fast API serving. We do not run analytics in DynamoDB.

### Table: SQL Concepts to DynamoDB Concepts

| SQL Concept | DynamoDB Concept |
|-------------|------------------|
| Database | (No direct equivalent; use table naming) |
| Table | Table |
| Row | Item |
| Column | Attribute |
| Primary Key | Partition Key (or Partition Key + Sort Key) |
| Index | Global Secondary Index (GSI) or Local Secondary Index (LSI) |
| JOIN | Not supported; design single-table access |
| SELECT * FROM t WHERE id = ? | GetItem (by primary key) |
| SELECT * FROM t WHERE pk = ? AND sk > ? | Query (by partition key, optional sort condition) |
| SELECT * FROM t | Scan (expensive; avoid) |

---

## 3. Key Concepts

### Tables, Items, and Attributes

- **Table:** A collection of items. Like a SQL table, but with no fixed schema.
- **Item:** A single record. Like a SQL row. Each item is uniquely identified by its primary key.
- **Attribute:** A field on an item. Like a SQL column. Each attribute has a name and a value (string, number, binary, boolean, null, map, list, or string set/number set/binary set).

**No fixed schema:** Each item can have different attributes. One item might have `category`, `revenue`, `orders`. Another might have `category`, `revenue`, `orders`, `last_updated`. DynamoDB does not enforce a schema.

Example item for revenue by category:

```json
{
  "category": "Electronics",
  "total_revenue": 15420.50,
  "total_orders": 342,
  "total_quantity": 891
}
```

### Primary Key (CRITICAL to Understand)

The primary key uniquely identifies each item. You **must** define it when creating the table. It cannot be changed later.

#### Partition Key Only (Simple Primary Key)

One attribute: the partition key. Example: `category` for revenue by category.

- Each partition key value maps to one partition (or group of partitions)
- GetItem and Query use the partition key

#### Partition Key + Sort Key (Composite Primary Key)

Two attributes: partition key (PK) and sort key (SK). Example: `category` + `product_id` for top products per category.

- Partition key determines which partition stores the item
- Sort key orders items within that partition
- Enables queries like: "Get all products in category X, sorted by product_id"
- Enables range queries: "Get products in category X where product_id between A and B"

#### How DynamoDB Distributes Data Using Partition Key Hash

DynamoDB hashes the partition key value to determine the partition. Items with the same partition key go to the same partition. Items with different partition keys are distributed across partitions.

- **Good:** High cardinality (many distinct values) and even distribution
- **Bad:** Low cardinality (e.g., partition key = "ALL") puts everything in one partition, causing a hot partition

#### Choosing a Good Partition Key

| Good Partition Key | Bad Partition Key |
|-------------------|-------------------|
| `category` (many categories) | `"all"` (one value for everything) |
| `date_str` (one per day) | `user_id` if only 10 users |
| `order_id` (unique per order) | `status` if 90% are "completed" |

**High cardinality:** Many distinct values. **Even distribution:** No single value dominates. Avoid hot partitions.

#### Examples for Our Pipeline Data

| Table | Partition Key | Sort Key | Why |
|-------|---------------|----------|-----|
| revenue_by_category | category | (none) | One item per category; fetch by category |
| top_products | category | product_id | Many products per category; fetch top N per category |
| daily_summary | date_str | (none) | One item per day; fetch by date |

### Secondary Indexes

Sometimes you need to query by attributes other than the primary key. Secondary indexes provide alternate access patterns.

#### Global Secondary Index (GSI)

- Has its own partition key and optional sort key (can differ from base table)
- Queries span **all** partitions of the table
- Eventually consistent by default
- **Cost:** Consumes additional read/write capacity (or On-Demand charges)
- **Use when:** You need to query by a different key (e.g., by date, by user_id)

Example: Base table has PK=category, SK=product_id. GSI with PK=date_str lets you query "all products updated on date X."

#### Local Secondary Index (LSI)

- Same partition key as base table; different sort key
- Queries only within one partition
- Must be created at table creation time (cannot add later)
- **Use when:** Same partition key, but you need a different sort order

Example: Base table has PK=category, SK=product_id. LSI with PK=category, SK=revenue lets you get "top products by revenue within category."

#### When to Use Each

| Scenario | Use |
|----------|-----|
| Query by different partition key | GSI |
| Same partition, different sort order | LSI |
| Need both at table creation | LSI (cannot add later) |
| Need to add index after table exists | GSI |

#### Cost Implications

- GSIs consume additional throughput. Each write to the base table also writes to each GSI.
- LSIs share the base table's partition key, so they do not add partitions but do consume read capacity when queried.

---

## 4. Read and Write Capacity

### On-Demand Mode

- Pay per request: no capacity planning
- AWS automatically scales up and down
- **Pricing:** $1.25 per million writes, $0.25 per million reads (for items up to 4 KB)
- **Best for:** Unpredictable workloads, new applications, spiky traffic

### Provisioned Mode

- You set Read Capacity Units (RCU) and Write Capacity Units (WCU)
- Table has guaranteed throughput up to your limits
- **Pricing:** $0.00065 per WCU/hour, $0.00013 per RCU/hour
- **Best for:** Predictable, steady workloads (often cheaper at scale)

### RCU (Read Capacity Unit)

- 1 RCU = 1 strongly consistent read of 4 KB per second
- 1 RCU = 2 eventually consistent reads of 4 KB per second
- Larger items consume more RCUs (e.g., 8 KB item = 2 RCUs for strongly consistent)

### WCU (Write Capacity Unit)

- 1 WCU = 1 write of 1 KB per second
- Larger items consume more WCUs (e.g., 3 KB item = 3 WCUs)

### Eventually Consistent vs Strongly Consistent Reads

| Type | Behavior | Cost |
|------|----------|------|
| **Eventually consistent** | May return slightly stale data (typically within 1 second) | Half the RCUs of strongly consistent |
| **Strongly consistent** | Returns latest committed data | Full RCUs |

For analytics dashboards and API responses, eventually consistent is usually fine. Use strongly consistent when you need the absolute latest value (e.g., inventory checks).

### Auto-Scaling for Provisioned Mode

You can configure auto-scaling for provisioned tables: RCU/WCU scales up when utilization is high and down when it is low. This reduces manual tuning but adds complexity. On-Demand avoids this entirely.

### Which Mode for Our Project: On-Demand

For our e-commerce analytics API:

- Traffic may be unpredictable (new API, variable usage)
- Free tier includes 25 GB storage and 25 WCU/25 RCU (Provisioned) or pay-per-request (On-Demand)
- On-Demand is simpler: no capacity to configure, scales automatically
- Our expected volume (periodic Glue loads + API reads) will easily fit in free tier or low cost

---

## 5. DynamoDB Operations

### PutItem: Insert or Replace an Item

Puts an item into the table. If an item with the same primary key exists, it is replaced.

```python
import boto3

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('ecommerce-revenue-by-category')

table.put_item(Item={
    'category': 'Electronics',
    'total_revenue': 15420.50,
    'total_orders': 342,
    'total_quantity': 891
})
```

### GetItem: Read by Primary Key (Fastest)

Fetches a single item by primary key. Most efficient read operation.

```python
response = table.get_item(Key={'category': 'Electronics'})
item = response.get('Item')
if item:
    print(item['total_revenue'])
```

### Query: Read Multiple Items by Partition Key (Efficient)

Returns items with a given partition key. Optionally filter by sort key (range). Much more efficient than Scan.

```python
# Table: ecommerce-top-products, PK=category, SK=product_id
table = dynamodb.Table('ecommerce-top-products')

response = table.query(
    KeyConditionExpression='category = :cat',
    ExpressionAttributeValues={':cat': 'Electronics'},
    Limit=10  # Top 10 products
)
items = response['Items']
```

With sort key range:

```python
response = table.query(
    KeyConditionExpression='category = :cat AND product_id > :pid',
    ExpressionAttributeValues={':cat': 'Electronics', ':pid': 'P100'}
)
```

### Scan: Read Entire Table (Expensive, Avoid in Production)

Scans the entire table. Consumes RCUs for every item. Use only for small tables or one-off exports.

```python
response = table.scan()
items = response['Items']

# Pagination: handle large tables
while 'LastEvaluatedKey' in response:
    response = table.scan(ExclusiveStartKey=response['LastEvaluatedKey'])
    items.extend(response['Items'])
```

### UpdateItem: Modify Specific Attributes

Updates one or more attributes without replacing the entire item. Supports conditional updates.

```python
table.update_item(
    Key={'category': 'Electronics'},
    UpdateExpression='SET total_revenue = :rev, total_orders = :ord',
    ExpressionAttributeValues={':rev': 16000.00, ':ord': 350}
)
```

Atomic increment:

```python
table.update_item(
    Key={'category': 'Electronics'},
    UpdateExpression='SET total_orders = total_orders + :inc',
    ExpressionAttributeValues={':inc': 1}
)
```

### DeleteItem: Remove an Item

Deletes an item by primary key.

```python
table.delete_item(Key={'category': 'Electronics'})
```

### BatchWriteItem: Bulk Insert (Up to 25 Items)

Writes up to 25 items in one request. More efficient than 25 PutItem calls.

```python
with table.batch_writer() as batch:
    batch.put_item(Item={'category': 'Electronics', 'total_revenue': 15420.50, 'total_orders': 342})
    batch.put_item(Item={'category': 'Clothing', 'total_revenue': 8900.00, 'total_orders': 210})
    # ... up to 25 items per batch; batch_writer handles chunking for more
```

For more than 25 items, `batch_writer()` automatically chunks into multiple BatchWriteItem calls.

---

## 6. Data Modeling for Our Pipeline

### Table: revenue_by_category

One item per category. Used to serve "revenue by category" API.

| Attribute | Type | Description |
|-----------|------|-------------|
| category (PK) | String | Category name |
| total_revenue | Number | Sum of order amounts |
| total_orders | Number | Count of orders |
| total_quantity | Number | Sum of quantities |

Access pattern: GetItem by category.

### Table: top_products

Multiple items per category. Used to serve "top N products per category" API.

| Attribute | Type | Description |
|-----------|------|-------------|
| category (PK) | String | Category name |
| product_id (SK) | String | Product identifier |
| product_name | String | Product name |
| revenue | Number | Revenue for this product |
| quantity | Number | Quantity sold |

Access pattern: Query by category, optionally Limit N. Sort by revenue by storing product_id in a way that sorts correctly, or use an LSI on revenue if needed.

### Table: daily_summary

One item per day. Used to serve "daily summary" API.

| Attribute | Type | Description |
|-----------|------|-------------|
| date_str (PK) | String | Date in YYYY-MM-DD format |
| total_orders | Number | Orders that day |
| revenue | Number | Revenue that day |
| avg_order_value | Number | revenue / total_orders |

Access pattern: GetItem by date.

### How to Load Data from Glue Analytics Output into DynamoDB

Our Glue ETL job writes analytics to S3 (e.g., Parquet in `s3://shubham-ecommerce-analytics/revenue_by_category/`). We need a process to:

1. Read the Glue output (from S3 or via Athena)
2. Transform into DynamoDB item format
3. Write to DynamoDB (PutItem or BatchWriteItem)

Options:

- **Lambda:** Triggered on S3 object create in analytics bucket; reads file, writes to DynamoDB
- **Glue Job:** Add a step to write directly to DynamoDB
- **Standalone script:** Run periodically (e.g., cron) to sync S3 analytics to DynamoDB

### Python Script to Load Analytics into DynamoDB

```python
import boto3
import pandas as pd

dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')

# Read revenue_by_category from S3 (Parquet written by Glue)
# Adjust bucket and key to match your analytics output
bucket = 'shubham-ecommerce-analytics'
key = 'revenue_by_category/run-xxx/part-00000.parquet'

obj = s3.get_object(Bucket=bucket, Key=key)
df = pd.read_parquet(obj['Body'].read())

table = dynamodb.Table('ecommerce-revenue-by-category')

with table.batch_writer() as batch:
    for _, row in df.iterrows():
        batch.put_item(Item={
            'category': str(row['category']),
            'total_revenue': float(row['total_revenue']),
            'total_orders': int(row['total_orders']),
            'total_quantity': int(row['total_quantity'])
        })

print(f"Loaded {len(df)} items into DynamoDB")
```

For daily_summary and top_products, follow the same pattern: read from S3, map columns to DynamoDB attributes, use batch_writer for efficiency.

---

## 7. DynamoDB Streams

### What They Are (Change Data Capture)

DynamoDB Streams capture **item-level changes** (insert, update, delete) in near real-time. Each change is recorded as a stream record with the old and new item images.

- Enable streams when creating or updating a table
- Choose: KEYS_ONLY, NEW_IMAGE, OLD_IMAGE, or NEW_AND_OLD_IMAGES
- Stream records are ordered per partition key
- Retention: 24 hours (configurable)

### Trigger Lambda on Insert/Update/Delete

You can attach a Lambda function as a stream consumer. Lambda is invoked for each batch of stream records.

Use case: When we add or update analytics in DynamoDB, we could trigger a Lambda that:

- Invalidates a cache
- Sends a notification
- Replicates to another system

### Use Cases

- **Real-time aggregation:** Stream changes to a Lambda that updates a running total
- **Replication:** Copy changes to another DynamoDB table or data store
- **Audit trail:** Log all changes to S3 or a database
- **Event-driven architecture:** One system writes to DynamoDB; another reacts to changes

### How This Connects to Event-Driven Architecture

```
Glue ETL writes analytics to S3
    |
    v
Lambda (or Glue) loads S3 data into DynamoDB
    |
    v
DynamoDB Stream captures PutItem
    |
    v
Lambda triggered by stream
    |
    v
Lambda updates cache / sends notification / etc.
```

DynamoDB Streams make DynamoDB a source of events. Other services can react to data changes without polling.

---

## 8. Console Walkthrough: Creating Our Tables

### Step 1: Create ecommerce-revenue-by-category Table

1. Open DynamoDB console, click **Create table**
2. **Table name:** `ecommerce-revenue-by-category`
3. **Partition key:** `category` (String)
4. **Sort key:** Leave blank
5. **Table settings:** Choose **On-Demand**
6. Click **Create table**

### Step 2: Create ecommerce-daily-summary Table

1. Click **Create table**
2. **Table name:** `ecommerce-daily-summary`
3. **Partition key:** `date_str` (String)
4. **Sort key:** Leave blank
5. **Table settings:** On-Demand
6. Click **Create table**

### Step 3: Create ecommerce-top-products Table

1. Click **Create table**
2. **Table name:** `ecommerce-top-products`
3. **Partition key:** `category` (String)
4. **Sort key:** `product_id` (String)
5. **Table settings:** On-Demand
6. Click **Create table**

### Step 4: Set Capacity Mode to On-Demand

For each table, if you did not choose On-Demand at creation:

1. Open the table
2. Go to **Additional settings** or **Capacity** tab
3. Switch to **On-Demand** capacity mode

### Step 5: Insert a Test Item Manually

1. Open `ecommerce-revenue-by-category`
2. Click **Explore table items**
3. Click **Create item**
4. Add attributes:
   - `category` (String): `Electronics`
   - `total_revenue` (Number): `15420.50`
   - `total_orders` (Number): `342`
   - `total_quantity` (Number): `891`
5. Click **Create item**

Verify the item appears. You can do the same for daily_summary and top_products.

---

## 9. DynamoDB Pricing

### On-Demand

- **Writes:** $1.25 per million write request units (1 KB per unit)
- **Reads:** $0.25 per million read request units (4 KB per unit, eventually consistent)
- **Strongly consistent reads:** 2x the cost of eventually consistent

### Provisioned

- **WCU:** $0.00065 per WCU per hour
- **RCU:** $0.00013 per RCU per hour
- **Free tier:** 25 WCU and 25 RCU per month (first 12 months)

### Storage

- $0.25 per GB per month
- **Free tier:** 25 GB storage (first 12 months)

### Our Project Will Easily Fit in Free Tier

- 25 GB storage: Our analytics tables (revenue by category, top products, daily summary) will be small (MB, not GB)
- 25 WCU / 25 RCU: Or On-Demand, where we pay per request. A few thousand reads/writes per day costs cents.
- Expect total DynamoDB cost to be negligible for this learning project.

---

## 10. Best Practices

### Design for Access Patterns First (Not Data Structure)

Before creating tables, list how you will query:

- "Get revenue for category X" -> GetItem on revenue_by_category by category
- "Get top 10 products for category X" -> Query top_products by category, Limit 10
- "Get summary for date Y" -> GetItem on daily_summary by date_str

Design keys and indexes to support these patterns. Do not design like a normalized SQL schema.

### Choose Partition Keys with High Cardinality

Many distinct values = even distribution across partitions. Avoid partition keys with few values (e.g., "all", "global").

### Avoid Hot Partitions

A hot partition receives a disproportionate share of traffic. Causes throttling. Fix by choosing a partition key that distributes load (e.g., add a random suffix, or use a composite key).

### Use Query Instead of Scan

Query uses the partition key and is efficient. Scan reads the entire table. Use Query whenever your access pattern allows.

### Use BatchWriteItem for Bulk Loads

Bulk loading with BatchWriteItem (or batch_writer in boto3) is more efficient than individual PutItem calls. Reduces round trips and cost.

### Use On-Demand for Variable Workloads

If traffic is unpredictable or you prefer simplicity, On-Demand avoids capacity planning and scales automatically.

### Use TTL to Auto-Expire Old Data

DynamoDB TTL (Time To Live) automatically deletes items after a timestamp. Useful for:

- Session data
- Temporary cache
- Old daily summaries (e.g., keep last 90 days)

Add a `ttl` attribute (Number, Unix timestamp). DynamoDB deletes items when the current time exceeds the TTL value.

---

## 11. Common Pitfalls

### Treating DynamoDB Like SQL (Trying to Do JOINs)

DynamoDB does not support JOINs. Do not design for normalized tables and JOINs. Denormalize: store data in the shape you need for reads. Use multiple GetItem or Query calls if you need data from multiple items, and accept that as the model.

### Bad Partition Key Choice (Everything in One Partition)

Using a partition key like "all" or "global" puts every item in one partition. That partition becomes a bottleneck. Choose a key with many distinct values.

### Using Scan for Everything (Slow, Expensive)

Scan reads every item and consumes RCUs for all of them. Use only for small tables or one-time exports. For production access, use GetItem or Query.

### Not Understanding Eventually Consistent Reads

Eventually consistent reads may return slightly stale data. For analytics dashboards, this is usually acceptable. For critical reads (e.g., "is this item in stock?"), use strongly consistent reads.

### Over-Provisioning Capacity

In Provisioned mode, setting RCU/WCU too high wastes money. Start low, monitor CloudWatch metrics (ConsumedReadCapacityUnits, ConsumedWriteCapacityUnits), and adjust. Or use On-Demand to avoid this.
