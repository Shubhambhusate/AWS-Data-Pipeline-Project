# Lambda and Serverless Computing

This document covers AWS Lambda and serverless computing in depth. Lambda is the core compute layer for our e-commerce data pipeline: it processes raw data when it lands in S3, serves analytics via API Gateway, and consumes real-time events from Kinesis. Understanding Lambda's execution model, triggers, and best practices is essential for building reliable, cost-effective serverless applications.

---

## 1. What is Serverless Computing?

### Traditional Servers vs Serverless

| Aspect | Traditional (EC2, on-prem) | Serverless (Lambda) |
|--------|----------------------------|---------------------|
| **Provisioning** | You provision and manage servers | No servers to provision; AWS manages infrastructure |
| **Scaling** | Manual or auto-scaling groups; you define min/max instances | Automatic; scales from 0 to thousands of invocations |
| **Pricing** | Pay for uptime (hours, regardless of traffic) | Pay per invocation and compute time (GB-seconds) |
| **Maintenance** | OS patches, security updates, capacity planning | AWS handles runtime, patches, and capacity |
| **Idle cost** | Servers cost money even when idle | No cost when no requests |

### Key Characteristics of Serverless

- **No servers to manage:** You deploy code; AWS runs it. No SSH, no load balancer configuration, no instance types to choose.
- **Auto-scaling:** Lambda scales automatically with incoming requests. One request or one million—no configuration change needed.
- **Pay-per-invocation:** You pay only when your code runs. No charge for idle time.
- **Event-driven:** Functions are triggered by events (S3 upload, API call, Kinesis record, etc.), not by long-running processes.

### Serverless != No Servers

The name is misleading. Servers *do* exist—AWS runs your code on their infrastructure. "Serverless" means *you* do not manage servers. The operational burden shifts from you to AWS. You focus on business logic; AWS handles provisioning, scaling, availability, and maintenance.

### AWS Serverless Services Beyond Lambda

| Service | Role | Serverless? |
|---------|------|-------------|
| **Lambda** | Compute (run code) | Yes |
| **API Gateway** | HTTP APIs, request routing | Yes |
| **S3** | Object storage | Yes |
| **DynamoDB** | NoSQL database | Yes |
| **SQS** | Message queues | Yes |
| **SNS** | Pub/sub notifications | Yes |
| **Kinesis** | Streaming data | Yes |
| **EventBridge** | Event bus, scheduled rules | Yes |
| **Fargate** | Run containers without managing EC2 | Yes (container serverless) |
| **Aurora Serverless** | Auto-scaling relational database | Yes |

Our pipeline uses Lambda with S3, API Gateway, DynamoDB, and Kinesis—all serverless building blocks.

---

## 2. What is AWS Lambda?

### Function-as-a-Service (FaaS)

Lambda is AWS's **Function-as-a-Service** offering. You write a function (a block of code with a single entry point), upload it, and AWS executes it when triggered. You do not deploy a full application or manage a runtime process—just the function.

### Event-Driven Execution Model

Lambda functions do not run continuously. They are invoked in response to events:

- **S3:** A file is uploaded to a bucket.
- **API Gateway:** An HTTP request hits your API.
- **Kinesis:** A record arrives in a stream.
- **SQS:** A message lands in a queue.
- **CloudWatch Events:** A scheduled time is reached.

Each event triggers one or more invocations. Lambda spins up execution environments as needed, runs your code, and shuts down when done.

### Supported Runtimes

| Runtime | Version | Use Case |
|---------|---------|----------|
| Python | 3.12, 3.11, 3.10 | Our pipeline; data processing, APIs |
| Node.js | 20.x, 18.x | APIs, lightweight processing |
| Java | 21, 17, 11 | Enterprise, high-throughput |
| Go | 1.x | Low cold start, high performance |
| .NET | 8, 6 | C# / .NET workloads |
| Ruby | 3.2 | Scripting, web apps |
| Custom | Any | Bring your own runtime (container) |

