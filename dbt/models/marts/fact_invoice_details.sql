{{
    config(
        materialized='incremental',
        unique_key='document_key',
        partition_by={
            "field": "email_date_day",
            "data_type": "date",
            "granularity": "day"
        },
        cluster_by=['category', 'vendor_key'],
        tags=['fact', 'invoices']
    )
}}

WITH invoices AS (
    SELECT * FROM {{ ref('stg_construction_invoices') }}
    WHERE document_type IN ('INVOICE', 'RECEIPT', 'PURCHASE_ORDER', 'STATEMENT')
    
    {% if is_incremental() %}
        AND email_date > (SELECT MAX(email_date) FROM {{ this }})
    {% endif %}
),

vendors AS (
    SELECT * FROM {{ ref('dim_vendors') }}
),

enriched_invoices AS (
    SELECT
        -- Keys
        i.document_key,
        i.email_id,
        COALESCE(v.vendor_key, {{ dbt_utils.surrogate_key(['i.vendor_name']) }}) AS vendor_key,
        
        -- Dates
        i.email_date,
        i.email_date_day,
        i.invoice_date,
        EXTRACT(YEAR FROM i.email_date) AS fiscal_year,
        EXTRACT(QUARTER FROM i.email_date) AS fiscal_quarter,
        EXTRACT(MONTH FROM i.email_date) AS fiscal_month,
        FORMAT_DATE('%Y-%m', i.email_date) AS year_month,
        
        -- Document info
        i.document_type,
        i.filename,
        i.invoice_number,
        
        -- Vendor info
        i.vendor_name,
        v.vendor_type,
        v.spend_tier,
        
        -- Project info
        i.project_name,
        
        -- Financial measures
        i.amount,
        i.currency,
        
        -- Amount in CAD (assuming all are CAD for now, can add currency conversion)
        CASE 
            WHEN i.currency = 'USD' THEN i.amount * 1.35
            ELSE i.amount
        END AS amount_cad,
        
        -- Category
        i.category,
        i.category_confidence,
        
        -- Quality metrics
        i.confidence_score,
        i.confidence_level,
        i.requires_manual_review,
        i.is_complete_record,
        
        -- Business logic flags
        CASE WHEN i.amount > 10000 THEN TRUE ELSE FALSE END AS is_high_value,
        CASE WHEN i.amount > 50000 THEN TRUE ELSE FALSE END AS requires_approval,
        
        CASE
            WHEN i.invoice_date IS NOT NULL THEN
                DATE_DIFF(CURRENT_DATE(), i.invoice_date, DAY)
            ELSE NULL
        END AS days_since_invoice,
        
        CASE
            WHEN i.invoice_date IS NOT NULL THEN
                CASE
                    WHEN DATE_DIFF(CURRENT_DATE(), i.invoice_date, DAY) <= 30 THEN 'CURRENT'
                    WHEN DATE_DIFF(CURRENT_DATE(), i.invoice_date, DAY) <= 60 THEN '30_60_DAYS'
                    WHEN DATE_DIFF(CURRENT_DATE(), i.invoice_date, DAY) <= 90 THEN '60_90_DAYS'
                    ELSE 'OVER_90_DAYS'
                END
            ELSE 'UNKNOWN'
        END AS aging_bucket,
        
        -- Processing metadata
        i.processing_time_seconds,
        i.processed_timestamp,
        
        -- Metadata
        CURRENT_TIMESTAMP() AS dbt_updated_at
        
    FROM invoices i
    LEFT JOIN vendors v ON i.vendor_name = v.vendor_name
)

SELECT * FROM enriched_invoices
