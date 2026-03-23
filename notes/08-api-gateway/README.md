# Amazon API Gateway

This document covers Amazon API Gateway in depth. API Gateway is the front door to our e-commerce analytics. We use it to expose the pre-computed analytics stored in DynamoDB via a REST API. Clients call endpoints like `GET /analytics/revenue-by-category`, `GET /analytics/top-products`, and `GET /analytics/daily-order-summary`. API Gateway receives the request, invokes a Lambda function, and returns the response.

---

## 1. What is API Gateway?

### Fully Managed Service to Create, Publish, and Manage APIs

Amazon API Gateway is a **fully managed** service. You create APIs, define endpoints, and connect them to backends. AWS handles scaling, availability, and infrastructure. No servers to provision or maintain.

### Acts as the "Front Door" to Your Backend

API Gateway sits between your clients (web apps, mobile apps, other services) and your backend (Lambda, HTTP servers, AWS services). Every request goes through API Gateway first. It routes the request to the right backend and returns the response.

Think of it as: **a receptionist that takes incoming requests and routes them to the right backend.** The receptionist does not do the work; it directs traffic.

### Supports REST APIs, HTTP APIs, and WebSocket APIs

- **REST API:** Full-featured REST APIs with resources, methods, stages, usage plans, API keys, and request/response transformation. More features, slightly higher cost.
- **HTTP API:** Simpler, cheaper, faster. Good for most use cases. Fewer features than REST API.
- **WebSocket API:** Two-way communication. Clients connect and receive real-time updates. Used for chat, live dashboards, gaming.

For our e-commerce analytics, we use a REST API to expose GET endpoints that return data from DynamoDB via Lambda.

### Serverless: No Servers, Auto-Scales

API Gateway is **serverless**:

- No instances, no clusters, no load balancers to manage
- Scales automatically with traffic (from zero to millions of requests)
- You pay per request and data transfer

---

## 2. How API Gateway Works

### Request Flow (Simple)

```
Client (browser, app, curl)
    |
    |  HTTP Request (GET /analytics/revenue-by-category)
    v
API Gateway
    |
    |  Receives request
    |  Validates path and method
    |  Applies auth (if configured)
    |  Applies throttling (if configured)
    |  Routes to integration (Lambda, HTTP, etc.)
    v
Backend (Lambda function)
    |
    |  Lambda runs, reads from DynamoDB
    |  Returns response
    v
API Gateway
    |
    |  Passes response back to client
    v
Client receives HTTP response
```

### What API Gateway Handles

| Capability | Description |
|------------|-------------|
| **Authentication** | API Keys, IAM, Cognito, Lambda Authorizers |
| **Throttling** | Limit requests per second to protect backend and control costs |
| **Caching** | Cache responses at the edge (optional, costs extra) |
| **CORS** | Cross-Origin Resource Sharing headers for web browsers |
| **Request validation** | Validate query params, headers, body before hitting backend |
| **Request/response transformation** | Modify requests or responses (with Lambda Custom integration) |

---

## 3. REST API vs HTTP API

### REST API

- **Cost:** $3.50 per million requests
- **Features:** Full set: API keys, usage plans, request validation, request/response mapping, WAF integration, private APIs
- **Use when:** You need API keys, usage plans, or advanced request/response transformation

### HTTP API

- **Cost:** $1.00 per million requests
- **Features:** Simpler. JWT authorizers, CORS, Lambda proxy. No API keys or usage plans built-in.
- **Use when:** Most new APIs. Cheaper, faster, simpler.

### Feature Comparison

| Feature | REST API | HTTP API |
|---------|----------|----------|
| Lambda integration | Yes | Yes |
| API Keys | Yes | No |
| Usage plans | Yes | No |
| Request validation | Yes | No |
| Request/response mapping | Yes | Limited |
| CORS | Yes | Yes |
| JWT authorizers | Via Lambda Authorizer | Native |
| Price per million requests | $3.50 | $1.00 |
| Latency | Slightly higher | Lower |

### Which to Use for Our Project

