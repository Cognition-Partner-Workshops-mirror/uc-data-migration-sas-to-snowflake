-- =============================================================================
-- Post-load validation queries for SAS-to-Snowflake migration
--
-- Compares row counts and checksums between the staged CSV data and the
-- loaded Snowflake tables to ensure data integrity.
--
-- Expected source row counts (from CSV headers excluded):
--   CUST_ACCOUNTS:  1,980 rows
--   DAILY_BALANCE:  122,760 rows
--   MONTHLY_AMB:    1,980 rows
-- =============================================================================

USE SCHEMA SAS_MIGRATION;

-- ---------------------------------------------------------------------------
-- 1. Row count validation
-- ---------------------------------------------------------------------------

-- Row counts for all three tables in a single query
SELECT 'CUST_ACCOUNTS' AS table_name, COUNT(*) AS row_count, 1980 AS expected_count,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS status
FROM CUST_ACCOUNTS
UNION ALL
SELECT 'DAILY_BALANCE', COUNT(*), 122760,
       CASE WHEN COUNT(*) = 122760 THEN 'PASS' ELSE 'FAIL' END
FROM DAILY_BALANCE
UNION ALL
SELECT 'MONTHLY_AMB', COUNT(*), 1980,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END
FROM MONTHLY_AMB;


-- ---------------------------------------------------------------------------
-- 2. Primary key uniqueness validation
-- ---------------------------------------------------------------------------

-- Verify no duplicate primary keys exist
SELECT 'CUST_ACCOUNTS PK' AS check_name,
       COUNT(*) - COUNT(DISTINCT CONCAT(CUSTOMER_ID, '|', ACCOUNT_ID)) AS duplicate_count,
       CASE WHEN COUNT(*) = COUNT(DISTINCT CONCAT(CUSTOMER_ID, '|', ACCOUNT_ID))
            THEN 'PASS' ELSE 'FAIL' END AS status
FROM CUST_ACCOUNTS
UNION ALL
SELECT 'DAILY_BALANCE PK',
       COUNT(*) - COUNT(DISTINCT CONCAT(CUSTOMER_ID, '|', ACCOUNT_ID, '|', BALANCE_DATE)),
       CASE WHEN COUNT(*) = COUNT(DISTINCT CONCAT(CUSTOMER_ID, '|', ACCOUNT_ID, '|', BALANCE_DATE))
            THEN 'PASS' ELSE 'FAIL' END
FROM DAILY_BALANCE
UNION ALL
SELECT 'MONTHLY_AMB PK',
       COUNT(*) - COUNT(DISTINCT CONCAT(CUSTOMER_ID, '|', ACCOUNT_ID, '|', REPORTING_MONTH_YYYYMM)),
       CASE WHEN COUNT(*) = COUNT(DISTINCT CONCAT(CUSTOMER_ID, '|', ACCOUNT_ID, '|', REPORTING_MONTH_YYYYMM))
            THEN 'PASS' ELSE 'FAIL' END
FROM MONTHLY_AMB;


-- ---------------------------------------------------------------------------
-- 3. Numeric checksum validation
--    Uses SUM of numeric columns as a simple checksum.
--    Compare these values against pandas: df['col'].sum()
-- ---------------------------------------------------------------------------

-- CUST_ACCOUNTS: checksum on customer_id
SELECT 'CUST_ACCOUNTS' AS table_name,
       SUM(CUSTOMER_ID)        AS sum_customer_id,
       COUNT(END_DATE)          AS non_null_end_dates,
       COUNT(*) - COUNT(END_DATE) AS null_end_dates
FROM CUST_ACCOUNTS;

-- DAILY_BALANCE: checksum on balance amounts
SELECT 'DAILY_BALANCE' AS table_name,
       SUM(CUSTOMER_ID)            AS sum_customer_id,
       SUM(END_OF_DAY_BALANCE)     AS sum_eod_balance,
       MIN(BALANCE_DATE)           AS min_date,
       MAX(BALANCE_DATE)           AS max_date,
       COUNT(DISTINCT MONTH)       AS distinct_months
