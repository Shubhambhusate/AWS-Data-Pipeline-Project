# Amazon CloudWatch Monitoring

This document covers Amazon CloudWatch in depth. CloudWatch is the central monitoring and observability service for our e-commerce data pipeline. We use it to collect metrics from Lambda, S3, DynamoDB, API Gateway, and Glue; store and query logs; set alarms when things go wrong; and build dashboards for at-a-glance visibility. Without CloudWatch, we would be flying blind.

---

## 1. What is CloudWatch?

### AWS's Monitoring and Observability Service

Amazon CloudWatch is AWS's **monitoring and observability** service. It collects metrics, logs, and events from almost every AWS service. You use it to understand how your applications and infrastructure are performing, troubleshoot issues, and respond to problems before they impact users.

Think of it as: **the dashboard and alarm system for your entire AWS setup.** If something breaks or slows down, CloudWatch helps you see it and act on it.

### Three Main Pillars

| Pillar | Purpose |
|--------|---------|
| **Metrics** | Numeric data points over time (CPU usage, request count, errors). Answers: "How is my system performing?" |
| **Logs** | Text output from applications and services. Answers: "What happened? What did my code print?" |
| **Alarms** | Automated actions when a metric crosses a threshold. Answers: "When should I be notified or take action?" |

CloudWatch also includes **Dashboards** (custom visualizations), **Events** (now EventBridge, for scheduling and event-driven triggers), and **Traces** (X-Ray for distributed tracing). For our pipeline, we focus on metrics, logs, and alarms.

### How It Fits Our Pipeline

Our e-commerce pipeline has several moving parts:

- **S3:** Raw data lands in buckets; Lambda is triggered.
- **Lambda:** Processes data, serves analytics via API Gateway.
- **Glue:** ETL jobs transform data for Athena.
- **DynamoDB:** Stores pre-computed analytics.
- **API Gateway:** Exposes REST endpoints to clients.

CloudWatch monitors all of these. Lambda logs go to CloudWatch Logs automatically. S3, DynamoDB, API Gateway, and Glue publish metrics to CloudWatch. We create alarms for errors and throttling, and a dashboard to see the whole pipeline at once.

---

## 2. CloudWatch Metrics

### What Metrics Are

A **metric** is a time-ordered set of data points. Each data point has a timestamp and a value. Examples:

- Lambda invocations per minute
- API Gateway request count per 5 minutes
- DynamoDB consumed read capacity units
- Glue job duration in seconds

Metrics answer questions like: "How many requests did we get? How many errors? How long did the Lambda take?"

### Namespaces

Metrics are organized into **namespaces**. A namespace is a container for related metrics. AWS services use namespaces like:

| Namespace | Service |
|-----------|---------|
| `AWS/Lambda` | Lambda functions |
| `AWS/S3` | S3 buckets |
| `AWS/DynamoDB` | DynamoDB tables |
| `AWS/ApiGateway` | API Gateway APIs |
| `Glue` | Glue jobs |

When you browse metrics in the console, you select a namespace first, then choose the metric and dimensions.

### Dimensions

**Dimensions** are name-value pairs that identify a specific metric. They let you filter metrics by resource. Examples:

- **Lambda:** `FunctionName` = `ecommerce-s3-processor`
- **S3:** `BucketName` = `ecommerce-raw-data`, `StorageType` = `Standard`
- **DynamoDB:** `TableName` = `ecommerce-analytics`
- **API Gateway:** `ApiName` = `ecommerce-analytics-api`, `Stage` = `prod`

Without dimensions, you would see aggregate metrics for all resources. With dimensions, you can drill down to a specific function, bucket, or table.

### Default vs Custom Metrics

| Type | Source | Cost |
|------|--------|------|
| **Default metrics** | AWS publishes automatically for most services | Free |
| **Custom metrics** | You publish via PutMetricData API or embedded in logs | First 10 free, then $0.30/metric/month |

For our pipeline, we rely mostly on default metrics. Custom metrics are useful when you need business-specific data (e.g., "orders processed per minute") or when you want to track something AWS does not expose by default.

### Metric Resolution

| Resolution | Granularity | Use Case |
|------------|-------------|----------|
| **Standard** | 1-minute intervals | Most use cases; default for AWS metrics |
| **High-resolution** | 1-second intervals | Real-time monitoring; custom metrics only |

High-resolution metrics cost more and are only available for custom metrics. For our pipeline, standard resolution is sufficient.