We use **REST API** for learning because it has more features to explore (API keys, usage plans, stages, request validation). In production, HTTP API is often the better choice for cost and simplicity.

---

## 4. Key Concepts

### Resources and Methods

- **Resource:** A URL path. Examples: `/analytics`, `/analytics/revenue-by-category`, `/analytics/top-products`
- **Method:** An HTTP verb on a resource. Examples: GET, POST, PUT, DELETE

A resource can have multiple methods. For example, `/analytics/revenue-by-category` might have:
- GET: return revenue by category
- POST: (if we add write capability) update revenue data

### Resource Hierarchy

Resources form a tree:

```
/ (root)
  /analytics
    /analytics/revenue-by-category
    /analytics/top-products
    /analytics/daily-summary
```

Child resources inherit nothing from parents. Each resource and method is configured separately.

### Path Parameters

Use curly braces for dynamic path segments:

```
/products/{productId}
/analytics/category/{categoryName}
```

When a client requests `GET /products/P123`, API Gateway passes `productId: "P123"` to the backend.

### Query String Parameters

Query params appear after `?` in the URL:

```
/analytics/top-products?category=Electronics&limit=10
```

API Gateway passes these to Lambda in `event.queryStringParameters` (e.g., `{ "category": "Electronics", "limit": "10" }`).

### Stages

A **stage** is a named reference to a deployment. Common stages: `dev`, `staging`, `prod`.

- Each stage has its own URL
- Example: `https://abc123xyz.execute-api.us-east-1.amazonaws.com/dev/analytics/revenue-by-category`
- Changing the API (adding resources, methods) does not affect the live URL until you **deploy** to a stage

**Important:** Edits in the API Gateway console do not go live until you deploy. Always deploy after making changes.

### Stage Variables

Stage variables let you pass configuration per stage (e.g., different Lambda function names for dev vs prod). Useful for environment-specific settings.

### Integration Types

| Type | Description | Use Case |
|------|-------------|----------|
| **Lambda Proxy** | API Gateway passes the entire request to Lambda as an event. Lambda returns statusCode, headers, body. | Most common. Full control in Lambda. |
| **Lambda Custom** | API Gateway transforms the request before passing to Lambda. You define mapping templates. | When you need to reshape the request or response. |
| **HTTP Proxy** | Forward request to another HTTP endpoint (your server, external API). | Integrating with existing HTTP backends. |
| **AWS Service** | Call AWS services directly (S3, DynamoDB, SQS) without Lambda. | Simple pass-through to S3 or DynamoDB. |
| **Mock** | Return a fixed response. No backend call. | Testing, prototyping. |

We use **Lambda Proxy** for our analytics API. Lambda receives the full request and returns a properly formatted response.

### Request: The Event Object Lambda Receives

When using Lambda Proxy integration, API Gateway sends an event object like this:

```json
{
  "resource": "/analytics/revenue-by-category",
  "path": "/analytics/revenue-by-category",
  "httpMethod": "GET",
  "headers": {
    "Accept": "application/json",
    "Host": "abc123.execute-api.us-east-1.amazonaws.com",
    "User-Agent": "curl/7.64.1"
  },
  "multiValueHeaders": {
    "Accept": ["application/json"]
  },
  "queryStringParameters": {
    "category": "Electronics"
  },
  "multiValueQueryStringParameters": {
    "category": ["Electronics"]
  },
  "pathParameters": null,
  "stageVariables": null,
  "requestContext": {
    "requestId": "abc-123-def",
    "accountId": "123456789012",
    "stage": "dev",
    "requestTime": "09/Mar/2025/12:00:00",
    "httpMethod": "GET",
    "path": "/analytics/revenue-by-category",
    "identity": {
      "sourceIp": "1.2.3.4"
    }
  },
  "body": null,
  "isBase64Encoded": false
}
```

Key fields:
- `httpMethod`: GET, POST, etc.
- `path`: The path that was requested
- `queryStringParameters`: Query params as a map (values are strings)
- `pathParameters`: Path params (e.g., `{ "productId": "P123" }`)
- `body`: Request body for POST/PUT (string, or null for GET)
- `headers`: Request headers

