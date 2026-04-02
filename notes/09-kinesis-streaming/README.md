# Amazon Kinesis Streaming

This document covers Amazon Kinesis in depth. Kinesis is the real-time streaming layer in our e-commerce data pipeline. While our current pipeline processes data in batches (S3 upload → Lambda → Glue → Athena), Kinesis enables us to ingest, process, and analyze data **as it arrives** — in real time. For the DEA-C01 exam, Kinesis is a Tier 1 service (appears heavily), and understanding Data Streams, Firehose, and Data Analytics is essential.

---

## 1. What is Amazon Kinesis?

### Real-Time Data Streaming Service

Amazon Kinesis is a family of services for collecting, processing, and analyzing **streaming data** in real time. Streaming data is data generated continuously by many sources — clickstreams, IoT sensors, application logs, social media feeds, financial transactions, and in our case, **e-commerce orders as they happen**.

Instead of waiting for data to accumulate in a file (batch), streaming lets you react within seconds or milliseconds. Think of it as the difference between checking your email once a day vs. getting instant notifications.

### Why We Need It

Our current batch pipeline works like this:

```
Orders generated → CSV/JSON files → Upload to S3 → Lambda processes → Glue transforms → Athena queries
```

This has latency: you wait for files to be written, uploaded, processed, and transformed before you can query. If an order is placed at 2:00 PM, you might not see it in analytics until 2:30 PM or later.

With Kinesis, the flow becomes:

```
Order placed → Kinesis Data Stream → Lambda/consumer processes in real-time → DynamoDB/S3
                    |
                    v
              Kinesis Data Analytics (real-time aggregation)
                    |
                    v
              Kinesis Firehose → S3/Redshift (near real-time delivery)
```

Now the order is available for processing within **seconds** of being placed.

### The Kinesis Family

| Service | Purpose | Latency | Key Use Case |
|---------|---------|---------|-------------|
| **Kinesis Data Streams** | Ingest and store streaming data for custom processing | Real-time (~200 ms) | Custom consumers, multiple readers, replay |
| **Kinesis Data Firehose** | Deliver streaming data to destinations (S3, Redshift, OpenSearch, Splunk) | Near real-time (60-900 sec buffer) | Loading streams into data stores without writing consumers |
| **Kinesis Data Analytics** | Run SQL or Apache Flink on streaming data | Real-time | Real-time aggregations, anomaly detection, dashboards |
| **Kinesis Video Streams** | Ingest and process video streams | Real-time | Video analytics, ML on video (not covered here) |

For our pipeline and the exam, focus on **Data Streams, Firehose, and Data Analytics**.

### How Kinesis Fits Our E-Commerce Pipeline

```
                                ┌─────────────────────────┐
                                │  Real-Time Dashboard    │
                                │  (orders per minute,    │
                                │   revenue per category) │
                                └────────────▲────────────┘
                                             │
┌──────────┐    ┌───────────────────┐    ┌───┴───────────────┐
│ Order    │    │ Kinesis Data      │    │ Kinesis Data      │
│ Events   │───▶│ Stream            │───▶│ Analytics         │
│ (Python  │    │ (ingest & buffer) │    │ (SQL aggregation) │
│  producer)    └──────┬────────────┘    └───────────────────┘
└──────────┘           │
                       │    ┌───────────────────┐    ┌──────────────┐
                       ├───▶│ Lambda Consumer    │───▶│ DynamoDB     │
                       │    │ (process records)  │    │ (analytics)  │
                       │    └───────────────────┘    └──────────────┘
                       │
                       │    ┌───────────────────┐    ┌──────────────┐
                       └───▶│ Kinesis Firehose   │───▶│ S3           │
                            │ (delivery stream)  │    │ (archive)    │
                            └───────────────────┘    └──────────────┘
```

The Data Stream ingests raw order events. Multiple consumers can read from it simultaneously: Lambda for real-time processing, Firehose for archival to S3, and Data Analytics for running continuous SQL queries.

---

## 2. Kinesis Data Streams

### What It Is

Kinesis Data Streams (KDS) is the core ingestion service. It collects data records from producers, stores them durably, and makes them available to consumers. Think of it as a **highway with lanes (shards)** for streaming data.

### Key Concepts

#### Records

A **record** is the unit of data in Kinesis. Each record has:

| Field | Description |
|-------|-------------|
| **Partition Key** | A string used to determine which shard receives the record (MD5 hash → shard) |
| **Sequence Number** | Unique identifier assigned by Kinesis after ingestion (monotonically increasing within a shard) |
| **Data Blob** | The payload, up to **1 MB** per record |

Example record for our pipeline: the partition key could be the `order_id` or `customer_id`, and the data blob is the JSON order event.

#### Shards

A **shard** is the unit of capacity in a Kinesis stream. Each shard provides:

| Capacity | Limit |
|----------|-------|
| **Write** | 1,000 records/sec OR 1 MB/sec (whichever comes first) |
| **Read** | 5 reads/sec, up to 2 MB/sec (shared across all consumers on that shard) |
| **Enhanced Fan-Out Read** | 2 MB/sec **per consumer** (dedicated throughput) |

If you need more throughput, add more shards. A stream with 4 shards handles 4,000 records/sec write and 8 MB/sec read.

#### Partition Keys and Shard Assignment

