# System Architecture

Technical overview of the invoice processing pipeline.

## Data Flow

```
Gmail → Extract → Classify → Store → Transform → Analyze
```

## Stage Breakdown

### Stage 1: Email Extraction

**Component:** `enhanced_processor.py` (Gmail API integration)

**Process:**
1. Connect to Gmail via OAuth2
2. Query for emails with attachments
3. Download each attachment temporarily
4. Extract metadata (sender, date, subject)

**Output:** Binary file content + metadata

---

### Stage 2: ML Classification

**Component:** `enhanced_processor.py` (Claude API integration)

**Process:**
1. Extract text from PDF using pdfplumber
2. Send to Claude 3.5 Sonnet with construction-specific prompt
3. Parse JSON response with extracted fields

**Extracted Fields:**
- Document type (INVOICE, RECEIPT, PURCHASE_ORDER, etc.)
- Vendor name
- Invoice amount
- Invoice number
- Project name
- Category (LABOUR, TRUCKING, MATERIAL, FLOAT, FUEL, FLEET)
- Confidence score

**Output:** Structured JSON data

---

### Stage 3: Raw Storage

**Component:** BigQuery `email_documents.processed_documents` table

**Schema:**
```sql
email_id              STRING
email_date            TIMESTAMP  (partitioned)
vendor_name           STRING
amount                FLOAT64
category              STRING
project_name          STRING
invoice_number        STRING
confidence_score      FLOAT64
processed_timestamp   TIMESTAMP
... (16 columns total)
```

**Partitioning:** By email_date (day granularity)  
**Purpose:** Raw data lake for all extracted information

---

### Stage 4: Data Transformation (dbt)

**Component:** dbt models in `analytics` dataset

**Model 1: stg_construction_invoices**
- Type: VIEW
- Purpose: Clean and standardize raw data
- Adds: Quality flags, data type corrections

**Model 2: dim_vendors**
- Type: TABLE
- Purpose: Vendor master dimension
- Contains: Total spend, invoice counts, vendor classification

**Model 3: fact_invoice_details**
- Type: TABLE (incremental)
- Purpose: Main analytics fact table
- Adds: Fiscal periods, aging, vendor joins, business flags
- Partitioned by: email_date_day
- Clustered by: category, vendor_key

**Model 4: fct_daily_spend_summary**
- Type: TABLE (incremental)
- Purpose: Pre-aggregated daily summaries
- Contains: Daily totals by category and vendor

---

### Stage 5: Analytics & Reporting

**Component:** SQL queries + Dashboards

**Tables Used:**
- `analytics.dim_vendors` - Vendor analysis
- `analytics.fact_invoice_details` - Detailed queries
- `analytics.fct_daily_spend_summary` - Quick summaries

**Outputs:**
- Looker dashboards (if connected)
- Excel exports
- Ad-hoc SQL queries

---

## Orchestration (Airflow)

**DAG:** `email_document_processing`  
**Schedule:** Every 2 hours  
**Tasks:**

1. Check prerequisites (credentials, env)
2. Run enhanced_processor.py
3. Validate results (min threshold checks)
4. Run dbt models
5. Run dbt tests
6. Check BigQuery data exists
7. Send notification

**Flow:**
```
check_prerequisites 
    ↓
process_documents
    ↓
validate_results
    ↓
run_dbt_models
    ↓
run_dbt_tests
    ↓
check_bigquery_data
    ↓
send_notification
```

---

## Technology Choices

### Why Python?
- Easy Gmail/BigQuery API integration
- Good ML library support
- Fast development

### Why Claude 3.5?
- Best accuracy for complex document extraction
- Handles construction terminology well
- JSON output works reliably

### Why BigQuery?
- Serverless (no DB management)
- Scales automatically
- Cheap for our data volume (~5GB)
- SQL interface familiar to finance team

### Why dbt?
- SQL-based transformations (easy to understand)
- Built-in testing framework
- Documentation generation
- Version control for analytics logic

### Why Airflow?
- Industry standard for data pipelines
- Good UI for monitoring
- Retry logic built-in
- Scales if needed

---

## Data Model

### Dimensional Model (Star Schema)

**Fact Table:**
- `fact_invoice_details` - One row per invoice with measures (amount, processing time, etc.)

**Dimension:**
- `dim_vendors` - One row per vendor with attributes (type, tier, status)

**Benefits:**
- Fast queries (optimized for analytics)
- Easy to understand (business-friendly)
- Scalable (BigQuery handles joins efficiently)

---

## Scalability

### Current Capacity
- **Throughput:** ~10 documents/minute
- **Daily Max:** ~500-1000 documents
- **Bottleneck:** Claude API rate limits

### Scaling Options

**Horizontal:**
- Add more Airflow workers
- Parallel processing in enhanced_processor.py
- Batch API calls to Claude

**Vertical:**
- Use faster machine for local processing
- Cloud Function for serverless scale
- BigQuery handles data volume automatically

**Cost-Optimized:**
- Cache duplicate document detection
- Use BigQuery slots for predictable pricing
- Batch processing during off-peak hours

---

## Monitoring

**Airflow UI:**
- DAG run history
- Task duration tracking
- Error logs

**BigQuery:**
- Query performance stats
- Storage costs
- Table sizes

**Custom Metrics:**
- Documents processed per day
- Average confidence scores
- Category distribution
- Vendor concentration

---

## Security

**Current:**
- OAuth2 for Gmail (user consent)
- Service account for BigQuery (scoped permissions)
- API keys in config.py (gitignored)

**Production Considerations:**
- Use Secret Manager for API keys
- Rotate credentials quarterly
- Audit log all BigQuery queries
- VPC for network isolation (if needed)

---

## Future Enhancements

Ideas I'm considering:
1. Real-time processing (Pub/Sub + Cloud Function)
2. OCR for scanned documents
3. Duplicate invoice detection
4. Vendor normalization/mapping
5. Integration with accounting software
6. Email notifications for high-value invoices
7. Dashboard in Looker for finance team

---

Built this incrementally as needs evolved. Started with basic extraction, added ML classification, then built out the full warehouse and orchestration.