### Response: What Lambda Must Return

Lambda must return an object with:
- `statusCode`: HTTP status (200, 404, 500, etc.)
- `headers`: Object of header names to values (needed for CORS)
- `body`: JSON string (even if it is JSON, it must be a string)

Example:

```json
{
  "statusCode": 200,
  "headers": {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*"
  },
  "body": "{\"category\":\"Electronics\",\"total_revenue\":15420.50,\"total_orders\":342}"
}
```

### CORS Headers Explained

**CORS** (Cross-Origin Resource Sharing) allows a web page from one domain (e.g., `https://myapp.com`) to call an API on another domain (e.g., `https://abc123.execute-api.us-east-1.amazonaws.com`).

Browsers block such requests by default unless the API responds with specific headers:
- `Access-Control-Allow-Origin`: Which origins can call the API (e.g., `*` for all, or `https://myapp.com` for one)
- `Access-Control-Allow-Methods`: Allowed HTTP methods (e.g., GET, POST)
- `Access-Control-Allow-Headers`: Allowed request headers

If you forget CORS, your frontend will get a CORS error in the browser console and the request will fail. Always include CORS headers in your Lambda response when the API is called from a browser.

---

## 5. Lambda Proxy Integration (What We Use)

### How It Works

1. Client sends `GET /analytics/revenue-by-category`
2. API Gateway receives it and invokes the configured Lambda function
3. API Gateway passes the entire request as the `event` argument
4. Lambda processes the request (e.g., reads from DynamoDB)
5. Lambda returns `{ statusCode, headers, body }`
6. API Gateway sends that as the HTTP response to the client

No mapping templates. Lambda has full control.

### Event Structure (Summary)

| Field | Type | Description |
|-------|------|-------------|
| httpMethod | string | GET, POST, PUT, DELETE |
| path | string | Request path |
| queryStringParameters | object or null | Query params (e.g., `{ "category": "Electronics" }`) |
| pathParameters | object or null | Path params (e.g., `{ "productId": "P123" }`) |
| body | string or null | Request body (POST/PUT) |
| headers | object | Request headers |

### Response Format

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| statusCode | number | Yes | HTTP status code |
| headers | object | Yes (for CORS) | Response headers |
| body | string | Yes | Response body (must be string; use JSON.stringify for JSON) |

### The Decimal Problem

DynamoDB returns all numbers as Python `Decimal` type (not `int` or `float`). Python's `json.dumps()` does not know how to serialize `Decimal`, so it throws: `Object of type Decimal is not JSON serializable`.

**Fix:** Add a `decimal_converter` function and pass it as `default=decimal_converter` to `json.dumps()`. This converter turns `Decimal` into `int` or `float` so JSON can serialize it.

All three handlers below include this fix.

### Complete Lambda Handler: /analytics/revenue-by-category

```python
import json
import boto3
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('ecommerce-revenue-by-category')

def lambda_handler(event, context):
    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type'
    }

    try:
        params = event.get('queryStringParameters') or {}
        category = params.get('category')

        if category:
            response = table.get_item(Key={'category': category})
            item = response.get('Item')
            if not item:
                return {
                    'statusCode': 404,
                    'headers': headers,
                    'body': json.dumps({'error': 'Category not found'})
                }
            body = item
        else:
            response = table.scan()
            body = response['Items']

        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps(body, default=decimal_converter)
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({'error': str(e)})
        }
```

### Lambda Handler for /analytics/top-products

```python
import json
import boto3
from decimal import Decimal
from boto3.dynamodb.conditions import Key

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('ecommerce-top-products')

def decimal_converter(obj):
    if isinstance(obj, Decimal):
        return float(obj) if '.' in str(obj) else int(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

def lambda_handler(event, context):
    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type'
    }

    try:
        params = event.get('queryStringParameters') or {}
        category = params.get('category')
        limit = int(params.get('limit', 10))

        if category:
            response = table.query(
                KeyConditionExpression=Key('category').eq(category),
                Limit=limit
            )
            body = response['Items']
        else:
            response = table.scan()
            body = response['Items']

        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps(body, default=decimal_converter)
        }

    except ValueError:
        return {
            'statusCode': 400,
            'headers': headers,
            'body': json.dumps({'error': 'limit must be a number'})
        }
    except Exception as e:
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({'error': str(e)})
        }
```