### Key Metrics for Our Pipeline Services

#### Lambda

| Metric | Description | Why It Matters |
|--------|-------------|----------------|
| `Invocations` | Number of times the function was invoked | Traffic volume |
| `Errors` | Number of invocations that failed | Reliability |
| `Duration` | Execution time in milliseconds | Performance |
| `Throttles` | Invocations rejected due to concurrency limits | Capacity planning |
| `ConcurrentExecutions` | Number of instances running at once | Scaling behavior |

High errors or throttles indicate problems. Long duration may mean the function is slow or hitting timeouts.

#### S3

| Metric | Description | Why It Matters |
|--------|-------------|----------------|
| `NumberOfObjects` | Total number of objects in the bucket | Storage growth |
| `BucketSizeBytes` | Total size of objects | Storage costs |

S3 does not emit per-request metrics by default. For request-level visibility, enable S3 access logging or use CloudTrail.

#### DynamoDB

| Metric | Description | Why It Matters |
|--------|-------------|----------------|
| `ConsumedReadCapacityUnits` | Read capacity units consumed | Read load |
| `ConsumedWriteCapacityUnits` | Write capacity units consumed | Write load |
| `ThrottledRequests` | Requests throttled due to capacity limits | Provisioned capacity may be too low |

Throttled requests mean clients are being rate-limited. Increase provisioned capacity or use on-demand mode.

#### API Gateway

| Metric | Description | Why It Matters |
|--------|-------------|----------------|
| `Count` | Total number of API requests | Traffic |
| `4XXError` | Client errors (bad request, not found, etc.) | Client-side issues |
| `5XXError` | Server errors | Backend failures |
| `Latency` | Time from API Gateway to response | User experience |
| `IntegrationLatency` | Time for backend (Lambda) to respond | Backend performance |

5XX errors are critical; they indicate Lambda or integration failures. Latency helps identify slow endpoints.

#### Glue

| Metric | Description | Why It Matters |
|--------|-------------|----------------|
| `glue.driver.aggregate.numCompletedTasks` | Tasks completed by the driver | Job progress |
| `glue.driver.aggregate.elapsedTime` | Time since job started | Job duration |
| `glue.driver.aggregate.numFailedTasks` | Failed tasks | Job failures |

Glue jobs run asynchronously. These metrics help track job progress and failures.

---

## 3. CloudWatch Logs

### What They Are

**CloudWatch Logs** store text output from your applications and services. When Lambda prints to stdout or stderr, when Glue writes logs, or when you explicitly send log events via the API, they land in CloudWatch Logs. Logs are essential for debugging: they show what your code did, what it received, and what went wrong.

### Log Groups

A **Log Group** is a container for logs from one source. Log groups have a name and optional retention policy. Examples:

- `/aws/lambda/ecommerce-s3-processor` — Lambda function logs
- `/aws/lambda/ecommerce-analytics-api` — API Lambda logs
- `/aws-glue/jobs/output` — Glue job output
- `/aws-glue/jobs/error` — Glue job errors

Lambda automatically creates a log group when a function is first invoked. The name follows the pattern `/aws/lambda/<function-name>`.

### Log Streams

A **Log Stream** is a sequence of log events within a log group. For Lambda, each invocation typically gets its own log stream. Log streams are ordered by time. When you view logs, you browse by log group and stream.

### Retention

**Retention** controls how long CloudWatch keeps logs. Options:

- **Never expire** (default) — Logs are kept indefinitely. Costs grow over time.
- **1 day to 10 years** — Set a retention period; older logs are deleted automatically.

For our pipeline, setting retention to **30 or 90 days** is a common choice. It keeps enough history for troubleshooting while controlling costs. Logs older than the retention period are permanently deleted.

### Log Insights

**Log Insights** is a query service for CloudWatch Logs. You write queries in a SQL-like syntax to search, filter, and aggregate log data. Use it to:

- Find all Lambda errors in the last hour
- Count slow invocations (duration > 5 seconds)
- Search for specific error messages
- Aggregate by status code or function name

### Structured Logging

**Structured logging** means writing logs in a machine-parseable format (usually JSON) instead of plain text. Example:

```json
{"timestamp":"2025-03-09T10:15:00Z","level":"ERROR","message":"Failed to process file","file":"s3://bucket/file.json","error":"Connection timeout"}
```

Benefits:

- Easy to filter and aggregate in Log Insights
- Consistent fields (level, message, error, etc.)
- Better for automation and alerting

Plain text like `Error: Failed to process file` is harder to query. Prefer JSON with consistent keys.

### Example Log Insights Queries

#### Find Lambda errors in the last hour

```
fields @timestamp, @message
| filter @message like /ERROR|error|Exception/
| sort @timestamp desc
```

#### Find slow Lambda invocations (REPORT line shows Duration)

```
fields @timestamp, @message
| filter @message like /REPORT/
| parse @message "Duration: * ms" as duration
| filter duration > 5000
| sort @timestamp desc
```

#### Count errors by hour

```
fields @timestamp, @message
| filter @message like /ERROR|Exception/
| stats count() by bin(1h)
```

#### Search for a specific S3 key in Lambda logs

```
fields @timestamp, @message
| filter @message like /s3:\/\/ecommerce-raw-data\/.*\.json/
| sort @timestamp desc
```

#### Find API Gateway or Lambda 5XX-related messages

```
fields @timestamp, @message
| filter @message like /500|502|503|Internal Server Error/
| sort @timestamp desc
```

#### Parse JSON logs and filter by level

```
fields @timestamp, @message
| parse @message '{"level":"*","message":"*"}' as level, msg
| filter level = "ERROR"
| sort @timestamp desc
```

---

## 4. CloudWatch Alarms

### What They Do

An **alarm** watches a metric and triggers an action when the metric crosses a threshold for a specified number of evaluation periods. For example: "If Lambda errors are greater than 0 for 1 consecutive period of 1 minute, send an SNS notification."

Alarms move you from reactive (checking dashboards manually) to proactive (being notified when something is wrong).

### States

| State | Meaning |
|-------|---------|
| **OK** | Metric is within the threshold |
| **ALARM** | Metric has breached the threshold for the required number of periods |
| **INSUFFICIENT_DATA** | Not enough data to evaluate (e.g., no invocations, metric not yet available) |

### Components

| Component | Description |
|-----------|-------------|
| **Metric** | What to watch (e.g., Lambda Errors) |
| **Threshold** | The value that triggers the alarm (e.g., > 0) |
| **Period** | Length of each evaluation period (e.g., 1 minute) |
| **Evaluation periods** | How many consecutive periods must breach to trigger (e.g., 1) |
| **Actions** | What to do when state changes (e.g., send SNS, trigger Lambda) |

Example: "Alarm if Lambda Errors > 0 for 1 out of 1 period of 1 minute" means: one error in one minute triggers the alarm.

### Actions

When an alarm changes state (OK to ALARM, or ALARM to OK), you can trigger actions:

- **SNS notification** — Send email or SMS to a topic's subscribers
- **Auto Scaling** — Scale EC2 or other resources up or down
- **Lambda** — Invoke a function (e.g., to run a remediation script)
- **EC2 action** — Reboot or recover an instance

For our pipeline, SNS is the most common: create a topic, subscribe your email, and get notified when alarms fire.

### Example Alarms for Our Pipeline

| Alarm | Metric | Condition | Action |
|-------|--------|-----------|--------|
| Lambda error rate | Lambda Errors | Sum > 0 for 1 period | SNS notification |
| Lambda slow | Lambda Duration | Average > 30000 ms (30 sec) for 2 periods | SNS notification |
| Lambda throttled | Lambda Throttles | Sum > 0 for 1 period | SNS notification |
| API Gateway 5XX | API Gateway 5XXError | Sum > 0 for 1 period | SNS notification |
| DynamoDB throttled | DynamoDB ThrottledRequests | Sum > 0 for 1 period | SNS notification |
| Glue job failure | Glue job run status | Job failed | SNS notification |

For error-rate alarms, you can use a metric math expression: `errors / invocations * 100 > 5` to alarm when error rate exceeds 5%. For simple "any error" detection, `Errors > 0` is often enough.

---

## 5. CloudWatch Dashboards

### Custom Dashboards

A **dashboard** is a single page with multiple **widgets** that display metrics, numbers, or logs. You create dashboards to get a unified view of your pipeline without switching between services.

### Widget Types

| Widget | Use Case |
|-------|----------|
| **Line chart** | Metrics over time (invocations, errors, latency) |
| **Number** | Single value (e.g., total errors in last 24h) |
| **Bar chart** | Compare values across dimensions |
| **Text** | Labels, instructions, or notes |
| **Logs** | Embed a Log Insights query result |

