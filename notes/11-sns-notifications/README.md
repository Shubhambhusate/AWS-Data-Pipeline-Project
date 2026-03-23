# Amazon SNS (Simple Notification Service)

This document covers Amazon SNS in depth. SNS is the notification layer for our e-commerce data pipeline. We use it to send alert notifications when things go wrong: Lambda errors, Glue job failures, API Gateway 5XX errors, and DynamoDB throttling. CloudWatch Alarms detect the problems; SNS delivers the alerts to your email or phone so you can respond quickly. Without SNS, alarms would fire silently and you would never know.

---

## 1. What is Amazon SNS?

### Fully Managed Pub/Sub Messaging Service

Amazon Simple Notification Service (SNS) is a **fully managed pub/sub messaging service**. A publisher sends a message to a topic; all subscribers to that topic receive the message. You do not manage servers, queues, or delivery infrastructure. AWS handles scaling, durability, and delivery.

Think of it as: **a group chat. You post a message to the group, and everyone in it gets notified.** One message goes in; many recipients get it. The publisher does not need to know who the subscribers are. Subscribers do not need to poll or check for messages; SNS pushes messages to them.

### Use Cases

| Use Case | Description |
|----------|-------------|
| **Alerts** | CloudWatch Alarm triggers when a metric breaches a threshold; SNS sends email or SMS to on-call engineers |
| **Notifications** | Order confirmation emails, password reset links, shipping updates |
| **Email/SMS** | Direct delivery to end users or internal teams |
| **Fan-out** | One event triggers multiple downstream actions (e.g., S3 upload triggers Lambda, SQS, and an HTTP webhook) |

For our e-commerce pipeline, the primary use case is **alerts**: when Lambda errors, Glue fails, or API Gateway returns 5XX, we want an email in our inbox immediately.

---

## 2. How SNS Works

### The Three Components

| Component | Role |
|-----------|------|
| **Publishers** | Entities that send messages to a topic. Can be CloudWatch Alarms, Lambda, S3 Events, any AWS service, or your own code. |
| **Topics** | Named channels that messages are sent to. Topics are the central routing point. |
| **Subscribers** | Endpoints that receive messages. Can be email, SMS, Lambda, SQS, HTTP/HTTPS, or other protocols. |

### Message Flow

```
Publisher  -->  Topic  -->  Subscriber 1 (email)
                        -->  Subscriber 2 (SMS)
                        -->  Subscriber 3 (Lambda)
                        -->  Subscriber 4 (SQS)
```

This is the **fan-out** pattern: one message is published once; the topic delivers it to all subscribers. Each subscriber gets its own copy. If one subscriber fails (e.g., email bounces), others still receive the message.

### Who Publishes in Our Pipeline?

| Publisher | When | What Message |
|-----------|------|--------------|
| **CloudWatch Alarm** | Lambda Errors > 0 | Alarm state change (ALARM, OK) with metric details |
| **CloudWatch Alarm** | API Gateway 5XXError > 0 | Same format |
| **CloudWatch Alarm** | Glue job failed | Job run status and error info |
| **CloudWatch Alarm** | DynamoDB ThrottledRequests > 0 | Throttle notification |
| **Lambda** (optional) | Custom business logic | E.g., "High-value order needs review" |
| **EventBridge** (optional) | Scheduled or event-driven | E.g., "Daily pipeline summary" |

---

## 3. Key Concepts

### Topics

A **topic** is a logical access point. You create a topic, give it a name (e.g., `ecommerce-pipeline-alerts`), and attach subscribers. All messages sent to that topic go to all subscribers (unless filtered).

#### Standard vs FIFO Topics

| Type | Ordering | Delivery | Throughput | Use Case |
|------|----------|----------|------------|----------|
| **Standard** | Best-effort; no guaranteed order | At-least-once (may duplicate) | Very high | Alerts, notifications, fan-out |
| **FIFO** | Strict FIFO order | Exactly-once | 300 msg/sec per topic | Order processing, transactional workflows |