**How it works:**

| Request | What happens |
|---------|-------------|
| `GET /analytics/top-products` | Scans entire table, returns all products across all categories |
| `GET /analytics/top-products?category=Electronics` | Queries by partition key `Electronics`, returns up to 10 products |
| `GET /analytics/top-products?category=Electronics&limit=5` | Queries by partition key `Electronics`, returns up to 5 products |
| `GET /analytics/top-products?limit=abc` | Returns 400 Bad Request (`limit must be a number`) |

**Key difference from revenue-by-category:** This table has a composite key (PK + SK), so we use `table.query()` with `KeyConditionExpression` instead of `table.get_item()`. Query returns multiple items sorted by the sort key (`product_id`).

### Lambda Handler for /analytics/daily-summary

```python
import json
import boto3
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
table = dynamodb.Table('ecommerce-daily-order-summary')

def decimal_converter(obj):
    if isinstance(obj, Decimal):
        return float(obj) if '.' in str(obj) else int(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")

def lambda_handler(event, context):
    headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type'
    }

    try:
        params = event.get('queryStringParameters') or {}
        date_str = params.get('date')

        if date_str:
            response = table.get_item(Key={'date_str': date_str})
            item = response.get('Item')
            if not item:
                return {
                    'statusCode': 404,
                    'headers': headers,
                    'body': json.dumps({'error': f'No summary found for date {date_str}'})
                }
            body = item
        else:
            response = table.scan()
            body = response['Items']

        return {
            'statusCode': 200,
            'headers': headers,
            'body': json.dumps(body, default=decimal_converter)
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'headers': headers,
            'body': json.dumps({'error': str(e)})
        }
```

**How it works:**

| Request | What happens |
|---------|-------------|
| `GET /analytics/daily-summary` | Scans entire table, returns all daily summaries |
| `GET /analytics/daily-summary?date=2025-03-09` | Gets single item by partition key `date_str`, returns that day's summary |
| `GET /analytics/daily-summary?date=2099-01-01` | Returns 404 (`No summary found for date 2099-01-01`) |

**Same pattern as revenue-by-category:** Simple primary key (partition key only), so we use `table.get_item()` for a single date and `table.scan()` for all dates.

### Pattern Summary: All Three Handlers

| Endpoint | Table | Key Type | Single Item | All Items |
|----------|-------|----------|-------------|-----------|
| `/analytics/revenue-by-category` | ecommerce-revenue-by-category | PK only (`category`) | `get_item(Key={'category': x})` | `scan()` |
| `/analytics/top-products` | ecommerce-top-products | PK + SK (`category` + `product_id`) | `query(KeyConditionExpression=...)` | `scan()` |
| `/analytics/daily-summary` | ecommerce-daily-summary | PK only (`date_str`) | `get_item(Key={'date_str': x})` | `scan()` |

---

## 6. Authentication and Authorization

### API Keys

- Simple way to identify clients
- You create API keys and attach them to usage plans
- Client sends `x-api-key` header with the key
- **Not very secure:** Keys can be leaked. Use for rate limiting and simple identification, not for sensitive data.

### IAM Authorization

- Request must be signed with AWS Signature Version 4
- Used for AWS-to-AWS calls (e.g., another Lambda calling your API)
- Good for internal services. Not practical for browser/mobile clients.

### Cognito User Pools

- Integrate with Amazon Cognito for user sign-in
- API Gateway validates the JWT token from Cognito
- Use when you have logged-in users (web/mobile app)

### Lambda Authorizers

- Custom auth logic in a Lambda function
- Lambda receives the token/headers and returns an IAM policy (allow/deny)
- Use for custom auth (e.g., validate your own JWT, check API key in database)

