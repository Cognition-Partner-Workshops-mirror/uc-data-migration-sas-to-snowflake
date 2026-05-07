-- ===========================================================================
-- Validation Queries: SAS-to-Snowflake Migration Data Integrity
-- Compare row counts, checksums, and data quality after loading
-- ===========================================================================

-- ---------------------------------------------------------------------------
-- 1. Row Count Validation
-- ---------------------------------------------------------------------------

-- Expected row counts (from source CSV files):
--   CUST_ACCOUNTS: 1,980 rows
--   DAILY_BALANCE: 122,760 rows
--   MONTHLY_AMB:   1,980 rows

SELECT 'CUST_ACCOUNTS' AS TABLE_NAME,
       COUNT(*)        AS SNOWFLAKE_ROW_COUNT,
       1980            AS EXPECTED_ROW_COUNT,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS STATUS
FROM SAS_MIGRATION.BANKING.CUST_ACCOUNTS

UNION ALL

SELECT 'DAILY_BALANCE' AS TABLE_NAME,
       COUNT(*)        AS SNOWFLAKE_ROW_COUNT,
       122760          AS EXPECTED_ROW_COUNT,
       CASE WHEN COUNT(*) = 122760 THEN 'PASS' ELSE 'FAIL' END AS STATUS
FROM SAS_MIGRATION.BANKING.DAILY_BALANCE

UNION ALL

SELECT 'MONTHLY_AMB'   AS TABLE_NAME,
       COUNT(*)         AS SNOWFLAKE_ROW_COUNT,
       1980             AS EXPECTED_ROW_COUNT,
       CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS STATUS
FROM SAS_MIGRATION.BANKING.MONTHLY_AMB
;

-- ---------------------------------------------------------------------------
-- 2. Checksum Validation (Sum of Numeric Columns)
-- ---------------------------------------------------------------------------

-- DAILY_BALANCE: Sum of end_of_day_balance
SELECT 'DAILY_BALANCE'             AS TABLE_NAME,
       'END_OF_DAY_BALANCE'        AS COLUMN_NAME,
       ROUND(SUM(END_OF_DAY_BALANCE), 2) AS SNOWFLAKE_SUM
FROM SAS_MIGRATION.BANKING.DAILY_BALANCE;

-- MONTHLY_AMB: Sum of average_monthly_balance
SELECT 'MONTHLY_AMB'                      AS TABLE_NAME,
       'AVERAGE_MONTHLY_BALANCE'           AS COLUMN_NAME,
       ROUND(SUM(AVERAGE_MONTHLY_BALANCE), 2) AS SNOWFLAKE_SUM
FROM SAS_MIGRATION.BANKING.MONTHLY_AMB;

-- ---------------------------------------------------------------------------
-- 3. Distinct Count Validation
-- ---------------------------------------------------------------------------

SELECT 'CUST_ACCOUNTS' AS TABLE_NAME,
       COUNT(DISTINCT CUSTOMER_ID) AS DISTINCT_CUSTOMERS,
       COUNT(DISTINCT ACCOUNT_ID)  AS DISTINCT_ACCOUNTS,
       COUNT(DISTINCT ACCOUNT_TYPE) AS DISTINCT_ACCOUNT_TYPES
FROM SAS_MIGRATION.BANKING.CUST_ACCOUNTS;

SELECT 'DAILY_BALANCE' AS TABLE_NAME,
       COUNT(DISTINCT CUSTOMER_ID) AS DISTINCT_CUSTOMERS,
       COUNT(DISTINCT ACCOUNT_ID)  AS DISTINCT_ACCOUNTS,
       COUNT(DISTINCT DATE)        AS DISTINCT_DATES,
       MIN(DATE)                   AS MIN_DATE,
       MAX(DATE)                   AS MAX_DATE
FROM SAS_MIGRATION.BANKING.DAILY_BALANCE;

SELECT 'MONTHLY_AMB' AS TABLE_NAME,
       COUNT(DISTINCT CUSTOMER_ID)            AS DISTINCT_CUSTOMERS,
       COUNT(DISTINCT ACCOUNT_ID)             AS DISTINCT_ACCOUNTS,
       COUNT(DISTINCT REPORTING_MONTH_YYYYMM) AS DISTINCT_MONTHS
FROM SAS_MIGRATION.BANKING.MONTHLY_AMB;

-- ---------------------------------------------------------------------------
-- 4. NULL Value Checks
-- ---------------------------------------------------------------------------

SELECT 'CUST_ACCOUNTS' AS TABLE_NAME,
       SUM(CASE WHEN END_DATE IS NULL THEN 1 ELSE 0 END) AS NULL_END_DATES,
       SUM(CASE WHEN IS_ACTIVE = 'ACTIVE' THEN 1 ELSE 0 END) AS ACTIVE_COUNT,
       SUM(CASE WHEN IS_ACTIVE = 'INACTIVE' THEN 1 ELSE 0 END) AS INACTIVE_COUNT
FROM SAS_MIGRATION.BANKING.CUST_ACCOUNTS;

