"""
Email Document Processing DAG
Orchestrates the financial document processing pipeline

Author: Mohammad Ghafari
"""

from datetime import datetime, timedelta
from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.operators.bash import BashOperator
from airflow.providers.google.cloud.operators.bigquery import BigQueryCheckOperator
import os

# Default arguments
default_args = {
    'owner': 'data-engineering',
    'depends_on_past': False,
    'start_date': datetime(2024, 1, 1),
    'email_on_failure': True,
    'email': ['your-email@company.com'],
    'retries': 2,
    'retry_delay': timedelta(minutes=5),
    'sla': timedelta(hours=2)
}

# DAG definition
dag = DAG(
    'email_document_processing',
    default_args=default_args,
    description='Process financial documents from email attachments',
    schedule_interval='0 */2 * * *',  # Every 2 hours
    catchup=False,
    max_active_runs=1,
    tags=['finance', 'ml', 'production']
)

def check_prerequisites(**context):
    """Verify environment is ready"""
    import sys
    import os
    
    # Add scripts directory to path
    sys.path.insert(0, '/opt/airflow/scripts')
    
    # Check credentials exist
    creds_path = os.getenv('GOOGLE_APPLICATION_CREDENTIALS')
    assert creds_path and os.path.exists(creds_path), "GCP credentials not found"
    
    # Check API key is set
    api_key = os.getenv('ANTHROPIC_API_KEY')
    assert api_key, "Anthropic API key not set"
    
    print("✓ All prerequisites met")
    return True

def run_document_processor(**context):
    """Execute the enhanced processor"""
    import sys
    import os
    
    # Add scripts directory to path
    sys.path.insert(0, '/opt/airflow/scripts')
    
    from enhanced_processor import EnhancedEmailProcessor
    
    # Get parameters from Airflow variables or use defaults
    max_emails = context['dag_run'].conf.get('max_emails', 50)
    
    # Initialize and run processor
    project_id = os.getenv('GCP_PROJECT_ID', 'your-project-id')
    processor = EnhancedEmailProcessor(
        gcp_project_id=project_id,
        bq_dataset='email_documents'
    )
    
    results = processor.process_emails(max_emails=max_emails)
    
    # Calculate detailed metrics
    total_amount = sum(r.amount for r in results if r.amount)
    by_category = {}
    for r in results:
        cat = r.category or 'UNKNOWN'
        by_category[cat] = by_category.get(cat, 0) + (r.amount or 0)
    
    # Push results to XCom for downstream tasks
    metrics = {
        'total_documents': len(results),
        'total_amount': total_amount,
        'by_category': by_category,
        'avg_confidence': sum(r.confidence_score for r in results) / len(results) if results else 0,
        'processing_time': sum(r.processing_time for r in results),
        'unique_vendors': len(set(r.vendor_name for r in results if r.vendor_name))
    }
    
    context['task_instance'].xcom_push(key='processing_results', value=metrics)
    
    return len(results)

def run_dbt_models(**context):
    """Run dbt transformations"""
    import subprocess
    
    result = subprocess.run(
        ['dbt', 'run', '--profiles-dir', '/opt/airflow/dbt', '--project-dir', '/opt/airflow/dbt'],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        raise Exception(f"dbt run failed: {result.stderr}")
    
    return "dbt models completed successfully"

def run_dbt_tests(**context):
    """Run dbt data quality tests"""
    import subprocess
    
    result = subprocess.run(
        ['dbt', 'test', '--profiles-dir', '/opt/airflow/dbt', '--project-dir', '/opt/airflow/dbt'],
        capture_output=True,
        text=True
    )
    
    if result.returncode != 0:
        raise Exception(f"dbt tests failed: {result.stderr}")
    
    return "dbt tests passed"

def validate_results(**context):
    """Validate processing results meet quality thresholds"""
    ti = context['task_instance']
    results = ti.xcom_pull(key='processing_results', task_ids='process_documents')
    
    # Quality checks
    assert results['total_documents'] > 0, "No documents processed"
    assert results['avg_confidence'] > 0.3, f"Low confidence: {results['avg_confidence']}"
    
    print(f"✓ Validated {results['total_documents']} documents")
    print(f"✓ Average confidence: {results['avg_confidence']:.2%}")
    
    return True

def send_notification(**context):
    """Send completion notification"""
    ti = context['task_instance']
    results = ti.xcom_pull(key='processing_results', task_ids='process_documents')
    
    # Format category breakdown
    category_breakdown = "\n".join([
        f"  {cat}: ${amt:,.2f}" 
        for cat, amt in sorted(results['by_category'].items(), key=lambda x: x[1], reverse=True)
    ])
    
    message = f"""
📊 FINANCIAL DOCUMENT PROCESSING COMPLETE

Documents Processed: {results['total_documents']}
Total Amount: ${results['total_amount']:,.2f}
Unique Vendors: {results['unique_vendors']}

Category Breakdown:
{category_breakdown}

Average ML Confidence: {results['avg_confidence']:.1%}
Processing Time: {results['processing_time']:.1f}s

Execution: {context['execution_date']}
DAG Run: {context['dag_run'].run_id}
    """
    
    print(message)
    
    # TODO: Add Slack/Email integration
    # from airflow.providers.slack.operators.slack_webhook import SlackWebhookOperator
    # SlackWebhookOperator(slack_webhook_conn_id='slack', message=message)
    
    return True

# Task definitions
with dag:
    
    check_env = PythonOperator(
        task_id='check_prerequisites',
        python_callable=check_prerequisites,
        provide_context=True
    )
    
    process_docs = PythonOperator(
        task_id='process_documents',
        python_callable=run_document_processor,
        provide_context=True
    )
    
    validate = PythonOperator(
        task_id='validate_results',
        python_callable=validate_results,
        provide_context=True
    )
    
    # Run dbt transformations
    dbt_run = PythonOperator(
        task_id='run_dbt_models',
        python_callable=run_dbt_models,
        provide_context=True
    )
    
    dbt_test = PythonOperator(
        task_id='run_dbt_tests',
        python_callable=run_dbt_tests,
        provide_context=True
    )
    
    # BigQuery data quality check
    bq_check = BigQueryCheckOperator(
        task_id='check_bigquery_data',
        sql="""
        SELECT COUNT(*) as cnt
        FROM `{{ var.value.project_id }}.email_documents.processed_documents`
        WHERE DATE(processed_timestamp) >= CURRENT_DATE()
        HAVING cnt > 0
        """,
        use_legacy_sql=False,
        gcp_conn_id='google_cloud_default'
    )
    
    notify = PythonOperator(
        task_id='send_notification',
        python_callable=send_notification,
        provide_context=True,
        trigger_rule='all_done'
    )
    
    # Define task dependencies
    check_env >> process_docs >> validate >> dbt_run >> dbt_test >> bq_check >> notify

# DAG documentation
dag.doc_md = """
## Email Document Processing Pipeline

This DAG orchestrates the processing of financial documents from email attachments.

### Schedule
Runs every 2 hours

### Tasks
1. **check_prerequisites**: Verify environment and credentials
2. **process_documents**: Run enhanced_processor.py to process emails
3. **validate_results**: Check quality thresholds
4. **check_bigquery_data**: Verify data in BigQuery
5. **send_notification**: Alert on completion

### SLA
2 hours per run with email alerts on failure

### Monitoring
- Check Airflow UI for task status
- BigQuery table: `email_documents.processed_documents`
- Alerts sent to: your-email@company.com
"""
