-- ==========================================================================
-- Post-load validation queries.
--
-- Compare row counts and checksums between the staged CSV source
-- (queried via an external-table or pre-computed constants) and the
-- loaded Snowflake tables.
--
-- Expected row counts (from SAS source files):
--   CUST_ACCOUNTS : 1 980
--   DAILY_BALANCE : 122 760
--   MONTHLY_AMB   : 1 980
-- ==========================================================================

-- =========================================================================
-- 1. ROW COUNT VALIDATION
-- =========================================================================

-- 1a. CUST_ACCOUNTS row count
SELECT
    'CUST_ACCOUNTS'         AS table_name,
    1980                    AS expected_rows,
    COUNT(*)                AS actual_rows,
    CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS status
FROM CUST_ACCOUNTS;

-- 1b. DAILY_BALANCE row count
SELECT
    'DAILY_BALANCE'         AS table_name,
    122760                  AS expected_rows,
    COUNT(*)                AS actual_rows,
    CASE WHEN COUNT(*) = 122760 THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE;

-- 1c. MONTHLY_AMB row count
SELECT
    'MONTHLY_AMB'           AS table_name,
    1980                    AS expected_rows,
    COUNT(*)                AS actual_rows,
    CASE WHEN COUNT(*) = 1980 THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB;


-- =========================================================================
-- 2. DISTINCT KEY VALIDATION
-- =========================================================================

-- 2a. CUST_ACCOUNTS — every ACCOUNT_ID should be unique
SELECT
    'CUST_ACCOUNTS unique ACCOUNT_ID' AS check_name,
    COUNT(DISTINCT ACCOUNT_ID)        AS distinct_keys,
    COUNT(*)                          AS total_rows,
    CASE WHEN COUNT(DISTINCT ACCOUNT_ID) = COUNT(*) THEN 'PASS' ELSE 'FAIL' END AS status
FROM CUST_ACCOUNTS;

-- 2b. DAILY_BALANCE — (ACCOUNT_ID, DATE) should be unique
SELECT
    'DAILY_BALANCE unique (ACCOUNT_ID, DATE)' AS check_name,
    COUNT(*)                                  AS total_rows,
    COUNT(DISTINCT CONCAT(ACCOUNT_ID, '|', DATE)) AS distinct_keys,
    CASE WHEN COUNT(DISTINCT CONCAT(ACCOUNT_ID, '|', DATE)) = COUNT(*)
         THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE;

-- 2c. MONTHLY_AMB — (ACCOUNT_ID, REPORTING_MONTH_YYYYMM) should be unique
SELECT
    'MONTHLY_AMB unique (ACCOUNT_ID, MONTH)' AS check_name,
    COUNT(*)                                  AS total_rows,
    COUNT(DISTINCT CONCAT(ACCOUNT_ID, '|', REPORTING_MONTH_YYYYMM)) AS distinct_keys,
    CASE WHEN COUNT(DISTINCT CONCAT(ACCOUNT_ID, '|', REPORTING_MONTH_YYYYMM)) = COUNT(*)
         THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB;


-- =========================================================================
-- 3. NUMERIC CHECKSUM VALIDATION
-- =========================================================================
-- Sum-of-amounts provides a quick integrity check. Compare the output
-- against the sums computed directly from the CSV source in Python/SAS.

-- 3a. DAILY_BALANCE — checksum on END_OF_DAY_BALANCE
SELECT
    'DAILY_BALANCE SUM(END_OF_DAY_BALANCE)' AS check_name,
    ROUND(SUM(END_OF_DAY_BALANCE), 2)       AS snowflake_sum
FROM DAILY_BALANCE;

-- 3b. MONTHLY_AMB — checksum on AVERAGE_MONTHLY_BALANCE
SELECT
    'MONTHLY_AMB SUM(AVERAGE_MONTHLY_BALANCE)' AS check_name,
    ROUND(SUM(AVERAGE_MONTHLY_BALANCE), 2)     AS snowflake_sum
FROM MONTHLY_AMB;


-- =========================================================================
-- 4. REFERENTIAL INTEGRITY
-- =========================================================================

-- 4a. Every DAILY_BALANCE.ACCOUNT_ID exists in CUST_ACCOUNTS
SELECT
    'DAILY_BALANCE FK check' AS check_name,
    COUNT(*) AS orphan_rows,
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM DAILY_BALANCE db
LEFT JOIN CUST_ACCOUNTS ca ON db.ACCOUNT_ID = ca.ACCOUNT_ID
WHERE ca.ACCOUNT_ID IS NULL;

-- 4b. Every MONTHLY_AMB.ACCOUNT_ID exists in CUST_ACCOUNTS
SELECT
    'MONTHLY_AMB FK check' AS check_name,
    COUNT(*) AS orphan_rows,
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'FAIL' END AS status
FROM MONTHLY_AMB ma
LEFT JOIN CUST_ACCOUNTS ca ON ma.ACCOUNT_ID = ca.ACCOUNT_ID
WHERE ca.ACCOUNT_ID IS NULL;


-- =========================================================================
-- 5. NULL / DATA-QUALITY CHECKS
-- =========================================================================

-- 5a. CUST_ACCOUNTS — active accounts should NOT have an END_DATE
SELECT
    'Active accounts with END_DATE' AS check_name,
    COUNT(*) AS violation_count,
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END AS status
FROM CUST_ACCOUNTS
WHERE IS_ACTIVE = 'ACTIVE' AND END_DATE IS NOT NULL;

-- 5b. CUST_ACCOUNTS — inactive accounts SHOULD have an END_DATE
SELECT
    'Inactive accounts without END_DATE' AS check_name,
    COUNT(*) AS violation_count,
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END AS status
FROM CUST_ACCOUNTS
WHERE IS_ACTIVE = 'INACTIVE' AND END_DATE IS NULL;

-- 5c. DAILY_BALANCE — no negative balances (business rule check)
SELECT
    'Negative daily balances' AS check_name,
    COUNT(*) AS violation_count,
    CASE WHEN COUNT(*) = 0 THEN 'PASS' ELSE 'WARN' END AS status
FROM DAILY_BALANCE
WHERE END_OF_DAY_BALANCE < 0;


-- =========================================================================
-- 6. ROW-LEVEL HASH (optional full-fidelity check)
-- =========================================================================
-- Generates an MD5 hash of each row's concatenated column values so that
-- individual rows can be compared between SAS and Snowflake.

-- 6a. CUST_ACCOUNTS row hash sample (first 10)
SELECT
    ACCOUNT_ID,
    MD5(CONCAT_WS('|',
        CUSTOMER_ID::VARCHAR,
        ACCOUNT_ID,
        ACCOUNT_TYPE,
        IS_ACTIVE,
        START_DATE::VARCHAR,
        COALESCE(END_DATE::VARCHAR, '')
    )) AS row_hash
FROM CUST_ACCOUNTS
ORDER BY CUSTOMER_ID, ACCOUNT_ID
LIMIT 10;
