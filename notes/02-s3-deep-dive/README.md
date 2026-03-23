# Amazon S3 Deep Dive

This document covers Amazon Simple Storage Service (S3) in depth. S3 is the foundation of our e-commerce data pipeline, serving as the primary data lake with three buckets: raw (landing), processed (cleaned), and analytics (aggregated).

---

## 1. What is Amazon S3?

### Object Storage vs Block Storage vs File Storage

Understanding storage types helps clarify why S3 is the right choice for our data lake:

| Storage Type | How Data is Organized | Access Pattern | Typical Use Case |
|--------------|----------------------|----------------|------------------|
| **Block Storage** | Fixed-size blocks (e.g., 512 bytes) | Low-level block addresses | EC2 instance volumes (EBS), databases |
| **File Storage** | Hierarchical directories and files | Path-based (e.g., `/data/orders/2024/01.csv`) | NFS, shared file systems |
| **Object Storage** | Flat namespace of objects with keys | Key-based (e.g., `orders/2024/01/15/data.parquet`) | S3, data lakes, backups |

**S3 is object storage.** There are no true folders—only object keys that can contain slashes to simulate hierarchy. Each object is an immutable unit identified by a unique key within a bucket.

### S3 as a Data Lake Foundation

A data lake stores raw and processed data in its native format until needed for analytics. S3 excels here because:

- **Scalability:** Virtually unlimited storage; no capacity planning
- **Durability:** 99.999999999% (11 9's) durability—objects are replicated across multiple devices and facilities
- **Cost:** Pay only for what you store; tiered pricing for different access patterns
- **Integration:** Native integration with Lambda, Glue, Athena, EMR, and hundreds of AWS services
- **Format flexibility:** Store CSV, JSON, Parquet, ORC—whatever your pipeline produces

Our pipeline uses S3 as the single source of truth: raw data lands in S3, Lambda processes it, Glue transforms it, and Athena queries it—all without moving data out of S3.

### Why S3 is Central to Almost Every AWS Architecture

S3 appears in nearly every AWS architecture because it:

- **Decouples compute from storage:** Lambda, EC2, and Glue read/write S3 without persistent disks
- **Enables event-driven workflows:** S3 events trigger Lambda, SQS, SNS, or EventBridge
- **Serves as a data hub:** Data flows through S3 between ingestion, transformation, and analytics
- **Provides durable backup:** Versioning and cross-region replication protect against accidental deletion
- **Hosts static assets:** Websites, logs, and application data

### Key Properties

| Property | Value |
|----------|-------|
| **Durability** | 99.999999999% (11 9's)—designed for 99.99% annual durability per object |
| **Availability** | 99.99% (S3 Standard)—designed for 99.9% monthly availability |
| **Max object size** | 5 TB (single PUT); 5 GB recommended for single PUT without multipart |
| **Max PUT size (single request)** | 5 GB |
| **Request rate** | 3,500 PUT/COPY/POST/DELETE and 5,500 GET/HEAD per prefix per second |

---

## 2. Key Concepts

### Buckets

A bucket is a top-level container for objects. All objects in S3 belong to exactly one bucket.

**Naming rules:**
- 3–63 characters
- Lowercase letters, numbers, hyphens
- Must start and end with a letter or number
- No `xn--` (punycode) prefix
- Must be **globally unique** across all AWS accounts and regions

**Region-specific:** Buckets are created in a specific region. Data stays in that region unless you explicitly replicate it. For our pipeline, create all three buckets in the same region (e.g., `us-east-1`) to avoid cross-region data transfer costs.

### Objects

Each object in S3 has:

- **Key:** Unique identifier within the bucket (e.g., `raw/orders/2024/01/15/orders_001.json`)
- **Value:** The actual data (up to 5 TB)
- **Metadata:** System metadata (Content-Type, Last-Modified) and custom user metadata (key-value pairs)
- **Version ID:** If versioning is enabled, each overwrite creates a new version

### Prefixes (Folders are an Illusion)

S3 has a flat structure. The "folder" `raw/orders/2024/` is just a common prefix shared by object keys. The console displays this as a folder for convenience, but S3 does not have a folder concept. Listing with prefix `raw/orders/2024/` returns all objects whose keys start with that string.

**Why this matters for our pipeline:**
- Partitioning by date (`year=2024/month=01/day=15/`) is a naming convention, not a real hierarchy
- Athena and Glue use these prefixes for partition pruning—fewer bytes scanned, lower cost

### S3 URI Format

```
s3://bucket-name/key/path/to/object.parquet
```

Examples for our pipeline:
- `s3://shubham-ecommerce-raw/orders/2024/01/15/orders_001.json`
- `s3://shubham-ecommerce-processed/orders/year=2024/month=01/day=15/orders.parquet`
- `s3://shubham-ecommerce-analytics/daily_sales/year=2024/month=01/daily_sales.parquet`

---

## 3. Storage Classes

| Storage Class | Use Case | Availability | Min Storage Duration | Retrieval Time | Cost Tier |
|---------------|----------|--------------|----------------------|----------------|-----------|
| **S3 Standard** | Frequently accessed data | 99.99% | None | Millisecond | Highest |
| **S3 Intelligent-Tiering** | Unknown or changing access patterns | 99.9% | None | Millisecond | Auto-optimizes |
| **S3 Standard-IA** | Infrequently accessed, rapid retrieval | 99.9% | 30 days | Millisecond | Lower than Standard |
| **S3 One Zone-IA** | Infrequently accessed, single AZ acceptable | 99.5% | 30 days | Millisecond | Lower than Standard-IA |
| **S3 Glacier Instant Retrieval** | Archive, instant access when needed | 99.9% | 90 days | Millisecond | Archive tier |
| **S3 Glacier Flexible Retrieval** | Archive, retrieval in minutes to hours | 99.99% | 90 days | 1 min–12 hours | Archive tier |
| **S3 Glacier Deep Archive** | Long-term archive, rarely accessed | 99.99% | 180 days | 12–48 hours | Lowest |

### Which Class for Our Pipeline?

| Bucket | Recommended Class | Rationale |
|--------|-------------------|-----------|
| **raw** | S3 Standard or Intelligent-Tiering | New data arrives constantly; Lambda reads immediately. After processing, raw can be transitioned to IA or Glacier via lifecycle rules. |
| **processed** | S3 Standard or Intelligent-Tiering | Glue and Athena query this frequently. Keep hot for analytics. |
| **analytics** | S3 Standard or Intelligent-Tiering | Aggregated data is queried by Athena and API. Same as processed. |

**Lifecycle strategy:** Keep raw data in Standard for 30 days (active processing window), then transition to S3 Glacier Flexible Retrieval for compliance/audit. Processed and analytics buckets can stay in Standard or use Intelligent-Tiering if access patterns vary.

---

## 4. Bucket Policies and Access Control

### Bucket Policies (JSON)

Bucket policies are resource-based policies attached to a bucket. They define who can perform what actions on the bucket and its objects.

**Example: Allow a specific IAM user to read/write our raw bucket**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowPipelineUser",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::123456789012:user/pipeline-user"
      },
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket",
        "s3:DeleteObject"
      ],
      "Resource": [
        "arn:aws:s3:::shubham-ecommerce-raw",
        "arn:aws:s3:::shubham-ecommerce-raw/*"
      ]
    }
  ]
}
```

**Example: Allow Lambda to read from raw and write to processed**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "LambdaReadRaw",
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::shubham-ecommerce-raw/*",
      "Condition": {
        "ArnLike": {
          "aws:SourceArn": "arn:aws:lambda:us-east-1:123456789012:function:s3-processor"
        }
      }
    }
  ]
}
```

### ACLs (Legacy, Generally Avoid)

Access Control Lists (ACLs) are a legacy, object-level permission model. AWS recommends using bucket policies and IAM instead. ACLs are still used for a few scenarios (e.g., granting access to S3 logs for another account), but for our pipeline we rely on bucket policies and IAM roles.

### Block Public Access Settings

By default, new buckets have **Block Public Access** enabled. This prevents accidental public exposure. For our pipeline, we do not need public access—all access is via IAM roles (Lambda, Glue, Athena). Keep Block Public Access enabled.

**Settings (all should be ON for our use case):**
- Block public access to buckets and objects granted through new access control lists (ACLs)
- Block public access to buckets and objects granted through any access control lists (ACLs)
- Block public access to buckets and objects granted through new public bucket or access point policies
- Block public and cross-account access to buckets and objects through any public bucket or access point policies

### Cross-Account Access

To allow another AWS account to access your bucket, use the `Principal` with the other account's ARN:

```json
{
  "Effect": "Allow",
  "Principal": {
    "AWS": "arn:aws:iam::111122223333:root"
  },
  "Action": ["s3:GetObject"],
  "Resource": "arn:aws:s3:::shubham-ecommerce-raw/*"
}
```