### For Our Project

Start **without authentication** to keep things simple. The API will be publicly accessible. For production, add:
- API Keys for basic identification and rate limiting
- Cognito or Lambda Authorizer if you need user-level access control

---

## 7. Throttling and Rate Limiting

### Default Limits

- **Account-level:** 10,000 requests per second, 5,000 burst
- **Per-method:** Can be overridden with usage plans

### Usage Plans with API Keys

Usage plans let you:
- Set throttle: e.g., 100 requests per second
- Set quota: e.g., 10,000 requests per day
- Associate API keys with plans

Clients without a valid API key (or with a key not in a usage plan) can be throttled or blocked.

### Why Throttling Matters

- **Protect backend:** Prevents a runaway client from overwhelming Lambda or DynamoDB
- **Control costs:** Limits unexpected spikes in API and Lambda charges
- **Fair usage:** Ensures one client does not monopolize capacity

For our learning project, default limits are sufficient. For production, define a usage plan and attach API keys.

---

## 8. Console Walkthrough: Building Our Analytics API

### Step 1: Create the API

1. Go to **API Gateway** in the AWS Console
2. Click **Create API**
3. Choose **REST API** (not private)
4. Click **Build**
5. **API name:** `ecommerce-analytics-api`
6. **Endpoint Type:** Regional
7. Click **Create API**

### Step 2: Create the /analytics Resource

1. In the Resources tree, select the root `/`
2. Click **Actions** > **Create Resource**
3. **Resource Name:** `analytics`
4. **Resource Path** will auto-fill as `/analytics`
5. Click **Create Resource**

### Step 3: Create Sub-Resources

Create these under `/analytics`:

1. Select `/analytics`, click **Actions** > **Create Resource**
   - **Resource Name:** `revenue-by-category`
   - **Resource Path:** `/analytics/revenue-by-category`
   - Click **Create Resource**

2. Select `/analytics`, click **Actions** > **Create Resource**
   - **Resource Name:** `top-products`
   - **Resource Path:** `/analytics/top-products`
   - Click **Create Resource**

3. Select `/analytics`, click **Actions** > **Create Resource**
   - **Resource Name:** `daily-summary`
   - **Resource Path:** `/analytics/daily-summary`
   - Click **Create Resource**

### Step 4: Create GET Method on /analytics/revenue-by-category

1. Select `/analytics/revenue-by-category`
2. Click **Actions** > **Create Method**
3. From the dropdown, select **GET**, click the checkmark
4. **Integration type:** Lambda Function
5. **Use Lambda Proxy integration:** Check this
6. **Lambda Function:** Select your Lambda (e.g., `ecommerce-analytics-revenue`)
7. Click **Save**

API Gateway automatically adds the permission for itself to invoke your Lambda function. (Older console versions showed a confirmation prompt; the current console does it silently.)

Repeat for `/analytics/top-products` and `/analytics/daily-summary`, each with its own Lambda or a shared Lambda that routes by path.

### Step 5: Enable CORS

1. Select a resource (e.g., `/analytics/revenue-by-category`)
2. Click **Enable CORS** (button in the resource details pane)
3. The CORS settings page appears with these fields:
   - **Gateway responses:** Check **Default 4XX** and **Default 5XX** so error responses also include CORS headers (otherwise browser blocks error responses too)
   - **Access-Control-Allow-Methods:** OPTIONS is pre-checked. Also check **GET** (and any other methods your resource uses)
   - **Access-Control-Allow-Headers:** Leave the default: `Content-Type,X-Amz-Date,Authorization,X-Api-Key,X-Amz-Security-Token`
   - **Access-Control-Allow-Origin:** `*` (allows any origin; for production, set to your specific domain)
4. Under **Additional settings** (optional, can leave blank for now):
   - **Access-Control-Expose-Headers:** Headers the browser can access from the response (leave blank unless needed)
   - **Access-Control-Max-Age:** How long (in seconds) the browser caches the preflight response (leave blank to use browser default)
   - **Access-Control-Allow-Credentials:** Leave unchecked (only needed if your API uses cookies or HTTP auth)
