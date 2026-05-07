-- ============================================================
-- Post-Load Validation Queries
-- Compare row counts and checksums between source (SAS/CSV)
-- and target (Snowflake) to verify data integrity.
-- ============================================================

-- ============================================================
-- 1. ROW COUNT VALIDATION
-- Expected counts derived from source CSV files:
--   CUST_ACCOUNTS:  1,980 rows
--   DAILY_BALANCE:  122,760 rows
--   MONTHLY_AMB:    1,980 rows
-- ============================================================

-- Row count comparison report
SELECT
    'CUST_ACCOUNTS' AS table_name,
    1980 AS expected_rows,
    COUNT(*) AS actual_rows,
    CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS status
FROM SAS_MIGRATION.CUST_ACCOUNTS

UNION ALL

SELECT
    'DAILY_BALANCE' AS table_name,
    122760 AS expected_rows,
    COUNT(*) AS actual_rows,
    CASE WHEN COUNT(*) = 122760 THEN 'PASS' ELSE 'FAIL' END AS status
FROM SAS_MIGRATION.DAILY_BALANCE

UNION ALL

SELECT
    'MONTHLY_AMB' AS table_name,
    1980 AS expected_rows,
    COUNT(*) AS actual_rows,
    CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS status
FROM SAS_MIGRATION.MONTHLY_AMB;


-- ============================================================
-- 2. CHECKSUM VALIDATION
-- Uses MD5-based hash of all columns to detect value differences.
-- Compare aggregate hash between SAS source and Snowflake target.
-- ============================================================

-- CUST_ACCOUNTS: Row-level hash and aggregate checksum
SELECT
    'CUST_ACCOUNTS' AS table_name,
    COUNT(*) AS row_count,
    MD5(LISTAGG(row_hash, ',') WITHIN GROUP (ORDER BY CUSTOMER_ID, ACCOUNT_ID)) AS table_checksum
FROM (
    SELECT
        MD5(
            COALESCE(CAST(CUSTOMER_ID AS VARCHAR), '') || '|' ||
            COALESCE(ACCOUNT_ID, '') || '|' ||
            COALESCE(ACCOUNT_TYPE, '') || '|' ||
            COALESCE(IS_ACTIVE, '') || '|' ||
            COALESCE(CAST(START_DATE AS VARCHAR), '') || '|' ||
            COALESCE(CAST(END_DATE AS VARCHAR), '')
        ) AS row_hash,
        CUSTOMER_ID,
        ACCOUNT_ID
    FROM SAS_MIGRATION.CUST_ACCOUNTS
);

-- DAILY_BALANCE: Aggregate checksum
SELECT
    'DAILY_BALANCE' AS table_name,
    COUNT(*) AS row_count,
    MD5(LISTAGG(row_hash, ',') WITHIN GROUP (ORDER BY CUSTOMER_ID, ACCOUNT_ID, DATE)) AS table_checksum
FROM (
    SELECT
        MD5(
            COALESCE(CAST(CUSTOMER_ID AS VARCHAR), '') || '|' ||
            COALESCE(ACCOUNT_ID, '') || '|' ||
            COALESCE(CAST(DATE AS VARCHAR), '') || '|' ||
            COALESCE(CAST(END_OF_DAY_BALANCE AS VARCHAR), '') || '|' ||
            COALESCE(MONTH, '')
        ) AS row_hash,
        CUSTOMER_ID,
        ACCOUNT_ID,
        DATE
    FROM SAS_MIGRATION.DAILY_BALANCE
);

-- MONTHLY_AMB: Aggregate checksum
SELECT
    'MONTHLY_AMB' AS table_name,
    COUNT(*) AS row_count,
    MD5(LISTAGG(row_hash, ',') WITHIN GROUP (ORDER BY CUSTOMER_ID, ACCOUNT_ID, REPORTING_MONTH_YYYYMM)) AS table_checksum
FROM (
    SELECT
        MD5(
            COALESCE(CAST(CUSTOMER_ID AS VARCHAR), '') || '|' ||
            COALESCE(ACCOUNT_ID, '') || '|' ||
            COALESCE(CAST(REPORTING_MONTH_YYYYMM AS VARCHAR), '') || '|' ||
            COALESCE(CAST(AVERAGE_MONTHLY_BALANCE AS VARCHAR), '') || '|' ||
            COALESCE(CAST(DATE_COMPUTED AS VARCHAR), '')
        ) AS row_hash,
        CUSTOMER_ID,
        ACCOUNT_ID,
        REPORTING_MONTH_YYYYMM
    FROM SAS_MIGRATION.MONTHLY_AMB
);