### Creating a Pipeline Monitoring Dashboard

1. Go to CloudWatch → Dashboards → Create dashboard.
2. Name it `ecommerce-pipeline-dashboard`.
3. Add widgets for each service.

### Layout Suggestions for Our E-Commerce Pipeline

| Row | Widgets |
|-----|---------|
| **1** | Lambda: Invocations (line), Errors (line), Duration (line) — one widget per function or combined |
| **2** | API Gateway: Count (line), 4XXError (line), 5XXError (line), Latency (line) |
| **3** | DynamoDB: ConsumedReadCapacityUnits (line), ConsumedWriteCapacityUnits (line), ThrottledRequests (line) |
| **4** | Glue: Job duration, failed tasks (if available) |
| **5** | Alarms: List of alarms and their current states |

Arrange widgets so that the most critical metrics (errors, throttles) are prominent. Use consistent time ranges (e.g., last 3 hours or last 24 hours) across widgets.

---

## 6. CloudWatch Events / EventBridge

### Schedule Lambda Functions (Cron Jobs)

CloudWatch Events (now **EventBridge**) can run Lambda on a schedule. Use a **rate expression** (e.g., `rate(1 day)`) or **cron expression** (e.g., `cron(0 2 * * ? *)` for 2 AM UTC daily).

Example: Trigger the data generator Lambda every day at 2 AM to simulate new orders.

### React to AWS Events

EventBridge can run Lambda when AWS events occur, such as:

- S3 object created
- Glue job completed (success or failure)
- DynamoDB stream record
- API Gateway request (via custom integration)

Example: When a Glue job fails, trigger a Lambda that sends a Slack notification or retries the job.

### EventBridge vs CloudWatch Events

**EventBridge** is the newer, expanded version of CloudWatch Events. It supports:

- More event sources (SaaS partners, custom apps)
- Schema registry
- Event buses for multi-account or hybrid setups

For basic scheduling and AWS service events, the behavior is the same. New features are added to EventBridge; CloudWatch Events rules still work.

### Example: Trigger Data Generator Lambda on Schedule

1. Create an EventBridge rule with schedule `cron(0 2 * * ? *)` (daily at 2 AM UTC).
2. Set the target to the data generator Lambda function.
3. Lambda runs automatically every day without manual invocation.

---

## 7. Console Walkthrough: Monitoring Our Pipeline

### Step 1: View Lambda Metrics

1. Open CloudWatch in the AWS Console.
2. Go to **Metrics** → **All metrics**.
3. Select the **Lambda** namespace.
4. Choose **By Function Name**.
5. Select the metric (e.g., Invocations, Errors, Duration) and the function (e.g., `ecommerce-s3-processor`).
6. View the graph. Adjust the time range as needed.

### Step 2: View Lambda Logs

1. Go to **Logs** → **Log groups**.
2. Find `/aws/lambda/ecommerce-s3-processor` (or your function name).
3. Click the log group.
4. Open a log stream to see individual invocations. Each stream corresponds to one Lambda instance.
5. Use the search bar to filter by text (e.g., "ERROR").

### Step 3: Create an Alarm

1. Go to **Alarms** → **All alarms** → **Create alarm**.
2. Select **Select metric**.
3. Choose **Lambda** → **By Function Name** → select your function → **Errors**.
4. Set the condition: **Greater/Equal** threshold **0**, for **1** period(s) of **1** minute.
5. Configure actions: Create a new SNS topic or select existing. Add your email as a subscriber.
6. Name the alarm (e.g., `ecommerce-s3-processor-errors`) and create it.
7. Confirm the SNS subscription via the email AWS sends.

### Step 4: Create a Dashboard

1. Go to **Dashboards** → **Create dashboard**.
2. Name it `ecommerce-pipeline-dashboard`.
3. Add a **Line** widget: choose Lambda Invocations for `ecommerce-s3-processor`.
4. Add another **Line** widget: Lambda Errors.
5. Add **Line** widgets for API Gateway Count, 5XXError, Latency.
6. Add **Line** widgets for DynamoDB ConsumedReadCapacityUnits, ThrottledRequests.
7. Add an **Alarm status** widget to show alarm states.
8. Arrange and resize widgets. Save the dashboard.

### Step 5: Set Log Retention to 30 Days