5. Click **Save**

Repeat for each sub-resource (`/analytics/top-products`, `/analytics/daily-summary`).

With Lambda Proxy integration, your Lambda must still return CORS headers (`Access-Control-Allow-Origin`, etc.) in its response. The CORS configuration here only handles the **OPTIONS preflight** request. API Gateway does not inject CORS headers into your Lambda's actual GET/POST responses.

### Step 6: Deploy the API

Make sure all three resources have their GET methods and CORS configured before deploying. Deployment publishes the **entire API** (all resources and methods) to a stage.

1. Click the **Deploy API** button (top-right area of the Resources page)
2. **Stage:** Select an existing stage or choose **New Stage**
3. **Stage name:** `dev`
4. Click **Deploy**

### Step 7: Get the Invoke URL

1. In the left sidebar, click **Stages**
2. Select your stage (e.g., `dev`)
3. The **Invoke URL** is displayed at the top of the stage details page, e.g.:
   `https://abc123xyz.execute-api.us-east-1.amazonaws.com/dev`

Your endpoints are:
- `https://abc123xyz.execute-api.us-east-1.amazonaws.com/dev/analytics/revenue-by-category`
- `https://abc123xyz.execute-api.us-east-1.amazonaws.com/dev/analytics/top-products`
- `https://abc123xyz.execute-api.us-east-1.amazonaws.com/dev/analytics/daily-summary`

### Step 8: Test Each Endpoint

Use curl or a browser to verify. See Section 9 for example commands.

---

## 9. Testing Your API

### Testing in the Console

1. Select a method (e.g., GET on `/analytics/revenue-by-category`)
2. Click **Test**
3. Add query parameters if needed (e.g., `category` = `Electronics`)
4. Click **Test**
5. View the response body and status code

### Testing with curl

Replace `YOUR_API_ID` and `YOUR_REGION` with your actual values.

**Revenue by category (all):**
```bash
curl "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/revenue-by-category"
```

**Revenue by category (filtered):**
```bash
curl "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/revenue-by-category?category=Electronics"
```

**Top products (all categories):**
```bash
curl "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/top-products"
```

**Top products (by category):**
```bash
curl "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/top-products?category=Electronics&limit=10"
```

**Daily summary (all):**
```bash
curl "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/daily-summary"
```

**Daily summary (by date):**
```bash
curl "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/daily-summary?date=2025-03-09"
```

### Testing with Browser

For GET requests, paste the URL in the address bar. The browser will display the JSON response. Useful for quick checks.

### Testing with Postman

1. Create a new request
2. Set method to GET
3. Enter the full URL (including query params if needed)
4. Send the request

---

## 10. Usage Plans and API Keys

### What Is a Usage Plan?

A usage plan defines **who** can access your API, **how fast**, and **how much**. It combines three things:

1. **Which API stages and methods** the plan covers (e.g., `ecommerce-analytics-api`, stage `prod`, all methods)
2. **Throttling limits** — requests per second and burst capacity
3. **Quota limits** — total number of requests allowed per day, week, or month

Think of it as: **a subscription tier for your API.** A "Free" plan might allow 1,000 requests/day. A "Pro" plan might allow 100,000 requests/day with higher rate limits.

### What Is an API Key?

An API key is a **unique alphanumeric string** (e.g., `a1b2c3d4e5f6g7h8i9j0`) that identifies a client. It is not authentication (it does not prove identity), but it is used for:

- **Identification:** Know which client is making requests
- **Rate limiting:** Enforce per-client throttling and quotas via usage plans
- **Access control (basic):** Block requests without a valid key

The client sends the key in the `x-api-key` HTTP header:
```
x-api-key: a1b2c3d4e5f6g7h8i9j0
```

### How They Work Together

```
API Key ──belongs to──▶ Usage Plan ──attached to──▶ API Stage
   │                        │
   │                        ├── Throttle: 10 req/sec, burst 20
   │                        └── Quota: 5,000 req/day
   │
   └── Client sends x-api-key header
       API Gateway looks up the key
       Finds the usage plan
       Enforces throttle and quota
```

