# IAM and Security

This document covers AWS Identity and Access Management (IAM) in depth. IAM is the foundation for securing your e-commerce data pipeline. Every service—Lambda, Glue, S3, DynamoDB, Kinesis—relies on IAM to determine who (or what) can perform which actions. Understanding IAM is non-negotiable for building a secure, production-ready pipeline.

---

## 1. What is IAM?

### Identity and Access Management Overview

IAM is the AWS service that controls **authentication** (who you are) and **authorization** (what you can do). It answers two questions:

1. **Who** is making the request? (Identity)
2. **What** are they allowed to do? (Permissions)

Every API call to AWS—whether from the console, CLI, SDK, or another AWS service—is evaluated by IAM. If the identity lacks the required permission, the request is denied.

### Why IAM is the MOST Important Service to Understand

- **Everything flows through IAM:** Lambda cannot read S3 without an execution role. Glue cannot write to your analytics bucket without a service role. A misconfigured policy can break your entire pipeline or, worse, expose data.
- **Security is foundational:** You cannot retrofit security. A pipeline built with overly permissive policies (e.g., `"Resource": "*"`) is a liability from day one.
- **Least privilege is a discipline:** IAM forces you to think explicitly about what each component needs. This mindset carries over to all security decisions.
- **Audit and compliance:** IAM integrates with CloudTrail. Every permission check is logged. For compliance (SOC2, HIPAA, etc.), you need a clear picture of who can access what.

### IAM is Global (Not Region-Specific)

Unlike S3, EC2, or Lambda, IAM is **global**. Users, groups, roles, and policies exist at the account level. You do not select a region when creating an IAM user or role. This means:

- One IAM user can access resources in any region (if they have permission)
- Roles can be assumed by services in any region
- Policies are evaluated the same way regardless of where the resource lives

### Root Account vs IAM Users

| Aspect | Root Account | IAM User |
|--------|--------------|----------|
| **Identity** | The email you used to create the AWS account | A named identity you create |
| **Permissions** | Full, unrestricted access to everything | Explicitly granted via policies |
| **Credentials** | Email + password; can create access keys | Can have console password and/or access keys |
| **MFA** | Recommended; required for sensitive operations | Recommended for all users |
| **Use case** | Account recovery, billing, initial setup | Daily work, automation, applications |

**Rule of thumb:** Never use the root account for daily work. Create an IAM user with admin permissions (or use AWS Organizations) and use that. Lock down the root account with MFA and use it only when absolutely necessary (e.g., changing account settings, closing the account).

---

## 2. IAM Identities

### Users

An **IAM user** represents a person or an application that interacts with AWS. Users have a name and credentials.

**What they represent:**
- **People:** Developers, data engineers, admins who sign in to the console or use the CLI
- **Applications:** Scripts, CI/CD pipelines, or legacy systems that use access keys (prefer roles when possible)

**Console access vs programmatic access:**
- **Console access:** User signs in at `https://signin.aws.amazon.com` with a username and password. Requires a password to be set.
- **Programmatic access:** User (or application) uses **access keys** to call AWS APIs via CLI, SDK, or HTTP. No password needed.

You can enable one or both. For a human doing both console and CLI work, enable both. For a CI/CD pipeline, enable only programmatic access.

**Access keys (access key ID + secret access key):**
- **Access Key ID:** A 20-character identifier (e.g., `AKIA****************`)
- **Secret Access Key:** A 40-character secret (e.g., `****************************************`)

The secret is shown only once at creation. Store it securely (e.g., AWS Secrets Manager, environment variables). Never commit it to version control.

### Groups

A **group** is a logical collection of IAM users. Groups simplify permission management: attach a policy to a group, and every user in that group inherits it.

**Key properties:**
- Policies attached to groups apply to all members
- A user can belong to multiple groups (permissions are cumulative)
- Groups cannot contain other groups
- Groups cannot have credentials (only users and roles can)

**Examples:**
- **DataEngineers:** Users who need S3, Glue, Athena, Lambda access for the pipeline
- **Admins:** Users with full administrative access (e.g., `AdministratorAccess` managed policy)
- **ReadOnly:** Users who can view resources but not modify them

### Roles

A **role** is an identity assumed by a user, application, or AWS service. It has permissions but no long-term credentials.

**What roles are and when to use them:**
- Roles are the primary way to grant permissions to **AWS services** (Lambda, Glue, EC2, etc.)
- Services assume a role and receive **temporary credentials** (valid for 15 minutes to 12 hours)
- Roles are also used for cross-account access and federated access (e.g., SSO)

**How roles differ from users:**
- **Users:** Have long-term credentials (password, access keys). Credentials stay valid until rotated or deleted.
- **Roles:** Have no long-term credentials. When assumed, AWS Security Token Service (STS) issues temporary credentials. When the session expires, the credentials are useless.