For our pipeline alerts, **Standard** topics are sufficient. We care that we get notified when something breaks; we do not need strict ordering or exactly-once delivery. Standard topics also support higher throughput and more subscription types (email, SMS).

### Subscriptions

A **subscription** links a topic to an endpoint. Each subscription has a **protocol** and an **endpoint**.

| Protocol | Endpoint Example | Notes |
|----------|------------------|-------|
| **Email** | `user@example.com` | Must confirm by clicking link in email; otherwise no notifications |
| **Email-JSON** | `user@example.com` | Same as Email but message body is JSON |
| **SMS** | `+1234567890` | Text message; costs vary by country |
| **Lambda** | `arn:aws:lambda:region:account:function:name` | Invokes Lambda with message payload |
| **SQS** | `arn:aws:sqs:region:account:queue-name` | Sends message to SQS queue |
| **HTTP/HTTPS** | `https://your-api.com/webhook` | POSTs message to URL |
| **Application** | Mobile app endpoint | For push notifications to mobile devices |

One topic can have multiple subscribers of different types. Example: `ecommerce-pipeline-alerts` could have your email, a Slack webhook (HTTP), and an SQS queue for logging.

### Message Filtering

Subscribers can filter which messages they receive using **filter policies**. A filter policy is a JSON object that specifies conditions on message attributes. Only messages that match the filter are delivered to that subscriber.

Example: You have one topic for all pipeline alerts. You want email only for critical alerts, and Slack for everything. You add a message attribute `severity` when publishing. Subscriber 1 (email) has filter `{"severity": ["critical"]}`. Subscriber 2 (HTTP) has no filter and receives all messages.

---

## 4. SNS + CloudWatch Alarms (Our Primary Use Case)

### The Standard Pattern

CloudWatch Alarm triggers when a metric breaches a threshold. The alarm action is "Send notification to SNS topic." SNS delivers the notification to all subscribers (email, SMS, etc.). This is the standard pattern for AWS monitoring alerts.

```
Metric breach  -->  CloudWatch Alarm  -->  SNS Topic  -->  Your email
```

### What the Alarm Notification Email Looks Like

When an alarm changes state (e.g., OK to ALARM), CloudWatch sends a JSON message to the SNS topic. For email subscribers, SNS formats it as a readable email. It typically includes:

- **Alarm name**
- **State** (ALARM, OK, INSUFFICIENT_DATA)
- **Reason** (e.g., "Threshold Crossed: 1 datapoint [1.0] was greater than the threshold (0.0)")
- **Metric** (e.g., Errors, Sum, 1 minute)
- **Timestamp**

Example subject: `ALARM: "ecommerce-s3-processor-errors" in US East (N. Virginia)`

### Setting Up the Chain: Alarm to SNS to Email

1. Create an SNS topic (e.g., `ecommerce-pipeline-alerts`).
2. Create a subscription: Protocol = Email, Endpoint = your email.
3. **Confirm the subscription** by clicking the link in the confirmation email. (If you skip this, you will never receive notifications.)
4. Create a CloudWatch Alarm. When configuring actions, choose "Send notification to SNS topic" and select your topic.
5. When the alarm fires, you receive an email.

---

## 5. SNS + Lambda (Fan-Out Pattern)

### How It Works

An event occurs (e.g., S3 object created). Instead of triggering Lambda directly, you can route through SNS:

```
S3 Event  -->  SNS Topic  -->  Lambda 1 (process and store)
                            -->  Lambda 2 (update analytics)
                            -->  Lambda 3 (send notification)
```

Each Lambda receives the same message and processes it in parallel. This is the **fan-out** pattern: one event, multiple consumers.

### Use Case: Same Data, Different Pipelines

Suppose a new order file lands in S3. You want to:

- Process and validate the order (Lambda 1)
- Update a real-time dashboard (Lambda 2)
- Send a confirmation email (Lambda 3)