The other account must also grant its users/roles permission to assume access (via IAM). Cross-account access is useful when a separate analytics team or partner needs read-only access to your data lake.

---

## 5. S3 Versioning

### What It Does

When versioning is enabled, S3 stores every version of an object. Overwriting or deleting does not remove previous versions—it creates a new version or adds a delete marker.

### Why It Matters

- **Accidental overwrites:** Restore a previous version if bad data is uploaded
- **Accidental deletes:** Remove the delete marker to "undelete" an object
- **Compliance:** Retain object history for audit requirements
- **Cross-region replication:** Versioning is required for CRR

### How to Enable It

**Console:** Bucket → Properties → Bucket Versioning → Enable

**CLI:**
```bash
aws s3api put-bucket-versioning \
  --bucket shubham-ecommerce-raw \
  --versioning-configuration Status=Enabled
```

### Cost Implications

- Every version is stored and billed. Deleting an object does not free space until all non-current versions are permanently deleted.
- Use lifecycle rules to transition non-current versions to cheaper storage or expire them after a retention period.

**For our raw bucket:** Enable versioning for safety during development. Consider a lifecycle rule to expire non-current versions after 7–30 days to control costs.

---

## 6. S3 Event Notifications

### Available Triggers

| Event Type | When Fired |
|------------|------------|
| `s3:ObjectCreated:*` | New object created (PUT, POST, COPY, multipart upload) |
| `s3:ObjectCreated:Put` | Object created via PUT |
| `s3:ObjectCreated:Post` | Object created via POST |
| `s3:ObjectCreated:Copy` | Object created via COPY |
| `s3:ObjectCreated:CompleteMultipartUpload` | Multipart upload completed |
| `s3:ObjectRemoved:*` | Object deleted (any delete) |
| `s3:ObjectRemoved:Delete` | Object deleted (non-versioned or permanent delete) |
| `s3:ObjectRemoved:DeleteMarkerCreated` | Delete marker added (versioned bucket) |

### Destinations

- **Lambda:** Invoke a function (our primary use case)
- **SQS:** Send message to a queue
- **SNS:** Publish to a topic
- **EventBridge:** Send to default event bus for complex routing

### How We Use S3 Events for Our Lambda Processor

When a new file lands in `s3://shubham-ecommerce-raw/orders/`, S3 triggers our Lambda function. Lambda reads the file, validates it, and writes cleaned data to `s3://shubham-ecommerce-processed/`.

**Configuration:**
- **Event:** `s3:ObjectCreated:*`
- **Prefix:** `orders/` (only objects under this prefix)
- **Suffix:** `.json` (optional—only JSON files)
- **Destination:** Lambda function `s3-processor`

### Example Event Notification JSON (S3 to Lambda)

```json
{
  "Records": [
    {
      "eventVersion": "2.1",
      "eventSource": "aws:s3",
      "awsRegion": "us-east-1",
      "eventTime": "2024-01-15T10:30:00.000Z",
      "eventName": "ObjectCreated:Put",
      "s3": {
        "s3SchemaVersion": "1.0",
        "configurationId": "lambda-trigger",
        "bucket": {
          "name": "shubham-ecommerce-raw",
          "arn": "arn:aws:s3:::shubham-ecommerce-raw"
        },
        "object": {
          "key": "orders/2024/01/15/orders_001.json",
          "size": 1024,
          "eTag": "d41d8cd98f00b204e9800998ecf8427e",
          "sequencer": "0A1B2C3D4E5F678901"
        }
      }
    }
  ]
}
```

Our Lambda handler receives this `event` and uses `event['Records'][0]['s3']['bucket']['name']` and `event['Records'][0]['s3']['object']['key']` to fetch and process the file.

---

## 7. S3 Lifecycle Rules

Lifecycle rules automate transitions between storage classes and object expiration.

### Transition Rules (Move Between Storage Classes)

**Example: Move raw data to Glacier after 30 days**

| Rule | When | Action |
|------|------|--------|
| Raw to Glacier | 30 days after creation | Transition to S3 Glacier Flexible Retrieval |

**Console:** Bucket → Management → Lifecycle rules → Create rule

**CLI (example):**
```json
{
  "Rules": [
    {
      "ID": "RawToGlacierAfter30Days",
      "Status": "Enabled",
      "Filter": {
        "Prefix": "orders/"
      },
      "Transitions": [
        {
          "Days": 30,
          "StorageClass": "GLACIER"
        }
      ]
    }
  ]
}
```

