"""
Configuration template for the invoice processing pipeline.

Copy this file to config.py and fill in your values.
DO NOT commit config.py to version control!
"""

import os

# Google Cloud Configuration
GCP_PROJECT_ID = os.getenv('GCP_PROJECT_ID', 'your-project-id')
GOOGLE_APPLICATION_CREDENTIALS = os.getenv('GOOGLE_APPLICATION_CREDENTIALS', 'credentials/service-account.json')
GOOGLE_CLIENT_SECRET = os.getenv('GOOGLE_CLIENT_SECRET', 'credentials/client_secret.json')

# Anthropic API
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY')

# BigQuery Configuration
BQ_DATASET = os.getenv('BQ_DATASET', 'email_documents')
BQ_ANALYTICS_DATASET = os.getenv('BQ_ANALYTICS_DATASET', 'analytics')

# Gmail Configuration
GMAIL_SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/spreadsheets',
    'https://www.googleapis.com/auth/drive'
]

# Processing Configuration
MAX_EMAILS_PER_RUN = int(os.getenv('MAX_EMAILS_PER_RUN', '50'))
BATCH_SIZE = int(os.getenv('BATCH_SIZE', '20'))

# ML Configuration
ML_MODEL = 'claude-3-5-sonnet-20241022'
MIN_CONFIDENCE_THRESHOLD = 0.7

# Categories
EXPENSE_CATEGORIES = [
    'LABOUR',
    'TRUCKING',
    'MATERIAL',
    'FLOAT',
    'FUEL',
    'FLEET',
    'OTHER'
]