When a producer sends a record, it provides a **partition key**. Kinesis hashes the key (MD5) and maps it to a shard. Records with the same partition key always go to the same shard, preserving order for that key.

```
Partition Key: "order-1234"  → MD5 hash → shard-0
Partition Key: "order-5678"  → MD5 hash → shard-2
Partition Key: "order-1234"  → MD5 hash → shard-0  (same shard, order preserved)
```

Choosing a good partition key matters. If all records use the same key, they all go to one shard (**hot shard**), and you lose parallelism. Use a key with high cardinality (e.g., `order_id`, `customer_id`).

#### Retention Period

| Setting | Duration | Use Case |
|---------|----------|----------|
| **Default** | 24 hours | Most use cases |
| **Extended** | Up to 7 days (168 hours) | Replay, reprocessing |
| **Long-term** | Up to 365 days | Compliance, audit trails |

Longer retention costs more. For our pipeline, 24 hours is usually enough. If you need to reprocess data (e.g., a consumer bug was fixed), extend retention temporarily.

### Capacity Modes

| Mode | How It Works | Best For |
|------|-------------|----------|
| **Provisioned** | You specify the number of shards. You pay per shard-hour ($0.015/shard-hour). You manage scaling (split/merge shards). | Predictable workloads, cost optimization |
| **On-Demand** | Kinesis auto-scales shards based on throughput. You pay per GB of data written and read. No shard management. | Variable/unpredictable workloads, less operational overhead |

On-demand is simpler (no shard management) but can be more expensive at scale. Provisioned gives you control and predictable cost.

### Producers

Producers are applications that put records into the stream. Options:

| Producer | Description | Best For |
|----------|-------------|----------|
| **AWS SDK (PutRecord / PutRecords)** | Direct API call. PutRecords batches up to 500 records per call. | Simple producers, low volume |
| **Kinesis Producer Library (KPL)** | High-performance library that batches, retries, and aggregates records automatically. Adds latency (configurable, default ~100ms) for better throughput. | High-volume producers |
| **Kinesis Agent** | Standalone Java app that monitors files and sends to stream. | Log file ingestion from servers |
| **AWS IoT, CloudWatch, EventBridge** | Managed services that can write directly to streams. | Event-driven sources |

#### KPL Details

The KPL optimizes throughput by:

1. **Aggregation:** Packing multiple user records into a single Kinesis record (reduces API calls).
2. **Collection:** Batching multiple Kinesis records into a single PutRecords API call.
3. **Retries:** Automatic retry with backoff for failed records.

Trade-off: KPL adds **latency** (records are buffered before sending). Configure `RecordMaxBufferedTime` to control this (default 100ms). The consumer must use the KCL or the KPL deaggregation library to unpack aggregated records.

#### Producer for Our Pipeline

```python
import boto3
import json
from datetime import datetime

kinesis = boto3.client('kinesis', region_name='us-east-1')

def send_order_to_stream(order):
    response = kinesis.put_record(
        StreamName='ecommerce-order-stream',
        Data=json.dumps(order),
        PartitionKey=order['order_id']
    )
    return response

order = {
    "order_id": "ORD-20250309-001",
    "customer_id": "CUST-4521",
    "product": "Wireless Headphones",
    "category": "Electronics",
    "quantity": 2,
    "price": 79.99,
    "timestamp": datetime.utcnow().isoformat()
}

response = send_order_to_stream(order)
print(f"Shard: {response['ShardId']}, Sequence: {response['SequenceNumber']}")
```

For higher throughput, use `put_records` to batch multiple orders:

```python
def send_orders_batch(orders):
    records = [
        {
            'Data': json.dumps(order),
            'PartitionKey': order['order_id']
        }
        for order in orders
    ]
    response = kinesis.put_records(
        StreamName='ecommerce-order-stream',
        Records=records
    )
    failed = response['FailedRecordCount']
    if failed > 0:
        print(f"{failed} records failed — implement retry logic")
    return response
```

### Consumers

Consumers read records from the stream and process them. Options:

| Consumer | Description | Best For |
|----------|-------------|----------|
| **AWS SDK (GetRecords)** | Direct API call. You manage shard iteration, checkpointing, and error handling. | Simple consumers, learning |
| **Kinesis Client Library (KCL)** | Java library (with multilang daemon for Python, etc.) that manages shard assignment, checkpointing (via DynamoDB), and failover automatically. | Production consumers |
| **AWS Lambda** | Kinesis triggers Lambda with batches of records. AWS manages polling, batching, and retries. | Serverless consumers, our pipeline |
| **Kinesis Data Firehose** | Reads from the stream and delivers to S3, Redshift, OpenSearch, Splunk. | Archival, loading into data stores |
| **Kinesis Data Analytics** | Reads from the stream and runs SQL or Flink. | Real-time analytics |

#### KCL Details

The Kinesis Client Library (KCL) is the standard way to build consumer applications:

1. **Shard assignment:** KCL assigns shards to worker instances. If you have 4 shards and 2 workers, each worker processes 2 shards.
2. **Checkpointing:** KCL stores the last-read sequence number in a **DynamoDB table** (one row per shard). If a worker crashes, the replacement picks up from the checkpoint.
3. **Resharding:** When shards split or merge, KCL detects the change and reassigns shards automatically.
4. **At-least-once delivery:** Records may be delivered more than once (e.g., after a crash before checkpoint). Your consumer must be **idempotent** (processing the same record twice should not cause errors or duplicates).

