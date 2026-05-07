-- ===========================================================================
-- Snowflake COPY INTO Statements for Bulk Loading
-- Source: sample_data/ CSV files staged to Snowflake
-- ===========================================================================

-- ---------------------------------------------------------------------------
-- Stage Setup (assumes files are uploaded to an internal stage)
-- ---------------------------------------------------------------------------
CREATE OR REPLACE STAGE SAS_MIGRATION.BANKING.SAS_DATA_STAGE
    FILE_FORMAT = (
        TYPE = 'CSV'
        FIELD_OPTIONALLY_ENCLOSED_BY = '"'
        SKIP_HEADER = 1
        NULL_IF = ('', 'NA', 'null', '.')
        EMPTY_FIELD_AS_NULL = TRUE
        DATE_FORMAT = 'YYYY-MM-DD'
        TRIM_SPACE = TRUE
    )
    COMMENT = 'Internal stage for SAS migration CSV files'
;

-- ---------------------------------------------------------------------------
-- Upload files to stage (run from SnowSQL CLI)
-- ---------------------------------------------------------------------------
-- PUT file://path/to/CUST_ACCOUNTS.csv @SAS_MIGRATION.BANKING.SAS_DATA_STAGE/;
-- PUT file://path/to/DAILY_BALANCE.csv @SAS_MIGRATION.BANKING.SAS_DATA_STAGE/;
-- PUT file://path/to/MONTHLY_AMB.csv @SAS_MIGRATION.BANKING.SAS_DATA_STAGE/;

-- ---------------------------------------------------------------------------
-- COPY INTO: CUST_ACCOUNTS
-- ---------------------------------------------------------------------------
COPY INTO SAS_MIGRATION.BANKING.CUST_ACCOUNTS (
    CUSTOMER_ID,
    ACCOUNT_ID,
    ACCOUNT_TYPE,
    IS_ACTIVE,
    START_DATE,
    END_DATE
)
FROM @SAS_MIGRATION.BANKING.SAS_DATA_STAGE/CUST_ACCOUNTS.csv
FILE_FORMAT = (
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NA', 'null', '.')
    EMPTY_FIELD_AS_NULL = TRUE
    DATE_FORMAT = 'YYYY-MM-DD'
    TRIM_SPACE = TRUE
)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE
;

-- ---------------------------------------------------------------------------
-- COPY INTO: DAILY_BALANCE
-- ---------------------------------------------------------------------------
COPY INTO SAS_MIGRATION.BANKING.DAILY_BALANCE (
    CUSTOMER_ID,
    ACCOUNT_ID,
    DATE,
    END_OF_DAY_BALANCE,
    MONTH
)
FROM @SAS_MIGRATION.BANKING.SAS_DATA_STAGE/DAILY_BALANCE.csv
FILE_FORMAT = (
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NA', 'null', '.')
    EMPTY_FIELD_AS_NULL = TRUE
    DATE_FORMAT = 'YYYY-MM-DD'
    TRIM_SPACE = TRUE
)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE
;

-- ---------------------------------------------------------------------------
-- COPY INTO: MONTHLY_AMB
-- ---------------------------------------------------------------------------
COPY INTO SAS_MIGRATION.BANKING.MONTHLY_AMB (
    CUSTOMER_ID,
    ACCOUNT_ID,
    REPORTING_MONTH_YYYYMM,
    AVERAGE_MONTHLY_BALANCE,
    DATE_COMPUTED
)
FROM @SAS_MIGRATION.BANKING.SAS_DATA_STAGE/MONTHLY_AMB.csv
FILE_FORMAT = (
    TYPE = 'CSV'
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    SKIP_HEADER = 1
    NULL_IF = ('', 'NA', 'null', '.')
    EMPTY_FIELD_AS_NULL = TRUE
    DATE_FORMAT = 'YYYY-MM-DD'
    TRIM_SPACE = TRUE
)
ON_ERROR = 'ABORT_STATEMENT'
PURGE = FALSE
;
