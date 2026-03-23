# AWS Fundamentals

This document covers the foundational concepts you need before building the e-commerce data pipeline. If you have some AWS exposure already, treat this as a structured refresher and reference.

---

## 1. What is Cloud Computing?

### What is it?

Cloud computing is the on-demand delivery of IT resources over the internet. Instead of buying and maintaining physical servers, storage, and networking gear, you rent access to these resources from a cloud provider (like AWS). You pay only for what you use, and the provider manages the underlying hardware.

### Why do we need it?

Traditional IT requires upfront capital investment, long procurement cycles, and ongoing maintenance. Cloud computing shifts this to an operational expense model: you provision resources in minutes, scale up or down as needed, and offload infrastructure management to experts.

### Key Concepts

| Term | Definition |
|------|------------|
| **On-Demand** | Resources are provisioned when you request them, without human intervention from the provider |
| **Elasticity** | Ability to scale resources up or down automatically based on demand |
| **Self-Service** | Users provision and manage resources through APIs or consoles without contacting support |
| **Resource Pooling** | Provider serves multiple customers from shared physical infrastructure (multi-tenancy) |
| **Measured Service** | Usage is metered and billed (pay-as-you-go) |

### On-Premises vs Cloud Comparison

| Aspect | On-Premises | Cloud |
|--------|-------------|-------|
| **Capital Cost** | High upfront (servers, racks, cooling) | No upfront; pay as you go |
| **Scaling** | Manual; buy more hardware | Elastic; add capacity in minutes |
| **Maintenance** | Your team patches, upgrades, replaces | Provider handles infrastructure |
| **Geographic Reach** | Limited to your data centers | Deploy globally in minutes |
| **Disaster Recovery** | Expensive; requires duplicate sites | Built-in; use multiple regions |
| **Time to Deploy** | Weeks to months | Minutes to hours |

### IaaS, PaaS, SaaS Explained

These are three layers of cloud service models, each offering different levels of abstraction:

**Infrastructure as a Service (IaaS)**
- You get: Virtual machines, storage, networking
- You manage: OS, runtime, applications, data
- Provider manages: Physical hardware, hypervisor
- **Examples:** Amazon EC2, Amazon S3, Amazon VPC

**Platform as a Service (PaaS)**
- You get: Runtime environment, databases, development tools
- You manage: Applications, data
- Provider manages: OS, runtime, infrastructure
- **Examples:** AWS Elastic Beanstalk, AWS Lambda, Amazon RDS

**Software as a Service (SaaS)**
- You get: Complete application
- You manage: Configuration, user access
- Provider manages: Everything else
- **Examples:** Amazon WorkSpaces, AWS Management Console (partially)

Our pipeline uses a mix: S3 (IaaS), Lambda (PaaS), Glue (PaaS), DynamoDB (PaaS).

### Benefits

- **Elasticity:** Scale out during peak (e.g., Black Friday) and scale in during quiet periods. No over-provisioning.
- **Pay-as-you-go:** No long-term contracts for most services. Stop paying when you stop using.
- **Global reach:** Deploy in multiple regions to reduce latency and comply with data residency requirements.
- **Speed and agility:** Launch new environments in minutes instead of weeks.
- **Focus on innovation:** Spend time building features, not managing servers.

---

## 2. AWS Global Infrastructure

### What is it?

AWS runs data centers in geographic clusters called **Regions**. Each Region contains multiple **Availability Zones** (AZs)—physically separate data centers with independent power and networking. **Edge Locations** are smaller sites used by CloudFront (CDN) to cache content closer to users.

### Why do we need it?

- **Latency:** Deploy close to users for faster response times.
- **Resilience:** Use multiple AZs for high availability.
- **Compliance:** Some regulations require data to stay in specific countries.
- **Cost:** Data transfer between regions costs more than within a region.

### Key Concepts

| Term | Definition |
|------|------------|
| **Region** | A geographic area (e.g., US East) containing multiple AZs. Resources are region-scoped. |
| **Availability Zone (AZ)** | One or more discrete data centers within a region. AZs are isolated from failures in other AZs. |
| **Edge Location** | A site where CloudFront caches content. Not used for running workloads. |
| **Regional Services** | Services like EC2, S3, DynamoDB are regional; you choose a region when creating resources. |
| **Global Services** | IAM, CloudFront, Route 53 are global; not tied to a single region. |

### Regions: What They Are and How to Choose

A **Region** is a physical location where AWS clusters data centers. When you create resources (e.g., an S3 bucket, a Lambda function), you choose a region. Data does not replicate across regions by default.