We use **Python 3.12** for all three Lambda functions in our pipeline.

### Key Limits (as of 2024)

| Limit | Value | Notes |
|-------|-------|-------|
| **Timeout** | 15 minutes max | Default is 3 seconds—often too short for S3 processing |
| **Memory** | 128 MB to 10,240 MB | More memory = more CPU; affects cost |
| **Deployment package** | 50 MB (zipped), 250 MB (unzipped) | Use layers for large dependencies |
| **/tmp storage** | 512 MB to 10,240 MB | Ephemeral; cleared between invocations |
| **Environment variables** | 4 KB total | Use Secrets Manager for large config |
| **Concurrent executions** | 1,000 default per region | Can request increase |

### Lambda Pricing

- **Requests:** $0.20 per 1 million requests.
- **Duration:** $0.0000166667 per GB-second (billed in 1 ms increments).
- **Free tier (monthly):** 1 million requests and 400,000 GB-seconds.

Example: 1 million invocations at 256 MB memory, 200 ms each:
- Requests: 1M * $0.20/1M = $0.20
- Duration: 1M * 0.2 s * 0.25 GB * $0.0000166667 ≈ $0.83
- Total: ~$1.03 (within free tier for many workloads).

---

## 3. Lambda Function Anatomy

### Handler Function: The Entry Point

Every Lambda function has a **handler**—the function AWS invokes. The format is `filename.function_name` (e.g., `lambda_function.handler`).

```python
# lambda_function.py
def handler(event, context):
    # event: data from the trigger (S3, API Gateway, etc.)
    # context: runtime information
    return {"statusCode": 200, "body": "OK"}
```

### The `event` Object

The `event` contains the payload from whatever triggered the function. Its structure varies by trigger:

| Trigger | Event Structure |
|---------|-----------------|
| S3 | `{"Records": [{"s3": {"bucket": {...}, "object": {...}}]}` |
| API Gateway | `{"httpMethod": "GET", "path": "/orders", "body": "...", ...}` |
| Kinesis | `{"Records": [{"kinesis": {"data": "base64..."}, ...}]}` |
| SQS | `{"Records": [{"body": "...", "messageId": "..."}]}` |

Always inspect the event structure for your trigger before writing logic.

### The `context` Object

The `context` provides runtime information:

| Attribute | Description |
|-----------|-------------|
| `context.function_name` | Name of the Lambda function |
| `context.function_version` | Version (e.g., `$LATEST`) |
| `context.memory_limit_in_mb` | Allocated memory |
| `context.aws_request_id` | Unique ID for this invocation |
| `context.get_remaining_time_in_millis()` | Milliseconds left before timeout |
| `context.invoked_function_arn` | ARN of the function |

Use `get_remaining_time_in_millis()` to avoid timeouts when doing long-running work.

### Return Values

- **API Gateway:** Return `{"statusCode": 200, "body": "..."}` (or similar) for HTTP responses.
- **S3, Kinesis, SQS:** Return value is often ignored; success/failure is determined by whether the function raises an exception.
- **Synchronous invocation:** Caller receives the return value.
- **Asynchronous invocation:** Return value is discarded.

### Minimal Python Lambda Function (Detailed Comments)

