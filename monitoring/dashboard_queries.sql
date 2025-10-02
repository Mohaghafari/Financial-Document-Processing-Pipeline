-- Financial Document Processing Dashboard Queries
-- Use these in Looker, Tableau, or Data Studio
-- Replace PROJECT_ID with your actual GCP project ID

-- ============================================
-- 1. EXECUTIVE SUMMARY
-- ============================================

-- Daily Processing Summary
SELECT
    DATE(email_date) as date,
    COUNT(*) as total_documents,
    SUM(amount_cad) as total_amount,
    COUNT(DISTINCT vendor_name) as unique_vendors,
    COUNT(DISTINCT project_name) as active_projects,
    AVG(confidence_score) as avg_ml_confidence
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE DATE(email_date) >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY date
ORDER BY date DESC;

-- ============================================
-- 2. CATEGORY ANALYSIS
-- ============================================

-- Spending by Category (Last 30 Days)
SELECT
    category,
    COUNT(*) as invoice_count,
    SUM(amount_cad) as total_spent,
    AVG(amount_cad) as avg_invoice,
    SUM(amount_cad) / (SELECT SUM(amount_cad) FROM `PROJECT_ID.analytics.fact_invoice_details` WHERE DATE(email_date) >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)) * 100 as pct_of_total
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE DATE(email_date) >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY category
ORDER BY total_spent DESC;

-- Category Trend (6 months)
SELECT
    FORMAT_DATE('%Y-%m', email_date) as month,
    category,
    SUM(amount_cad) as monthly_spend
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE DATE(email_date) >= DATE_SUB(CURRENT_DATE(), INTERVAL 6 MONTH)
GROUP BY month, category
ORDER BY month DESC, monthly_spend DESC;

-- ============================================
-- 3. VENDOR ANALYSIS
-- ============================================

-- Top 10 Vendors by Spend
SELECT
    v.vendor_name,
    v.vendor_type,
    v.total_spend,
    v.total_invoices,
    v.avg_invoice_amount,
    v.spend_tier,
    v.activity_status,
    DATE_DIFF(CURRENT_DATE(), DATE(v.last_invoice_date), DAY) as days_since_last_invoice
FROM `PROJECT_ID.analytics.dim_vendors` v
ORDER BY v.total_spend DESC
LIMIT 10;

-- Vendor Concentration Risk
SELECT
    vendor_name,
    total_spend,
    total_spend / (SELECT SUM(total_spend) FROM `PROJECT_ID.analytics.dim_vendors`) * 100 as pct_of_total_spend,
    total_invoices
FROM `PROJECT_ID.analytics.dim_vendors`
WHERE total_spend > 0
ORDER BY pct_of_total_spend DESC;

-- ============================================
-- 4. PROJECT ANALYSIS
-- ============================================

-- Project-Level Costs
SELECT
    project_name,
    COUNT(*) as invoice_count,
    SUM(CASE WHEN category = 'LABOUR' THEN amount_cad ELSE 0 END) as labour_cost,
    SUM(CASE WHEN category = 'MATERIAL' THEN amount_cad ELSE 0 END) as material_cost,
    SUM(CASE WHEN category = 'TRUCKING' THEN amount_cad ELSE 0 END) as trucking_cost,
    SUM(CASE WHEN category = 'FLOAT' THEN amount_cad ELSE 0 END) as equipment_cost,
    SUM(amount_cad) as total_cost
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE project_name IS NOT NULL
GROUP BY project_name
ORDER BY total_cost DESC;

-- ============================================
-- 5. DATA QUALITY METRICS
-- ============================================

-- ML Classification Quality
SELECT
    confidence_level,
    COUNT(*) as document_count,
    AVG(confidence_score) as avg_confidence,
    SUM(CASE WHEN requires_manual_review THEN 1 ELSE 0 END) as needs_review_count
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE DATE(email_date) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
GROUP BY confidence_level;

-- Completeness Report
SELECT
    'Total Invoices' as metric,
    COUNT(*) as count
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE document_type IN ('INVOICE', 'RECEIPT')

UNION ALL

SELECT
    'Missing Vendor',
    COUNT(*)
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE document_type IN ('INVOICE', 'RECEIPT') AND vendor_name IS NULL