### Expiration Rules (Auto-Delete)

**Example: Delete temporary files after 7 days**

```json
{
  "Expiration": {
    "Days": 7
  }
}
```

**Example: Expire incomplete multipart uploads after 7 days**

```json
{
  "AbortIncompleteMultipartUpload": {
    "DaysAfterInitiation": 7
  }
}
```

### Example: Full Lifecycle for Raw Bucket

| Rule | Prefix | Transition | Expiration |
|------|--------|------------|------------|
| Raw to Glacier | `orders/` | 30 days → Glacier | — |
| Expire old versions | `orders/` | — | 90 days (non-current versions) |
| Abort incomplete uploads | (all) | — | 7 days |

---

## 8. Data Formats for Data Pipelines

| Format | Type | Compression | Schema | Best For |
|--------|------|-------------|--------|----------|
| **CSV** | Row-based | Optional (gzip) | No | Simple ingestion, human-readable |
| **JSON** | Row-based | Optional (gzip) | No (schema-on-read) | APIs, semi-structured data |
| **Parquet** | Columnar | Built-in (Snappy, GZIP) | Yes (embedded) | Analytics, Athena, Spark |
| **ORC** | Columnar | Built-in | Yes | Hive, Spark (less common on AWS) |

### Why Parquet is King for Analytics

- **Columnar:** Only read columns you need—Athena scans fewer bytes, lower cost
- **Compressed:** Snappy/GZIP reduces storage and scan size
- **Schema embedded:** No separate schema registry; Athena infers types
- **Predicate pushdown:** Athena can skip row groups that don't match filters
- **Partition-friendly:** Works well with Hive-style partitioning (`year=2024/month=01/`)

### Format Choice for Our Pipeline

| Stage | Format | Rationale |
|-------|--------|-----------|
| **Raw** | JSON | Data generator produces JSON; easy to validate and debug |
| **Processed** | Parquet | Glue converts to Parquet for Athena; columnar = cheaper queries |
| **Analytics** | Parquet | Aggregated tables in Parquet; same benefits as processed |

### How Format Affects Athena Query Costs

Athena charges $5 per TB scanned. Parquet with Snappy can reduce scan size by 10–100x compared to CSV. For a 1 GB CSV file, Athena might scan 1 GB ($0.005). The same data in Parquet might be 100 MB ($0.0005)—10x cheaper, and columnar means you often scan only a fraction of columns.

---

## 9. Console Walkthrough: Setting Up Our Pipeline Buckets

### Step 1: Create the Raw Bucket

1. Open **S3** in the AWS Console
2. Click **Create bucket**
3. **Bucket name:** `your-name-ecommerce-raw` (e.g., `shubham-ecommerce-raw`)
4. **Region:** Choose your region (e.g., `us-east-1`)
5. **Block Public Access:** Keep all four options checked
6. **Bucket Versioning:** Enable
7. **Default encryption:** Enable (SSE-S3)
8. Click **Create bucket**

### Step 2: Create the Processed Bucket

1. Click **Create bucket**
2. **Bucket name:** `your-name-ecommerce-processed`
3. **Region:** Same as raw
4. **Block Public Access:** Keep all checked
5. **Bucket Versioning:** Optional (enable if you want version history)
6. **Default encryption:** Enable (SSE-S3)
7. Click **Create bucket**

### Step 3: Create the Analytics Bucket

1. Click **Create bucket**
2. **Bucket name:** `your-name-ecommerce-analytics`
3. **Region:** Same as raw
4. **Block Public Access:** Keep all checked
5. **Bucket Versioning:** Optional
6. **Default encryption:** Enable (SSE-S3)
7. Click **Create bucket**

### Step 4: Enable Versioning on Raw Bucket (if not done in Step 1)

1. Click the raw bucket name
2. Go to **Properties** tab
3. **Bucket Versioning** → Edit → Enable → Save changes

### Step 5: Set Up Event Notification for Lambda Trigger

1. Click the raw bucket name
2. Go to **Properties** tab
3. Scroll to **Event notifications** → Create event notification
4. **Event name:** `lambda-processor-trigger`
5. **Event types:** Select `All object create events` (or only `Put` if you prefer)
6. **Prefix:** `orders/` (optional—limits to objects under this prefix)
7. **Suffix:** `.json` (optional—only JSON files)
8. **Destination:** Lambda function → Select your `s3-processor` function
9. Click **Save changes**