KCL versions:

| Version | Language | Notes |
|---------|----------|-------|
| **KCL 1.x** | Java (multilang daemon for other languages) | Uses shared throughput (GetRecords API) |
| **KCL 2.x** | Java (multilang daemon for other languages) | Supports enhanced fan-out (dedicated throughput per consumer) |

#### Lambda as a Consumer

For our pipeline, **Lambda** is the simplest consumer. AWS manages the polling:

1. Lambda polls the stream.
2. When records are available, Lambda invokes your function with a batch.
3. Your function processes the batch and returns success or failure.
4. On success, Lambda advances the checkpoint. On failure, Lambda retries the batch.

Configuration options:

| Setting | Description | Default |
|---------|-------------|---------|
| **Batch size** | Max records per invocation | 100 (max 10,000) |
| **Batch window** | Max time to wait before invoking (gathers more records) | 0 sec (max 300 sec) |
| **Starting position** | Where to start reading: LATEST, TRIM_HORIZON, AT_TIMESTAMP | LATEST |
| **Parallelization factor** | Number of concurrent batches per shard | 1 (max 10) |
| **Max retry attempts** | How many times to retry a failed batch | -1 (infinite) |
| **Bisect on error** | Split the batch in half to isolate the failing record | false |
| **Max record age** | Skip records older than this age | -1 (no limit) |

Example Lambda event source mapping (AWS CLI):

```bash
aws lambda create-event-source-mapping \
  --function-name ecommerce-stream-consumer \
  --event-source-arn arn:aws:kinesis:us-east-1:123456789012:stream/ecommerce-order-stream \
  --starting-position LATEST \
  --batch-size 100 \
  --maximum-batching-window-in-seconds 30
```

Example Lambda function:

```python
import json

def lambda_handler(event, context):
    for record in event['Records']:
        payload = json.loads(
            base64.b64decode(record['kinesis']['data']).decode('utf-8')
        )
        order_id = payload['order_id']
        category = payload['category']
        price = payload['price']
        
        # Update real-time analytics in DynamoDB
        update_analytics(category, price)
    
    return {'statusCode': 200}
```

Records arrive **base64 encoded** in the Lambda event. You must decode them.

### Shared Throughput vs Enhanced Fan-Out

| Feature | Shared (GetRecords) | Enhanced Fan-Out (SubscribeToShard) |
|---------|--------------------|------------------------------------|
| **Throughput** | 2 MB/sec per shard, **shared** across all consumers | 2 MB/sec per shard, **per consumer** (dedicated) |
| **Model** | Pull (consumer polls via GetRecords) | Push (Kinesis pushes to consumer via HTTP/2) |
| **Latency** | ~200 ms (depends on polling frequency) | ~70 ms |
| **Cost** | Included in shard cost | Additional cost ($0.015/consumer-shard-hour + $0.013/GB) |
| **Max consumers** | ~5 per shard (due to 5 reads/sec limit) | Up to 20 registered consumers |
| **Best for** | 1-2 consumers, cost-sensitive | Multiple consumers, low latency requirements |

For our pipeline with Lambda + Firehose + Analytics (3 consumers), enhanced fan-out avoids throughput contention. With shared throughput and 3 consumers, each gets ~0.67 MB/sec instead of 2 MB/sec.

### Shard Management (Provisioned Mode)

#### Scaling Up: Splitting

When a shard gets hot (approaching 1 MB/sec write or 1,000 records/sec), split it into two child shards. The parent shard becomes inactive (still readable until retention expires), and new data goes to the children.

```bash
aws kinesis split-shard \
  --stream-name ecommerce-order-stream \
  --shard-to-split shardId-000000000000 \
  --new-starting-hash-key 170141183460469231731687303715884105728
```

The hash key is the midpoint of the parent shard's range. Splitting doubles capacity for that portion of the key space.

#### Scaling Down: Merging

When throughput drops, merge two adjacent shards to reduce cost:

```bash
aws kinesis merge-shards \
  --stream-name ecommerce-order-stream \
  --shard-to-merge shardId-000000000001 \
  --adjacent-shard-to-merge shardId-000000000002
```

#### Auto Scaling

Kinesis does not natively auto-scale in provisioned mode. You can build auto-scaling using CloudWatch metrics (IncomingBytes, IncomingRecords) + Lambda/Application Auto Scaling. Or use **on-demand mode** to avoid manual scaling entirely.

---

## 3. Kinesis Data Firehose

### What It Is

Kinesis Data Firehose (now called **Amazon Data Firehose**) is the easiest way to load streaming data into data stores. You create a **delivery stream**, point it at a source (direct put or Kinesis Data Stream), and Firehose delivers data to your destination. No consumers to write, no infrastructure to manage.

### Key Differences from Data Streams

| Feature | Data Streams | Firehose |
|---------|-------------|----------|
| **Purpose** | Ingest and store for custom processing | Deliver to data stores |
| **Latency** | Real-time (~200 ms) | Near real-time (60-900 sec buffer) |
| **Custom consumers** | Yes (Lambda, KCL, SDK) | No (destinations are predefined) |
| **Data retention** | 24 hours to 365 days | No retention (delivers and discards) |
| **Scaling** | Manual (shards) or on-demand | Fully automatic |
| **Transformations** | Not built-in (consumers transform) | Built-in Lambda transformation |
| **Pricing** | Per shard-hour + per GB (on-demand) | Per GB ingested |
| **Replay** | Yes (re-read from any point in retention) | No (data is not stored) |

