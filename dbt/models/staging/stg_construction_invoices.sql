{{
    config(
        materialized='view',
        tags=['staging', 'construction']
    )
}}

WITH source AS (
    SELECT * FROM {{ source('raw', 'processed_documents') }}
),

cleaned AS (
    SELECT
        -- Primary keys
        email_id,
        {{ dbt_utils.surrogate_key(['email_id', 'filename']) }} AS document_key,
        
        -- Timestamps
        email_date,
        processed_timestamp,
        DATE(email_date) AS email_date_day,
        
        -- Email metadata
        TRIM(email_subject) AS email_subject,
        LOWER(TRIM(email_from)) AS email_from,
        filename,
        
        -- Document classification
        UPPER(COALESCE(document_type, 'UNKNOWN')) AS document_type,
        COALESCE(confidence_score, 0.0) AS confidence_score,
        
        -- Financial data
        TRIM(vendor_name) AS vendor_name,
        TRIM(project_name) AS project_name,
        TRIM(invoice_number) AS invoice_number,
        CAST(amount AS FLOAT64) AS amount,
        COALESCE(currency, 'CAD') AS currency,
        SAFE.PARSE_DATE('%Y-%m-%d', invoice_date) AS invoice_date,
        
        -- Category
        UPPER(COALESCE(category, 'OTHER')) AS category,
        COALESCE(category_confidence, 0.0) AS category_confidence,
        description,
        
        -- Processing metrics
        processing_time_seconds,
        
        -- Data quality flags
        CASE 
            WHEN confidence_score >= 0.8 THEN 'HIGH'
            WHEN confidence_score >= 0.6 THEN 'MEDIUM'
            ELSE 'LOW'
        END AS confidence_level,
        
        CASE
            WHEN document_type IN ('INVOICE', 'RECEIPT') AND vendor_name IS NULL THEN TRUE
            WHEN document_type IN ('INVOICE', 'RECEIPT') AND amount IS NULL THEN TRUE
            WHEN category = 'OTHER' AND document_type = 'INVOICE' THEN TRUE
            ELSE FALSE
        END AS requires_manual_review,
        
        CASE
            WHEN amount IS NOT NULL AND vendor_name IS NOT NULL 
                 AND category != 'OTHER' THEN TRUE
            ELSE FALSE
        END AS is_complete_record

    FROM source
    WHERE document_type IS NOT NULL
)

SELECT * FROM cleaned
