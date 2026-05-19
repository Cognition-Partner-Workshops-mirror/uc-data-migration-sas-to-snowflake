-- ============================================================================
-- Post-Load Validation Queries
-- Compares Snowflake data against source CSV row counts and checksums
-- to ensure data integrity after SAS-to-Snowflake migration.
-- ============================================================================
-- Run these queries after executing copy_into.sql to validate the load.
-- Expected values are derived from the source CSV files.
-- ============================================================================

USE SCHEMA SAS_MIGRATION;

-- ============================================================================
-- 1. ROW COUNT VALIDATION
-- Compare loaded row counts against source CSV counts
-- ============================================================================

-- Expected: 1,980 rows
SELECT 'CUST_ACCOUNTS' AS table_name,
       COUNT(*) AS loaded_rows,
       1980 AS expected_rows,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS status
FROM CUST_ACCOUNTS

UNION ALL

-- Expected: 122,760 rows
SELECT 'DAILY_BALANCE' AS table_name,
       COUNT(*) AS loaded_rows,
       122760 AS expected_rows,
       CASE WHEN COUNT(*) = 122760 THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE

UNION ALL

-- Expected: 1,980 rows
SELECT 'MONTHLY_AMB' AS table_name,
       COUNT(*) AS loaded_rows,
       1980 AS expected_rows,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB;


-- ============================================================================
-- 2. PRIMARY KEY UNIQUENESS VALIDATION
-- Ensure no duplicate primary keys were loaded
-- ============================================================================

-- CUST_ACCOUNTS: account_id should be unique
SELECT 'CUST_ACCOUNTS PK' AS check_name,
       COUNT(*) AS total_rows,
       COUNT(DISTINCT account_id) AS distinct_keys,
       CASE WHEN COUNT(*) = COUNT(DISTINCT account_id) THEN 'PASS' ELSE 'FAIL' END AS status
FROM CUST_ACCOUNTS

UNION ALL

-- DAILY_BALANCE: (account_id, date) should be unique
SELECT 'DAILY_BALANCE PK' AS check_name,
       COUNT(*) AS total_rows,
       COUNT(DISTINCT CONCAT(account_id, '|', date)) AS distinct_keys,
       CASE WHEN COUNT(*) = COUNT(DISTINCT CONCAT(account_id, '|', date))
            THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE

UNION ALL

-- MONTHLY_AMB: (account_id, reporting_month_yyyymm) should be unique
SELECT 'MONTHLY_AMB PK' AS check_name,
       COUNT(*) AS total_rows,
       COUNT(DISTINCT CONCAT(account_id, '|', reporting_month_yyyymm)) AS distinct_keys,
       CASE WHEN COUNT(*) = COUNT(DISTINCT CONCAT(account_id, '|', reporting_month_yyyymm))
            THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB;


-- ============================================================================
-- 3. NUMERIC CHECKSUM VALIDATION
-- Aggregate checksums on numeric columns to detect data corruption
-- ============================================================================

-- CUST_ACCOUNTS: checksum on customer_id
SELECT 'CUST_ACCOUNTS' AS table_name,
       SUM(customer_id) AS sum_customer_id,
       MIN(customer_id) AS min_customer_id,
       MAX(customer_id) AS max_customer_id,
       COUNT(DISTINCT customer_id) AS distinct_customers
FROM CUST_ACCOUNTS;

-- DAILY_BALANCE: checksum on end_of_day_balance
SELECT 'DAILY_BALANCE' AS table_name,
       ROUND(SUM(end_of_day_balance), 2) AS sum_balance,
       ROUND(MIN(end_of_day_balance), 2) AS min_balance,
       ROUND(MAX(end_of_day_balance), 2) AS max_balance,
       ROUND(AVG(end_of_day_balance), 2) AS avg_balance
FROM DAILY_BALANCE;

-- MONTHLY_AMB: checksum on average_monthly_balance
SELECT 'MONTHLY_AMB' AS table_name,
       ROUND(SUM(average_monthly_balance), 2) AS sum_amb,
       ROUND(MIN(average_monthly_balance), 2) AS min_amb,
       ROUND(MAX(average_monthly_balance), 2) AS max_amb,
       ROUND(AVG(average_monthly_balance), 2) AS avg_amb