**Trust policies (who can assume the role):**
A trust policy (also called an assume role policy) defines which principals can assume the role. It is attached to the role and is separate from the permission policy.

Example: Lambda can assume a role only if the trust policy allows `lambda.amazonaws.com`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "lambda.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

**Permission policies (what the role can do):**
Once assumed, the role's permission policies determine what actions the principal can perform. These are separate from the trust policy.

**Why roles are essential for our pipeline:**
- **Lambda execution role:** Lambda needs a role to read from S3, write to S3, and write logs to CloudWatch. Without it, Lambda cannot access any AWS resource.
- **Glue service role:** Glue needs a role to read from S3, write to S3, and access the Glue Data Catalog. The same role is used by crawlers and ETL jobs.

---

## 3. IAM Policies Deep Dive

### JSON Policy Structure

A policy is a JSON document. The structure:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "OptionalDescription",
      "Effect": "Allow",
      "Action": ["s3:GetObject", "s3:ListBucket"],
      "Resource": ["arn:aws:s3:::my-bucket", "arn:aws:s3:::my-bucket/*"],
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "us-east-1"
        }
      }
    }
  ]
}
```

| Element | Purpose |
|---------|---------|
| **Version** | Policy language version. Always use `2012-10-17`. |
| **Statement** | Array of permission statements. |
| **Sid** | Optional identifier for the statement. |
| **Effect** | `Allow` or `Deny`. |
| **Action** | The API operation(s) being allowed or denied (e.g., `s3:GetObject`). |
| **Resource** | The AWS resource(s) the action applies to (e.g., bucket ARN). |
| **Condition** | Optional. Restricts when the statement applies (e.g., by region, IP, MFA). |

### AWS Managed Policies vs Customer Managed vs Inline

| Type | Description | Use Case |
|------|-------------|----------|
| **AWS Managed** | Created and maintained by AWS (e.g., `AmazonS3ReadOnlyAccess`). | Common patterns; quick to attach. |
| **Customer Managed** | You create and maintain. Reusable across users, groups, roles. | Custom permissions for your pipeline. |
| **Inline** | Embedded directly in a user, group, or role. Not reusable. | One-off, tightly coupled permissions. |

**Recommendation:** Prefer customer-managed policies for your pipeline. They are versioned, reusable, and easier to audit. Use inline only for very specific, non-reusable cases.

### Policy Evaluation Logic

1. **Default deny:** If no policy explicitly allows an action, it is denied.
2. **Explicit deny wins:** A `Deny` in any applicable policy overrides any `Allow`.
3. **Explicit allow:** An action is allowed only if at least one policy explicitly allows it and no policy explicitly denies it.

Order of evaluation: All applicable policies are evaluated. A single explicit deny anywhere results in denial.

### Example Policies

**S3 read-only for a specific bucket:**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListBucket",
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::shubham-ecommerce-raw"
    },
    {
      "Sid": "GetObjects",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": "arn:aws:s3:::shubham-ecommerce-raw/*"
    }
  ]
}
```