UNION ALL

SELECT
    'Missing Amount',
    COUNT(*)
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE document_type IN ('INVOICE', 'RECEIPT') AND amount_cad IS NULL

UNION ALL

SELECT
    'Uncategorized',
    COUNT(*)
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE document_type IN ('INVOICE', 'RECEIPT') AND category = 'OTHER';

-- ============================================
-- 6. AGING ANALYSIS
-- ============================================

-- Invoice Aging Report
SELECT
    aging_bucket,
    COUNT(*) as invoice_count,
    SUM(amount_cad) as total_amount,
    AVG(days_since_invoice) as avg_age_days
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE invoice_date IS NOT NULL
  AND document_type = 'INVOICE'
GROUP BY aging_bucket
ORDER BY 
    CASE aging_bucket
        WHEN 'CURRENT' THEN 1
        WHEN '30_60_DAYS' THEN 2
        WHEN '60_90_DAYS' THEN 3
        WHEN 'OVER_90_DAYS' THEN 4
        ELSE 5
    END;

-- ============================================
-- 7. PROCESSING PERFORMANCE
-- ============================================

-- Pipeline Performance Metrics
SELECT
    DATE(processed_timestamp) as date,
    COUNT(*) as documents_processed,
    AVG(processing_time_seconds) as avg_processing_time,
    MAX(processing_time_seconds) as max_processing_time,
    SUM(processing_time_seconds) / 60 as total_processing_minutes
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE DATE(processed_timestamp) >= DATE_SUB(CURRENT_DATE(), INTERVAL 7 DAY)
GROUP BY date
ORDER BY date DESC;

-- ============================================
-- 8. ALERTS & EXCEPTIONS
-- ============================================

-- High Value Invoices Requiring Review
SELECT
    email_date,
    vendor_name,
    amount_cad,
    category,
    project_name,
    confidence_score,
    CASE 
        WHEN amount_cad > 50000 THEN 'EXECUTIVE_APPROVAL_REQUIRED'
        WHEN confidence_score < 0.7 THEN 'LOW_ML_CONFIDENCE'
        WHEN vendor_name IS NULL THEN 'MISSING_VENDOR'
        ELSE 'REVIEW_REQUIRED'
    END as alert_reason
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE requires_manual_review = TRUE
   OR is_high_value = TRUE
   OR confidence_score < 0.7
ORDER BY amount_cad DESC;

-- Duplicate Invoice Detection
SELECT
    vendor_name,
    invoice_number,
    COUNT(*) as occurrence_count,
    SUM(amount_cad) as total_amount,
    STRING_AGG(CAST(email_date AS STRING), ', ') as dates
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE invoice_number IS NOT NULL
GROUP BY vendor_name, invoice_number
HAVING COUNT(*) > 1;

-- ============================================
-- 9. MONTHLY CLOSE REPORT
-- ============================================

-- Month-End Financial Summary
WITH current_month AS (
    SELECT
        FORMAT_DATE('%Y-%m', CURRENT_DATE()) as month
)
SELECT
    category,
    COUNT(*) as invoice_count,
    SUM(amount_cad) as total_amount,
    AVG(amount_cad) as avg_amount
FROM `PROJECT_ID.analytics.fact_invoice_details`, current_month
WHERE FORMAT_DATE('%Y-%m', email_date) = current_month.month
GROUP BY category
ORDER BY total_amount DESC;

-- ============================================
-- 10. BUDGET VARIANCE (if budgets are defined)
-- ============================================

-- Category Budget vs Actual (Month-to-Date)
SELECT
    category,
    SUM(amount_cad) as actual_mtd,
    -- Add budget amounts from separate table
    0 as budget_mtd,  -- TODO: Join with budget table
    0 - SUM(amount_cad) as variance,
    CASE 
        WHEN 0 > 0 THEN (SUM(amount_cad) / 0) * 100
        ELSE NULL
    END as pct_of_budget
FROM `PROJECT_ID.analytics.fact_invoice_details`
WHERE DATE_TRUNC(DATE(email_date), MONTH) = DATE_TRUNC(CURRENT_DATE(), MONTH)
GROUP BY category
ORDER BY actual_mtd DESC;