With SNS, you publish once to a topic. All three Lambdas are subscribed and run in parallel. Without SNS, you would need to invoke each Lambda from the first one, creating tight coupling and sequential execution.

### Event-Driven Architecture

SNS fits event-driven architecture: producers emit events without knowing consumers. Consumers subscribe to topics they care about. Adding a new consumer (e.g., a new Lambda for fraud detection) does not require changes to the producer. You add a new subscription to the topic.

---

## 6. Console Walkthrough: Setting Up Alerts for Our Pipeline

### Step 1: Create an SNS Topic

1. Go to the AWS Console and open **SNS** (Simple Notification Service).
2. In the left sidebar, click **Topics**.
3. Click **Create topic**.
4. **Topic type:** Standard.
5. **Topic name:** `ecommerce-pipeline-alerts`.
6. **Display name:** (optional) `E-Commerce Pipeline Alerts`.
7. Click **Create topic**.

### Step 2: Create an Email Subscription

1. On the topic detail page, click **Create subscription**.
2. **Topic ARN:** Should be pre-filled with your new topic.
3. **Protocol:** Email.
4. **Endpoint:** Your email address (e.g., `you@example.com`).
5. Click **Create subscription**.

### Step 3: Confirm the Subscription (Critical)

1. Check your email inbox for a message from AWS SNS.
2. Subject will be something like "AWS Notification - Subscription Confirmation."
3. Click the **Confirm subscription** link in the email.
4. You should see a confirmation page. The subscription status in the SNS console will change from "Pending confirmation" to "Confirmed."

**If you skip this step, you will never receive any notifications.** The subscription remains pending until confirmed.

### Step 4: Create a CloudWatch Alarm

1. Go to **CloudWatch** in the AWS Console.
2. Click **Alarms** in the left sidebar, then **All alarms**.
3. Click **Create alarm**.
4. Click **Select metric**.
5. Choose **Lambda** > **By function name**.
6. Select your function (e.g., `ecommerce-s3-processor`) and the **Errors** metric.
7. Click **Select metric**.
8. **Statistic:** Sum.
9. **Period:** 1 minute.
10. **Threshold type:** Static.
11. **Condition:** Greater/Equal than 0 (or Greater than 0 if you prefer).
12. Click **Next**.
13. **Alarm state trigger:** In alarm.
14. **Send a notification to:** Select your SNS topic `ecommerce-pipeline-alerts`.
15. Click **Next**.
16. **Alarm name:** `ecommerce-s3-processor-errors`.
17. **Alarm description:** (optional) "Triggers when Lambda function throws an error."
18. Click **Create alarm**.

### Step 5: Test the Alarm

1. Intentionally trigger a Lambda error. For example, modify your Lambda to raise an exception on the next invocation, or invoke it with invalid input that causes a failure.
2. Wait 1–2 minutes for the alarm to evaluate.
3. Check your email. You should receive an alarm notification with state ALARM.
4. Fix the Lambda (or remove the intentional error). The alarm will return to OK, and you may receive another email (state OK) if you configured the alarm to notify on both state changes.

### Repeat for Other Pipeline Components

Create similar alarms for:

- **API Gateway 5XX:** Metric `5XXError`, namespace `AWS/ApiGateway`, dimension by API name and stage.
- **Glue job failure:** Use the Glue job run metric or EventBridge rule for job state change.
- **DynamoDB throttles:** Metric `ThrottledRequests`, namespace `AWS/DynamoDB`, dimension by table name.

For each alarm, use the same SNS topic `ecommerce-pipeline-alerts` so all alerts go to one place.

---

## 7. Publishing Messages with Python (boto3)

### Prerequisites

```python
import boto3

sns = boto3.client('sns', region_name='us-east-1')
```

### Create a Topic

```python
response = sns.create_topic(Name='ecommerce-pipeline-alerts')
topic_arn = response['TopicArn']
print(f"Created topic: {topic_arn}")
```

