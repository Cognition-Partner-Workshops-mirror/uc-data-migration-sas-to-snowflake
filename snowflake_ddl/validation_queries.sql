-- =============================================================================
-- Validation Queries for SAS-to-Snowflake Migration
-- Compare Snowflake table contents against SAS source data to verify:
--   1. Row count parity
--   2. Numeric checksum integrity
--   3. Data distribution consistency
--   4. Referential integrity between tables
-- =============================================================================

-- ---------------------------------------------------------------------------
-- 1. ROW COUNT VALIDATION
-- Compare actual row counts against expected counts from SAS source CSVs.
-- SAS equivalent: PROC SQL SELECT COUNT(*) / PROC CONTENTS nobs=
-- ---------------------------------------------------------------------------

-- Expected: 1,980 rows (from CUST_ACCOUNTS.csv minus header)
SELECT 'CUST_ACCOUNTS' AS table_name,
       COUNT(*)         AS snowflake_row_count,
       1980             AS expected_sas_row_count,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS validation_status
FROM CUST_ACCOUNTS;

-- Expected: 122,760 rows (from DAILY_BALANCE.csv minus header)
SELECT 'DAILY_BALANCE' AS table_name,
       COUNT(*)         AS snowflake_row_count,
       122760           AS expected_sas_row_count,
       CASE WHEN COUNT(*) = 122760 THEN 'PASS' ELSE 'FAIL' END AS validation_status
FROM DAILY_BALANCE;

-- Expected: 1,980 rows (from MONTHLY_AMB.csv minus header)
SELECT 'MONTHLY_AMB'   AS table_name,
       COUNT(*)         AS snowflake_row_count,
       1980             AS expected_sas_row_count,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS validation_status
FROM MONTHLY_AMB;


-- ---------------------------------------------------------------------------
-- 2. NUMERIC CHECKSUM VALIDATION
-- Compare SUM/MIN/MAX/AVG of numeric columns between SAS and Snowflake.
-- SAS equivalent: PROC MEANS / PROC SUMMARY with SUM/MIN/MAX/MEAN statistics
-- ---------------------------------------------------------------------------

-- DAILY_BALANCE checksum (largest table — most critical to validate)
SELECT 'DAILY_BALANCE'                          AS table_name,
       SUM(END_OF_DAY_BALANCE)                  AS sum_balance,
       MIN(END_OF_DAY_BALANCE)                  AS min_balance,
       MAX(END_OF_DAY_BALANCE)                  AS max_balance,
       ROUND(AVG(END_OF_DAY_BALANCE), 2)        AS avg_balance,
       COUNT(DISTINCT CUSTOMER_ID)              AS distinct_customers,
       COUNT(DISTINCT ACCOUNT_ID)               AS distinct_accounts,
       MIN(DATE)                                AS min_date,
       MAX(DATE)                                AS max_date
FROM DAILY_BALANCE;

-- MONTHLY_AMB checksum
SELECT 'MONTHLY_AMB'                                   AS table_name,
       SUM(AVERAGE_MONTHLY_BALANCE)                     AS sum_amb,
       MIN(AVERAGE_MONTHLY_BALANCE)                     AS min_amb,
       MAX(AVERAGE_MONTHLY_BALANCE)                     AS max_amb,
       ROUND(AVG(AVERAGE_MONTHLY_BALANCE), 2)           AS avg_amb,
       COUNT(DISTINCT REPORTING_MONTH_YYYYMM)           AS distinct_months
FROM MONTHLY_AMB;

-- CUST_ACCOUNTS checksum
SELECT 'CUST_ACCOUNTS'                          AS table_name,
       COUNT(DISTINCT CUSTOMER_ID)              AS distinct_customers,
       COUNT(DISTINCT ACCOUNT_ID)               AS distinct_accounts,
       COUNT(DISTINCT ACCOUNT_TYPE)             AS distinct_account_types,
       SUM(CASE WHEN IS_ACTIVE = 'ACTIVE' THEN 1 ELSE 0 END) AS active_count,
       SUM(CASE WHEN IS_ACTIVE = 'INACTIVE' THEN 1 ELSE 0 END) AS inactive_count,
       SUM(CASE WHEN END_DATE IS NULL THEN 1 ELSE 0 END) AS open_accounts,
       MIN(START_DATE)                          AS earliest_start,
       MAX(START_DATE)                          AS latest_start
FROM CUST_ACCOUNTS;


-- ---------------------------------------------------------------------------
-- 3. DATA DISTRIBUTION VALIDATION
-- Verify that categorical distributions match SAS source.
-- SAS equivalent: PROC FREQ for frequency tables
-- ---------------------------------------------------------------------------

-- Account type distribution
SELECT ACCOUNT_TYPE,
       COUNT(*)                                 AS count,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 2) AS pct
FROM CUST_ACCOUNTS
GROUP BY ACCOUNT_TYPE
ORDER BY ACCOUNT_TYPE;

