-- ============================================================================
-- Snowflake COPY INTO Statements for Bulk Loading CSV Data
-- Source: sample_data/ CSV files
-- ============================================================================
-- Prerequisites:
--   1. Tables must be created (run create_tables.sql first)
--   2. CSV files must be staged (internal or external stage)
--   3. File format must be created
-- ============================================================================

USE SCHEMA SAS_MIGRATION;

-- ============================================================================
-- Step 1: Create a named file format for CSV ingestion
-- Matches the SAS-exported CSV structure (header row, comma-delimited,
-- double-quote enclosed, empty fields for SAS missing values)
-- ============================================================================
CREATE OR REPLACE FILE FORMAT sas_csv_format
    TYPE = 'CSV'
    FIELD_DELIMITER = ','
    SKIP_HEADER = 1                    -- Skip the header row
    FIELD_OPTIONALLY_ENCLOSED_BY = '"' -- Handle quoted fields
    NULL_IF = ('', 'NA', '.')          -- SAS missing: '.' for numeric, '' for char
    EMPTY_FIELD_AS_NULL = TRUE         -- Treat empty fields as NULL
    DATE_FORMAT = 'YYYY-MM-DD'         -- SAS date export format
    TRIM_SPACE = TRUE                  -- Strip leading/trailing whitespace
    ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE
    COMMENT = 'File format for SAS-exported CSV files with standard delimiters';


-- ============================================================================
-- Step 2: Create an internal stage for CSV uploads
-- ============================================================================
CREATE OR REPLACE STAGE sas_migration_stage
    FILE_FORMAT = sas_csv_format
    COMMENT = 'Staging area for SAS migration CSV files';

-- Upload files to stage (run from SnowSQL CLI):
-- PUT file://sample_data/CUST_ACCOUNTS.csv @sas_migration_stage/cust_accounts/;
-- PUT file://sample_data/DAILY_BALANCE.csv @sas_migration_stage/daily_balance/;
-- PUT file://sample_data/MONTHLY_AMB.csv @sas_migration_stage/monthly_amb/;


-- ============================================================================
-- Step 3: COPY INTO - Load CUST_ACCOUNTS (1,980 rows)
-- Load order: CUST_ACCOUNTS first (parent table for foreign keys)
-- ============================================================================
COPY INTO CUST_ACCOUNTS (
    customer_id,
    account_id,
    account_type,
    is_active,
    start_date,
    end_date
)
FROM @sas_migration_stage/cust_accounts/
FILE_FORMAT = (FORMAT_NAME = 'sas_csv_format')
ON_ERROR = 'ABORT_STATEMENT'     -- Fail fast on data quality issues
PURGE = FALSE                    -- Keep staged files for re-processing
FORCE = FALSE;                   -- Skip already-loaded files


-- ============================================================================
-- Step 4: COPY INTO - Load DAILY_BALANCE (122,760 rows)
-- Depends on CUST_ACCOUNTS being loaded first (FK constraint)
-- ============================================================================
COPY INTO DAILY_BALANCE (
    customer_id,
    account_id,
    date,
    end_of_day_balance,
    month
)
FROM @sas_migration_stage/daily_balance/
FILE_FORMAT = (FORMAT_NAME = 'sas_csv_format')
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE
FORCE = FALSE;


-- ============================================================================
-- Step 5: COPY INTO - Load MONTHLY_AMB (1,980 rows)
-- Depends on CUST_ACCOUNTS being loaded first (FK constraint)
-- ============================================================================
COPY INTO MONTHLY_AMB (
    customer_id,
    account_id,
    reporting_month_yyyymm,
    average_monthly_balance,
    date_computed
)
FROM @sas_migration_stage/monthly_amb/
FILE_FORMAT = (FORMAT_NAME = 'sas_csv_format')
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE
FORCE = FALSE;
