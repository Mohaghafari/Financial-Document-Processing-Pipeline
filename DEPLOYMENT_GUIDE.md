# Deployment Guide

Deployment options for the financial document processing pipeline.

## Local Development

The simplest way to run this:

```bash
python enhanced_processor.py --max-emails 20
```

Good for testing and small batches.

## Docker Deployment

Run the full stack with Airflow:

```bash
docker-compose up -d
```

Access Airflow UI at http://localhost:8080 (admin/admin).

The DAG runs every 2 hours automatically.

## Cloud Deployment

### Option 1: Cloud Composer (Managed Airflow)

```bash
gcloud composer environments create invoice-pipeline \
  --location us-central1 \
  --python-version 3.11

gcloud composer environments storage dags import \
  --environment invoice-pipeline \
  --source airflow/dags/email_processing_dag.py
```

### Option 2: Cloud Run (Serverless)

```bash
gcloud builds submit --tag gcr.io/PROJECT_ID/invoice-processor
gcloud run deploy invoice-processor \
  --image gcr.io/PROJECT_ID/invoice-processor
```

### Option 3: Simple Cron Job

```bash
# Add to crontab
0 */2 * * * cd /path/to/project && python enhanced_processor.py --max-emails 50
```

## Monitoring

Check BigQuery for processing stats:

```sql
SELECT 
    DATE(processed_timestamp) as date,
    COUNT(*) as documents
FROM `PROJECT_ID.email_documents.processed_documents`
GROUP BY date;
```

Airflow provides built-in monitoring through its web UI.

## Costs

Running this costs about $77/month:
- Claude API: ~$72
- BigQuery: ~$5

Compared to $3,000/month in manual labor.