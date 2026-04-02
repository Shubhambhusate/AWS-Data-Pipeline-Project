# AWS DEA-C01 (Data Engineer Associate) - Study Plan

**Target Exam Date:** April 30, 2026  
**Available Days:** 37 (March 24 - April 30)  
**Daily Commitment:** 2-3 hours/day (weekdays), 4-5 hours/day (weekends)

---

## Exam Overview

| Detail | Info |
|--------|------|
| **Exam Code** | DEA-C01 |
| **Duration** | 170 minutes |
| **Questions** | 65 (scored) + 15 (unscored) = 80 total |
| **Passing Score** | 720 / 1000 |
| **Format** | Multiple choice & multiple response |
| **Cost** | $150 USD |
| **Validity** | 3 years |

---

## Exam Domain Breakdown

| Domain | Weight | Your Current Readiness |
|--------|--------|----------------------|
| **1. Data Ingestion & Transformation** | 34% | Medium (S3, Lambda, Glue basics done) |
| **2. Data Store Management** | 26% | Medium (S3, DynamoDB done; need Redshift, RDS, Lake Formation) |
| **3. Data Operations & Support** | 22% | Low-Medium (CloudWatch done; need automation, orchestration) |
| **4. Data Security & Governance** | 18% | Low-Medium (IAM done; need KMS, Lake Formation, encryption deep-dive) |

---

## What You Already Know (from your project)

- [x] AWS Fundamentals (notes/01)
- [x] S3 Deep Dive (notes/02)
- [x] IAM & Security basics (notes/03)
- [x] Lambda Serverless (notes/04)
- [x] Glue ETL basics (notes/05)
- [x] Athena Querying (notes/06)
- [x] DynamoDB (notes/07)
- [x] API Gateway (notes/08)
- [x] CloudWatch Monitoring (notes/10)
- [x] SNS Notifications (notes/11)
- [x] Redshift Concepts (notes/13)

## What You Still Need (critical for DEA-C01)

- [ ] **Kinesis** (Data Streams, Firehose, Data Analytics) — HIGH PRIORITY
- [ ] **AWS Glue Advanced** (Schema Registry, DataBrew, Glue Studio, bookmarks, pushdown predicates)
- [ ] **Amazon Redshift Deep Dive** (Spectrum, AQUA, distribution styles, sort keys, WLM, Redshift Serverless)
- [ ] **Amazon EMR** (Spark on EMR, Hive, cluster config, EMRFS)
- [ ] **AWS Lake Formation** (data lake permissions, governed tables, blueprints)
- [ ] **Amazon MSK / Kafka** (managed Kafka, Connect, integration patterns)
- [ ] **Step Functions** (orchestration of data pipelines)
- [ ] **EventBridge** (event-driven data architectures)
- [ ] **Amazon OpenSearch** (log analytics, search use cases)
- [ ] **AWS Data Pipeline** (legacy but tested)
- [ ] **Amazon RDS / Aurora** (relational data store patterns)
- [ ] **AWS KMS & Encryption** (at-rest, in-transit, CMK, SSE-S3, SSE-KMS)
- [ ] **Amazon QuickSight** (BI/visualization basics)
- [ ] **AWS DMS** (Database Migration Service)
- [ ] **Amazon AppFlow** (SaaS data ingestion)
- [ ] **Data Modeling Patterns** (star schema, snowflake, denormalization, partitioning strategies)
- [ ] **Cost Optimization** (choosing right service, compression, partitioning to reduce scan)

---

## 6-Week Study Plan (Week by Week)

---

### WEEK 1: March 24 - March 30 — Kinesis & Streaming + Glue Advanced

**Theme:** Fill the biggest gap — real-time data + deepen ETL knowledge

| Day | Date | Topic | Hours | Resources |
|-----|------|-------|-------|-----------|
| Mon | Mar 24 | Kinesis Data Streams (shards, producers, consumers, KCL, KPL) | 2.5 | AWS Docs, Tutorials Dojo |
| Tue | Mar 25 | Kinesis Data Firehose (delivery streams, transformations, buffering) | 2.5 | AWS Docs |
| Wed | Mar 26 | Kinesis Data Analytics (SQL/Flink apps on streaming data) | 2.5 | AWS Docs |
| Thu | Mar 27 | Glue Advanced — Schema Registry, crawlers deep-dive, classifiers | 2.5 | AWS Docs, re:Invent videos |
| Fri | Mar 28 | Glue Advanced — DataBrew, Glue Studio, job bookmarks, pushdown predicates | 2.5 | AWS Docs |
| Sat | Mar 29 | Hands-on: Build Kinesis stream → Firehose → S3 pipeline + Create notes/09 | 4 | AWS Console |
| Sun | Mar 30 | Review Week 1 + Practice Questions (Kinesis & Glue) | 4 | Tutorials Dojo practice exams |