### Sources

| Source | Description |
|--------|-------------|
| **Direct PUT** | Applications send data directly to Firehose (PutRecord / PutRecordBatch API) |
| **Kinesis Data Stream** | Firehose reads from an existing Data Stream (use when you need both real-time consumers and Firehose delivery) |
| **Amazon MSK** | Firehose reads from a Kafka topic |
| **CloudWatch Logs** | Subscription filter sends logs to Firehose |
| **AWS IoT** | IoT rules send data to Firehose |

For our pipeline, we use **Kinesis Data Stream as source** so that Lambda and Firehose can both consume the same data.

### Destinations

| Destination | Description |
|-------------|-------------|
| **Amazon S3** | Most common. Delivers data as objects (JSON, Parquet, ORC). Good for archival and data lake loading. |
| **Amazon Redshift** | Firehose delivers to S3 first, then issues a COPY command to load into Redshift. |
| **Amazon OpenSearch** | Delivers JSON to an OpenSearch index for search and log analytics. |
| **Splunk** | Delivers to Splunk HEC endpoint. |
| **HTTP Endpoint** | Delivers to any HTTP endpoint (e.g., Datadog, New Relic, custom API). |
| **Third-party partners** | MongoDB, Dynatrace, and others via partner integrations. |

For our pipeline, we deliver to **S3** to archive raw order events and make them available for Athena/Glue.

### Buffering

Firehose buffers incoming data before delivering. You configure:

| Setting | Description | Range |
|---------|-------------|-------|
| **Buffer size** | Deliver when buffer reaches this size | 1 MB - 128 MB |
| **Buffer interval** | Deliver after this time, even if buffer is not full | 60 - 900 seconds |

Whichever condition is met first triggers delivery. For near-real-time, set buffer to 1 MB and 60 seconds. For cost efficiency with high volume, use larger buffers.

### Data Transformation with Lambda

Firehose can invoke a Lambda function to transform records before delivery:

```
Source → Firehose → Lambda (transform) → Firehose → Destination
```

Common transformations:
- Convert CSV to JSON
- Filter or enrich records
- Convert to Parquet or ORC format
- Add metadata or timestamps

The Lambda function receives a batch of records and must return each record with a status:

| Status | Meaning |
|--------|---------|
| **Ok** | Record transformed successfully; deliver it |
| **Dropped** | Record should be discarded (e.g., filtered out) |
| **ProcessingFailed** | Transformation failed; send to error output (S3) |

Example transformation Lambda:

```python
import base64
import json

def lambda_handler(event, context):
    output = []
    for record in event['records']:
        payload = json.loads(base64.b64decode(record['data']).decode('utf-8'))
        
        # Enrich with processing timestamp
        payload['processed_at'] = context.function_name
        
        # Filter: drop test orders
        if payload.get('customer_id', '').startswith('TEST-'):
            output.append({
                'recordId': record['recordId'],
                'result': 'Dropped',
                'data': record['data']
            })
            continue
        
        output_data = json.dumps(payload) + '\n'
        output.append({
            'recordId': record['recordId'],
            'result': 'Ok',
            'data': base64.b64encode(output_data.encode('utf-8')).decode('utf-8')
        })
    
    return {'records': output}
```

### Format Conversion

Firehose can convert data formats **without Lambda**:

| Conversion | How |
|------------|-----|
| **JSON → Parquet** | Firehose uses a Glue Data Catalog table schema to convert JSON to Parquet. Parquet is columnar and compressed, ideal for Athena queries. |
| **JSON → ORC** | Same as Parquet, but ORC format. Common with Hive/EMR. |

This is powerful: your producers send JSON, and Firehose delivers Parquet to S3 automatically. Athena queries on Parquet are dramatically faster and cheaper (less data scanned).

To enable format conversion:
1. Create a Glue database and table with the expected schema.
2. In the Firehose delivery stream, enable "Record format conversion."
3. Select the Glue table as the schema source.
4. Choose output format (Parquet or ORC).

### Backup and Error Handling

| Feature | Description |
|---------|-------------|
| **Source record backup** | Optionally deliver raw (untransformed) records to a separate S3 bucket. Useful if your transformation has bugs — you still have the originals. |
| **Error output** | Records that fail transformation go to an S3 error prefix. |
| **Retry** | Firehose retries delivery for up to 24 hours. If the destination is unavailable, records are buffered and retried. |

### Firehose for Our Pipeline

```
Kinesis Data Stream (ecommerce-order-stream)
    │
    ▼
Firehose Delivery Stream (ecommerce-order-firehose)
    │
    ├── Lambda transformation (enrich, filter test orders)
    │
    ├── Format conversion: JSON → Parquet (via Glue table schema)
    │
    ▼
S3 (s3://shubham-ecommerce-streaming-archive/)
    ├── data/year=2025/month=03/day=09/  (partitioned Parquet files)
    └── errors/  (failed records)
```

Firehose delivers Parquet files partitioned by date to S3. Athena can query these directly. No Glue crawler needed if the Glue table already exists with the correct schema and partition projection.

---

## 4. Kinesis Data Analytics

### What It Is

