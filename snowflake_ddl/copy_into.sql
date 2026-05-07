-- ============================================================
-- Snowflake COPY INTO Statements for Bulk Loading
-- Source: CSV files staged from SAS environment
-- ============================================================

-- Prerequisite: Create a named stage for the CSV files
-- This assumes files are uploaded to an internal stage or S3/GCS/Azure
CREATE OR REPLACE STAGE SAS_MIGRATION.CSV_STAGE
    FILE_FORMAT = (
        TYPE = 'CSV'
        FIELD_OPTIONALLY_ENCLOSED_BY = '"'
        SKIP_HEADER = 1
        NULL_IF = ('', 'NA', '.')           -- SAS missing value representations
        DATE_FORMAT = 'YYYY-MM-DD'
        TRIM_SPACE = TRUE
        ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE
    )
    COMMENT = 'Stage for SAS-migrated CSV data files';

-- ============================================================
-- COPY INTO: CUST_ACCOUNTS
-- SAS missing values: numeric missing (.) maps to NULL
-- SAS dates: converted from DATE9. to ISO 8601 in CSV export
-- ============================================================
COPY INTO SAS_MIGRATION.CUST_ACCOUNTS (
    CUSTOMER_ID,
    ACCOUNT_ID,
    ACCOUNT_TYPE,
    IS_ACTIVE,
    START_DATE,
    END_DATE
)
FROM @SAS_MIGRATION.CSV_STAGE/CUST_ACCOUNTS.csv
FILE_FORMAT = (
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NA', '.')
    DATE_FORMAT = 'YYYY-MM-DD'
    TRIM_SPACE = TRUE
)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;


-- ============================================================
-- COPY INTO: DAILY_BALANCE
-- Large table (122K+ rows) - consider using parallel loading
-- SAS numeric 8.2 format preserved as NUMBER(15,2)
-- ============================================================
COPY INTO SAS_MIGRATION.DAILY_BALANCE (
    CUSTOMER_ID,
    ACCOUNT_ID,
    DATE,
    END_OF_DAY_BALANCE,
    MONTH
)
FROM @SAS_MIGRATION.CSV_STAGE/DAILY_BALANCE.csv
FILE_FORMAT = (
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NA', '.')
    DATE_FORMAT = 'YYYY-MM-DD'
    TRIM_SPACE = TRUE
)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;


-- ============================================================
-- COPY INTO: MONTHLY_AMB
-- REPORTING_MONTH_YYYYMM is integer (e.g., 202507)
-- DATE_COMPUTED is a date (typically 1st of following month)
-- ============================================================
COPY INTO SAS_MIGRATION.MONTHLY_AMB (
    CUSTOMER_ID,
    ACCOUNT_ID,
    REPORTING_MONTH_YYYYMM,
    AVERAGE_MONTHLY_BALANCE,
    DATE_COMPUTED
)
FROM @SAS_MIGRATION.CSV_STAGE/MONTHLY_AMB.csv
FILE_FORMAT = (
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NA', '.')
    DATE_FORMAT = 'YYYY-MM-DD'
    TRIM_SPACE = TRUE
)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE;