```python
"""
Minimal Lambda function with detailed comments.
Handler: lambda_function.handler
"""

import json
import logging

# Configure logging - output goes to CloudWatch Logs
logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    """
    Lambda handler - the entry point AWS invokes.
    
    Args:
        event: Trigger-specific payload. Structure depends on the event source.
        context: LambdaContext object with runtime info (function name, memory, etc.)
    
    Returns:
        Dict or any JSON-serializable value. For API Gateway, use statusCode + body.
    """
    # Log the incoming event (useful for debugging; redact sensitive data in production)
    logger.info("Received event: %s", json.dumps(event, default=str))
    
    # Access context metadata
    logger.info("Function: %s, Request ID: %s", context.function_name, context.aws_request_id)
    
    # Check remaining time (useful for long-running operations)
    remaining_ms = context.get_remaining_time_in_millis()
    logger.info("Remaining time: %d ms", remaining_ms)
    
    # Process the event based on trigger type
    # For a generic handler, you might branch on event keys
    if "Records" in event:
        # S3, Kinesis, SQS, DynamoDB Streams all use Records
        for record in event["Records"]:
            process_record(record)
    else:
        # API Gateway, direct invoke, etc.
        process_direct_invoke(event)
    
    # Return a result (format depends on trigger)
    return {"status": "success", "processed": len(event.get("Records", [1]))}


def process_record(record):
    """Process a single record from event source."""
    logger.info("Processing record: %s", record.get("eventSource", "unknown"))


def process_direct_invoke(event):
    """Process a direct invocation (e.g., test event)."""
    logger.info("Direct invoke with keys: %s", list(event.keys()))
```

---

## 4. Lambda Execution Model (Important!)

### Cold Starts vs Warm Starts

| Type | What Happens | Latency |
|------|--------------|---------|
| **Cold start** | Lambda creates a new execution environment: loads runtime, your code, runs global/import code. Then invokes handler. | Higher (100 ms to several seconds) |
| **Warm start** | Lambda reuses an existing execution environment. Handler runs immediately. | Lower (typically &lt; 10 ms) |

Cold starts occur when:
- No recent invocations (environment was shut down)
- Concurrency increases (new environments needed)
- Function code or config changes (new version)

### Execution Environment Lifecycle

```
INIT  -->  INVOKE  -->  (idle)  -->  INVOKE  -->  ...  -->  SHUTDOWN
  |           |                         |
  |           |                         +-- Reused for subsequent invocations
  |           +-- Your handler runs
  +-- Runtime starts, imports run, global code executes
```

1. **INIT:** AWS provisions an execution environment, loads the runtime (e.g., Python), runs your code's imports and module-level statements.
2. **INVOKE:** Your handler is called with the event and context.
3. **Idle:** If another request arrives soon, the same environment is reused (warm start).
4. **SHUTDOWN:** After a period of inactivity (minutes), the environment is terminated.

### Variables Outside the Handler Persist

Code at module level runs once per environment and persists across invocations:

```python
import boto3

# This runs once per cold start; the client is reused for warm invocations
s3_client = boto3.client("s3")


def handler(event, context):
    # s3_client is already initialized - no need to create it here
    response = s3_client.list_objects_v2(Bucket="my-bucket", MaxKeys=10)
    return response
```

### Connection Pooling Pattern

Reuse expensive resources (boto3 clients, HTTP connections, etc.) by initializing them outside the handler:

```python
import boto3
import os

# Initialize once; reused across warm invocations
s3_client = boto3.client("s3")
dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ.get("ANALYTICS_TABLE", "ecommerce-analytics"))


def handler(event, context):
    # table is already initialized - no connection overhead
    response = table.scan(Limit=100)
    return {"items": response["Items"]}
```

**Important:** boto3 clients are thread-safe and connection-pooled internally. Creating them once is a best practice.

### Cold Start Optimization Strategies

1. **Minimize deployment package size:** Fewer dependencies = faster cold start.
2. **Use Lambda layers:** Put large dependencies in layers; they're cached and reused.
3. **Use Provisioned Concurrency:** Pre-warm a fixed number of environments (adds cost).
4. **Choose a smaller runtime:** Python is generally faster to cold start than Java.
5. **Use ARM (Graviton2):** Often 20% cheaper and faster cold starts.
6. **Lazy load heavy imports:** Import inside the handler if a module is rarely used.

---

## 5. Lambda Triggers and Event Sources

### Common Triggers and Use Cases