FROM DAILY_BALANCE;

-- MONTHLY_AMB: checksum on balance amounts
SELECT 'MONTHLY_AMB' AS table_name,
       SUM(CUSTOMER_ID)                AS sum_customer_id,
       SUM(AVERAGE_MONTHLY_BALANCE)    AS sum_avg_balance,
       SUM(REPORTING_MONTH_YYYYMM)     AS sum_reporting_months,
       MIN(DATE_COMPUTED)              AS min_computed,
       MAX(DATE_COMPUTED)              AS max_computed
FROM MONTHLY_AMB;


-- ---------------------------------------------------------------------------
-- 4. Referential integrity validation
--    Verify all child rows have a matching parent in CUST_ACCOUNTS
-- ---------------------------------------------------------------------------

-- DAILY_BALANCE orphan check
SELECT 'DAILY_BALANCE orphans' AS check_name,
       COUNT(*) AS orphan_count,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE db
LEFT JOIN CUST_ACCOUNTS ca
    ON db.CUSTOMER_ID = ca.CUSTOMER_ID
   AND db.ACCOUNT_ID  = ca.ACCOUNT_ID
WHERE ca.CUSTOMER_ID IS NULL;

-- MONTHLY_AMB orphan check
SELECT 'MONTHLY_AMB orphans' AS check_name,
       COUNT(*) AS orphan_count,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB ma
LEFT JOIN CUST_ACCOUNTS ca
    ON ma.CUSTOMER_ID = ca.CUSTOMER_ID
   AND ma.ACCOUNT_ID  = ca.ACCOUNT_ID
WHERE ca.CUSTOMER_ID IS NULL;


-- ---------------------------------------------------------------------------
-- 5. Data domain validation
--    Verify enumerated values match expected SAS formats/informats
-- ---------------------------------------------------------------------------

-- CUST_ACCOUNTS: check ACCOUNT_TYPE domain
SELECT 'ACCOUNT_TYPE domain' AS check_name,
       LISTAGG(DISTINCT ACCOUNT_TYPE, ', ') WITHIN GROUP (ORDER BY ACCOUNT_TYPE) AS distinct_values,
       CASE WHEN COUNT(DISTINCT ACCOUNT_TYPE) <= 3 THEN 'PASS' ELSE 'REVIEW' END AS status
FROM CUST_ACCOUNTS;

-- CUST_ACCOUNTS: check IS_ACTIVE domain
SELECT 'IS_ACTIVE domain' AS check_name,
       LISTAGG(DISTINCT IS_ACTIVE, ', ') WITHIN GROUP (ORDER BY IS_ACTIVE) AS distinct_values,
       CASE WHEN COUNT(DISTINCT IS_ACTIVE) <= 2 THEN 'PASS' ELSE 'REVIEW' END AS status
FROM CUST_ACCOUNTS;


-- ---------------------------------------------------------------------------
-- 6. NULL distribution validation
--    Matches SAS PROC FREQ / PROC MEANS missing-value analysis
-- ---------------------------------------------------------------------------

SELECT 'CUST_ACCOUNTS NULL check' AS check_name,
       SUM(CASE WHEN CUSTOMER_ID IS NULL THEN 1 ELSE 0 END) AS null_customer_id,
       SUM(CASE WHEN ACCOUNT_ID IS NULL THEN 1 ELSE 0 END)  AS null_account_id,
       SUM(CASE WHEN ACCOUNT_TYPE IS NULL THEN 1 ELSE 0 END) AS null_account_type,
       SUM(CASE WHEN START_DATE IS NULL THEN 1 ELSE 0 END)  AS null_start_date,
       SUM(CASE WHEN END_DATE IS NULL THEN 1 ELSE 0 END)    AS null_end_date
FROM CUST_ACCOUNTS;
