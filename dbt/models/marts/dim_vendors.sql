{{
    config(
        materialized='table',
        tags=['dimension', 'vendors']
    )
}}

WITH vendors AS (
    SELECT DISTINCT
        vendor_name
    FROM {{ ref('stg_construction_invoices') }}
    WHERE vendor_name IS NOT NULL
),

vendor_stats AS (
    SELECT
        vendor_name,
        COUNT(*) AS total_invoices,
        SUM(amount) AS total_spend,
        AVG(amount) AS avg_invoice_amount,
        MIN(email_date) AS first_invoice_date,
        MAX(email_date) AS last_invoice_date,
        COUNT(DISTINCT category) AS categories_used
    FROM {{ ref('stg_construction_invoices') }}
    WHERE vendor_name IS NOT NULL
    GROUP BY vendor_name
),

enriched AS (
    SELECT
        {{ dbt_utils.surrogate_key(['v.vendor_name']) }} AS vendor_key,
        v.vendor_name,
        
        -- Stats
        COALESCE(vs.total_invoices, 0) AS total_invoices,
        COALESCE(vs.total_spend, 0) AS total_spend,
        COALESCE(vs.avg_invoice_amount, 0) AS avg_invoice_amount,
        vs.first_invoice_date,
        vs.last_invoice_date,
        vs.categories_used,
        
        -- Vendor classification
        CASE
            WHEN UPPER(v.vendor_name) LIKE '%TRUCKING%' THEN 'TRUCKING'
            WHEN UPPER(v.vendor_name) LIKE '%EXCAVAT%' THEN 'EXCAVATION'
            WHEN UPPER(v.vendor_name) LIKE '%WASTE%' THEN 'WASTE_MANAGEMENT'
            WHEN UPPER(v.vendor_name) LIKE '%LUMBER%' OR UPPER(v.vendor_name) LIKE '%SUPPLY%' THEN 'SUPPLIER'
            ELSE 'OTHER'
        END AS vendor_type,
        
        -- Spend tier
        CASE
            WHEN vs.total_spend > 50000 THEN 'TIER_1_HIGH'
            WHEN vs.total_spend > 10000 THEN 'TIER_2_MEDIUM'
            WHEN vs.total_spend > 1000 THEN 'TIER_3_LOW'
            ELSE 'TIER_4_MINIMAL'
        END AS spend_tier,
        
        -- Activity status
        CASE
            WHEN DATE_DIFF(CURRENT_DATE(), DATE(vs.last_invoice_date), DAY) <= 30 THEN 'ACTIVE'
            WHEN DATE_DIFF(CURRENT_DATE(), DATE(vs.last_invoice_date), DAY) <= 90 THEN 'RECENT'
            ELSE 'INACTIVE'
        END AS activity_status,
        
        -- Metadata
        CURRENT_TIMESTAMP() AS created_at,
        CURRENT_TIMESTAMP() AS updated_at
        
    FROM vendors v
    LEFT JOIN vendor_stats vs ON v.vendor_name = vs.vendor_name
)

SELECT * FROM enriched