| Trigger | Use Case | Our Pipeline |
|---------|----------|--------------|
| **S3** | Process files when uploaded | Primary: raw data lands, Lambda validates and writes to processed bucket |
| **API Gateway** | HTTP API backend | Serves analytics from DynamoDB |
| **Kinesis** | Process streaming records | Consumes order stream, writes to DynamoDB |
| **DynamoDB Streams** | React to table changes | Could trigger sync to other systems |
| **SQS** | Process messages from queue | Decouple producers and consumers |
| **SNS** | React to notifications | Fan-out, email triggers |
| **EventBridge** | Scheduled or event-driven | Cron jobs, cross-service events |

### S3 Event Structure (Our Primary Trigger)

When a file is uploaded to our raw bucket, S3 sends this structure to Lambda:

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

**Key fields for our S3 processor:**
- `event['Records'][0]['s3']['bucket']['name']` → bucket name
- `event['Records'][0]['s3']['object']['key']` → object key (path)

S3 can batch up to 10,000 records in a single invocation (for high-throughput buckets). Our processor should loop over `event['Records']`.

### API Gateway Event Structure (Our API Trigger)

When a request hits our API Gateway endpoint:

```json
{
  "resource": "/analytics/daily",
  "path": "/analytics/daily",
  "httpMethod": "GET",
  "headers": {
    "Accept": "*/*",
    "Host": "abc123.execute-api.us-east-1.amazonaws.com"
  },
  "queryStringParameters": {
    "date": "2024-01-15"
  },
  "pathParameters": null,
  "stageVariables": null,
  "requestContext": {
    "requestId": "abc-123",
    "stage": "prod",
    "identity": {
      "sourceIp": "1.2.3.4"
    }
  },
  "body": null,
  "isBase64Encoded": false
}
```

**Key fields for our API handler:**
- `event['httpMethod']` → GET, POST, etc.
- `event['path']` → URL path
- `event['queryStringParameters']` → Query params (e.g., `?date=2024-01-15`)
- `event['body']` → Request body (for POST)

Response format for API Gateway:

```python
return {
    "statusCode": 200,
    "headers": {"Content-Type": "application/json"},
    "body": json.dumps({"orders": 150, "revenue": 45000})
}
```

### Kinesis Event Structure (Our Streaming Trigger)

When Lambda is triggered by a Kinesis stream:

```json
{
  "Records": [
    {
      "kinesis": {
        "kinesisSchemaVersion": "1.0",
        "partitionKey": "order-123",
        "sequenceNumber": "495903824714937182773837463773837463773837463",
        "data": "eyJvcmRlcl9pZCI6IjEyMyIsInJldmVudWUiOjE1MH0=",
        "approximateArrivalTimestamp": 1609459200.0
      },
      "eventSource": "aws:kinesis",
      "eventVersion": "1.0",
      "eventID": "shardId-000000000000:495903824714937182773837463773837463773837463",
      "eventName": "aws:kinesis:record",
      "invokeIdentityArn": "arn:aws:iam::123456789012:role/ecommerce-lambda-kinesis-role",
      "awsRegion": "us-east-1",
      "eventSourceARN": "arn:aws:kinesis:us-east-1:123456789012:stream/ecommerce-orders"
    }
  ]
}
```

**Key fields for our Kinesis consumer:**
- `record['kinesis']['data']` → Base64-encoded payload (decode with `base64.b64decode`)
- `record['kinesis']['partitionKey']` → Partition key
- `record['kinesis']['sequenceNumber']` → For checkpointing

```python
import base64
import json

for record in event["Records"]:
    payload = base64.b64decode(record["kinesis"]["data"]).decode("utf-8")
    data = json.loads(payload)
    # Process data (e.g., write to DynamoDB)
```

---

## 6. Lambda Layers

### What Are Lambda Layers?

Layers are a way to package **shared code and dependencies** separately from your function code. Multiple functions can attach the same layer, reducing duplication and deployment package size.

### When to Use Layers

- **Common libraries:** pandas, requests, boto3 (though boto3 is provided by default)
- **Large dependencies:** numpy, scipy—avoid bloating every function's package
- **Shared utilities:** Custom modules used by multiple Lambdas
- **Runtime extensions:** Custom runtimes, binaries