Note: `ListBucket` applies to the bucket itself; `GetObject` applies to objects (use `/*` for the bucket's objects).

**Lambda execution policy for our S3 processor:**

Our S3 processor Lambda needs to:
- Write logs to CloudWatch (use `AWSLambdaBasicExecutionRole` or custom)
- Read from the raw bucket
- Write to the processed bucket

See `configs/iam-policies/lambda-s3-processor-policy.json` for the full policy.

**Full custom policy for our pipeline:**

A consolidated policy for a Lambda that reads raw, writes processed, and logs to CloudWatch. See `configs/iam-policies/ecommerce-pipeline-lambda-policy.json`.

---

## 4. Principle of Least Privilege

### What It Means

**Least privilege:** Grant only the permissions necessary to perform a task. No more, no less.

### Why It Matters

- **Blast radius:** A compromised identity with minimal permissions can do limited damage. A compromised admin can delete everything.
- **Real-world breaches:** Many incidents involve over-privileged credentials. A developer's access key with `*` permissions, left in a public repo, has led to cryptocurrency mining, data exfiltration, and ransom demands.
- **Compliance:** Auditors expect least privilege. "Why does this Lambda need `s3:*` on all buckets?" is a valid question.

### How to Implement It

1. **Start with zero:** Begin with no permissions. Add only what is needed.
2. **Be specific:** Use specific actions (`s3:GetObject`) instead of wildcards (`s3:*`). Use specific resources (`arn:aws:s3:::my-bucket/orders/*`) instead of `*`.
3. **Use conditions:** Restrict by region, IP, or time if applicable.
4. **Review regularly:** Remove permissions that are no longer needed.

### Using IAM Access Analyzer

IAM Access Analyzer helps identify:
- Resources shared with external principals
- Overly permissive policies
- Unused permissions (with IAM Access Analyzer policy validation)

Enable it in the IAM console and run periodic scans. Use the findings to tighten policies.

---

## 5. Security Best Practices

| Practice | Why |
|----------|-----|
| **Never use root for daily work** | Root has unrestricted access. One mistake can be catastrophic. |
| **Enable MFA everywhere** | Multi-factor authentication significantly reduces risk of credential theft. |
| **Rotate access keys regularly** | Compromised keys have a limited window if rotated every 90 days. |
| **Use roles instead of access keys when possible** | Roles use temporary credentials. No long-term secrets to steal. |
| **Use AWS Organizations for multiple accounts** | Isolate environments (dev, prod). Use SCPs for guardrails. |
| **Enable CloudTrail for audit logging** | Every API call is logged. Essential for forensics and compliance. |

---

## 6. Console Walkthrough: Setting Up IAM for Our Pipeline

### Step 1: Create a "DataPipelineAdmin" IAM User

1. Go to **IAM** > **Users** > **Add users**
2. User name: `DataPipelineAdmin`
3. Select **Provide user access to the AWS Management Console** (console access)
4. Select **I want to create an IAM user** (custom password or auto-generated)
5. Select **Programmatic access** (for CLI/SDK)
6. Click **Next**
7. Add user to group (create group in Step 2 first, or attach policy directly)
8. Review and create. **Save the access key ID and secret access key**—the secret is shown only once.

### Step 2: Create a "DataEngineers" Group

1. Go to **IAM** > **User groups** > **Create group**
2. Group name: `DataEngineers`
3. Attach policies: `AmazonS3FullAccess` (or a custom policy scoped to our buckets), `AWSGlueConsoleFullAccess`, `AWSLambda_FullAccess`, `AmazonDynamoDBFullAccess`, `CloudWatchLogsFullAccess`
4. For production, create custom policies with least privilege instead of full-access managed policies
5. Add `DataPipelineAdmin` (and other users) to the group

### Step 3: Create Lambda Execution Role ("ecommerce-lambda-s3-role")

1. Go to **IAM** > **Roles** > **Create role**
2. Trusted entity: **AWS service** > **Lambda**
3. Role name: `ecommerce-lambda-s3-role`
4. Attach policies:
   - **AWSLambdaBasicExecutionRole** (for CloudWatch Logs)
   - **Custom policy:** Use the contents of `configs/iam-policies/lambda-s3-processor-policy.json`
5. Create role

### Step 4: Create Glue Service Role ("ecommerce-glue-role")

1. Go to **IAM** > **Roles** > **Create role**
2. Trusted entity: **AWS service** > **Glue**
3. Role name: `ecommerce-glue-role`
4. Attach policies:
   - **AWSGlueServiceRole** (allows Glue to access other services on your behalf)
   - **Custom policy:** S3 read/write for processed and analytics buckets, Glue catalog access (see `configs/iam-policies/glue-etl-policy.json`)
5. Create role

### Step 5: Attach Policies Step by Step

When creating a custom policy:
1. **IAM** > **Policies** > **Create policy**
2. Choose **JSON** tab
3. Paste the policy document
4. Name it (e.g., `ecommerce-lambda-s3-access`)
5. Create policy
6. Go to the role > **Add permissions** > **Attach policies** > Select your policy

---

## 7. IAM for Our Data Pipeline

| Service | Role/Identity | Permissions Needed |
|---------|---------------|-------------------|
| **Lambda S3 processor** | `ecommerce-lambda-s3-role` | Read raw bucket, write processed bucket, CloudWatch Logs |
| **Lambda API handler** | `ecommerce-lambda-api-role` | Read DynamoDB, CloudWatch Logs |
| **Glue ETL** | `ecommerce-glue-role` | Read processed bucket, write analytics bucket, Glue catalog |
| **Kinesis Lambda consumer** | `ecommerce-lambda-kinesis-role` | Read Kinesis stream, write DynamoDB, CloudWatch Logs |

### Detailed Mapping

**Lambda S3 processor:**
- `s3:GetObject` on `arn:aws:s3:::shubham-ecommerce-raw/*`
- `s3:ListBucket` on `arn:aws:s3:::shubham-ecommerce-raw`
- `s3:PutObject`, `s3:DeleteObject` on `arn:aws:s3:::shubham-ecommerce-processed/*`
- `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`

**Lambda API handler:**
- `dynamodb:GetItem`, `dynamodb:Query`, `dynamodb:Scan` (or `BatchGetItem`) on analytics table
- `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`

**Glue ETL:**
- `s3:GetObject`, `s3:ListBucket` on processed bucket
- `s3:PutObject`, `s3:DeleteObject` on analytics bucket
- `glue:GetTable`, `glue:GetDatabase`, `glue:GetPartitions`, `glue:CreatePartition`, `glue:BatchCreatePartition`, `glue:UpdatePartition`

**Kinesis Lambda consumer:**
- `kinesis:GetRecords`, `kinesis:GetShardIterator`, `kinesis:DescribeStream`, `kinesis:ListShards`
- `dynamodb:PutItem`, `dynamodb:BatchWriteItem` (or similar)
- `logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`

---

## 8. Working with IAM via AWS CLI

### List Users, Roles, Policies

```bash
# List IAM users
aws iam list-users

# List roles
aws iam list-roles

# List policies (customer managed)
aws iam list-policies --scope Local

# List policies attached to a role
aws iam list-attached-role-policies --role-name ecommerce-lambda-s3-role
```

### Create Role from JSON File

```bash
# Create trust policy file (trust-policy.json)
# Then create role:
aws iam create-role \
  --role-name ecommerce-lambda-s3-role \
  --assume-role-policy-document file://configs/iam-policies/lambda-trust-policy.json
```

### Attach Policy to Role

```bash
# Attach AWS managed policy
aws iam attach-role-policy \
  --role-name ecommerce-lambda-s3-role \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole

# Attach customer managed policy (create policy first, get ARN)
aws iam attach-role-policy \
  --role-name ecommerce-lambda-s3-role \
  --policy-arn arn:aws:iam::YOUR_ACCOUNT_ID:policy/ecommerce-lambda-s3-access
```

### Create and Attach Custom Policy

```bash
# Create policy from JSON file
aws iam create-policy \
  --policy-name ecommerce-lambda-s3-access \
  --policy-document file://configs/iam-policies/lambda-s3-processor-policy.json

# Attach to role (replace YOUR_ACCOUNT_ID with your 12-digit account ID)
aws iam attach-role-policy \
  --role-name ecommerce-lambda-s3-role \
  --policy-arn arn:aws:iam::YOUR_ACCOUNT_ID:policy/ecommerce-lambda-s3-access
```

---

## 9. Common Pitfalls

| Pitfall | Problem | Fix |
|---------|---------|-----|
| **Wildcard resources in production** | `"Resource": "*"` grants access to all resources of that type. A bug or compromise can affect everything. | Use specific ARNs. |
| **Hardcoding access keys in code** | Keys in source code get committed, leaked, and abused. | Use environment variables, AWS credentials file, or (best) IAM roles. |
| **Forgetting trust policy for service roles** | Lambda/Glue cannot assume the role without the correct trust policy. | Ensure `Principal` includes the correct service (e.g., `lambda.amazonaws.com`). |
| **Not understanding policy evaluation order** | Assuming "last policy wins" or "allow overrides deny." | Explicit deny always wins. All policies are evaluated. |
| **Using root or shared credentials** | No audit trail; high risk. | Use IAM users/roles per person or service. |
| **Overly broad actions** | `s3:*` instead of `s3:GetObject`, `s3:PutObject`. | Use specific actions. |

---

## 10. Key Terminology

| Term | Definition |
|------|------------|
| **Principal** | The entity (user, role, service, account) making a request. In a trust policy, the principal is who can assume the role. |
| **Policy** | A JSON document that defines permissions (allow/deny) for one or more actions on one or more resources. |
| **Permission Boundary** | A policy that sets the maximum permissions a user or role can have. Used to delegate permission creation without granting full access. |
| **STS** | Security Token Service. Issues temporary credentials (e.g., when assuming a role). |
| **AssumeRole** | The action that allows a principal to assume a role and receive temporary credentials. |
| **Trust Policy** | The resource-based policy on a role that defines which principals can assume it. |
| **Federation** | Allowing users from an external identity provider (e.g., corporate AD, Okta) to access AWS without creating IAM users. Uses SAML or OpenID Connect. |

---

## Next Steps

With IAM roles and policies configured:

- **04-lambda-serverless:** Build the S3-triggered Lambda processor and assign `ecommerce-lambda-s3-role` as its execution role
- **05-glue-etl:** Create Glue crawlers and ETL jobs using `ecommerce-glue-role`

---

## Reference: Policy Files in configs/

This notes document references the following policy files. Save them in `configs/iam-policies/`:

- `lambda-trust-policy.json` - Trust policy for Lambda to assume roles
- `glue-trust-policy.json` - Trust policy for Glue service role
- `lambda-s3-processor-policy.json` - S3 + CloudWatch permissions for S3 processor Lambda
- `lambda-api-handler-policy.json` - DynamoDB + CloudWatch for API handler Lambda
- `glue-etl-policy.json` - S3 + Glue catalog for Glue ETL jobs
- `lambda-kinesis-consumer-policy.json` - Kinesis + DynamoDB for stream consumer Lambda
- `s3-read-only-policy.json` - Read-only access to a specific bucket (reusable)
