# IAM Policy Templates for E-Commerce Data Pipeline

These JSON policy files are referenced by the IAM learning notes (`notes/03-iam-and-security/README.md`). Use them when creating IAM roles and policies for the pipeline.

## Trust Policies (Assume Role)

| File | Use With | Purpose |
|------|----------|---------|
| `lambda-trust-policy.json` | Lambda execution roles | Allows Lambda service to assume the role |
| `glue-trust-policy.json` | Glue service role | Allows Glue service to assume the role |

## Permission Policies

| File | Attach To | Purpose |
|------|-----------|---------|
| `lambda-s3-processor-policy.json` | `ecommerce-lambda-s3-role` | S3 processor Lambda: read raw, write processed, CloudWatch Logs |
| `lambda-api-handler-policy.json` | `ecommerce-lambda-api-role` | API handler Lambda: read DynamoDB analytics table, CloudWatch Logs |
| `lambda-kinesis-consumer-policy.json` | `ecommerce-lambda-kinesis-role` | Kinesis consumer Lambda: read stream, write DynamoDB, CloudWatch Logs |
| `glue-etl-policy.json` | `ecommerce-glue-role` | Glue ETL: read processed bucket, write analytics bucket, Glue catalog |
| `s3-read-only-policy.json` | Users/roles | Read-only access to raw bucket (reusable) |
| `ecommerce-pipeline-lambda-policy.json` | Lambda S3 processor | Consolidated policy (alternative to lambda-s3-processor-policy) |

## Customization

Replace placeholder values with your actual resource names:

- **Buckets:** `shubham-ecommerce-raw`, `shubham-ecommerce-processed`, `shubham-ecommerce-analytics`
- **DynamoDB tables:** `ecommerce-analytics`, `ecommerce-realtime-events`
- **Glue database:** `ecommerce_db`
- **Kinesis stream:** `ecommerce-orders-stream`

## Usage

```bash
# Create trust policy for Lambda role
aws iam create-role \
  --role-name ecommerce-lambda-s3-role \
  --assume-role-policy-document file://configs/iam-policies/lambda-trust-policy.json

# Create and attach permission policy
aws iam create-policy \
  --policy-name ecommerce-lambda-s3-access \
  --policy-document file://configs/iam-policies/lambda-s3-processor-policy.json

aws iam attach-role-policy \
  --role-name ecommerce-lambda-s3-role \
  --policy-arn arn:aws:iam::YOUR_ACCOUNT_ID:policy/ecommerce-lambda-s3-access
```