### How to Create and Attach a Layer

**1. Create a layer package (directory structure for Python):**

```
python/
  pandas/
  numpy/
  (or) your_module/
```

Zip the contents (not the folder itself): `zip -r layer.zip python/`

**2. Create the layer in AWS:**

```bash
aws lambda publish-layer-version \
  --layer-name ecommerce-dependencies \
  --description "pandas, numpy for e-commerce pipeline" \
  --zip-file fileb://layer.zip \
  --compatible-runtimes python3.12 python3.11
```

**3. Attach to function:**

Console: Function → Layers → Add layer → Choose "ecommerce-dependencies"

CLI:

```bash
aws lambda update-function-configuration \
  --function-name ecommerce-s3-processor \
  --layers arn:aws:lambda:us-east-1:ACCOUNT_ID:layer:ecommerce-dependencies:1
```

### Size Limits

| Component | Limit |
|-----------|-------|
| Deployment package (zipped) | 50 MB |
| Deployment package (unzipped) | 250 MB |
| All layers combined (unzipped) | 250 MB |
| Total (function + layers) | 250 MB unzipped |

---

## 7. Environment Variables and Configuration

### Setting Environment Variables

In the Lambda console: Function → Configuration → Environment variables → Edit

Via CLI:

```bash
aws lambda update-function-configuration \
  --function-name ecommerce-s3-processor \
  --environment "Variables={PROCESSED_BUCKET=shubham-ecommerce-processed,RAW_BUCKET=shubham-ecommerce-raw}"
```

### Using Them in Code

```python
import os

RAW_BUCKET = os.environ.get("RAW_BUCKET", "shubham-ecommerce-raw")
PROCESSED_BUCKET = os.environ.get("PROCESSED_BUCKET", "shubham-ecommerce-processed")
ANALYTICS_TABLE = os.environ["ANALYTICS_TABLE"]  # Required; KeyError if missing
```

### Encrypting Sensitive Values with KMS

For secrets (API keys, DB passwords):

1. Create a KMS key (or use default `aws/lambda`).
2. Enable encryption for environment variables in the Lambda config.
3. Lambda uses the key to encrypt at rest; your code reads decrypted values at runtime.

For highly sensitive data, prefer **AWS Secrets Manager** or **SSM Parameter Store** and fetch at runtime (with caching to avoid repeated API calls).

### Best Practice: Never Hardcode Credentials

- Use IAM roles for Lambda (execution role).
- Use environment variables for non-secret config (bucket names, table names).
- Use Secrets Manager or Parameter Store for passwords, API keys.
- Never commit credentials to version control.

---

## 8. Lambda Permissions (IAM Roles)

### Execution Role (What Lambda Can Access)

The **execution role** is assumed by Lambda when it runs. It defines what AWS resources the function can access (S3, DynamoDB, Kinesis, etc.).

Our pipeline uses three roles (created in `notes/03-iam-and-security`):

| Function | Role | Permissions |
|----------|------|-------------|
| S3 processor | `ecommerce-lambda-s3-role` | Read raw bucket, write processed bucket, CloudWatch Logs |
| API handler | `ecommerce-lambda-api-role` | Read DynamoDB analytics table, CloudWatch Logs |
| Kinesis consumer | `ecommerce-lambda-kinesis-role` | Read Kinesis stream, write DynamoDB, CloudWatch Logs |

Policy files in `configs/iam-policies/`:
- `lambda-s3-processor-policy.json`
- `lambda-api-handler-policy.json`
- `lambda-kinesis-consumer-policy.json`

### Resource-Based Policy (Who Can Invoke Lambda)

The **resource-based policy** controls *who* can invoke the function. When S3, API Gateway, or Kinesis triggers Lambda, AWS adds a permission like:

```
Principal: s3.amazonaws.com
Action: lambda:InvokeFunction
Condition: SourceArn matches our bucket
```