Kinesis Data Analytics (KDA) lets you run **SQL queries or Apache Flink applications** on streaming data in real time. Instead of writing a consumer application to aggregate data, you write SQL or Flink code, and KDA runs it continuously against your stream.

### Two Flavors

| Flavor | Engine | Language | Use Case |
|--------|--------|----------|----------|
| **SQL Applications** (legacy, no longer recommended for new apps) | Custom SQL engine | SQL | Simple transformations, filters, aggregations |
| **Apache Flink Applications** (recommended) | Apache Flink | Java, Scala, Python, SQL | Complex event processing, stateful computations, exactly-once semantics |

AWS recommends **Managed Service for Apache Flink** (the new name for KDA Flink) for new applications. SQL applications still work but are not receiving new features.

### SQL Applications (Legacy but Exam-Relevant)

#### Concept

You define:

1. **In-application input stream:** Kinesis Data Stream or Firehose as source.
2. **SQL queries:** Run continuously against the input.
3. **In-application output stream:** Results go to another Kinesis stream, Firehose, or Lambda.

#### Example: Real-Time Revenue by Category

```sql
CREATE OR REPLACE STREAM "REVENUE_BY_CATEGORY" (
    category VARCHAR(64),
    total_revenue DOUBLE,
    order_count INTEGER,
    window_end TIMESTAMP
);

CREATE OR REPLACE PUMP "REVENUE_PUMP" AS
INSERT INTO "REVENUE_BY_CATEGORY"
SELECT STREAM
    category,
    SUM(price * quantity) AS total_revenue,
    COUNT(*) AS order_count,
    STEP("SOURCE_SQL_STREAM_001".ROWTIME BY INTERVAL '1' MINUTE) AS window_end
FROM "SOURCE_SQL_STREAM_001"
GROUP BY
    category,
    STEP("SOURCE_SQL_STREAM_001".ROWTIME BY INTERVAL '1' MINUTE);
```

This aggregates revenue and order count by category every minute, continuously. The results can feed a real-time dashboard or write to DynamoDB.

#### Key SQL Concepts

| Concept | Description |
|---------|-------------|
| **In-application stream** | A continuously flowing table inside KDA |
| **Pump** | Moves data from one in-application stream to another (like a continuous INSERT...SELECT) |
| **Tumbling window** | Fixed-size, non-overlapping time windows (e.g., every 1 minute) |
| **Sliding window** | Overlapping windows (e.g., last 5 minutes, updated every 1 minute) |
| **ROWTIME** | The arrival timestamp of each record in KDA |

#### Windowing

Windowing is how you aggregate streaming data over time:

| Window Type | SQL Pattern | Behavior |
|-------------|-------------|----------|
| **Tumbling** | `GROUP BY STEP(ROWTIME BY INTERVAL '1' MINUTE)` | Non-overlapping. Every minute, emit one result. |
| **Sliding** | `GROUP BY ROWTIME, RANGE INTERVAL '5' MINUTE PRECEDING` | Overlapping. Continuously emit results for the last 5 minutes. |
| **Stagger** | Custom logic using session gaps | Groups records that arrive close together. Useful for handling late data. |

### Apache Flink Applications (Recommended)

#### What is Flink?

Apache Flink is an open-source stream processing framework. It provides:

- **Exactly-once processing semantics** (via checkpointing and state backends)
- **Event-time processing** (handle out-of-order and late-arriving data)
- **Complex event processing** (pattern matching, sessionization)
- **Stateful computations** (maintain counters, aggregations, windows)

AWS manages the Flink cluster for you. You provide a JAR (Java/Scala) or a Python script, and KDA runs it on managed infrastructure.

#### Key Flink Concepts

| Concept | Description |
|---------|-------------|
| **Source** | Where data comes from (Kinesis Data Stream, MSK, S3) |
| **Sink** | Where results go (Kinesis Data Stream, Firehose, S3, DynamoDB) |
| **Operator** | A processing step (map, filter, window, join) |
| **State** | Data kept between events (counters, aggregations). Flink manages state with checkpoints. |
| **Checkpoint** | Periodic snapshot of state. On failure, Flink recovers from the last checkpoint. |
| **Watermark** | Tracks event-time progress. Tells Flink when a window can close (all events for that time have arrived). |
| **Parallelism** | Number of parallel instances of each operator. Controls throughput. |

#### Flink vs SQL for Our Pipeline

| Scenario | SQL Application | Flink Application |
|----------|----------------|-------------------|
| Simple count/sum by category per minute | Good fit | Overkill |
| Sessionization (group events by user session) | Difficult | Natural fit |
| Pattern detection (3 failed orders in 10 minutes) | Very difficult | Built-in CEP library |
| Join two streams (orders + inventory) | Limited | Full support |
| Exactly-once processing guarantee | Not supported | Supported |

#### Scaling

KDA scales using **Kinesis Processing Units (KPUs)**:

| Resource per KPU | Amount |
|------------------|--------|
| **vCPU** | 1 |
| **Memory** | 4 GB |
| **Network** | Included |

You specify the parallelism, and KDA allocates KPUs accordingly. Auto-scaling can add or remove KPUs based on throughput.

---

## 5. Kinesis vs Other Streaming Services (Exam Comparisons)

### Kinesis Data Streams vs Amazon MSK (Managed Kafka)