### Subscribe an Email Address

```python
response = sns.subscribe(
    TopicArn=topic_arn,
    Protocol='email',
    Endpoint='you@example.com'
)
subscription_arn = response['SubscriptionArn']
# SubscriptionArn is 'pending confirmation' until user clicks the link in email
print(f"Subscription: {subscription_arn}")
```

### Publish a Simple Message

```python
response = sns.publish(
    TopicArn=topic_arn,
    Subject='Pipeline Alert: Lambda Error',
    Message='The ecommerce-s3-processor Lambda function has thrown an error. Check CloudWatch Logs.'
)
message_id = response['MessageId']
print(f"Published message: {message_id}")
```

### Publish with Message Attributes (for Filtering)

```python
response = sns.publish(
    TopicArn=topic_arn,
    Subject='Pipeline Alert',
    Message='Lambda errors detected.',
    MessageAttributes={
        'severity': {
            'DataType': 'String',
            'StringValue': 'critical'
        },
        'component': {
            'DataType': 'String',
            'StringValue': 'lambda'
        }
    }
)
```

Subscribers with filter policies can use these attributes. For example, a filter `{"severity": ["critical"]}` would receive this message; a filter `{"severity": ["warning"]}` would not.

### Publish to a Specific Endpoint (Direct)

For SMS or email without a topic, you can use `sns.publish` with `PhoneNumber` or `TargetArn` (for a topic). For topic-based fan-out, always use `TopicArn`.

### Subscribe an SQS Queue (for Reliable Processing)

```python
# Ensure SQS queue policy allows SNS to send messages
response = sns.subscribe(
    TopicArn=topic_arn,
    Protocol='sqs',
    Endpoint='arn:aws:sqs:us-east-1:123456789012:ecommerce-alerts-queue'
)
```

### List Subscriptions for a Topic

```python
response = sns.list_subscriptions_by_topic(TopicArn=topic_arn)
for sub in response['Subscriptions']:
    print(f"{sub['Protocol']}: {sub['Endpoint']} - {sub['SubscriptionArn']}")
```

### Delete a Subscription

```python
sns.unsubscribe(SubscriptionArn='arn:aws:sns:us-east-1:123456789012:topic:subscription-id')
```

---

## 8. SNS Pricing

### Request-Based Pricing

| Component | Price |
|-----------|-------|
| **Requests** | First 1 million requests per month: Free. Then $0.50 per 1 million requests. |
| **Email** | No additional charge for email notifications. |
| **SMS** | Varies by country. US: $0.00645 per message. Other countries: see AWS pricing page. |
| **HTTP/HTTPS** | $0.06 per 100,000 notifications (after free tier). |
| **Lambda, SQS** | No additional SNS charge; you pay for Lambda invocations or SQS requests. |

### Our Project: Effectively Free

For our e-commerce pipeline:

- We send a handful of alert emails per day (or week) when alarms fire.
- Total volume is well under 1 million requests per month.
- Email notifications have no per-message charge.
- **Cost: $0** for typical usage.

SMS can add up quickly in production (e.g., 1000 alerts/day at $0.00645 each is about $193/month in the US). Use email for development and low-volume alerts; reserve SMS for critical, rare events.

---

## 9. SNS vs SQS

| Aspect | SNS | SQS |
|--------|-----|-----|
| **Model** | Push-based. SNS pushes messages to subscribers. | Pull-based. Consumers poll the queue for messages. |
| **Delivery** | Fan-out. One message to many recipients. | Point-to-point. One message to one consumer (or competing consumers). |
| **Persistence** | No. SNS does not store messages. If a subscriber is unavailable, the message may be lost (retries exist but are limited). | Yes. SQS stores messages until consumed or retention expires. |
| **Ordering** | Standard: best-effort. FIFO: strict order. | Standard: best-effort. FIFO: strict order. |
| **Use case** | Real-time notifications, alerts, fan-out. | Decoupling, buffering, reliable processing. |

### When to Use Each