This is configured when you add the trigger. Without it, S3 would get "Access Denied" when trying to invoke Lambda.

### Connection to IAM Notes

See `notes/03-iam-and-security/README.md` for:
- How to create the execution roles
- Trust policies (lambda.amazonaws.com)
- Attaching custom policies
- Least-privilege examples

---

## 9. Error Handling and Retries

### Synchronous Invocation

When Lambda is invoked **synchronously** (e.g., API Gateway, CLI `invoke`), the caller receives the response or error immediately. No automatic retries. The caller must handle retries if needed.

### Asynchronous Invocation

When Lambda is invoked **asynchronously** (e.g., S3, SNS, EventBridge), AWS retries failed invocations:
- **Default:** 2 retries (3 total attempts).
- **Configurable:** Set retry attempts (0–2) and choose a **Dead Letter Queue (DLQ)** for failed events.

### Event Source Mapping (Kinesis, SQS, DynamoDB Streams)

For **stream-based** triggers (Kinesis, SQS, DynamoDB Streams), Lambda uses **event source mappings**. Behavior:
- Lambda processes records in batches.
- If the function returns successfully, the batch is considered processed; records are not retried.
- If the function throws an error, Lambda retries the *entire batch* until:
  - Success, or
  - Record expires (Kinesis: 24–168 hours; SQS: visibility timeout + retries).
- Partial batch failure: with Kinesis, you can use **bisect on error** to isolate failing records.

### Dead Letter Queues (DLQ)

For asynchronous invocations, you can send failed events to an SQS queue or SNS topic:

1. Create an SQS queue (or SNS topic).
2. In Lambda config: Asynchronous invocation → Configure → Dead letter queue → Select queue.
3. Failed events (after all retries) are sent to the DLQ for inspection and manual replay.

### Best Practice: Make Functions Idempotent

Because retries can deliver the same event multiple times, design for **idempotency**:
- Use a unique key (e.g., order_id) to avoid duplicate writes.
- Check if a record was already processed before writing.
- Use conditional writes in DynamoDB (`ConditionExpression`).

---

## 10. Logging and Monitoring

### CloudWatch Logs

Every `print()` or `logging` statement goes to **CloudWatch Logs**. Lambda creates a log group per function: `/aws/lambda/ecommerce-s3-processor`.

- **Log stream:** One per execution environment (reused across warm invocations).
- **Retention:** Default is "never expire"; set retention to control cost.

### CloudWatch Metrics

Lambda publishes metrics automatically:

| Metric | Description |
|--------|-------------|
| Invocations | Number of invocations |
| Errors | Invocations that result in an error |
| Duration | Execution time (ms) |
| Throttles | Invocations throttled due to concurrency limits |
| ConcurrentExecutions | Number of concurrent executions |
| DeadLetterErrors | Failures sending to DLQ |

Use these for alarms (e.g., alert when Errors &gt; 0 or Duration &gt; 5000 ms).

### Structured Logging with Python

```python
import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def handler(event, context):
    logger.info(
        json.dumps({
            "event": "processing_started",
            "request_id": context.aws_request_id,
            "bucket": event.get("Records", [{}])[0].get("s3", {}).get("bucket", {}).get("name"),
            "key": event.get("Records", [{}])[0].get("s3", {}).get("object", {}).get("key"),
        })
    )
    # ... process ...
    logger.info(json.dumps({"event": "processing_completed", "request_id": context.aws_request_id}))
```

Structured logs (JSON) are easier to query in CloudWatch Logs Insights.

### X-Ray Tracing

Enable **AWS X-Ray** for distributed tracing:
- Function config → Monitoring and operations tools → Enable active tracing
- X-Ray records traces for each invocation and downstream calls (S3, DynamoDB, etc.)
- Useful for debugging latency and failures across services

---

## 11. Console Walkthrough: Creating Our S3 Processor Lambda

### Step 1: Create Function

