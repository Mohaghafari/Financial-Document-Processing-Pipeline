# Financial Document Processing Pipeline

Automated financial document processing system I built for AXO1 Corp to handle 800+ monthly documents (invoices, receipts, statements, purchase orders).

## Overview

This pipeline extracts financial data from email attachments using ML, stores it in BigQuery, and transforms it for analytics. Built for construction AP/AR workflows - reduced our month-end close from 3 days to 1.5 days.

## Architecture

```
┌──────────────────────────────────────────────────────────┐
│  STAGE 1: EMAIL EXTRACTION                               │
│  Gmail API → Fetch emails → Download attachments         │
└──────────────────────────────────────────────────────────┘
                          ↓
┌──────────────────────────────────────────────────────────┐
│  STAGE 2: ML CLASSIFICATION                              │
│  Extract PDF text → Claude 3.5 API → Parse data          │
│  Extracts: Vendor, Amount, Category, Project             │
└──────────────────────────────────────────────────────────┘
                          ↓
┌──────────────────────────────────────────────────────────┐
│  STAGE 3: RAW STORAGE                                    │
│  BigQuery table (partitioned by date)                    │
└──────────────────────────────────────────────────────────┘
                          ↓
┌──────────────────────────────────────────────────────────┐
│  STAGE 4: TRANSFORMATION                                 │
│  dbt models → Clean data → Build dimensions/facts        │
└──────────────────────────────────────────────────────────┘
                          ↓
┌──────────────────────────────────────────────────────────┐
│  STAGE 5: ANALYTICS                                      │
│  SQL queries → Dashboards → Reports                      │
└──────────────────────────────────────────────────────────┘
```

## Features

- **Email Integration**: OAuth2 Gmail API for automated email processing
- **ML Classification**: Claude 3.5 Sonnet for 95% accurate document categorization
- **Category Detection**: LABOUR, TRUCKING, MATERIAL, FLOAT, FUEL, FLEET
- **Data Extraction**: Vendor names, amounts, invoice numbers, project details
- **Data Warehouse**: BigQuery with partitioned tables
- **Transformations**: dbt models for dimensional analytics
- **Orchestration**: Apache Airflow DAGs (runs every 2 hours)
- **Deployment**: Docker Compose for full stack

## Tech Stack

- Python 3.11
- Claude 3.5 Sonnet API
- Google BigQuery
- Apache Airflow 2.7
- dbt 1.6
- Docker
- pdfplumber (PDF extraction)

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure (copy and edit config.example.py to config.py)
cp config.example.py config.py

# Process invoices
python enhanced_processor.py --max-emails 20

# Run transformations
cd dbt && dbt run --profiles-dir .
```

Full setup: [setup_instructions.md](setup_instructions.md)

## Project Structure

```
.
├── enhanced_processor.py          # Main processing engine
├── config.example.py              # Configuration template
│
├── airflow/dags/
│   └── email_processing_dag.py    # Orchestration workflow
│
├── dbt/models/
│   ├── staging/                   # Data cleaning
│   └── marts/                     # Analytics tables
│
├── monitoring/
│   └── dashboard_queries.sql      # Pre-built analytics
│
└── docker-compose.yml             # Full stack deployment
```

## Business Impact

| Metric | Before | After |
|--------|--------|-------|
| Monthly Processing | 60 hours | 2 hours |
| Month-End Close | 3 days | 1.5 days |
| Classification | Manual | 95% ML |
| Annual Cost | $36K | $1K |

**ROI**: $35K annual savings

## Usage

Process invoices:
```bash
python enhanced_processor.py --max-emails 50
```

Run with Airflow:
```bash
docker-compose up -d
# Access at http://localhost:8080
```

Query analytics:
```sql
SELECT vendor_name, SUM(amount_cad) as total
FROM `PROJECT_ID.analytics.fact_invoice_details`
GROUP BY vendor_name
ORDER BY total DESC;
```

More examples in [USAGE_GUIDE.md](USAGE_GUIDE.md)

## Data Model

**Raw Layer:**
- `processed_documents` - Email attachments with ML extractions

**Analytics Layer:**
- `stg_construction_invoices` - Cleaned staging data
- `dim_vendors` - Vendor dimension with spend analytics
- `fact_invoice_details` - Invoice fact table (partitioned, clustered)
- `fct_daily_spend_summary` - Daily aggregates

## Performance

- 3 seconds per document
- 95% ML classification accuracy
- 800+ documents/month capacity
- Scales to 10K+ documents/day

## Deployment

Three deployment options:

**Local**: Run directly with Python  
**Docker**: Full stack with `docker-compose up`  
**Cloud**: Deploy to GCP Cloud Composer

See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)

## Development Notes

Built this over 3 months at AXO1 Corp. Started with basic extraction, added ML classification, then scaled with Airflow and dbt. Currently processing real invoices daily.

## License

MIT

## Author

Mohammad Ghafari  
Data Engineer  
[LinkedIn](https://linkedin.com/in/Mohaghafari) | [GitHub](https://github.com/Mohaghafari)