| Feature | Kinesis Data Streams | Amazon MSK |
|---------|---------------------|------------|
| **Protocol** | AWS proprietary API | Apache Kafka protocol |
| **Scaling unit** | Shard | Broker + partitions |
| **Scaling method** | Split/merge shards or on-demand | Add brokers, increase partitions |
| **Retention** | 24 hours - 365 days | Unlimited (tiered storage) |
| **Ordering** | Per shard (by partition key) | Per partition (by key) |
| **Serverless option** | Yes (on-demand mode) | Yes (MSK Serverless) |
| **Ecosystem** | AWS SDK, KPL, KCL, Lambda | Kafka Connect, Kafka Streams, Schema Registry, vast ecosystem |
| **Best for** | AWS-native pipelines, simpler setup | Kafka migrations, complex routing, existing Kafka expertise |
| **Exam tip** | "Real-time streaming with AWS" → Kinesis | "Migrate from on-prem Kafka" or "Kafka ecosystem" → MSK |

### Kinesis Data Firehose vs Direct S3 PUT

| Feature | Firehose → S3 | Direct S3 PUT (from Lambda/app) |
|---------|---------------|--------------------------------|
| **Effort** | Zero consumer code | Write upload logic |
| **Batching** | Automatic (buffer by size/time) | Manual |
| **Format conversion** | Built-in (JSON → Parquet) | Manual (Glue or custom) |
| **Error handling** | Built-in retry + error bucket | Manual |
| **Best for** | Continuous streaming → S3 | One-off or batch uploads |

### Kinesis vs SQS

| Feature | Kinesis Data Streams | Amazon SQS |
|---------|---------------------|------------|
| **Model** | Streaming (multiple consumers read same data) | Queue (each message consumed once) |
| **Ordering** | Per shard | FIFO queues only |
| **Retention** | 24h - 365 days | 4 days (max 14 days) |
| **Consumers** | Multiple, simultaneously | One consumer group |
| **Replay** | Yes | No (message deleted after processing) |
| **Throughput** | Provisioned (shards) or on-demand | Nearly unlimited |
| **Exam tip** | "Multiple consumers", "replay", "real-time analytics" → Kinesis | "Decouple microservices", "task queue", "single consumer" → SQS |

---

## 6. Console Walkthrough: Building a Kinesis Streaming Pipeline

### Step 1: Create a Kinesis Data Stream

1. Open the **Kinesis** console.
2. Click **Create data stream**.
3. **Stream name:** `ecommerce-order-stream`
4. **Capacity mode:** Choose **Provisioned** (to control costs) or **On-demand** (simpler).
   - If provisioned: set **Number of shards** to 1 (sufficient for learning; handles 1,000 records/sec).
5. Click **Create data stream**.
6. Wait for status to become **Active**.

### Step 2: Send Test Records (AWS CLI)

```bash
# Send a single test record
aws kinesis put-record \
  --stream-name ecommerce-order-stream \
  --partition-key "ORD-001" \
  --data '{"order_id":"ORD-001","product":"Laptop","category":"Electronics","price":999.99,"quantity":1}' \
  --cli-binary-format raw-in-base64-out

# Verify by reading from the stream
SHARD_ITERATOR=$(aws kinesis get-shard-iterator \
  --stream-name ecommerce-order-stream \
  --shard-id shardId-000000000000 \
  --shard-iterator-type TRIM_HORIZON \
  --query 'ShardIterator' --output text)

aws kinesis get-records --shard-iterator $SHARD_ITERATOR
```

The response includes your record (base64 encoded). Decode the `Data` field to see the JSON.

### Step 3: Create a Lambda Consumer

1. Go to the **Lambda** console → **Create function**.
2. **Function name:** `ecommerce-stream-consumer`
3. **Runtime:** Python 3.12
4. **Execution role:** Create a role with `AWSLambdaKinesisExecutionRole` managed policy.
5. Add the function code:

```python
import json
import base64
import boto3
from datetime import datetime

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('ecommerce-analytics')

def lambda_handler(event, context):
    processed = 0
    for record in event['Records']:
        payload = json.loads(
            base64.b64decode(record['kinesis']['data']).decode('utf-8')
        )
        
        category = payload['category']
        revenue = payload['price'] * payload['quantity']
        
        table.update_item(
            Key={'pk': f"STREAM#CATEGORY#{category}", 'sk': 'TOTAL'},
            UpdateExpression='ADD revenue :r, order_count :c',
            ExpressionAttributeValues={':r': int(revenue * 100), ':c': 1}
        )
        processed += 1
    
    print(f"Processed {processed} records from stream")
    return {'statusCode': 200, 'processed': processed}
```

6. Go to **Configuration** → **Triggers** → **Add trigger**.
7. Select **Kinesis**, choose `ecommerce-order-stream`.
8. **Batch size:** 100, **Starting position:** LATEST.
9. Click **Add**.

### Step 4: Create a Firehose Delivery Stream

1. Go to the **Kinesis** console → **Delivery streams** → **Create delivery stream**.
2. **Source:** Kinesis Data Stream → select `ecommerce-order-stream`.
3. **Destination:** Amazon S3.
4. **Delivery stream name:** `ecommerce-order-firehose`
5. **S3 bucket:** Select or create `shubham-ecommerce-streaming-archive`.
6. **S3 prefix:** `data/year=!{timestamp:yyyy}/month=!{timestamp:MM}/day=!{timestamp:dd}/`
7. **S3 error prefix:** `errors/year=!{timestamp:yyyy}/month=!{timestamp:MM}/day=!{timestamp:dd}/`
8. **Buffer conditions:** 1 MB or 60 seconds (for near real-time).
9. (Optional) Enable **record format conversion** → select a Glue table for Parquet output.
10. Click **Create delivery stream**.

