# Setup Guide

How to get this pipeline running.

## Prerequisites

- Python 3.11+
- Google Cloud account
- Gmail account
- Anthropic API account

## Installation

```bash
git clone https://github.com/mohaghafari/Financial-Document-Processing-Pipeline.git
cd Financial-Document-Processing-Pipeline
pip install -r requirements.txt
```

## Configuration

### 1. Google Cloud Setup

Create a GCP project and enable BigQuery API:

```bash
gcloud services enable bigquery.googleapis.com
bq mk --dataset YOUR_PROJECT:email_documents
bq mk --dataset YOUR_PROJECT:analytics
```

Create a service account and download the JSON key to `credentials/service-account.json`.

### 2. Gmail API

Get OAuth credentials from Google Cloud Console and save as `credentials/client_secret.json`.

### 3. Anthropic API

Sign up at console.anthropic.com and get an API key.

### 4. Create config.py

```bash
cp config.example.py config.py
```

Edit with your values:

```python
GCP_PROJECT_ID = "your-project-id"
GOOGLE_APPLICATION_CREDENTIALS = "credentials/service-account.json"
CLIENT_SECRETS_FILE = "credentials/client_secret.json"
ANTHROPIC_API_KEY = "sk-ant-your-key"
```

## First Run

```bash
# This will authenticate with Gmail
python enhanced_processor.py --max-emails 1

# Process more
python enhanced_processor.py --max-emails 20
```

## Run dbt

```bash
cd dbt
dbt deps
dbt run --profiles-dir .
dbt test --profiles-dir .
```

## Docker (Optional)

```bash
docker-compose up -d
# Access Airflow at http://localhost:8080
```

See DEPLOYMENT_GUIDE.md for more options.