-- Active/Inactive distribution
SELECT IS_ACTIVE,
       COUNT(*)                                 AS count,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER(), 2) AS pct
FROM CUST_ACCOUNTS
GROUP BY IS_ACTIVE
ORDER BY IS_ACTIVE;

-- Daily balance records per month
SELECT MONTH,
       COUNT(*)                                 AS record_count,
       ROUND(AVG(END_OF_DAY_BALANCE), 2)        AS avg_daily_balance
FROM DAILY_BALANCE
GROUP BY MONTH
ORDER BY MONTH;


-- ---------------------------------------------------------------------------
-- 4. REFERENTIAL INTEGRITY VALIDATION
-- Ensure foreign key relationships are consistent across tables.
-- SAS equivalent: PROC SQL with NOT IN subquery
-- ---------------------------------------------------------------------------

-- All DAILY_BALANCE account IDs exist in CUST_ACCOUNTS
SELECT 'DAILY_BALANCE orphan accounts' AS check_name,
       COUNT(DISTINCT db.ACCOUNT_ID) AS orphan_count,
       CASE WHEN COUNT(DISTINCT db.ACCOUNT_ID) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE db
LEFT JOIN CUST_ACCOUNTS ca
    ON db.CUSTOMER_ID = ca.CUSTOMER_ID
   AND db.ACCOUNT_ID = ca.ACCOUNT_ID
WHERE ca.ACCOUNT_ID IS NULL;

-- All MONTHLY_AMB account IDs exist in CUST_ACCOUNTS
SELECT 'MONTHLY_AMB orphan accounts' AS check_name,
       COUNT(DISTINCT ma.ACCOUNT_ID) AS orphan_count,
       CASE WHEN COUNT(DISTINCT ma.ACCOUNT_ID) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB ma
LEFT JOIN CUST_ACCOUNTS ca
    ON ma.CUSTOMER_ID = ca.CUSTOMER_ID
   AND ma.ACCOUNT_ID = ca.ACCOUNT_ID
WHERE ca.ACCOUNT_ID IS NULL;

-- Cross-check: MONTHLY_AMB balance should approximate DAILY_BALANCE average
-- (validates the AMB computation logic from SAS)
SELECT ma.CUSTOMER_ID,
       ma.ACCOUNT_ID,
       ma.REPORTING_MONTH_YYYYMM,
       ma.AVERAGE_MONTHLY_BALANCE                           AS sas_amb,
       ROUND(AVG(db.END_OF_DAY_BALANCE), 2)                 AS computed_amb,
       ROUND(ABS(ma.AVERAGE_MONTHLY_BALANCE
                 - AVG(db.END_OF_DAY_BALANCE)), 2)           AS amb_difference,
       CASE
           WHEN ABS(ma.AVERAGE_MONTHLY_BALANCE - AVG(db.END_OF_DAY_BALANCE)) < 1.00
           THEN 'PASS'
           ELSE 'REVIEW'
       END                                                   AS validation_status
FROM MONTHLY_AMB ma
JOIN DAILY_BALANCE db
    ON  ma.CUSTOMER_ID = db.CUSTOMER_ID
    AND ma.ACCOUNT_ID  = db.ACCOUNT_ID
    AND TO_CHAR(db.DATE, 'YYYYMM') = TO_CHAR(ma.REPORTING_MONTH_YYYYMM)
GROUP BY ma.CUSTOMER_ID, ma.ACCOUNT_ID, ma.REPORTING_MONTH_YYYYMM,
         ma.AVERAGE_MONTHLY_BALANCE
HAVING ABS(ma.AVERAGE_MONTHLY_BALANCE - AVG(db.END_OF_DAY_BALANCE)) >= 0.01
ORDER BY amb_difference DESC
LIMIT 20;


-- ---------------------------------------------------------------------------
-- 5. NULL HANDLING VALIDATION
-- SAS missing values (. for numeric, blank for character) → Snowflake NULL
-- Verify NULL counts match expected SAS missing patterns
-- ---------------------------------------------------------------------------

-- CUST_ACCOUNTS: END_DATE should be NULL for active accounts
SELECT 'END_DATE nulls vs active status' AS check_name,
       SUM(CASE WHEN IS_ACTIVE = 'ACTIVE'   AND END_DATE IS NOT NULL THEN 1 ELSE 0 END) AS active_with_end_date,
       SUM(CASE WHEN IS_ACTIVE = 'INACTIVE' AND END_DATE IS NULL     THEN 1 ELSE 0 END) AS inactive_without_end_date,
       CASE
           WHEN SUM(CASE WHEN IS_ACTIVE = 'ACTIVE'   AND END_DATE IS NOT NULL THEN 1 ELSE 0 END) = 0
            AND SUM(CASE WHEN IS_ACTIVE = 'INACTIVE' AND END_DATE IS NULL     THEN 1 ELSE 0 END) = 0
           THEN 'PASS'
           ELSE 'REVIEW'
       END AS validation_status
FROM CUST_ACCOUNTS;