**Deliverable:** Complete `notes/09-kinesis-streaming/` and update `notes/05-glue-etl/` with advanced topics.

---

### WEEK 2: March 31 - April 6 — Redshift + EMR + Lake Formation

**Theme:** Analytics & Data Lake governance — the heaviest exam topics after Glue/Kinesis

| Day | Date | Topic | Hours | Resources |
|-----|------|-------|-------|-----------|
| Mon | Mar 31 | Redshift Architecture (nodes, slices, distribution styles: KEY/ALL/EVEN/AUTO) | 2.5 | AWS Docs |
| Tue | Apr 1 | Redshift Deep Dive (sort keys, compression, COPY command, Redshift Spectrum) | 2.5 | AWS Docs |
| Wed | Apr 2 | Redshift Serverless + AQUA + Workload Management (WLM) + Materialized Views | 2.5 | AWS Docs |
| Thu | Apr 3 | Amazon EMR (architecture, Spark/Hive/Presto, EMRFS, instance fleets, spot) | 2.5 | AWS Docs |
| Fri | Apr 4 | EMR continued (EMR Serverless, EMR on EKS, step execution, bootstrap actions) | 2.5 | AWS Docs |
| Sat | Apr 5 | AWS Lake Formation (permissions model, governed tables, blueprints, data sharing) | 4 | AWS Docs, re:Invent |
| Sun | Apr 6 | Review Week 2 + Practice Questions (Redshift, EMR, Lake Formation) | 4 | Tutorials Dojo |

**Deliverable:** Deepen `notes/13-redshift-data-warehouse/`, create EMR and Lake Formation notes.

---

### WEEK 3: April 7 - April 13 — Orchestration, Migration & Supporting Services

**Theme:** Step Functions, DMS, EventBridge, MSK, and other exam-relevant services

| Day | Date | Topic | Hours | Resources |
|-----|------|-------|-------|-----------|
| Mon | Apr 7 | Step Functions (state machines, workflow patterns, error handling, Wait/Choice/Parallel) | 2.5 | AWS Docs |
| Tue | Apr 8 | EventBridge (rules, event buses, schema discovery, scheduling) | 2.5 | AWS Docs |
| Wed | Apr 9 | Amazon MSK (managed Kafka, Connect, vs Kinesis comparison, integration patterns) | 2.5 | AWS Docs |
| Thu | Apr 10 | AWS DMS (migration types, CDC, SCT, homogeneous vs heterogeneous migrations) | 2.5 | AWS Docs |
| Fri | Apr 11 | Amazon AppFlow + AWS Data Pipeline (legacy) + Amazon OpenSearch basics | 2.5 | AWS Docs |
| Sat | Apr 12 | Amazon RDS/Aurora (Multi-AZ, read replicas, Aurora Serverless, Global Database) | 4 | AWS Docs |
| Sun | Apr 13 | Review Week 3 + Practice Questions (orchestration, migration, supporting services) | 4 | Tutorials Dojo |

**Deliverable:** Create `notes/12-architecture-patterns/` covering orchestration and integration.

---

### WEEK 4: April 14 - April 20 — Security, Governance & Data Modeling

**Theme:** Domain 4 (Security & Governance) + data modeling patterns

| Day | Date | Topic | Hours | Resources |
|-----|------|-------|-------|-----------|
| Mon | Apr 14 | KMS deep dive (CMKs, data keys, envelope encryption, key policies, grants) | 2.5 | AWS Docs |
| Tue | Apr 15 | Encryption patterns (SSE-S3, SSE-KMS, SSE-C, CSE, TLS, VPC endpoints) | 2.5 | AWS Docs |
| Wed | Apr 16 | Lake Formation security (fine-grained access, row/column level, tag-based access) | 2.5 | AWS Docs |
| Thu | Apr 17 | VPC for data services (endpoints, PrivateLink, NAT, security groups for Redshift/EMR) | 2.5 | AWS Docs |
| Fri | Apr 18 | Data modeling (star schema, snowflake, denormalization, partitioning, bucketing) | 2.5 | General + AWS Docs |
| Sat | Apr 19 | Cost optimization patterns (compression, columnar formats, partition pruning, caching) | 4 | AWS Well-Architected |
| Sun | Apr 20 | Review Week 4 + FULL Practice Exam #1 | 4 | Tutorials Dojo |

**Deliverable:** Update `notes/03-iam-and-security/` with encryption and governance topics.

---