1. Go to **Logs** → **Log groups**.
2. Select `/aws/lambda/ecommerce-s3-processor` (and other Lambda log groups).
3. Click **Actions** → **Edit retention setting**.
4. Set retention to **30 days**.
5. Repeat for other log groups (API Lambda, Glue, etc.).

### Step 6: Run a Log Insights Query to Find Errors

1. Go to **Logs** → **Log Insights**.
2. Select the log group `/aws/lambda/ecommerce-s3-processor`.
3. Set the time range (e.g., Last 1 hour).
4. Enter the query:

```
fields @timestamp, @message
| filter @message like /ERROR|error|Exception/
| sort @timestamp desc
```

5. Click **Run query**.
6. Review the results. Click a log event to see the full message.

---

## 8. CloudWatch Pricing

### Metrics

- **Default AWS service metrics:** Free
- **Custom metrics:** First 10 free, then $0.30 per metric per month
- **High-resolution custom metrics:** $0.30 per metric per month (no free tier)

### Alarms

- First 10 alarms: Free
- Additional alarms: $0.10 per alarm per month

### Logs

- **Ingestion:** $0.50 per GB ingested
- **Storage:** $0.03 per GB per month
- **Log Insights queries:** $0.005 per GB scanned

### Dashboards

- First 3 dashboards: Free
- Additional dashboards: $3 per dashboard per month

### Our Project and Free Tier

For our e-commerce pipeline:

- We use mostly default metrics (free).
- We may have a few custom metrics (first 10 free).
- We create a handful of alarms (first 10 free).
- Logs are the main cost driver. Setting retention to 30 days and avoiding verbose logging keeps costs low.
- One or two dashboards fit in the free tier.

With moderate traffic and good retention settings, the project should stay within or near the free tier. Monitor the **Billing** dashboard to track CloudWatch costs.

---

## 9. Best Practices

| Practice | Why |
|----------|-----|
| **Set log retention** | Logs grow indefinitely by default. Retention (e.g., 30 or 90 days) prevents unbounded storage costs. |
| **Use structured JSON logging** | Easier to query in Log Insights, consistent schema, better for automation. |
| **Create alarms for critical errors** | Lambda errors, API 5XX, DynamoDB throttles. Get notified instead of discovering issues later. |
| **Build a dashboard** | Single place to see pipeline health. Reduces time to detect and diagnose issues. |
| **Use Log Insights for troubleshooting** | Faster than scanning logs manually. Save useful queries for reuse. |
| **Set up anomaly detection** | For key metrics (e.g., Lambda duration), CloudWatch can detect statistical anomalies. Useful for gradual degradation. |
| **Avoid over-logging** | Log only what you need. Excessive logging increases ingestion and storage costs. |
| **Use metric filters** | Create metric filters to extract custom metrics from logs (e.g., count of "ERROR" in logs) and alarm on them. |

---

## 10. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---------|-------------|------------|
| **Log costs growing unexpectedly** | High bills from log ingestion and storage | Set retention on all log groups. Avoid logging large payloads. |
| **Too many alarms** | Alarm fatigue; important alerts get ignored | Alarm only on critical issues. Use composite alarms to reduce noise. |
| **Not setting up alarms at all** | Issues go unnoticed until users complain | Create at least alarms for errors and throttles. |
| **Using console logs instead of structured logging** | Hard to query; inconsistent format | Use JSON with consistent keys (level, message, error, etc.). |
| **Assuming CloudWatch Logs are real-time** | Logs can be delayed by seconds or minutes | Accept slight delay; use for debugging and analysis, not for sub-second alerting. |
| **Forgetting to confirm SNS subscriptions** | Alarms fire but no one receives notifications | Confirm the subscription email when creating the SNS topic. |
| **Alarms in INSUFFICIENT_DATA** | No invocations or new metric data; alarm may be noisy | Consider using "Treat missing data as" (e.g., notBreaching) for sparse metrics. |

---

## Summary

CloudWatch is the central monitoring service for our e-commerce data pipeline. We use it to:

- **Metrics:** Track Lambda invocations, errors, duration; API Gateway requests and latency; DynamoDB capacity and throttles; Glue job progress.
- **Logs:** Store Lambda and Glue output; query with Log Insights; use structured JSON for better filtering.
- **Alarms:** Get notified when errors or throttles occur; use SNS for email or SMS.
- **Dashboards:** Visualize metrics and alarms in one place.

Set log retention, create alarms for critical failures, build a dashboard, and use Log Insights for troubleshooting. These practices keep the pipeline observable and costs under control.
