# Usage Guide

How I use this pipeline at work.

## Daily Processing

```bash
python enhanced_processor.py --max-emails 50
```

Takes 2-3 minutes to process 50 emails.

## With Transformations

```bash
# Extract and load
python enhanced_processor.py --max-emails 50

# Transform
cd dbt && dbt run --profiles-dir .
```

## Common Queries

### Top Vendors

```sql
SELECT 
    vendor_name,
    SUM(amount_cad) as total_spend
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE DATE(email_date) >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY vendor_name
ORDER BY total_spend DESC;
```

### Category Breakdown

```sql
SELECT 
    category,
    SUM(amount_cad) as total,
    COUNT(*) as invoice_count
FROM `PROJECT_ID.analytics.fact_invoice_details`
GROUP BY category
ORDER BY total DESC;
```

### Project Costs

```sql
SELECT 
    project_name,
    SUM(CASE WHEN category = 'LABOUR' THEN amount_cad ELSE 0 END) as labour,
    SUM(CASE WHEN category = 'TRUCKING' THEN amount_cad ELSE 0 END) as trucking,
    SUM(CASE WHEN category = 'MATERIAL' THEN amount_cad ELSE 0 END) as material,
    SUM(amount_cad) as total
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE project_name IS NOT NULL
GROUP BY project_name;
```

More queries in `monitoring/dashboard_queries.sql`.

## Month-End Workflow

```bash
# Process all recent emails
python enhanced_processor.py --max-emails 200

# Run transformations
cd dbt && dbt run --profiles-dir .

# Export results for finance team
# Use queries from monitoring/dashboard_queries.sql
```

## Export to Excel

```python
from google.cloud import bigquery
import pandas as pd

client = bigquery.Client(project='your-project')
query = "SELECT * FROM `PROJECT_ID.analytics.fact_invoice_details`"

df = pd.read_gbq(query, project_id='your-project')
df.to_excel('invoices.xlsx', index=False)
```

## Airflow

If using Docker deployment:

1. Open http://localhost:8080
2. Enable the `email_document_processing` DAG
3. It runs every 2 hours automatically

View logs in the Airflow UI for debugging.