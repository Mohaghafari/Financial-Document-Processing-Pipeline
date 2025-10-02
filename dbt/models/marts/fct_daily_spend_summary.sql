{{
    config(
        materialized='incremental',
        unique_key=['summary_date', 'category', 'vendor_key'],
        tags=['fact', 'summary']
    )
}}

WITH daily_invoices AS (
    SELECT
        email_date_day AS summary_date,
        category,
        vendor_key,
        vendor_name,
        
        -- Aggregations
        COUNT(*) AS invoice_count,
        SUM(amount_cad) AS total_amount,
        AVG(amount_cad) AS avg_amount,
        MIN(amount_cad) AS min_amount,
        MAX(amount_cad) AS max_amount,
        
        -- Quality metrics
        AVG(confidence_score) AS avg_confidence,
        SUM(CASE WHEN requires_manual_review THEN 1 ELSE 0 END) AS requires_review_count,
        SUM(CASE WHEN is_complete_record THEN 1 ELSE 0 END) AS complete_records_count,
        
        -- High value tracking
        SUM(CASE WHEN is_high_value THEN 1 ELSE 0 END) AS high_value_count,
        SUM(CASE WHEN is_high_value THEN amount_cad ELSE 0 END) AS high_value_amount,
        
        -- Processing performance
        AVG(processing_time_seconds) AS avg_processing_time,
        
        COUNT(DISTINCT project_name) AS unique_projects
        
    FROM {{ ref('fact_invoice_details') }}
    
    {% if is_incremental() %}
    WHERE email_date_day > (SELECT MAX(summary_date) FROM {{ this }})
    {% endif %}
    
    GROUP BY summary_date, category, vendor_key, vendor_name
)

SELECT 
    *,
    CURRENT_TIMESTAMP() AS dbt_updated_at
FROM daily_invoices