1. Go to **AWS Lambda** console (us-east-1 or your region).
2. Click **Create function**.
3. Choose **Author from scratch**.

### Step 2: Basic Configuration

- **Function name:** `ecommerce-s3-processor`
- **Runtime:** Python 3.12
- **Architecture:** x86_64 (or arm64 for Graviton2)
- **Execution role:** Use an existing role → Select `ecommerce-lambda-s3-role` (created in `notes/03-iam-and-security`)

Click **Create function**.

### Step 3: Handler Code

In the **Code** tab, replace the default handler with:

```python
import json
import logging
import boto3
import os

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client("s3")
RAW_BUCKET = os.environ.get("RAW_BUCKET", "shubham-ecommerce-raw")
PROCESSED_BUCKET = os.environ.get("PROCESSED_BUCKET", "shubham-ecommerce-processed")


def handler(event, context):
    """Process S3 objects from raw bucket, write to processed bucket."""
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = record["s3"]["object"]["key"]
        logger.info("Processing s3://%s/%s", bucket, key)
        try:
            obj = s3_client.get_object(Bucket=bucket, Key=key)
            content = obj["Body"].read().decode("utf-8")
            # Simple pass-through for now; add validation/transformation as needed
            processed_key = key.replace("raw", "processed", 1) if "raw" in key else key
            s3_client.put_object(
                Bucket=PROCESSED_BUCKET,
                Key=processed_key,
                Body=content,
                ContentType=obj.get("ContentType", "application/octet-stream"),
            )
            logger.info("Wrote to s3://%s/%s", PROCESSED_BUCKET, processed_key)
        except Exception as e:
            logger.exception("Failed to process s3://%s/%s: %s", bucket, key, e)
            raise
    return {"statusCode": 200, "processed": len(event["Records"])}
```

Click **Deploy**.

### Step 4: Environment Variables

1. Go to **Configuration** → **Environment variables** → **Edit**.
2. Add:
   - `RAW_BUCKET` = `shubham-ecommerce-raw`
   - `PROCESSED_BUCKET` = `shubham-ecommerce-processed`
3. Save.

### Step 5: Timeout and Memory

1. **Configuration** → **General configuration** → **Edit**.
2. **Timeout:** 1 minute (60 seconds). Default 3 seconds is too short for S3 processing.
3. **Memory:** 256 MB.
4. Save.

### Step 6: Add S3 Trigger

1. **Configuration** → **Triggers** → **Add trigger**.
2. **Source:** S3.
3. **Bucket:** `shubham-ecommerce-raw`.
4. **Event types:** All object create events (or `Put` only).
5. **Prefix:** `orders/` (optional).
6. **Suffix:** `.csv` and `.json` (add two triggers or use one with multiple suffixes if supported; some configs use one trigger with prefix only).
7. Acknowledge the permission for S3 to invoke Lambda.
8. Add trigger.

### Step 7: Test with Sample S3 Event