### WEEK 5: April 21 - April 27 — Full Practice Exams & Weak Area Review

**Theme:** Test-taking mode — identify and fix weak areas

| Day | Date | Topic | Hours | Resources |
|-----|------|-------|-------|-----------|
| Mon | Apr 21 | Review Practice Exam #1 mistakes, study weak domains | 2.5 | Notes review |
| Tue | Apr 22 | FULL Practice Exam #2 | 2.5 | Tutorials Dojo / Whizlabs |
| Wed | Apr 23 | Review Practice Exam #2 mistakes, deep-dive weak topics | 2.5 | AWS Docs |
| Thu | Apr 24 | FULL Practice Exam #3 | 2.5 | Different source |
| Fri | Apr 25 | Review Practice Exam #3 + create cheat sheets for weak areas | 2.5 | Personal notes |
| Sat | Apr 26 | FULL Practice Exam #4 + QuickSight basics + CloudTrail for data governance | 4 | Tutorials Dojo |
| Sun | Apr 27 | Review all mistakes, finalize cheat sheets | 4 | All notes |

**Target:** Score 80%+ consistently on practice exams before moving to final review.

---

### WEEK 6: April 28 - April 30 — Final Review & Exam Day

**Theme:** Confidence building and last-minute reinforcement

| Day | Date | Topic | Hours | Resources |
|-----|------|-------|-------|-----------|
| Mon | Apr 28 | Quick review of all cheat sheets + one more practice exam section | 2.5 | Cheat sheets |
| Tue | Apr 29 | Light review only — service comparison tables, read AWS FAQs for top 5 services | 2 | AWS FAQs |
| Wed | Apr 30 | **EXAM DAY** — light warm-up review in morning, take exam | — | You've got this! |

---

## Key Services — Priority Ranking for DEA-C01

### Tier 1 — MUST KNOW (appear heavily on exam)
1. **Amazon S3** — storage classes, lifecycle, events, encryption, access points ✅ (mostly done)
2. **AWS Glue** — ETL, Catalog, crawlers, Schema Registry, DataBrew, bookmarks
3. **Amazon Kinesis** — Data Streams, Firehose, Data Analytics
4. **Amazon Redshift** — architecture, Spectrum, Serverless, distribution/sort keys
5. **Amazon Athena** — querying, optimization, CTAS, federated queries ✅ (mostly done)
6. **AWS Lake Formation** — permissions, governance, blueprints
7. **AWS IAM** — roles, policies, cross-account access ✅ (mostly done)

### Tier 2 — IMPORTANT (several questions each)
8. **Amazon EMR** — Spark, cluster config, EMRFS, Serverless
9. **AWS Step Functions** — orchestration patterns
10. **Amazon DynamoDB** — design patterns, streams, DAX ✅ (mostly done)
11. **AWS DMS** — migration, CDC, SCT
12. **Amazon MSK** — managed Kafka vs Kinesis
13. **AWS KMS** — encryption, key management
14. **Amazon EventBridge** — event-driven architectures

### Tier 3 — KNOW THE BASICS (a few questions)
15. **Amazon RDS/Aurora** — relational patterns, read replicas
16. **Amazon OpenSearch** — log analytics
17. **Amazon QuickSight** — BI basics
18. **AWS Data Pipeline** — legacy orchestration
19. **Amazon AppFlow** — SaaS ingestion
20. **AWS Lambda** — serverless data processing ✅ (done)

---

## Recommended Resources

### Primary Study Materials
| Resource | Type | Cost | Notes |
|----------|------|------|-------|
| **AWS Skill Builder** (official) | Course | Free / $29/mo | Official exam prep course, highly recommended |
| **Stephane Maarek — Udemy DEA-C01** | Video Course | ~$15 | Best-rated course for this cert |
| **Tutorials Dojo — DEA-C01 Practice Exams** | Practice Tests | ~$15 | Most exam-realistic questions |
| **AWS Documentation** | Reference | Free | Use for deep-dives on specific services |
| **AWS re:Invent YouTube Videos** | Videos | Free | Search "DEA-C01" or specific service deep-dives |

### Supplementary
| Resource | Type | Notes |
|----------|------|-------|
| **Whizlabs DEA-C01 Practice Exams** | Practice Tests | Good alternative/supplement to Tutorials Dojo |
| **AWS Well-Architected (Data Analytics Lens)** | Whitepaper | Architecture best practices |
| **AWS Big Data Analytics Whitepaper** | Whitepaper | Comprehensive but older, still relevant |
| **ExamTopics DEA-C01** | Community Q&A | Free but verify answers independently |

---

## Service Comparison Cheat Sheet (Exam Favorites)

