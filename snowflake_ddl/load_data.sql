-- =============================================================================
-- Snowflake COPY INTO statements for bulk loading SAS migration sample data
--
-- Prerequisites:
--   1. Tables created via create_tables.sql
--   2. CSV files staged to a Snowflake stage (internal or external)
--      Example: CREATE STAGE sas_migration_stage;
--               PUT file://path/to/CUST_ACCOUNTS.csv @sas_migration_stage;
--
-- Loading order matters due to foreign key constraints:
--   1. CUST_ACCOUNTS  (parent)
--   2. DAILY_BALANCE  (child — references CUST_ACCOUNTS)
--   3. MONTHLY_AMB    (child — references CUST_ACCOUNTS)
-- =============================================================================

USE SCHEMA SAS_MIGRATION;

-- ---------------------------------------------------------------------------
-- Step 1: Define a file format matching the CSV export from SAS/pandas
-- ---------------------------------------------------------------------------
CREATE OR REPLACE FILE FORMAT SAS_CSV_FORMAT
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1                     -- CSVs have a header row
    NULL_IF = ('', 'NA', '.')           -- SAS missing (.) → NULL; empty string → NULL
    DATE_FORMAT = 'YYYY-MM-DD'          -- ISO date format used in the CSVs
    TRIM_SPACE = TRUE                   -- Strip leading/trailing whitespace
    ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE
    COMMENT = 'File format for SAS-migrated CSV files with ISO dates and SAS missing value handling';


-- ---------------------------------------------------------------------------
-- Step 2: Load CUST_ACCOUNTS (parent table — must load first)
-- ---------------------------------------------------------------------------
COPY INTO CUST_ACCOUNTS (
    CUSTOMER_ID,
    ACCOUNT_ID,
    ACCOUNT_TYPE,
    IS_ACTIVE,
    START_DATE,
    END_DATE
)
FROM (
    SELECT
        $1::NUMBER(10,0),       -- customer_id
        $2::VARCHAR(36),        -- account_id
        $3::VARCHAR(20),        -- account_type
        $4::VARCHAR(10),        -- is_active
        $5::DATE,               -- start_date
        $6::DATE                -- end_date (NULL for active accounts)
    FROM @sas_migration_stage/CUST_ACCOUNTS.csv
)
FILE_FORMAT = (FORMAT_NAME = 'SAS_CSV_FORMAT')
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;                  -- Keep staged file for audit/re-load


-- ---------------------------------------------------------------------------
-- Step 3: Load DAILY_BALANCE (child — references CUST_ACCOUNTS)
-- ---------------------------------------------------------------------------
COPY INTO DAILY_BALANCE (
    CUSTOMER_ID,
    ACCOUNT_ID,
    BALANCE_DATE,
    END_OF_DAY_BALANCE,
    MONTH
)
FROM (
    SELECT
        $1::NUMBER(10,0),       -- customer_id
        $2::VARCHAR(36),        -- account_id
        $3::DATE,               -- date → BALANCE_DATE
        $4::DECIMAL(15,2),      -- end_of_day_balance
        $5::VARCHAR(7)          -- month (YYYY-MM)
    FROM @sas_migration_stage/DAILY_BALANCE.csv
)
FILE_FORMAT = (FORMAT_NAME = 'SAS_CSV_FORMAT')
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;


-- ---------------------------------------------------------------------------
-- Step 4: Load MONTHLY_AMB (child — references CUST_ACCOUNTS)
-- ---------------------------------------------------------------------------
COPY INTO MONTHLY_AMB (
    CUSTOMER_ID,
    ACCOUNT_ID,
    REPORTING_MONTH_YYYYMM,
    AVERAGE_MONTHLY_BALANCE,
    DATE_COMPUTED
)
FROM (
    SELECT
        $1::NUMBER(10,0),       -- customer_id
        $2::VARCHAR(36),        -- account_id
        $3::NUMBER(6,0),        -- reporting_month_yyyymm
        $4::DECIMAL(15,2),      -- average_monthly_balance
        $5::DATE                -- date_computed
    FROM @sas_migration_stage/MONTHLY_AMB.csv
)
FILE_FORMAT = (FORMAT_NAME = 'SAS_CSV_FORMAT')
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;