### Step 5: Verify the Pipeline

1. Send records using the CLI or the Python producer script.
2. Check the **Lambda** function's CloudWatch Logs to see processing output.
3. Check the **DynamoDB** table for updated analytics.
4. Check the **S3 bucket** after 60 seconds to see archived files from Firehose.
5. Monitor the **Kinesis Data Stream** metrics in CloudWatch:
   - `IncomingRecords` — records written by producers
   - `GetRecords.IteratorAgeMilliseconds` — consumer lag (how far behind real-time)
   - `ReadProvisionedThroughputExceeded` — consumers hitting throughput limits

---

## 7. Important Metrics for Monitoring Kinesis

### Data Stream Metrics (CloudWatch)

| Metric | Description | Alert When |
|--------|-------------|------------|
| `IncomingRecords` | Number of records written to the stream | Sudden drop (producer failure) |
| `IncomingBytes` | Bytes written to the stream | Approaching shard write limit (1 MB/sec) |
| `GetRecords.IteratorAgeMilliseconds` | How far the consumer is behind the latest record | > 60,000 ms (1 min behind); indicates consumer cannot keep up |
| `ReadProvisionedThroughputExceeded` | Consumer read requests that were throttled | > 0; add consumers with enhanced fan-out or increase shards |
| `WriteProvisionedThroughputExceeded` | Producer write requests that were throttled | > 0; add shards or use on-demand mode |
| `PutRecord.Success` / `PutRecords.Success` | Successful writes | Drop indicates problems |

### Firehose Metrics

| Metric | Description | Alert When |
|--------|-------------|------------|
| `DeliveryToS3.Success` | Successful deliveries to S3 | Drop or zero |
| `DeliveryToS3.DataFreshness` | Age of the oldest record in the buffer | > buffer interval + margin |
| `IncomingRecords` | Records received by Firehose | Sudden drop |

### Key Alarm: Iterator Age

The single most important metric for Kinesis consumers is `GetRecords.IteratorAgeMilliseconds`. If this grows, your consumer is falling behind. Causes:

1. Consumer processing is too slow → optimize Lambda, increase memory/timeout
2. Too many consumers sharing throughput → enable enhanced fan-out
3. Shard is overloaded → split the shard
4. Spike in incoming data → scale shards or use on-demand

---

## 8. Kinesis Pricing

### Data Streams (Provisioned)

| Component | Cost |
|-----------|------|
| **Shard hour** | $0.015/shard-hour (~$10.80/shard/month) |
| **PUT payload unit** (25 KB) | $0.014 per 1M units |
| **Extended retention** (> 24h) | $0.020/shard-hour |
| **Long-term retention** (> 7 days) | $0.023/GB/month |
| **Enhanced fan-out** | $0.015/consumer-shard-hour + $0.013/GB |

### Data Streams (On-Demand)

| Component | Cost |
|-----------|------|
| **Stream hour** | $0.04/GB written |
| **Read** | $0.04/GB read |
| **Minimum** | 4 MB/sec write, 8 MB/sec read (per stream) |

### Data Firehose

| Component | Cost |
|-----------|------|
| **Data ingested** | $0.029/GB (first 500 TB/month) |
| **Format conversion** | $0.018/GB |
| **VPC delivery** | $0.01/GB + $0.01/hr per ENI |

### Data Analytics (Flink)

| Component | Cost |
|-----------|------|
| **KPU hour** | $0.11/KPU-hour |
| **Running application storage** | $0.10/GB/month |
| **Durable application storage** | $0.023/GB/month |

### Cost Tips for Our Project

- Kinesis is **not in the AWS Free Tier**.
- Use 1 shard in provisioned mode for learning (~$11/month).
- **Delete the stream when not in use** to stop charges.
- For the exam, focus on understanding cost trade-offs, not memorizing prices.

---

## 9. Security

### Encryption

| Type | Description |
|------|-------------|
| **In-transit** | TLS (HTTPS) for all API calls. Always on. |
| **At-rest (server-side)** | SSE using AWS-managed KMS key or customer-managed CMK. Enable on the stream. |

Enable server-side encryption on the stream:

```bash
aws kinesis start-stream-encryption \
  --stream-name ecommerce-order-stream \
  --encryption-type KMS \
  --key-id alias/aws/kinesis
```

### IAM Policies

Producer policy (write to stream):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "kinesis:PutRecord",
        "kinesis:PutRecords",
        "kinesis:DescribeStream"
      ],
      "Resource": "arn:aws:kinesis:us-east-1:123456789012:stream/ecommerce-order-stream"
    }
  ]
}
```

Consumer policy (read from stream):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "kinesis:GetRecords",
        "kinesis:GetShardIterator",
        "kinesis:DescribeStream",
        "kinesis:ListShards",
        "kinesis:SubscribeToShard"
      ],
      "Resource": "arn:aws:kinesis:us-east-1:123456789012:stream/ecommerce-order-stream"
    }
  ]
}
```