FROM MONTHLY_AMB;


-- ============================================================================
-- 4. NULL / MISSING VALUE VALIDATION
-- Verify NULL handling matches SAS missing value semantics
-- ============================================================================

-- CUST_ACCOUNTS: end_date should be NULL for active accounts
SELECT 'CUST_ACCOUNTS NULL CHECK' AS check_name,
       COUNT(*) AS total_rows,
       COUNT(end_date) AS non_null_end_dates,
       SUM(CASE WHEN is_active = 'ACTIVE' AND end_date IS NOT NULL THEN 1 ELSE 0 END)
           AS active_with_end_date,
       CASE WHEN SUM(CASE WHEN is_active = 'ACTIVE' AND end_date IS NOT NULL THEN 1 ELSE 0 END) = 0
            THEN 'PASS' ELSE 'FAIL' END AS status
FROM CUST_ACCOUNTS;


-- ============================================================================
-- 5. REFERENTIAL INTEGRITY VALIDATION
-- Ensure foreign key relationships are valid
-- ============================================================================

-- DAILY_BALANCE -> CUST_ACCOUNTS: all account_ids should exist
SELECT 'DAILY_BALANCE FK' AS check_name,
       COUNT(DISTINCT db.account_id) AS balance_accounts,
       COUNT(DISTINCT ca.account_id) AS matched_accounts,
       CASE WHEN COUNT(DISTINCT db.account_id) = COUNT(DISTINCT ca.account_id)
            THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE db
LEFT JOIN CUST_ACCOUNTS ca ON db.account_id = ca.account_id;

-- MONTHLY_AMB -> CUST_ACCOUNTS: all account_ids should exist
SELECT 'MONTHLY_AMB FK' AS check_name,
       COUNT(DISTINCT ma.account_id) AS amb_accounts,
       COUNT(DISTINCT ca.account_id) AS matched_accounts,
       CASE WHEN COUNT(DISTINCT ma.account_id) = COUNT(DISTINCT ca.account_id)
            THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB ma
LEFT JOIN CUST_ACCOUNTS ca ON ma.account_id = ca.account_id;


-- ============================================================================
-- 6. DATA RANGE VALIDATION
-- Verify value ranges match source data characteristics
-- ============================================================================

SELECT 'DATA RANGES' AS check_name,
       -- Customer ID range: 1001-2000
       MIN(customer_id) AS min_cust_id,
       MAX(customer_id) AS max_cust_id,
       -- Account types: exactly 3
       COUNT(DISTINCT account_type) AS distinct_acct_types,
       -- Active statuses: exactly 2
       COUNT(DISTINCT is_active) AS distinct_statuses
FROM CUST_ACCOUNTS;


-- ============================================================================
-- 7. CROSS-TABLE CONSISTENCY
-- Verify daily balances aggregate to match monthly AMB
-- ============================================================================

-- Compare calculated average vs stored AMB (should be within tolerance)
SELECT
    db.account_id,
    db.month,
    ROUND(AVG(db.end_of_day_balance), 2) AS calculated_avg,
    ma.average_monthly_balance AS stored_amb,
    ROUND(ABS(AVG(db.end_of_day_balance) - ma.average_monthly_balance), 2) AS diff,
    CASE WHEN ABS(AVG(db.end_of_day_balance) - ma.average_monthly_balance) < 1.0
         THEN 'PASS' ELSE 'CHECK' END AS status
FROM DAILY_BALANCE db
JOIN MONTHLY_AMB ma
    ON db.account_id = ma.account_id
    AND CAST(REPLACE(db.month, '-', '') AS NUMBER) = ma.reporting_month_yyyymm
GROUP BY db.account_id, db.month, ma.average_monthly_balance
HAVING ABS(AVG(db.end_of_day_balance) - ma.average_monthly_balance) >= 1.0
ORDER BY diff DESC
LIMIT 20;