The relationship:
- A **usage plan** can have multiple **API keys** (many clients share the same tier)
- An **API key** belongs to exactly one **usage plan**
- A **usage plan** can be attached to multiple **API stages** (e.g., both `dev` and `prod`)

### Step-by-Step: Require API Key on a Method

Before creating a usage plan, you must tell API Gateway that a method **requires** an API key.

1. Go to your API in the API Gateway console
2. Select a resource (e.g., `/analytics/revenue-by-category`)
3. Select the **GET** method
4. Click **Method Request**
5. Set **API Key Required** to `true`
6. **Deploy the API** (Actions > Deploy API > select stage)

Without this step, API Gateway will not check for API keys even if you create a usage plan.

### Step-by-Step: Create a Usage Plan

The current console uses a single-page form (not a multi-step wizard):

1. In the API Gateway console, click **Usage Plans** in the left sidebar
2. Click **Create usage plan**
3. Fill in the **Usage plan details**:
   - **Name:** `free-tier` (or `basic`, `pro`, etc.)
   - **Description:** `Free tier - limited access`
4. Under **Throttling** (configure rate limits):
   - **Rate:** `10` (requests per second, steady state)
   - **Burst:** `20` (max concurrent requests before throttling kicks in)
5. Under **Quota** (configure total request limit):
   - **Number of requests:** `1000`
   - **Period:** `Day` (options: Day, Week, Month)
6. Under **Associated API stages**, click **Add API stage**:
   - **API:** Select `ecommerce-analytics-api`
   - **Stage:** Select `dev`
   - Click **Add API stage** to confirm
7. Click **Create usage plan**

The usage plan is now created with throttling, quota, and the API stage all configured in one step.

### Step-by-Step: Create an API Key

1. In the left sidebar, click **API Keys**
2. Click **Create API key**
3. Fill in:
   - **Name:** `client-app-key` (descriptive name for the client)
   - Leave **API key** as **Auto Generate**
4. Click **Save**

### Step-by-Step: Add the API Key to the Usage Plan

1. In the left sidebar, click **Usage Plans**
2. Click on your usage plan (e.g., `free-tier`)
3. Go to the **Associated API keys** tab
4. Click **Add API key to usage plan**
5. Search for and select `client-app-key`
6. Click **Add API key**

The API key is now linked to the usage plan. Any client sending this key will be subject to the plan's throttle and quota limits.

### Testing with the API Key

After all the above, test that the key enforcement works:

**Without API key (should fail with 403):**
```bash
curl "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/revenue-by-category"
```

Response:
```json
{"message": "Forbidden"}
```

**With API key (should succeed with 200):**
```bash
curl -H "x-api-key: YOUR_API_KEY_VALUE" \
  "https://YOUR_API_ID.execute-api.YOUR_REGION.amazonaws.com/dev/analytics/revenue-by-category"
```

Response:
```json
[{"category": "Electronics", "total_revenue": 15420.50, ...}]
```

To find your API key value: Go to **API Keys** in the left sidebar, click the key name, click **Show** next to **API Key**.

### Multiple Usage Plans (Tiered Access)

You can create multiple plans for different access levels:

| Plan | Rate (req/sec) | Burst | Quota | Use Case |
|------|----------------|-------|-------|----------|
| **Free** | 5 | 10 | 1,000/day | Trial users, hobbyists |
| **Basic** | 50 | 100 | 50,000/day | Small applications |
| **Pro** | 500 | 1,000 | 1,000,000/day | Production workloads |

Each client gets an API key assigned to the appropriate plan. Upgrading a client means moving their API key from one plan to another.

### What Happens When Limits Are Exceeded

**Throttle exceeded (rate limit):**
- API Gateway returns **429 Too Many Requests**
- The client should retry after a short delay (exponential backoff)

**Quota exceeded (daily/monthly limit):**
- API Gateway returns **429 Too Many Requests** with message `"Limit Exceeded"`
- The client must wait until the quota resets (next day/week/month) or upgrade their plan

