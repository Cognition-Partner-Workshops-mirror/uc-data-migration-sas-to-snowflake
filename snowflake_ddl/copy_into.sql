-- =============================================================================
-- Snowflake COPY INTO Statements for Bulk Loading
-- Source: sample_data/ CSV files staged to a Snowflake stage
-- =============================================================================
-- Prerequisites:
--   1. Tables created via create_tables.sql
--   2. CSV files uploaded to a named stage (e.g., @sas_migration_stage)
--      or an external S3/Azure/GCS stage
--   3. File format created for CSV parsing
-- =============================================================================

-- ---------------------------------------------------------------------------
-- Step 1: Create file format for CSV files
-- Matches the CSV format produced by SAS PROC EXPORT / %export_csv macro:
--   - Comma-delimited
--   - First row is header (SKIP_HEADER=1)
--   - Empty fields treated as NULL (maps SAS missing values)
--   - Double-quote field enclosure
-- ---------------------------------------------------------------------------
CREATE FILE FORMAT IF NOT EXISTS sas_csv_format
    TYPE = 'CSV'
    FIELD_DELIMITER = ','
    SKIP_HEADER = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    NULL_IF = ('', 'NA', '.')               -- SAS missing value representations
    EMPTY_FIELD_AS_NULL = TRUE
    TRIM_SPACE = TRUE
    ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE   -- Strict: reject rows with wrong column count
    COMMENT = 'CSV format matching SAS PROC EXPORT output conventions';

-- ---------------------------------------------------------------------------
-- Step 2: Create internal stage for file upload
-- Replace with external stage (S3/Azure/GCS) for production use
-- ---------------------------------------------------------------------------
CREATE STAGE IF NOT EXISTS sas_migration_stage
    FILE_FORMAT = sas_csv_format
    COMMENT = 'Stage for SAS-to-Snowflake migration CSV files';

-- ---------------------------------------------------------------------------
-- Step 3: Upload files to stage (run from SnowSQL CLI)
-- ---------------------------------------------------------------------------
-- PUT file://path/to/CUST_ACCOUNTS.csv @sas_migration_stage/;
-- PUT file://path/to/DAILY_BALANCE.csv  @sas_migration_stage/;
-- PUT file://path/to/MONTHLY_AMB.csv    @sas_migration_stage/;

-- ---------------------------------------------------------------------------
-- Step 4: COPY INTO — Bulk load each table
-- ---------------------------------------------------------------------------

-- CUST_ACCOUNTS (1,980 rows expected)
-- SAS date columns (START_DATE, END_DATE) stored as YYYY-MM-DD strings in CSV
COPY INTO CUST_ACCOUNTS (
    CUSTOMER_ID,
    ACCOUNT_ID,
    ACCOUNT_TYPE,
    IS_ACTIVE,
    START_DATE,
    END_DATE
)
FROM @sas_migration_stage/CUST_ACCOUNTS.csv
FILE_FORMAT = (FORMAT_NAME = sas_csv_format)
ON_ERROR = 'ABORT_STATEMENT'                -- Fail fast on bad data
PURGE = FALSE;                              -- Keep staged files for re-processing


-- DAILY_BALANCE (122,760 rows expected)
-- Largest dataset — balance is numeric with 2 decimal places
COPY INTO DAILY_BALANCE (
    CUSTOMER_ID,
    ACCOUNT_ID,
    DATE,
    END_OF_DAY_BALANCE,
    MONTH
)
FROM @sas_migration_stage/DAILY_BALANCE.csv
FILE_FORMAT = (FORMAT_NAME = sas_csv_format)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;


-- MONTHLY_AMB (1,980 rows expected)
-- REPORTING_MONTH_YYYYMM is an integer (202507), not a date
COPY INTO MONTHLY_AMB (
    CUSTOMER_ID,
    ACCOUNT_ID,
    REPORTING_MONTH_YYYYMM,
    AVERAGE_MONTHLY_BALANCE,
    DATE_COMPUTED
)
FROM @sas_migration_stage/MONTHLY_AMB.csv
FILE_FORMAT = (FORMAT_NAME = sas_csv_format)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;