-- Verify: NULL end_date should correspond to ACTIVE accounts
SELECT 'ACTIVE_WITHOUT_END_DATE' AS CHECK_NAME,
       COUNT(*) AS COUNT,
       CASE WHEN COUNT(*) = 0 THEN 'N/A - CHECK DATA' ELSE 'REVIEW' END AS STATUS
FROM SAS_MIGRATION.BANKING.CUST_ACCOUNTS
WHERE IS_ACTIVE = 'ACTIVE' AND END_DATE IS NOT NULL;

-- ---------------------------------------------------------------------------
-- 5. Row Hash Validation (MD5-based integrity check)
-- ---------------------------------------------------------------------------

-- Generate an aggregate hash for each table to compare with SAS source hash
SELECT 'CUST_ACCOUNTS' AS TABLE_NAME,
       MD5(LISTAGG(
           MD5(CONCAT_WS('|',
               CUSTOMER_ID::VARCHAR,
               ACCOUNT_ID,
               ACCOUNT_TYPE,
               IS_ACTIVE,
               START_DATE::VARCHAR,
               COALESCE(END_DATE::VARCHAR, '')
           )), ''
       ) WITHIN GROUP (ORDER BY CUSTOMER_ID, ACCOUNT_ID)) AS TABLE_HASH
FROM SAS_MIGRATION.BANKING.CUST_ACCOUNTS;

SELECT 'MONTHLY_AMB' AS TABLE_NAME,
       MD5(LISTAGG(
           MD5(CONCAT_WS('|',
               CUSTOMER_ID::VARCHAR,
               ACCOUNT_ID,
               REPORTING_MONTH_YYYYMM::VARCHAR,
               AVERAGE_MONTHLY_BALANCE::VARCHAR,
               DATE_COMPUTED::VARCHAR
           )), ''
       ) WITHIN GROUP (ORDER BY CUSTOMER_ID, ACCOUNT_ID, REPORTING_MONTH_YYYYMM)) AS TABLE_HASH
FROM SAS_MIGRATION.BANKING.MONTHLY_AMB;

-- ---------------------------------------------------------------------------
-- 6. Referential Integrity Checks
-- ---------------------------------------------------------------------------

-- Orphan check: DAILY_BALANCE records without matching CUST_ACCOUNTS
SELECT 'DAILY_BALANCE_ORPHANS' AS CHECK_NAME,
       COUNT(*) AS ORPHAN_COUNT,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS STATUS
FROM SAS_MIGRATION.BANKING.DAILY_BALANCE db
LEFT JOIN SAS_MIGRATION.BANKING.CUST_ACCOUNTS ca
    ON db.CUSTOMER_ID = ca.CUSTOMER_ID
    AND db.ACCOUNT_ID = ca.ACCOUNT_ID
WHERE ca.CUSTOMER_ID IS NULL;

-- Orphan check: MONTHLY_AMB records without matching CUST_ACCOUNTS
SELECT 'MONTHLY_AMB_ORPHANS' AS CHECK_NAME,
       COUNT(*) AS ORPHAN_COUNT,
       CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS STATUS
FROM SAS_MIGRATION.BANKING.MONTHLY_AMB amb
LEFT JOIN SAS_MIGRATION.BANKING.CUST_ACCOUNTS ca
    ON amb.CUSTOMER_ID = ca.CUSTOMER_ID
    AND amb.ACCOUNT_ID = ca.ACCOUNT_ID
WHERE ca.CUSTOMER_ID IS NULL;

-- ---------------------------------------------------------------------------
-- 7. Cross-table Consistency
-- ---------------------------------------------------------------------------

-- AMB should be derivable from DAILY_BALANCE
-- Validate: recalculate AMB from daily balances and compare
SELECT
    amb.CUSTOMER_ID,
    amb.ACCOUNT_ID,
    amb.REPORTING_MONTH_YYYYMM,
    amb.AVERAGE_MONTHLY_BALANCE AS STORED_AMB,
    ROUND(AVG(db.END_OF_DAY_BALANCE), 2) AS CALCULATED_AMB,
    ROUND(ABS(amb.AVERAGE_MONTHLY_BALANCE - AVG(db.END_OF_DAY_BALANCE)), 2) AS DIFFERENCE
FROM SAS_MIGRATION.BANKING.MONTHLY_AMB amb
JOIN SAS_MIGRATION.BANKING.DAILY_BALANCE db
    ON amb.CUSTOMER_ID = db.CUSTOMER_ID
    AND amb.ACCOUNT_ID = db.ACCOUNT_ID
    AND db.MONTH = LEFT(amb.REPORTING_MONTH_YYYYMM::VARCHAR, 4) || '-' ||
                   RIGHT(amb.REPORTING_MONTH_YYYYMM::VARCHAR, 2)
GROUP BY amb.CUSTOMER_ID, amb.ACCOUNT_ID, amb.REPORTING_MONTH_YYYYMM,
         amb.AVERAGE_MONTHLY_BALANCE
HAVING ABS(amb.AVERAGE_MONTHLY_BALANCE - AVG(db.END_OF_DAY_BALANCE)) > 0.01
ORDER BY DIFFERENCE DESC
LIMIT 20;
