-- ==========================================================================
-- COPY INTO statements for bulk-loading CSV files into Snowflake.
--
-- Prerequisites:
--   1. Tables created via create_tables.sql
--   2. CSV files uploaded to a Snowflake stage (internal or external).
--      Example stage creation:
--        CREATE OR REPLACE STAGE sas_migration_stage;
--        PUT file://./sample_data/CUST_ACCOUNTS.csv @sas_migration_stage;
--        PUT file://./sample_data/DAILY_BALANCE.csv  @sas_migration_stage;
--        PUT file://./sample_data/MONTHLY_AMB.csv    @sas_migration_stage;
--
-- Notes:
--   - SKIP_HEADER = 1 because all CSVs have a header row.
--   - NULL_IF handles empty strings for END_DATE (CUST_ACCOUNTS).
--   - FIELD_OPTIONALLY_ENCLOSED_BY handles any quoted fields.
-- ==========================================================================

-- File format shared by all three loads
CREATE OR REPLACE FILE FORMAT sas_csv_format
    TYPE = 'CSV'
    FIELD_DELIMITER = ','
    SKIP_HEADER = 1
    NULL_IF = ('', 'NA', 'null', '.')          -- '.' is SAS missing-value notation
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    TRIM_SPACE = TRUE
    ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE;

-- --------------------------------------------------------------------------
-- Load CUST_ACCOUNTS
-- --------------------------------------------------------------------------
COPY INTO CUST_ACCOUNTS (
    CUSTOMER_ID, ACCOUNT_ID, ACCOUNT_TYPE, IS_ACTIVE, START_DATE, END_DATE
)
FROM @sas_migration_stage/CUST_ACCOUNTS.csv
FILE_FORMAT = (FORMAT_NAME = 'sas_csv_format')
ON_ERROR = 'ABORT_STATEMENT';

-- --------------------------------------------------------------------------
-- Load DAILY_BALANCE
-- --------------------------------------------------------------------------
COPY INTO DAILY_BALANCE (
    CUSTOMER_ID, ACCOUNT_ID, DATE, END_OF_DAY_BALANCE, MONTH
)
FROM @sas_migration_stage/DAILY_BALANCE.csv
FILE_FORMAT = (FORMAT_NAME = 'sas_csv_format')
ON_ERROR = 'ABORT_STATEMENT';

-- --------------------------------------------------------------------------
-- Load MONTHLY_AMB
-- --------------------------------------------------------------------------
COPY INTO MONTHLY_AMB (
    CUSTOMER_ID, ACCOUNT_ID, REPORTING_MONTH_YYYYMM, AVERAGE_MONTHLY_BALANCE, DATE_COMPUTED
)
FROM @sas_migration_stage/MONTHLY_AMB.csv
FILE_FORMAT = (FORMAT_NAME = 'sas_csv_format')
ON_ERROR = 'ABORT_STATEMENT';