### Important Notes

| Point | Detail |
|-------|--------|
| **API Key ≠ Authentication** | API keys identify callers but do not authenticate them. Anyone with the key can use it. For security, combine with IAM, Cognito, or a Lambda Authorizer. |
| **Deploy after changes** | After setting "API Key Required" on a method, you must deploy the API for it to take effect. |
| **Key in header, not URL** | The key goes in the `x-api-key` header, not as a query parameter. This prevents the key from appearing in server logs and browser history. |
| **Usage data** | You can view per-key usage (request counts) in the usage plan dashboard. Useful for billing and monitoring. |

---

## 11. API Gateway Pricing

### REST API

- **Requests:** $3.50 per million requests
- **Data transfer:** Standard AWS data transfer rates (out to internet, etc.)

### HTTP API

- **Requests:** $1.00 per million requests
- **Data transfer:** Same as REST API

### Free Tier

- **REST API:** 1 million API calls per month for the first 12 months
- **HTTP API:** 1 million API calls per month for the first 12 months

### Caching

- Optional. Cache responses at the edge.
- **Cost:** About $0.02 per hour for 0.5 GB cache
- Use when you have repeated requests for the same data

### Our Project

With a few hundred or few thousand requests per day, we stay well within the free tier. Expect negligible cost for this learning project.

---

## 12. Best Practices

| Practice | Why |
|----------|-----|
| Use HTTP API unless you need REST API features | Cheaper, faster, simpler |
| Enable CORS properly | Required for browser-based clients |
| Use stages for environments (dev, prod) | Separate URLs, safe deployments |
| Set up throttling | Protects backend and controls cost |
| Validate request parameters | Fail fast, return clear errors |
| Use descriptive resource paths | `/analytics/revenue-by-category` not `/r` |
| Return proper HTTP status codes | 200 OK, 404 Not Found, 500 Internal Server Error |

---

## 13. Common Pitfalls

### Forgetting CORS

**Symptom:** Frontend gets "blocked by CORS policy" in the browser console.

**Fix:** Include CORS headers in every Lambda response:
```python
headers = {
    'Access-Control-Allow-Origin': '*',
    'Content-Type': 'application/json'
}
```

Enable CORS on the API Gateway resources (adds OPTIONS method). For Lambda Proxy, your Lambda must return these headers.

### Wrong Lambda Response Format

**Symptom:** API returns 502 Bad Gateway or empty response.

**Fix:** Lambda must return exactly:
```python
{
    'statusCode': 200,
    'headers': {'Content-Type': 'application/json', ...},
    'body': json.dumps(data)  # body must be a string
}
```

If `body` is a dict instead of a string, API Gateway will fail. Use `json.dumps()`.

### Not Deploying After Changes

**Symptom:** Changes in the console do not appear when you call the API.

**Fix:** After editing resources or methods, click **Actions** > **Deploy API** and select your stage. Changes take effect only after deployment.

### Timeout: 29 Seconds

**Symptom:** Long-running Lambda succeeds, but API returns 504 Gateway Timeout.

**Fix:** API Gateway has a **29-second maximum** timeout. Lambda can run up to 15 minutes, but API Gateway will stop waiting at 29 seconds. Optimize your Lambda or use asynchronous patterns for long operations.

### Missing Lambda Invoke Permission

**Symptom:** API returns 500 with "Execution failed due to configuration error: Invalid permissions on Lambda function".

**Fix:** API Gateway needs permission to invoke your Lambda. When you create the integration, AWS usually adds it. If not, add a resource-based policy on the Lambda:
```json
{
  "Effect": "Allow",
  "Principal": { "Service": "apigateway.amazonaws.com" },
  "Action": "lambda:InvokeFunction",
  "Resource": "arn:aws:lambda:region:account:function:YourFunction",
  "Condition": {
    "ArnLike": {
      "AWS:SourceArn": "arn:aws:execute-api:region:account:api-id/*"
    }
  }
}
```

---
