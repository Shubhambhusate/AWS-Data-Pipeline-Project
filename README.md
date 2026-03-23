# AWS Data Pipeline Project - Learn AWS by Building

A hands-on learning project to master AWS services by building a real-world **e-commerce analytics data pipeline**.

## What You'll Build

An end-to-end data pipeline that:
1. **Generates** fake e-commerce order data (Python)
2. **Ingests** data into S3 with Lambda-based processing
3. **Transforms** data using AWS Glue ETL jobs
4. **Queries** data with Athena (serverless SQL)
5. **Serves** analytics via DynamoDB + API Gateway
6. **Streams** real-time data through Kinesis
7. **Monitors** everything with CloudWatch + SNS alerts

## AWS Services Covered

| Phase | Services | What You Learn |
|-------|----------|---------------|
| 1 - Ingestion | IAM, S3, Lambda, CloudWatch Logs | Foundations, serverless, event-driven |
| 2 - Transform | Glue, Athena, S3 | ETL, data catalog, SQL analytics |
| 3 - Serve & Monitor | DynamoDB, API Gateway, CloudWatch, SNS | NoSQL, REST APIs, observability |
| 4 - Streaming | Kinesis, Lambda | Real-time processing |

## Project Structure

```
AWS-Data-Pipeline-Project/
├── notes/                      # Detailed learning notes for each AWS service
│   ├── 01-aws-fundamentals/
│   ├── 02-s3-deep-dive/
│   ├── 03-iam-and-security/
│   ├── 04-lambda-serverless/
│   ├── 05-glue-etl/
│   ├── 06-athena-querying/
│   ├── 07-dynamodb/
│   ├── 08-api-gateway/
│   ├── 09-kinesis-streaming/
│   ├── 10-cloudwatch-monitoring/
│   ├── 11-sns-notifications/
│   └── 12-architecture-patterns/
├── src/
│   ├── data_generator/         # Python scripts to generate fake order data
│   ├── lambda_functions/       # All Lambda function code
│   │   ├── s3_processor/       # Triggered by S3 events
│   │   ├── api_handler/        # REST API backend
│   │   └── stream_consumer/    # Kinesis stream processor
│   ├── glue_jobs/              # PySpark ETL scripts
│   └── utils/                  # Shared helper code
├── tests/                      # Unit tests
├── configs/                    # Sample IAM policies, AWS CLI configs
├── requirements.txt
└── README.md
```

## Getting Started

### Prerequisites
- An AWS account (free tier is sufficient for most of this project)
- Python 3.9+
- AWS CLI installed and configured

### Setup
```bash
# Clone/navigate to this project
cd AWS-Data-Pipeline-Project

# Create a virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Learning Path
Start with `notes/01-aws-fundamentals/` and follow the numbered sequence. Each notes folder contains theory, console walkthroughs, and references to the code you'll build.

## Estimated Cost

This project is designed to stay within **AWS Free Tier** limits. Key free tier allowances:
- **S3**: 5 GB storage, 20,000 GET, 2,000 PUT requests/month
- **Lambda**: 1M requests, 400,000 GB-seconds/month
- **DynamoDB**: 25 GB storage, 25 RCU/WCU
- **Glue**: First 1M objects in Data Catalog free
- **Athena**: $5 per TB scanned (our data will be tiny)
- **Kinesis**: Not in free tier (~$0.015/shard-hour, use sparingly)

> Always set up billing alerts (covered in the fundamentals notes) to avoid surprises.