### VPC Endpoints

Use a **VPC Interface Endpoint** (PrivateLink) to access Kinesis from within a VPC without going through the internet. Required when producers/consumers run in private subnets.

---

## 10. Best Practices

| Practice | Why |
|----------|-----|
| **Choose a high-cardinality partition key** | Prevents hot shards. Use `order_id` or `customer_id`, not `category` (low cardinality). |
| **Monitor Iterator Age** | The best indicator of consumer health. Alert if it grows. |
| **Use enhanced fan-out for multiple consumers** | Avoids throughput contention between Lambda, Firehose, and Analytics. |
| **Enable server-side encryption** | Protects data at rest. Required for compliance. |
| **Use Firehose for S3 delivery** | Saves you from writing and maintaining a consumer for archival. |
| **Use Firehose format conversion** | Deliver Parquet to S3 directly. Reduces Athena costs and query time. |
| **Set appropriate Lambda batch size and window** | Larger batches = fewer invocations = lower cost. But adds latency. Balance based on requirements. |
| **Make consumers idempotent** | Kinesis provides at-least-once delivery. Duplicate processing can occur after failures. |
| **Use on-demand mode for unpredictable workloads** | Avoid over-provisioning or under-provisioning shards. |
| **Delete streams when not needed** | Kinesis charges per shard-hour even with zero traffic. |

---

## 11. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---------|-------------|------------|
| **Hot shard (bad partition key)** | One shard gets all traffic; throughput limit hit; records throttled | Use high-cardinality partition key. Add random suffix if needed. |
| **Not handling ProvisionedThroughputExceeded** | Producer or consumer records are lost or delayed | Implement retries with exponential backoff. Use KPL for producers. |
| **Lambda consumer timeout** | Batch is retried, causing duplicate processing | Increase Lambda timeout. Reduce batch size. Make handler idempotent. |
| **Forgetting to decode base64 in Lambda** | JSON parse fails on raw base64 string | Always `base64.b64decode(record['kinesis']['data'])`. |
| **Using KPL without KCL deaggregation** | Consumer receives aggregated records and cannot parse them | Use KCL 2.x or add the KPL deaggregation library to your consumer. |
| **Ignoring Iterator Age** | Consumer falls behind without anyone noticing. Data may expire before being processed. | Set a CloudWatch alarm on `GetRecords.IteratorAgeMilliseconds`. |
| **Firehose buffer too large** | Data appears in S3 only after a long delay | Reduce buffer size (1 MB) and interval (60 sec) for faster delivery. |
| **Not enabling encryption** | Data in the stream is not encrypted at rest | Enable SSE-KMS on the stream. |
| **Leaving streams running** | Unexpected charges (shards cost $0.015/hr each, 24/7) | Delete or scale down streams when not actively using them. |
| **Assuming exactly-once delivery** | Kinesis provides at-least-once. Duplicates can occur. | Design consumers to be idempotent (e.g., conditional writes in DynamoDB). |

---

## 12. DEA-C01 Exam Tips for Kinesis

| Scenario in Question | Answer |
|----------------------|--------|
| "Real-time data ingestion and processing" | Kinesis Data Streams |
| "Deliver streaming data to S3 with minimal code" | Kinesis Data Firehose |
| "Convert streaming JSON to Parquet for S3" | Firehose with format conversion (Glue schema) |
| "Run SQL on streaming data" | Kinesis Data Analytics (SQL) |
| "Complex stream processing with exactly-once" | Kinesis Data Analytics (Flink) / Managed Service for Apache Flink |
| "Multiple consumers on same stream" | Kinesis Data Streams with enhanced fan-out |
| "Replay data from a stream" | Kinesis Data Streams (has retention; Firehose does not) |
| "Lowest latency streaming" | Kinesis Data Streams (~200 ms) or enhanced fan-out (~70 ms) |
| "Near real-time loading to S3/Redshift" | Firehose (60-900 sec buffer) |
| "Migrate from Apache Kafka" | Amazon MSK, not Kinesis |
| "Serverless stream processing, no shard management" | Kinesis Data Streams on-demand mode |
| "Real-time dashboard / alerts" | Kinesis Data Analytics + destination (DynamoDB, Lambda, SNS) |

---

## Summary

Amazon Kinesis is the real-time streaming backbone of our pipeline:

- **Data Streams:** Ingests order events from producers. Stores them durably with configurable retention. Supports multiple consumers (Lambda, Firehose, Analytics) via shared throughput or enhanced fan-out.
- **Data Firehose:** Delivers streaming data to S3 (and other destinations) with zero consumer code. Supports Lambda transformation and Parquet format conversion. Near real-time (60+ second buffer).
- **Data Analytics:** Runs continuous SQL or Apache Flink on streaming data. Enables real-time aggregations (revenue by category, order count per minute) without writing consumer infrastructure.

For our e-commerce pipeline, the streaming architecture is: producers send orders to a Data Stream → Lambda processes records into DynamoDB for real-time analytics → Firehose archives to S3 in Parquet for Athena → Data Analytics computes real-time dashboards.

Key things to remember: partition keys determine shard assignment, Iterator Age is the critical health metric, consumers must be idempotent, and Firehose is the easiest path from stream to S3.

**Next:** `notes/10-cloudwatch-monitoring/` — monitor the entire pipeline including Kinesis metrics with CloudWatch.