- **SNS:** You want to notify multiple parties immediately (email, SMS, Lambda, webhook). You do not need to guarantee that every message is processed; you want fast delivery.
- **SQS:** You need a queue. Producers send messages; consumers process them asynchronously. Messages are stored until consumed. Good for decoupling, load leveling, and ensuring no message is lost.

### Common Pattern: SNS + SQS Together

SNS can publish to SQS queues. Use this when you want fan-out plus reliable processing:

```
Event  -->  SNS Topic  -->  SQS Queue 1  -->  Lambda 1
                        -->  SQS Queue 2  -->  Lambda 2
                        -->  Email
```

Each SQS queue gets a copy of the message. Lambda consumers pull from the queue, so they can retry on failure and process at their own pace. Email still gets the notification immediately. This pattern gives you both real-time notification and durable, asynchronous processing.

---

## 10. Best Practices

| Practice | Why |
|----------|-----|
| **Always confirm email subscriptions** | Pending subscriptions receive nothing. Click the confirmation link before expecting alerts. |
| **Use message attributes for filtering** | When you have multiple subscriber types, attributes let you route. E.g., `severity: critical` for email, all messages for a logging queue. |
| **Set up a dedicated alerts topic** | One topic for pipeline monitoring keeps configuration simple. All alarms point to it; you manage subscribers in one place. |
| **Avoid alert fatigue** | Too many non-critical alerts lead to ignored emails. Alarm only on actionable issues: errors, throttles, failures. Use thresholds that reflect real problems. |
| **Use separate topics for severity** | Optional: `ecommerce-pipeline-critical` for immediate email/SMS, `ecommerce-pipeline-warning` for less urgent items. Reduces noise. |
| **Include useful context in messages** | When publishing from Lambda, include function name, timestamp, error message, and relevant IDs. Makes debugging faster. |
| **Set up SNS for Glue and API Gateway** | Lambda is common; also add alarms for Glue job failures and API Gateway 5XX. Cover the full pipeline. |

---

## 11. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---------|-------------|------------|
| **Forgetting to confirm email subscription** | No notifications received. Alarms fire but you never see them. | Check subscription status in SNS console. Ensure it says "Confirmed." Click the link in the confirmation email. |
| **SMS costs in production** | High bills if many alerts go to SMS. | Use email for most alerts. Reserve SMS for critical, rare events. Set budget alerts. |
| **Sparse alert messages** | "Something went wrong" with no details. Hard to debug. | Include function name, metric, timestamp, and error context. Use structured format (e.g., JSON) when publishing from code. |
| **Alert fatigue** | Too many alarms; important ones get ignored. | Alarm only on critical issues. Tune thresholds. Use composite alarms to reduce noise. Consider severity-based routing. |
| **Assuming SNS stores messages** | Expecting to retrieve or replay messages later. | SNS does not store messages. Use SQS as a subscriber if you need durability and replay. |
| **Wrong SNS topic in alarm** | Alarms point to a topic that has no confirmed subscribers. | Double-check alarm actions. Verify topic has at least one confirmed subscription. |
| **SNS topic in different region** | Alarm in us-east-1, topic in us-west-2. Cross-region works but adds complexity. | Keep alarms and topics in the same region when possible. |

---

## Summary

Amazon SNS is the notification layer for our e-commerce data pipeline. We use it to:

- **Receive alerts** when CloudWatch Alarms fire (Lambda errors, Glue failures, API 5XX, DynamoDB throttles).
- **Fan out** one event to multiple subscribers (email, SMS, Lambda, SQS, HTTP).
- **Decouple** publishers from subscribers; add new alert channels by adding subscriptions.

Key steps: Create a topic, add email subscription, **confirm the subscription**, then point CloudWatch Alarms to the topic. Use boto3 to publish messages programmatically when needed. Keep alerts actionable, include context, and avoid alert fatigue. For our project, SNS is effectively free and essential for proactive pipeline monitoring.