-- ============================================================
-- 3. NUMERIC PRECISION VALIDATION
-- SAS uses 8-byte floating point; Snowflake NUMBER(15,2) is exact.
-- Verify no precision loss by checking sum aggregates.
-- ============================================================

-- Sum validation for DAILY_BALANCE
SELECT
    'DAILY_BALANCE' AS table_name,
    'END_OF_DAY_BALANCE' AS column_name,
    SUM(END_OF_DAY_BALANCE) AS total_sum,
    AVG(END_OF_DAY_BALANCE) AS avg_value,
    MIN(END_OF_DAY_BALANCE) AS min_value,
    MAX(END_OF_DAY_BALANCE) AS max_value
FROM SAS_MIGRATION.DAILY_BALANCE;

-- Sum validation for MONTHLY_AMB
SELECT
    'MONTHLY_AMB' AS table_name,
    'AVERAGE_MONTHLY_BALANCE' AS column_name,
    SUM(AVERAGE_MONTHLY_BALANCE) AS total_sum,
    AVG(AVERAGE_MONTHLY_BALANCE) AS avg_value,
    MIN(AVERAGE_MONTHLY_BALANCE) AS min_value,
    MAX(AVERAGE_MONTHLY_BALANCE) AS max_value
FROM SAS_MIGRATION.MONTHLY_AMB;


-- ============================================================
-- 4. NULL VALUE VALIDATION
-- Verify SAS missing values were correctly mapped to NULLs.
-- END_DATE is the only nullable column in our schema.
-- ============================================================

SELECT
    'CUST_ACCOUNTS' AS table_name,
    COUNT(*) AS total_rows,
    COUNT(END_DATE) AS non_null_end_date,
    SUM(CASE WHEN END_DATE IS NULL THEN 1 ELSE 0 END) AS null_end_date,
    SUM(CASE WHEN IS_ACTIVE = 'INACTIVE' AND END_DATE IS NULL THEN 1 ELSE 0 END) AS inactive_missing_end_date
FROM SAS_MIGRATION.CUST_ACCOUNTS;


-- ============================================================
-- 5. REFERENTIAL INTEGRITY VALIDATION
-- Verify FK relationships are intact after loading.
-- ============================================================

-- Orphan check: DAILY_BALANCE rows without parent in CUST_ACCOUNTS
SELECT
    'DAILY_BALANCE orphans' AS check_name,
    COUNT(*) AS orphan_count
FROM SAS_MIGRATION.DAILY_BALANCE d
LEFT JOIN SAS_MIGRATION.CUST_ACCOUNTS c
    ON d.CUSTOMER_ID = c.CUSTOMER_ID AND d.ACCOUNT_ID = c.ACCOUNT_ID
WHERE c.CUSTOMER_ID IS NULL;

-- Orphan check: MONTHLY_AMB rows without parent in CUST_ACCOUNTS
SELECT
    'MONTHLY_AMB orphans' AS check_name,
    COUNT(*) AS orphan_count
FROM SAS_MIGRATION.MONTHLY_AMB m
LEFT JOIN SAS_MIGRATION.CUST_ACCOUNTS c
    ON m.CUSTOMER_ID = c.CUSTOMER_ID AND m.ACCOUNT_ID = c.ACCOUNT_ID
WHERE c.CUSTOMER_ID IS NULL;


-- ============================================================
-- 6. DISTINCT VALUE VALIDATION
-- Verify cardinality of key dimensions matches source.
-- ============================================================

SELECT
    'CUST_ACCOUNTS' AS table_name,
    COUNT(DISTINCT CUSTOMER_ID) AS distinct_customers,
    COUNT(DISTINCT ACCOUNT_ID) AS distinct_accounts,
    COUNT(DISTINCT ACCOUNT_TYPE) AS distinct_account_types
FROM SAS_MIGRATION.CUST_ACCOUNTS;

SELECT
    'DAILY_BALANCE' AS table_name,
    COUNT(DISTINCT CUSTOMER_ID) AS distinct_customers,
    COUNT(DISTINCT ACCOUNT_ID) AS distinct_accounts,
    COUNT(DISTINCT DATE) AS distinct_dates,
    MIN(DATE) AS min_date,
    MAX(DATE) AS max_date
FROM SAS_MIGRATION.DAILY_BALANCE;

SELECT
    'MONTHLY_AMB' AS table_name,
    COUNT(DISTINCT CUSTOMER_ID) AS distinct_customers,
    COUNT(DISTINCT ACCOUNT_ID) AS distinct_accounts,
    COUNT(DISTINCT REPORTING_MONTH_YYYYMM) AS distinct_months
FROM SAS_MIGRATION.MONTHLY_AMB;