**How to choose a region:**
1. **Latency:** Pick a region close to your users or data sources.
2. **Compliance:** Some industries require data residency (e.g., EU GDPR).
3. **Service availability:** Newer services may launch in some regions first.
4. **Pricing:** Prices vary by region (e.g., us-east-1 is often cheapest).
5. **Data transfer:** Cross-region transfer incurs charges.

### Availability Zones (AZs) and Why They Matter

Each Region has multiple **Availability Zones**—physically separate data centers, typically miles apart, with independent power, cooling, and networking. A failure in one AZ should not affect others.

**Why AZs matter:**
- **High availability:** Run workloads across 2+ AZs so a single AZ failure does not take you down.
- **Disaster recovery:** Replicate data across AZs for durability.
- **Low latency:** AZs within a region are connected by low-latency links.

When you create resources like EC2 instances or RDS databases, you can specify which AZ(s) to use. For our pipeline, S3 and DynamoDB automatically replicate across AZs within a region.

### Edge Locations and CloudFront (Brief)

**Edge Locations** are points of presence (PoPs) where AWS caches content for CloudFront (Amazon's CDN). When a user requests a file, CloudFront serves it from the nearest edge location if cached, reducing latency and load on the origin.

For our data pipeline, we primarily use regional services. CloudFront is more relevant when serving web applications or APIs to global users.

### Popular Regions Reference Table

| Region Code | Location | AZs | Notes |
|-------------|----------|-----|-------|
| us-east-1 | US East (N. Virginia) | 6 | Default for many services; often cheapest |
| us-east-2 | US East (Ohio) | 3 | Good US East alternative |
| us-west-1 | US West (N. California) | 3 | West coast US |
| us-west-2 | US West (Oregon) | 4 | Popular; many services |
| eu-west-1 | Europe (Ireland) | 3 | Major EU region |
| eu-central-1 | Europe (Frankfurt) | 3 | EU; strong compliance |
| ap-south-1 | Asia Pacific (Mumbai) | 3 | India |
| ap-southeast-1 | Asia Pacific (Singapore) | 3 | Southeast Asia |
| ap-northeast-1 | Asia Pacific (Tokyo) | 4 | Japan |
| ap-northeast-2 | Asia Pacific (Seoul) | 3 | South Korea |

---

## 3. AWS Account Setup

### What is it?

An AWS account is your entry point to AWS. It includes a root user (full access), IAM users and roles for day-to-day use, and billing. Proper setup involves securing the root account, creating an admin user, and configuring the AWS CLI.

### Why do we need it?

- **Security:** The root account has unrestricted access. Compromise = total account compromise. Use IAM users/roles for daily work.
- **Automation:** The AWS CLI and SDKs require credentials. Configuring them once enables scripts and pipelines.
- **Collaboration:** IAM lets you grant least-privilege access to team members.

### Key Concepts

| Term | Definition |
|------|------------|
| **Root User** | The email and password used to create the account. Has full access. Use only for account-level tasks. |
| **IAM User** | An identity for a person or application. Has its own credentials and permissions. |
| **IAM Role** | An identity with permissions, assumed temporarily (e.g., by Lambda, EC2). No long-term credentials. |
| **MFA** | Multi-Factor Authentication. Adds a second factor (e.g., TOTP app) beyond password. |
| **Access Key** | A key pair (Access Key ID + Secret Access Key) for programmatic access. |

### Step-by-Step: Creating an AWS Account

1. Go to [aws.amazon.com](https://aws.amazon.com) and click **Create an AWS Account**.
2. Enter your email address and choose a password. Use a strong, unique password.
3. Choose **Personal** or **Business** account type.
4. Enter contact information (name, address, phone).
5. Enter payment information. A credit card is required; you will not be charged if you stay within Free Tier.
6. Verify your identity via phone (SMS or voice).
7. Choose a support plan (Basic is free).
8. Confirm your email address via the link AWS sends.

### Setting Up MFA on Root Account (CRITICAL)

The root account can close the account, change billing, and disable MFA. If compromised, an attacker has full control. MFA significantly reduces this risk.

**Steps:**
1. Sign in as the root user.
2. Go to **IAM** > **Dashboard** > **Add MFA to your root account** (or Account > Security credentials).
3. Click **Assign MFA**.
4. Choose **Authenticator app** (e.g., Google Authenticator, Authy).
5. Scan the QR code with your app.
6. Enter two consecutive codes from the app to verify.
7. Click **Assign MFA**.

Store backup codes in a secure place. Do not use the root account for daily tasks.

### Creating an IAM Admin User (Never Use Root for Daily Work)

**Steps:**
1. Sign in as root, go to **IAM** > **Users** > **Create user**.
2. Enter a username (e.g., `admin-yourname`).
3. Select **Provide user access to the AWS Management Console**.
4. Choose **Custom password** and set a strong password. Uncheck "Users must create a new password" if this is your personal account.
5. Click **Next**.
6. Choose **Attach policies directly** and select **AdministratorAccess** (or a custom policy with the permissions you need).
7. Click **Next** through tags (optional) and **Create user**.
8. Save the sign-in URL (e.g., `https://123456789012.signin.aws.amazon.com/console`) and the user's password.
https://861276123343.signin.aws.amazon.com/console

From now on, sign in as this IAM user, not the root user. Use root only for tasks that require it (e.g., changing account settings, closing the account).

### Installing and Configuring AWS CLI

**Install (macOS with Homebrew):**
```bash
brew install awscli
```

**Install (Windows with MSI):**
Download from [AWS CLI Install](https://aws.amazon.com/cli/) and run the installer.

**Configure:**
```bash
aws configure
```

You will be prompted for:
- **AWS Access Key ID:** Create one in IAM > Users > Your user > Security credentials > Create access key.
- **AWS Secret Access Key:** Shown only once when you create the key.
- **Default region name:** e.g., `us-east-1`.
- **Default output format:** `json` (recommended).

**Verify:**
```bash
aws sts get-caller-identity
```

You should see your account ID, user ARN, and user ID.

---

## 4. AWS Pricing Model

### What is it?

AWS uses a **pay-as-you-go** model: you pay for the resources you consume, with no long-term commitment for most services. Free Tier offers limited free usage for new accounts and certain services.

### Why do we need it?

- **Cost control:** Understand pricing to avoid surprises and optimize spend.
- **Free Tier:** New accounts get free usage for 12 months (or always-free for some services). Our pipeline is designed to stay within these limits.
- **Billing alerts:** Set thresholds to get notified before costs escalate.

### Key Concepts

| Term | Definition |
|------|------------|
| **Pay-as-you-go** | No upfront fees; pay only for what you use. |
| **Free Tier** | Free usage for eligible accounts. Types: Always Free, 12-Month Free, Trials. |
| **Reserved Instances / Savings Plans** | Commit to usage for 1–3 years for discounts (not relevant for our serverless pipeline). |
| **Data Transfer** | Data in is free; data out to the internet is charged. Cross-region transfer has costs. |

### Pay-As-You-Go Explained

- **No minimum fee:** You can have $0 spend if you use nothing.
- **Per-second or per-request billing:** Many services bill in small increments (e.g., Lambda per 1ms, S3 per request).
- **No termination fees:** Stop using a service and stop paying.
- **Volume discounts:** Some services offer lower rates at higher usage.

### Free Tier: 3 Types

| Type | Description | Example |
|------|-------------|---------|
| **Always Free** | Free forever, regardless of account age | 5 GB S3 storage, 1M Lambda requests/month |
| **12-Month Free** | Free for 12 months from account creation | 750 hours EC2 t2.micro/month |
| **Trials** | Short-term free trials | 30-day free trial for some services |

Eligibility: Free Tier applies to accounts that have not exceeded 12 months of existence (for 12-month offers) and are in good standing. Always-free offers apply regardless of account age.

### Free Tier Limits for Our Pipeline Services

| Service | Free Tier | Notes |
|---------|-----------|-------|
| **S3** | 5 GB standard storage, 20,000 GET requests, 2,000 PUT requests/month | Sufficient for small datasets |
| **Lambda** | 1 million requests/month, 400,000 GB-seconds compute/month | Very generous for development |
| **DynamoDB** | 25 GB storage, 25 read capacity units (RCU), 25 write capacity units (WCU) | Use on-demand for variable workloads |
| **Glue** | 1 million objects in Data Catalog, 1 million requests/month | Tables/partitions count as objects |
| **CloudWatch** | 5 GB logs ingestion, 10 custom metrics, 10 alarms, 1M API requests | Adequate for monitoring |
| **Athena** | No free tier for queries | $5 per TB scanned; tiny datasets cost cents |
| **Kinesis** | Not in Free Tier | ~$0.015/shard-hour; use sparingly for learning |

### How to Set Up Billing Alerts

Billing alerts notify you when costs approach or exceed a threshold. Use **AWS Budgets** (not the older Billing Alerts, which are deprecated).

**Step-by-step (Console):**

1. Sign in to the AWS Management Console.
2. Open **Billing and Cost Management** (search in the top bar or go to `https://console.aws.amazon.com/billing/`).
3. In the left navigation, click **Budgets**.
4. Click **Create budget**.
5. Choose **Cost budget** > **Next**.
6. **Budget setup:**
   - Name: e.g., `Monthly-Free-Tier-Guard`
   - Period: Monthly
   - Recurring budget
   - Budgeted amount: e.g., `10` (USD) for a safety net above Free Tier
7. **Configure alerts:**
   - Add alert: 80% of budgeted amount (e.g., $8)
   - Add alert: 100% of budgeted amount (e.g., $10)
   - Add alert: Forecasted to exceed (optional)
8. **Notification:**
   - Email: Enter your email address.
   - (Optional) Add SNS topic for programmatic alerts.
9. Click **Create budget**.

**Notes:**
- AWS provides a limited number of free budget days per month; additional budgets cost about $0.02/day.
- Confirm any SNS email subscriptions via the confirmation link.
- Review budgets periodically and adjust thresholds as needed.

---

## 5. Core AWS Service Categories

### What is it?

AWS offers hundreds of services grouped into categories: Compute, Storage, Database, Networking, Security, Analytics, Application Integration, and more. Understanding these categories helps you choose the right service for each task.

### Why do we need it?

Our pipeline uses services from multiple categories. A mental map of categories and key services speeds up design and troubleshooting.

### Overview by Category

| Category | Purpose | Key Services |
|----------|---------|--------------|
| **Compute** | Run code and workloads | EC2, Lambda, ECS, Fargate |
| **Storage** | Store and retrieve data | S3, EBS, EFS, Glacier |
| **Database** | Managed databases | RDS, DynamoDB, Aurora, DocumentDB |
| **Networking** | Connect and route traffic | VPC, CloudFront, Route 53, API Gateway |
| **Security** | Identity and access control | IAM, Secrets Manager, KMS, WAF |
| **Analytics** | Process and analyze data | Athena, Glue, EMR, Redshift, Kinesis |
| **Application Integration** | Decouple and orchestrate | SQS, SNS, EventBridge, Step Functions |

### Key Services (One-Line Descriptions)

**Compute**
- **EC2:** Virtual servers; full control over OS and configuration.
- **Lambda:** Serverless functions; run code without managing servers.
- **ECS/Fargate:** Run containers; Fargate is serverless containers.

**Storage**
- **S3:** Object storage; unlimited scalability, durable, cheap.
- **EBS:** Block storage for EC2; persistent disks.
- **Glacier:** Archive storage; very low cost, retrieval takes time.

**Database**
- **RDS:** Managed relational databases (MySQL, PostgreSQL, etc.).
- **DynamoDB:** Managed NoSQL; key-value and document; serverless scaling.
- **Aurora:** MySQL/PostgreSQL-compatible; high performance, auto-scaling.

**Networking**
- **VPC:** Isolated network; define subnets, route tables, security groups.
- **CloudFront:** CDN; cache and deliver content at the edge.
- **API Gateway:** Create and manage REST and WebSocket APIs.

**Security**
- **IAM:** Users, roles, policies; control who can do what.
- **Secrets Manager:** Store and rotate secrets (passwords, API keys).
- **KMS:** Key management for encryption.

**Analytics**
- **Athena:** Serverless SQL over data in S3.
- **Glue:** ETL; data catalog, crawlers, Spark jobs.
- **Kinesis:** Real-time streaming; ingest and process event streams.

**Application Integration**
- **SQS:** Message queues; decouple producers and consumers.
- **SNS:** Pub/sub; fan-out notifications.
- **EventBridge:** Event bus; route events to targets.

### Services We Use in Our Data Pipeline

| Pipeline Stage | AWS Services |
|----------------|--------------|
| **Ingestion** | S3, Lambda, IAM, CloudWatch Logs |
| **Transform** | Glue, Athena, S3 |
| **Serve** | DynamoDB, API Gateway |
| **Stream** | Kinesis, Lambda |
| **Monitor** | CloudWatch, SNS |

---

## 6. How Our Pipeline Fits Together

### High-Level Architecture

We are building an **e-commerce analytics data pipeline** that:

1. **Generates** fake order data (Python scripts).
2. **Ingests** data into S3, with Lambda processing files on upload.
3. **Transforms** data using AWS Glue ETL jobs (catalog, crawl, Spark).
4. **Queries** data with Athena (serverless SQL over S3).
5. **Serves** analytics via DynamoDB and API Gateway (REST API).
6. **Streams** real-time data through Kinesis and Lambda.
7. **Monitors** everything with CloudWatch and SNS alerts.

### Service Mapping to Pipeline Stages

| Stage | Services | Role |
|-------|----------|------|
| **Ingestion** | S3, Lambda, IAM | Raw data lands in S3; Lambda is triggered on upload to validate, enrich, or move files |
| **Transform** | Glue, Athena, S3 | Glue crawls S3, builds catalog, runs ETL; Athena queries transformed data |
| **Serve** | DynamoDB, API Gateway | Aggregated metrics stored in DynamoDB; API Gateway exposes REST endpoints |
| **Stream** | Kinesis, Lambda | Real-time events flow through Kinesis; Lambda processes and writes to DynamoDB or S3 |
| **Monitor** | CloudWatch, SNS | Logs, metrics, alarms; SNS sends email/SMS when thresholds are breached |

### Data Flow

```
[Python Data Generator]
        |
        v
[S3 Bucket - Raw Zone]  -->  [Lambda: S3 Event Trigger]  -->  [S3 Bucket - Processed Zone]
        |                                                              |
        v                                                              v
[Glue Crawler]  -->  [Glue Data Catalog]  <--  [Glue ETL Job]
        |                    |
        v                    v
[Athena Queries]  -->  [Aggregated Results]
        |                    |
        v                    v
[DynamoDB]  <--  [API Gateway]  <--  [Clients/Dashboards]

[Kinesis Stream]  -->  [Lambda: Stream Consumer]  -->  [DynamoDB / S3]
```

**Flow summary:**
1. **Batch path:** Data generator writes to S3 → Lambda processes on upload → Glue crawls and catalogs → Glue ETL transforms → Athena queries → Results to DynamoDB or direct query.
2. **Real-time path:** Events go to Kinesis → Lambda consumes and processes → Writes to DynamoDB or S3.
3. **Serve path:** API Gateway receives requests → Lambda or direct integration → DynamoDB returns data.
4. **Monitor path:** CloudWatch collects logs and metrics → Alarms trigger SNS → Notifications sent.

---

## 7. Key Terminology Glossary

| Term | Definition |
|------|------------|
| **ARN** | Amazon Resource Name; unique identifier for AWS resources. Format: `arn:aws:service:region:account:resource` |
| **Region** | Geographic area containing multiple Availability Zones |
| **AZ** | Availability Zone; isolated data center within a region |
| **VPC** | Virtual Private Cloud; isolated network in AWS |
| **IAM** | Identity and Access Management; users, roles, policies |
| **SDK** | Software Development Kit; libraries to call AWS APIs (e.g., boto3 for Python) |
| **CLI** | Command Line Interface; `aws` command-line tool |
| **CloudFormation** | Infrastructure as Code; define and deploy resources via templates |
| **Tags** | Key-value metadata on resources for organization and cost allocation |
| **Endpoint** | URL or hostname to access an AWS service (e.g., `s3.us-east-1.amazonaws.com`) |
| **Partition** | Top-level grouping of regions (e.g., `aws`, `aws-cn`, `aws-us-gov`) |
| **Account ID** | 12-digit identifier for your AWS account |
| **Root User** | The identity that created the account; has full access |
| **IAM User** | Identity with long-term credentials for a person or application |
| **IAM Role** | Identity assumed temporarily; no permanent credentials |
| **Policy** | JSON document defining permissions (allow/deny) |
| **Bucket** | S3 container for objects; globally unique name |
| **Object** | File stored in S3; key + data + metadata |
| **Stream** | Kinesis stream; ordered sequence of records |
| **Shard** | Unit of throughput in Kinesis; 1 MB/s write, 2 MB/s read per shard |
| **Invocation** | Single execution of a Lambda function |
| **Cold Start** | First invocation of a Lambda after idle period; higher latency |
| **Crawler** | Glue component that scans data sources and populates the Data Catalog |
| **Data Catalog** | Glue metadata store; tables, schemas, partitions |
| **ETL** | Extract, Transform, Load; process to move and transform data |
| **RCU** | Read Capacity Unit; DynamoDB throughput for reads |
| **WCU** | Write Capacity Unit; DynamoDB throughput for writes |
| **Log Group** | CloudWatch container for log streams |
| **Alarm** | CloudWatch rule that triggers when a metric crosses a threshold |
| **Topic** | SNS channel for pub/sub; subscribers receive messages |

---

*Next: [02-s3-deep-dive](../02-s3-deep-dive/) — Deep dive into S3 for the ingestion layer.*
