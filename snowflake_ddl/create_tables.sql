-- =============================================================================
-- Snowflake DDL for SAS-to-Snowflake migration sample datasets
-- Source: uc-data-migration-sas-to-snowflake/sample_data/
--
-- Each table mirrors the CSV schema with Snowflake-native types.
-- Clustering keys are chosen based on typical query patterns
-- (customer lookups, date-range scans).
-- =============================================================================

-- Schema for migration artifacts
CREATE SCHEMA IF NOT EXISTS SAS_MIGRATION;
USE SCHEMA SAS_MIGRATION;

-- ---------------------------------------------------------------------------
-- CUST_ACCOUNTS: Customer-to-account mapping
-- Source: CUST_ACCOUNTS.csv  (1,980 rows)
-- Columns: customer_id, account_id, account_type, is_active, start_date, end_date
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE CUST_ACCOUNTS (
    -- Numeric customer identifier; NOT NULL because every account has an owner
    CUSTOMER_ID     NUMBER(10, 0)   NOT NULL
        COMMENT 'Unique customer identifier — maps to SAS numeric variable',

    -- 8-character hex account ID from the source system
    ACCOUNT_ID      VARCHAR(36)     NOT NULL
        COMMENT 'Unique account identifier (hex string from SAS character variable)',

    -- Account product type: CHECKING, SAVINGS, CREDIT
    ACCOUNT_TYPE    VARCHAR(20)     NOT NULL
        COMMENT 'Account product type — SAS character variable with CHECKING/SAVINGS/CREDIT values',

    -- Account status: ACTIVE or INACTIVE
    -- Stored as VARCHAR to preserve the original SAS character encoding
    IS_ACTIVE       VARCHAR(10)     NOT NULL
        COMMENT 'Account status flag — maps from SAS character variable (ACTIVE/INACTIVE)',

    -- Account opening date; always populated
    START_DATE      DATE            NOT NULL
        COMMENT 'Account opening date — converted from SAS date value (days since 1960-01-01)',

    -- Account closing date; NULL for currently active accounts
    -- SAS missing value (.) maps to Snowflake NULL
    END_DATE        DATE            NULL
        COMMENT 'Account closing date — SAS missing value (.) maps to NULL for active accounts',

    -- Composite primary key: one row per customer-account pair
    CONSTRAINT pk_cust_accounts PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID)
)
-- Cluster on customer_id for fast customer-level lookups
CLUSTER BY (CUSTOMER_ID)
COMMENT = 'Customer account master — migrated from SAS CUST_ACCOUNTS.sas7bdat';


-- ---------------------------------------------------------------------------
-- DAILY_BALANCE: End-of-day account balances
-- Source: DAILY_BALANCE.csv  (122,760 rows)
-- Columns: customer_id, account_id, date, end_of_day_balance, month
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE DAILY_BALANCE (
    -- Foreign key to CUST_ACCOUNTS
    CUSTOMER_ID         NUMBER(10, 0)   NOT NULL
        COMMENT 'Customer identifier — FK to CUST_ACCOUNTS',

    ACCOUNT_ID          VARCHAR(36)     NOT NULL
        COMMENT 'Account identifier — FK to CUST_ACCOUNTS',

    -- Calendar date for the balance snapshot
    BALANCE_DATE        DATE            NOT NULL
        COMMENT 'Balance snapshot date — renamed from "date" to avoid Snowflake reserved word',

    -- End-of-day balance; DECIMAL(15,2) accommodates typical banking precision
    -- SAS numeric (8 bytes, ~15 significant digits) maps to DECIMAL
    END_OF_DAY_BALANCE  DECIMAL(15, 2)  NOT NULL
        COMMENT 'End-of-day account balance — SAS numeric mapped to DECIMAL(15,2)',

    -- Reporting month in YYYY-MM format (derived from date)
    MONTH               VARCHAR(7)      NOT NULL
        COMMENT 'Reporting month (YYYY-MM) — SAS character variable',

    -- Primary key: one balance per account per day
    CONSTRAINT pk_daily_balance PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, BALANCE_DATE),

    -- Foreign key to accounts table
    CONSTRAINT fk_daily_balance_account
        FOREIGN KEY (CUSTOMER_ID, ACCOUNT_ID)
        REFERENCES CUST_ACCOUNTS (CUSTOMER_ID, ACCOUNT_ID)
)
-- Cluster on date for time-range queries, then account for within-date lookups
CLUSTER BY (BALANCE_DATE, ACCOUNT_ID)
COMMENT = 'Daily end-of-day balances — migrated from SAS DAILY_BALANCE.sas7bdat';


-- ---------------------------------------------------------------------------
-- MONTHLY_AMB: Average Monthly Balance
-- Source: MONTHLY_AMB.csv  (1,980 rows)
-- Columns: customer_id, account_id, reporting_month_yyyymm,
--          average_monthly_balance, date_computed
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE MONTHLY_AMB (
    -- Foreign key to CUST_ACCOUNTS
    CUSTOMER_ID                 NUMBER(10, 0)   NOT NULL
        COMMENT 'Customer identifier — FK to CUST_ACCOUNTS',

    ACCOUNT_ID                  VARCHAR(36)     NOT NULL
        COMMENT 'Account identifier — FK to CUST_ACCOUNTS',

    -- Reporting month as YYYYMM integer (e.g. 202507)
    -- SAS stores this as numeric; Snowflake NUMBER preserves the format
    REPORTING_MONTH_YYYYMM      NUMBER(6, 0)    NOT NULL
        COMMENT 'Reporting month as YYYYMM integer — SAS numeric variable',

    -- Computed average balance for the month
    AVERAGE_MONTHLY_BALANCE     DECIMAL(15, 2)  NOT NULL
        COMMENT 'Average monthly balance — SAS numeric mapped to DECIMAL(15,2)',

    -- Date when the AMB was computed
    DATE_COMPUTED               DATE            NOT NULL
        COMMENT 'Computation date — SAS date value converted to Snowflake DATE',

    -- Primary key: one AMB per account per month
    CONSTRAINT pk_monthly_amb PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, REPORTING_MONTH_YYYYMM),

    -- Foreign key to accounts table
    CONSTRAINT fk_monthly_amb_account
        FOREIGN KEY (CUSTOMER_ID, ACCOUNT_ID)
        REFERENCES CUST_ACCOUNTS (CUSTOMER_ID, ACCOUNT_ID)
)
-- Cluster on reporting month for period-based analytics
CLUSTER BY (REPORTING_MONTH_YYYYMM)
COMMENT = 'Average Monthly Balance — migrated from SAS MONTHLY_AMB.sas7bdat';