**Note:** Lambda must have permission to be invoked by S3. Add a resource-based policy to the Lambda function allowing `s3.amazonaws.com` to invoke it (or use the console's automatic prompt to add permissions when creating the notification).

---

## 10. Working with S3 using Python (boto3)

### Installing boto3

```bash
pip install boto3
```

Or add to `requirements.txt`:
```
boto3>=1.28.0
```

### Creating a Bucket

```python
import boto3

s3 = boto3.client('s3', region_name='us-east-1')

bucket_name = 'shubham-ecommerce-raw'
s3.create_bucket(
    Bucket=bucket_name,
    CreateBucketConfiguration={'LocationConstraint': 'us-east-1'}
)
# Note: us-east-1 is the default; omit LocationConstraint for us-east-1
```

### Uploading Files

**put_object (low-level, for small files or when you need control):**

```python
s3.put_object(
    Bucket='shubham-ecommerce-raw',
    Key='orders/2024/01/15/orders_001.json',
    Body=json.dumps(order_data).encode('utf-8'),
    ContentType='application/json'
)
```

**upload_file (high-level, handles multipart for large files):**

```python
s3.upload_file(
    Filename='local_orders.json',
    Bucket='shubham-ecommerce-raw',
    Key='orders/2024/01/15/orders_001.json',
    ExtraArgs={'ContentType': 'application/json'}
)
```

### Downloading Files

```python
# Download to file
s3.download_file(
    Bucket='shubham-ecommerce-raw',
    Key='orders/2024/01/15/orders_001.json',
    Filename='downloaded_orders.json'
)

# Get object as bytes (for in-memory processing)
response = s3.get_object(
    Bucket='shubham-ecommerce-raw',
    Key='orders/2024/01/15/orders_001.json'
)
data = response['Body'].read().decode('utf-8')
```

### Listing Objects

```python
# List objects (returns up to 1000 per call)
response = s3.list_objects_v2(
    Bucket='shubham-ecommerce-raw',
    Prefix='orders/2024/01/',
    MaxKeys=100
)

for obj in response.get('Contents', []):
    print(obj['Key'], obj['Size'], obj['LastModified'])
```

**Handling pagination (>1000 objects):**

```python
paginator = s3.get_paginator('list_objects_v2')
for page in paginator.paginate(Bucket='shubham-ecommerce-raw', Prefix='orders/'):
    for obj in page.get('Contents', []):
        print(obj['Key'])
```

### Deleting Objects

```python
# Delete single object
s3.delete_object(
    Bucket='shubham-ecommerce-raw',
    Key='orders/2024/01/15/orders_001.json'
)

# Delete multiple objects
s3.delete_objects(
    Bucket='shubham-ecommerce-raw',
    Delete={
        'Objects': [
            {'Key': 'orders/2024/01/15/orders_001.json'},
            {'Key': 'orders/2024/01/15/orders_002.json'}
        ]
    }
)
```

### Complete Example: Upload from Data Generator

```python
import boto3
import json
from datetime import datetime

s3 = boto3.client('s3')
bucket = 'shubham-ecommerce-raw'

def upload_order(order: dict) -> str:
    date = datetime.now()
    key = f"orders/{date.year}/{date.month:02d}/{date.day:02d}/order_{order['order_id']}.json"
    s3.put_object(
        Bucket=bucket,
        Key=key,
        Body=json.dumps(order).encode('utf-8'),
        ContentType='application/json'
    )
    return f"s3://{bucket}/{key}"
```

---

## 11. Working with S3 using AWS CLI

### Common Commands

| Command | Purpose |
|---------|---------|
| `aws s3 mb s3://bucket-name` | Make bucket (create) |
| `aws s3 rb s3://bucket-name` | Remove bucket (delete; must be empty) |
| `aws s3 cp local-file s3://bucket/key` | Copy file to S3 |
| `aws s3 cp s3://bucket/key local-file` | Copy file from S3 |
| `aws s3 ls s3://bucket/` | List objects |
| `aws s3 rm s3://bucket/key` | Remove object |
| `aws s3 sync local-dir s3://bucket/prefix/` | Sync directory to S3 |
| `aws s3 sync s3://bucket/prefix/ local-dir` | Sync S3 to local |

### Examples for Our Pipeline

**Create buckets:**
```bash
aws s3 mb s3://shubham-ecommerce-raw --region us-east-1
aws s3 mb s3://shubham-ecommerce-processed --region us-east-1
aws s3 mb s3://shubham-ecommerce-analytics --region us-east-1
```

**Upload generated orders:**
```bash
aws s3 cp orders_2024-01-15.json s3://shubham-ecommerce-raw/orders/2024/01/15/orders_batch.json
```

**Sync local data directory to raw bucket:**
```bash
aws s3 sync ./data/orders/ s3://shubham-ecommerce-raw/orders/ --exclude "*.tmp"
```

**List objects in raw bucket:**
```bash
aws s3 ls s3://shubham-ecommerce-raw/orders/ --recursive --human-readable
```

**Copy from raw to processed (e.g., after manual validation):**
```bash
aws s3 cp s3://shubham-ecommerce-raw/orders/2024/01/15/orders.json \
  s3://shubham-ecommerce-processed/orders/year=2024/month=01/day=15/orders.parquet
```

**Remove test data:**
```bash
aws s3 rm s3://shubham-ecommerce-raw/orders/2024/01/15/ --recursive
```

---

## 12. Best Practices

### Naming Conventions for Data Lake Prefixes

Use Hive-style partitioning for Athena and Glue compatibility:

```
bucket/table_name/year=2024/month=01/day=15/file.parquet
```

**Benefits:**
- Athena can partition prune: `WHERE year=2024 AND month=01` skips other partitions
- Glue crawler discovers partitions automatically
- Clear, sortable structure

**For our pipeline:**
- Raw: `orders/2024/01/15/orders_001.json` (simple date path)
- Processed: `orders/year=2024/month=01/day=15/orders.parquet` (Hive-style)
- Analytics: `daily_sales/year=2024/month=01/daily_sales.parquet`

### Cost Optimization Tips

| Tip | Action |
|-----|--------|
| Use lifecycle rules | Transition infrequently accessed data to IA or Glacier |
| Choose the right storage class | Standard for hot data; Intelligent-Tiering for unknown patterns |
| Compress data | Parquet with Snappy reduces storage and Athena scan costs |
| Use prefixes wisely | Avoid too many objects under one prefix (limits request rate per prefix) |
| Enable request metrics | Identify expensive prefixes; consider partitioning |
| Delete incomplete multipart uploads | Lifecycle rule to abort after 7 days |

### Security Checklist

- [ ] Block Public Access enabled on all buckets
- [ ] Bucket policies restrict access to known principals (IAM roles/users)
- [ ] Default encryption (SSE-S3) enabled
- [ ] Versioning on raw bucket for recoverability
- [ ] IAM roles for Lambda/Glue use least-privilege (specific buckets, specific actions)
- [ ] Enable access logging if audit trail is required (logs to another bucket)
- [ ] Consider VPC endpoints for S3 if accessing from VPC (no internet egress)

---

## 13. Common Pitfalls

### Forgetting to Handle Pagination for Listing

`list_objects_v2` returns at most 1000 objects. If your bucket has more, you must use `ContinuationToken` or the paginator.

**Wrong:**
```python
response = s3.list_objects_v2(Bucket=bucket, Prefix='orders/')
# Only gets first 1000
```

**Right:**
```python
paginator = s3.get_paginator('list_objects_v2')
for page in paginator.paginate(Bucket=bucket, Prefix='orders/'):
    for obj in page.get('Contents', []):
        process(obj)
```

### Public Bucket Misconfigurations

Accidentally making a bucket public is a common security incident. Always:
- Keep Block Public Access ON
- Avoid `"Effect": "Allow"` with `"Principal": "*"` in bucket policies
- Review bucket policies before deploying

### Not Using Multipart Upload for Large Files

Single PUT is limited to 5 GB. For larger files, use multipart upload. The high-level `upload_file` in boto3 uses multipart automatically for files > 8 MB. For `put_object`, you must implement multipart yourself for files > 5 GB.

### Region Mismatch Issues

- Buckets are region-specific. Lambda, Glue, and Athena must be in the same region (or have cross-region access configured) to avoid latency and data transfer costs.
- `us-east-1` does not use `LocationConstraint` in `CreateBucketConfiguration`; other regions do.
- Cross-region data transfer is billed—keep everything in one region for our pipeline.

---

## Next Steps

With S3 buckets created and configured, proceed to:
- **03-iam-and-security:** Configure IAM roles for Lambda and Glue to access these buckets
- **04-lambda-serverless:** Build the S3-triggered Lambda processor that validates and transforms raw data