1. **Test** tab → **Create new event**.
2. Event name: `S3PutEvent`.
3. Use this payload:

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
        "bucket": {
          "name": "shubham-ecommerce-raw",
          "arn": "arn:aws:s3:::shubham-ecommerce-raw"
        },
        "object": {
          "key": "orders/2024/01/15/test_orders.json",
          "size": 1024,
          "eTag": "d41d8cd98f00b204e9800998ecf8427e",
          "sequencer": "0A1B2C3D4E5F678901"
        }
      }
    }
  ]
}
```

4. Click **Test**. (It will fail if the object does not exist; upload a test file first, or expect a "NoSuchKey" error for a valid test of the code path.)

### Step 8: Check CloudWatch Logs

1. **Monitor** tab → **View CloudWatch logs**.
2. Open the latest log stream.
3. Verify "Processing s3://..." and "Wrote to s3://..." (or the error message if the object was missing).

---

## 12. Console Walkthrough: Testing Lambda Functions

### Creating Test Events

1. **Test** tab → **Create new event**.
2. Choose a template (S3, API Gateway, Kinesis) or start from scratch.
3. Edit the JSON to match your scenario.
4. Save and click **Test**.

### Sample S3 Test Event

Use the S3 event structure from Section 5. Ensure `bucket.name` and `object.key` match real objects if you want a full end-to-end test.

### Reading CloudWatch Logs

1. **Monitor** → **View CloudWatch logs**.
2. Or: CloudWatch → Log groups → `/aws/lambda/ecommerce-s3-processor`.
3. Select a log stream (each invocation may create or reuse a stream).
4. Use **Logs Insights** for queries:

```
fields @timestamp, @message
| filter @message like /ERROR/ or @message like /Failed/
| sort @timestamp desc
```

### Debugging Common Errors

| Error | Cause | Fix |
|-------|-------|-----|
| `Task timed out after 3.00 seconds` | Default timeout too short | Increase timeout (e.g., 60 s) |
| `AccessDenied` / `Unauthorized` | Missing IAM permissions | Add required actions to execution role |
| `NoSuchKey` | Object does not exist in S3 | Verify bucket and key; check event payload |
| `ModuleNotFoundError` | Missing dependency | Add to deployment package or layer |
| `Unable to import module` | Handler path wrong | Use `filename.function_name` (e.g., `lambda_function.handler`) |
| Infinite loop | Lambda writes to S3, triggers itself | Use different bucket/prefix for output, or exclude in trigger |

---

## 13. Best Practices

| Practice | Reason |
|----------|--------|
| **Keep functions focused** | Single responsibility; easier to test, debug, and scale |
| **Minimize deployment package size** | Faster cold starts, quicker deployments |
| **Use environment variables** | No hardcoded config; different values per stage |
| **Initialize SDK clients outside handler** | Reuse connections; avoid cold start overhead per request |
| **Handle errors with logging** | Use try/except, log context, re-raise when appropriate |
| **Set appropriate timeout** | Too short = failures; too long = wasted cost and delayed failure detection |
| **Set appropriate memory** | More memory = more CPU; tune for your workload |
| **Use /tmp for temporary files** | Ephemeral storage; 512 MB–10 GB; cleared between invocations |
| **Make functions idempotent** | Safe retries; no duplicate side effects |
| **Use structured logging** | JSON logs for easier querying in CloudWatch |

---

## 14. Common Pitfalls

| Pitfall | Description | Mitigation |
|---------|-------------|------------|
| **Timeout too short** | Default 3 s often fails for S3, DynamoDB, or external APIs | Set timeout to 30–60 s or more for I/O-heavy work |
| **Missing permissions** | Execution role lacks s3:GetObject, dynamodb:PutItem, etc. | Attach policies from `configs/iam-policies/`; test with minimal privileges |
| **Wrong event structure** | Assuming flat event; S3 uses `Records[0].s3.bucket.name` | Inspect event in logs; use sample events from AWS docs |
| **Import errors** | pandas, requests not in package | Add to deployment zip or use a Lambda layer |
| **Infinite loop** | Lambda writes to same S3 bucket/prefix that triggers it | Write to different bucket (e.g., processed); or use prefix/suffix to exclude output path |
| **Large payload** | Event &gt; 256 KB (synchronous) or 128 KB (async) | Use S3 or DynamoDB for large payloads; pass references in event |
| **Cold start in API** | First request slow | Use Provisioned Concurrency for critical APIs; or accept cold start for low-traffic APIs |

---

## Summary

Lambda is the compute backbone of our e-commerce pipeline. We use it in three places:

1. **S3 processor:** Triggered when raw data lands; validates and writes to processed bucket.
2. **API handler:** Serves analytics from DynamoDB via API Gateway.
3. **Kinesis consumer:** Processes streaming orders and writes to DynamoDB.

Understanding cold starts, event structures, IAM roles, and error handling will help you build reliable, cost-effective serverless functions. The next notes cover Glue (ETL), Athena (querying), and the rest of the pipeline.
