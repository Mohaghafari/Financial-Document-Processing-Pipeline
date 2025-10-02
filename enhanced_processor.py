"""
Enhanced Email Attachment Processor
Processes emails with ML classification and BigQuery storage
"""

import tempfile
import os
import base64
import mimetypes
import anthropic
import json
import pickle
import time
from datetime import datetime
from typing import Dict, List, Optional
from dataclasses import dataclass
from email.utils import parsedate_to_datetime

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.cloud import bigquery
from google.cloud import storage

# Configuration - Load from config file or environment variables
import os
from dotenv import load_dotenv

# Try to load from .env file
load_dotenv()

# Try to import from config.py (local only, not in git)
try:
    from config import (
        ANTHROPIC_API_KEY as CONFIG_API_KEY,
        CLIENT_SECRETS_FILE as CONFIG_CLIENT_SECRET,
        GCP_PROJECT_ID as CONFIG_PROJECT_ID
    )
except ImportError:
    CONFIG_API_KEY = None
    CONFIG_CLIENT_SECRET = None
    CONFIG_PROJECT_ID = None

# Configuration with fallbacks
SCOPES = ['https://www.googleapis.com/auth/gmail.readonly', 'https://www.googleapis.com/auth/spreadsheets', 'https://www.googleapis.com/auth/drive']
ANTHROPIC_API_KEY = os.getenv('ANTHROPIC_API_KEY') or CONFIG_API_KEY
CLIENT_SECRETS_FILE = os.getenv('GOOGLE_CLIENT_SECRET') or CONFIG_CLIENT_SECRET or 'client_secret.json'
GCP_PROJECT_ID = os.getenv('GCP_PROJECT_ID') or CONFIG_PROJECT_ID or 'your-project-id'

@dataclass
class DocumentMetadata:
    """Document processing metadata for construction invoices"""
    email_id: str
    email_date: str
    email_subject: str
    email_from: str
    filename: str
    document_type: str
    confidence_score: float
    
    # Construction-specific fields
    vendor_name: Optional[str]
    project_name: Optional[str]
    invoice_number: Optional[str]
    amount: Optional[float]
    currency: Optional[str]
    invoice_date: Optional[str]
    category: Optional[str]
    category_confidence: Optional[float]
    description: Optional[str]
    
    processing_time: float