### Streaming: Kinesis vs MSK
| Feature | Kinesis Data Streams | Amazon MSK |
|---------|---------------------|------------|
| Protocol | AWS proprietary | Apache Kafka |
| Scaling | Shard splitting/merging | Broker scaling |
| Retention | 1-365 days | Unlimited (with tiered storage) |
| Best for | AWS-native pipelines | Kafka migrations, complex routing |
| Serverless option | Yes (on-demand) | Yes (MSK Serverless) |

### ETL: Glue vs EMR
| Feature | AWS Glue | Amazon EMR |
|---------|----------|------------|
| Management | Fully serverless | You manage clusters (or use Serverless) |
| Engine | Spark (PySpark/Scala) | Spark, Hive, Presto, Flink, HBase |
| Best for | Standard ETL, catalog | Complex/custom big data processing |
| Cost model | DPU-hours | EC2 instance hours |
| Data Catalog | Built-in | Uses Glue Catalog |

### Query: Athena vs Redshift vs Redshift Spectrum
| Feature | Athena | Redshift | Redshift Spectrum |
|---------|--------|----------|-------------------|
| Type | Serverless SQL | Provisioned DW | Extension of Redshift |
| Data location | S3 | Local SSD + S3 | S3 (queried from Redshift) |
| Best for | Ad-hoc queries | Complex analytics, dashboards | Extending Redshift to data lake |
| Cost | Per TB scanned | Per node-hour | Per TB scanned |
| Performance | Good | Best (local storage) | Good (offloads to S3) |

### Storage: S3 vs DynamoDB vs RDS vs Redshift
| Feature | S3 | DynamoDB | RDS/Aurora | Redshift |
|---------|-----|---------|------------|----------|
| Type | Object store | Key-value/document | Relational | Columnar DW |
| Best for | Data lake, files | Low-latency lookups | OLTP | OLAP |
| Scale | Unlimited | Unlimited | Vertical + read replicas | Cluster scaling |
| Query | Athena/Spectrum | GetItem/Query | SQL | SQL |

---

## Exam Day Tips

1. **Time management:** 170 min / 80 questions = ~2 min per question. Flag hard ones and come back.
2. **Elimination strategy:** Usually 2 answers are obviously wrong. Focus on the remaining 2.
3. **Key phrases to watch for:**
   - "most cost-effective" → think serverless, pay-per-use
   - "least operational overhead" → think managed/serverless services
   - "real-time" → think Kinesis or MSK
   - "near real-time" → could be Kinesis Firehose (buffering)
   - "batch processing" → think Glue or EMR
   - "ad-hoc queries" → think Athena
   - "complex analytics / dashboards" → think Redshift
   - "migrate from on-premises" → think DMS + SCT
   - "fine-grained access control on data lake" → think Lake Formation
   - "schema evolution" → think Glue Schema Registry
4. **Read the FULL question** — AWS loves adding constraints in the last sentence.
5. **"Best" answer:** Sometimes multiple answers work, but one is more AWS-recommended.

---

## Weekly Checkpoint Targets

| Week | Target | How to Validate |
|------|--------|-----------------|
| Week 1 | Can explain Kinesis architecture and Glue advanced features | Write notes from memory |
| Week 2 | Can choose between Redshift/EMR/Athena for any scenario | Scenario-based questions |
| Week 3 | Can design end-to-end pipeline with orchestration | Whiteboard a full architecture |
| Week 4 | Can answer security/governance questions confidently | Practice exam Domain 4 score > 75% |
| Week 5 | Scoring 80%+ on full practice exams | Practice exam scores |
| Week 6 | Confident and calm | You know you're ready |

---

## Progress Tracker

### Practice Exam Scores
| Exam | Date | Score | Weak Areas |
|------|------|-------|------------|
| Practice #1 | Apr 20 | __/100 | |
| Practice #2 | Apr 22 | __/100 | |
| Practice #3 | Apr 24 | __/100 | |
| Practice #4 | Apr 26 | __/100 | |
| Practice #5 | Apr 28 | __/100 | |

### Domain Confidence (update weekly)
| Domain | Week 1 | Week 2 | Week 3 | Week 4 | Week 5 |
|--------|--------|--------|--------|--------|--------|
| D1: Ingestion & Transform (34%) | | | | | |
| D2: Data Store Management (26%) | | | | | |
| D3: Data Operations (22%) | | | | | |
| D4: Security & Governance (18%) | | | | | |

---

*Good luck! You already have a strong foundation from your hands-on project. The key is filling the gaps (Kinesis, Redshift deep-dive, EMR, Lake Formation) and doing enough practice exams to build pattern recognition.*