class EnhancedEmailProcessor:
    def __init__(self, gcp_project_id: str, bq_dataset: str = "email_documents"):
        self.project_id = gcp_project_id
        self.bq_dataset = bq_dataset
        self.gmail_service = None
        self.bq_client = None
        self.storage_client = None
        self.anthropic_client = None
        
        # Initialize clients
        self._setup_gmail()
        self._setup_bigquery()
        self._setup_anthropic()
        
    def _setup_gmail(self):
        """Set up Gmail API authentication"""
        creds = None
        if os.path.exists('token.pickle'):
            with open('token.pickle', 'rb') as token:
                creds = pickle.load(token)
                
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    CLIENT_SECRETS_FILE,
                    SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            with open('token.pickle', 'wb') as token:
                pickle.dump(creds, token)
        
        self.gmail_service = build('gmail', 'v1', credentials=creds)
        print("[OK] Gmail API authenticated")
        
    def _setup_bigquery(self):
        """Set up BigQuery client and create table if needed"""
        try:
            self.bq_client = bigquery.Client(project=self.project_id)
            self._create_bq_table()
            print("[OK] BigQuery connected")
        except Exception as e:
            print(f"[WARNING] BigQuery setup failed: {e}")
            print("  Will continue without BigQuery storage")
            
    def _setup_anthropic(self):
        """Set up Anthropic API client"""
        try:
            self.anthropic_client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
            print("[OK] Claude API connected")
        except Exception as e:
            print(f"[WARNING] Claude API setup failed: {e}")
            self.anthropic_client = None
            
    def _create_bq_table(self):
        """Create BigQuery table for construction invoice data"""
        table_id = f"{self.project_id}.{self.bq_dataset}.processed_documents"
        
        schema = [
            # Email metadata
            bigquery.SchemaField("email_id", "STRING", mode="REQUIRED"),
            bigquery.SchemaField("email_date", "TIMESTAMP", mode="REQUIRED"),
            bigquery.SchemaField("email_subject", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("email_from", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("filename", "STRING", mode="REQUIRED"),
            
            # Document classification
            bigquery.SchemaField("document_type", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("confidence_score", "FLOAT64", mode="NULLABLE"),
            
            # Construction-specific fields
            bigquery.SchemaField("vendor_name", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("project_name", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("invoice_number", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("amount", "FLOAT64", mode="NULLABLE"),
            bigquery.SchemaField("currency", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("invoice_date", "DATE", mode="NULLABLE"),
            bigquery.SchemaField("category", "STRING", mode="NULLABLE"),
            bigquery.SchemaField("category_confidence", "FLOAT64", mode="NULLABLE"),
            bigquery.SchemaField("description", "STRING", mode="NULLABLE"),
            
            # Processing metadata
            bigquery.SchemaField("processing_time_seconds", "FLOAT64", mode="NULLABLE"),
            bigquery.SchemaField("processed_timestamp", "TIMESTAMP", mode="REQUIRED"),
        ]
        
        table = bigquery.Table(table_id, schema=schema)
        table.time_partitioning = bigquery.TimePartitioning(
            type_=bigquery.TimePartitioningType.DAY,
            field="email_date"
        )
        
        try:
            table = self.bq_client.create_table(table)
            print(f"[OK] Created table {table_id}")
        except Exception as e:
            if "Already Exists" in str(e):
                print(f"[OK] Table {table_id} already exists")
            else:
                raise
                
    def classify_document(self, content: bytes, filename: str) -> Dict:
        """Classify document using Claude API"""
        if not self.anthropic_client:
            return {
                'document_type': 'UNKNOWN',
                'confidence_score': 0.0,
                'extracted_data': {}
            }
        
        try:
            # Extract more text for better classification
            # For PDFs, try to get more content
            if filename.lower().endswith('.pdf'):
                # Try pdfplumber for better PDF extraction
                try:
                    import pdfplumber
                    import io
                    with pdfplumber.open(io.BytesIO(content)) as pdf:
                        text_content = ""
                        # Get first 3 pages
                        for page in pdf.pages[:3]:
                            text_content += page.extract_text() or ""
                            if len(text_content) > 10000:
                                break
                        text_content = text_content[:10000]
                except ImportError:
                    # Fallback to simple decode
                    text_content = content[:8000].decode('utf-8', errors='ignore')
                except:
                    text_content = content[:8000].decode('utf-8', errors='ignore')
            else:
                # For images and other files
                text_content = content[:5000].decode('utf-8', errors='ignore')
            
            message = self.anthropic_client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=2000,
                messages=[{
                    "role": "user",
                    "content": f"""You are analyzing a construction industry financial document. Extract the following information:

Filename: {filename}
Content: {text_content}

Extract and return ONLY valid JSON (no markdown, no explanations):
{{
  "document_type": "INVOICE|RECEIPT|PURCHASE_ORDER|STATEMENT|OTHER",
  "confidence_score": 0.0-1.0,
  "extracted_data": {{
    "vendor_name": "exact company/vendor name",
    "project_name": "project or job site name if mentioned",
    "invoice_number": "invoice/reference number",
    "amount": numeric_amount_only,
    "currency": "CAD|USD",
    "invoice_date": "YYYY-MM-DD format",
    "category": "LABOUR|TRUCKING|MATERIAL|FLOAT|FUEL|FLEET|OTHER",
    "category_confidence": 0.0-1.0,
    "description": "brief description of charges"
  }}
}}

CATEGORY DETECTION RULES:
- LABOUR: wages, payroll, workers, employees, labor costs, subcontractor services
- TRUCKING: hauling, transportation, delivery, freight, dump truck
- MATERIAL: supplies, lumber, concrete, steel, gravel, sand, building materials
- FLOAT: equipment rental, crane rental, lift rental, machinery rental
- FUEL: gas, diesel, fuel, gasoline, propane
- FLEET: vehicle maintenance, truck repair, fleet services, oil change
- OTHER: if none of the above clearly apply

Return ONLY the JSON object, no other text."""
                }]
            )
            
            # Parse the response - handle both JSON and text responses
            response_text = message.content[0].text
            try:
                result = json.loads(response_text)
            except json.JSONDecodeError:
                # Try to extract JSON from text
                import re
                json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                if json_match:
                    result = json.loads(json_match.group())
                else:
                    # Fallback: parse from text
                    result = {
                        'document_type': 'UNKNOWN',
                        'confidence_score': 0.5,
                        'extracted_data': {}
                    }
            return result
            
        except Exception as e:
            print(f"  Classification error: {e}")
            return {
                'document_type': 'UNKNOWN',
                'confidence_score': 0.0,
                'extracted_data': {}
            }
            
    def process_emails(self, max_emails: int = 20):
        """Process emails with attachments"""
        print(f"\nFetching emails with attachments...")
        
        # Search for emails with attachments
        results = self.gmail_service.users().messages().list(
            userId='me',
            q='has:attachment',
            maxResults=max_emails
        ).execute()
        
        messages = results.get('messages', [])
        print(f"Found {len(messages)} emails to process\n")
        
        processed_docs = []
        
        for idx, message in enumerate(messages, 1):
            msg_id = message['id']
            print(f"[{idx}/{len(messages)}] Processing email {msg_id[:10]}...")
            
            # Get full message
            msg = self.gmail_service.users().messages().get(
                userId='me',
                id=msg_id,
                format='full'
            ).execute()
            
            # Extract metadata
            headers = msg['payload']['headers']
            subject = next((h['value'] for h in headers if h['name'] == 'Subject'), 'No Subject')
            sender = next((h['value'] for h in headers if h['name'] == 'From'), 'Unknown')
            date_str = next((h['value'] for h in headers if h['name'] == 'Date'), '')
            
            # Parse email date to proper format
            try:
                email_datetime = parsedate_to_datetime(date_str)
                date_str = email_datetime.strftime('%Y-%m-%d %H:%M:%S')
            except:
                date_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            
            # Process attachments
            docs = self._process_attachments(msg, msg_id, subject, sender, date_str)
            processed_docs.extend(docs)
            
        # Save to BigQuery
        if processed_docs and self.bq_client:
            try:
                self._save_to_bigquery(processed_docs)
            except Exception as e:
                print(f"[WARNING] Could not save to BigQuery: {e}")
                print("  Results are still available in the summary below")
            
        # Print summary
        self._print_summary(processed_docs)
        
        return processed_docs
        
    def _process_attachments(self, msg: Dict, email_id: str, subject: str, 
                            sender: str, date_str: str) -> List[DocumentMetadata]:
        """Process all attachments in an email"""
        processed = []
        
        def extract_parts(parts, email_id):
            for part in parts:
                if part.get('filename'):
                    start_time = time.time()
                    
                    # Download attachment
                    if 'data' in part['body']:
                        data = part['body']['data']
                    else:
                        att_id = part['body']['attachmentId']
                        att = self.gmail_service.users().messages().attachments().get(
                            userId='me',
                            messageId=email_id,
                            id=att_id
                        ).execute()
                        data = att['data']
                    
                    file_data = base64.urlsafe_b64decode(data)
                    filename = part['filename']
                    
                    print(f"  -> {filename} ({len(file_data)} bytes)")
                    
                    # Classify document
                    classification = self.classify_document(file_data, filename)
                    
                    processing_time = time.time() - start_time
                    
                    extracted = classification.get('extracted_data', {})
                    
                    doc = DocumentMetadata(
                        email_id=email_id,
                        email_date=date_str,
                        email_subject=subject,
                        email_from=sender,
                        filename=filename,
                        document_type=classification['document_type'],
                        confidence_score=classification['confidence_score'],
                        
                        # Construction-specific data
                        vendor_name=extracted.get('vendor_name'),
                        project_name=extracted.get('project_name'),
                        invoice_number=extracted.get('invoice_number'),
                        amount=extracted.get('amount'),
                        currency=extracted.get('currency', 'CAD'),
                        invoice_date=extracted.get('invoice_date'),
                        category=extracted.get('category', 'OTHER'),
                        category_confidence=extracted.get('category_confidence', 0.0),
                        description=extracted.get('description'),
                        
                        processing_time=processing_time
                    )
                    
                    processed.append(doc)
                    print(f"     Type: {doc.document_type} | Category: {doc.category}")
                    if doc.vendor_name:
                        print(f"     Vendor: {doc.vendor_name}")
                    if doc.amount:
                        print(f"     Amount: ${doc.amount:,.2f} {doc.currency}")
                    if doc.project_name:
                        print(f"     Project: {doc.project_name}")
                    
                if 'parts' in part:
                    extract_parts(part['parts'], email_id)
        
        if 'parts' in msg['payload']:
            extract_parts(msg['payload']['parts'], email_id)
            
        return processed
        
    def _save_to_bigquery(self, docs: List[DocumentMetadata]):
        """Save processed documents to BigQuery"""
        table_id = f"{self.project_id}.{self.bq_dataset}.processed_documents"
        
        rows = []
        for doc in docs:
            row = {
                # Email metadata
                "email_id": doc.email_id,
                "email_date": doc.email_date,
                "email_subject": doc.email_subject,
                "email_from": doc.email_from,
                "filename": doc.filename,
                
                # Document classification
                "document_type": doc.document_type,
                "confidence_score": doc.confidence_score,
                
                # Construction-specific data
                "vendor_name": doc.vendor_name,
                "project_name": doc.project_name,
                "invoice_number": doc.invoice_number,
                "amount": doc.amount,
                "currency": doc.currency,
                "invoice_date": doc.invoice_date if doc.invoice_date else None,
                "category": doc.category,
                "category_confidence": doc.category_confidence,
                "description": doc.description,
                
                # Processing metadata
                "processing_time_seconds": doc.processing_time,
                "processed_timestamp": datetime.utcnow().isoformat(),
            }
            rows.append(row)
        
        try:
            errors = self.bq_client.insert_rows_json(table_id, rows)
            if errors:
                print(f"[WARNING] BigQuery errors: {errors}")
            else:
                print(f"\n[OK] Saved {len(rows)} documents to BigQuery")
        except Exception as e:
            print(f"[WARNING] Failed to save to BigQuery: {e}")
            
    def _print_summary(self, docs: List[DocumentMetadata]):
        """Print processing summary"""
        print("\n" + "="*60)
        print("PROCESSING SUMMARY")
        print("="*60)
        print(f"Total documents processed: {len(docs)}")
        
        if docs:
            # Group by category
            by_category = {}
            for doc in docs:
                cat = doc.category or 'UNKNOWN'
                by_category[cat] = by_category.get(cat, 0) + 1
            
            print("\nCategories:")
            for category, count in sorted(by_category.items()):
                print(f"  {category}: {count}")
            
            # Calculate total amounts by category
            category_totals = {}
            for doc in docs:
                if doc.amount and doc.category:
                    cat = doc.category
                    category_totals[cat] = category_totals.get(cat, 0) + doc.amount
            
            if category_totals:
                print("\nTotal Amounts by Category:")
                for cat, total in sorted(category_totals.items(), key=lambda x: x[1], reverse=True):
                    print(f"  {cat}: ${total:,.2f}")
            
            # Overall stats
            total_amount = sum(d.amount for d in docs if d.amount)
            if total_amount > 0:
                print(f"\nTotal Amount Extracted: ${total_amount:,.2f}")
            
            vendors = set(d.vendor_name for d in docs if d.vendor_name)
            print(f"Unique Vendors: {len(vendors)}")
            
            projects = set(d.project_name for d in docs if d.project_name)
            if projects:
                print(f"Projects: {len(projects)}")
            
            avg_confidence = sum(d.confidence_score for d in docs) / len(docs)
            print(f"\nAverage Classification Confidence: {avg_confidence:.2%}")
            
            total_time = sum(d.processing_time for d in docs)
            print(f"Total processing time: {total_time:.2f}s")
            print(f"Average per document: {total_time/len(docs):.2f}s")
        
        print("="*60 + "\n")


def main():
    """Main execution"""
    import argparse
    
    parser = argparse.ArgumentParser(description='Enhanced Email Processor')
    parser.add_argument('--project-id', default=GCP_PROJECT_ID, help='GCP Project ID')
    parser.add_argument('--dataset', default='email_documents', help='BigQuery dataset')
    parser.add_argument('--max-emails', type=int, default=20, help='Max emails to process')
    
    args = parser.parse_args()
    
    print("="*60)
    print("FINANCIAL DOCUMENT PROCESSOR")
    print("="*60)
    print(f"Project: {args.project_id}")
    print(f"Dataset: {args.dataset}")
    print(f"Max emails: {args.max_emails}")
    print("="*60 + "\n")
    
    # Initialize processor
    processor = EnhancedEmailProcessor(
        gcp_project_id=args.project_id,
        bq_dataset=args.dataset
    )
    
    # Process emails
    processor.process_emails(max_emails=args.max_emails)


if __name__ == '__main__':
    main()

