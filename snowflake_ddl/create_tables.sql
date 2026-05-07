-- ============================================================
-- Snowflake DDL for SAS-to-Snowflake Migration
-- Source: sample_data/ CSV files (CUST_ACCOUNTS, DAILY_BALANCE, MONTHLY_AMB)
-- ============================================================

-- Schema for banking data migration
CREATE SCHEMA IF NOT EXISTS SAS_MIGRATION;
USE SCHEMA SAS_MIGRATION;

-- ============================================================
-- Table: CUST_ACCOUNTS
-- Source: CUST_ACCOUNTS.csv / CUST_ACCOUNTS.sas7bdat
-- Description: Customer account master data with account types
--              and active status. Supports both checking and
--              credit accounts.
-- Row count: 1,980 records
-- ============================================================
CREATE OR REPLACE TABLE CUST_ACCOUNTS (
    -- Primary identifiers
    CUSTOMER_ID     NUMBER(10, 0)       NOT NULL
        COMMENT 'Unique customer identifier (SAS numeric)',
    ACCOUNT_ID      VARCHAR(8)          NOT NULL
        COMMENT 'Unique account identifier (hex string from SAS $8. format)',

    -- Account attributes
    ACCOUNT_TYPE    VARCHAR(10)         NOT NULL
        COMMENT 'Account classification: CHECKING or CREDIT',
    IS_ACTIVE       VARCHAR(10)         NOT NULL
        COMMENT 'Account status: ACTIVE or INACTIVE',

    -- Temporal columns
    START_DATE      DATE                NOT NULL
        COMMENT 'Account opening date (SAS DATE9. format -> ISO 8601)',
    END_DATE        DATE                NULL
        COMMENT 'Account closure date, NULL if still active',

    -- Constraints
    CONSTRAINT pk_cust_accounts PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID),
    CONSTRAINT chk_account_type CHECK (ACCOUNT_TYPE IN ('CHECKING', 'CREDIT')),
    CONSTRAINT chk_is_active CHECK (IS_ACTIVE IN ('ACTIVE', 'INACTIVE')),
    CONSTRAINT chk_dates CHECK (END_DATE IS NULL OR END_DATE >= START_DATE)
)
-- Clustering key: most queries filter by customer_id and account_type
CLUSTER BY (CUSTOMER_ID, ACCOUNT_TYPE)
COMMENT = 'Customer account master table migrated from SAS sas7bdat.
Source: CUST_ACCOUNTS.sas7bdat. SAS missing values mapped to NULL.';


-- ============================================================
-- Table: DAILY_BALANCE
-- Source: DAILY_BALANCE.csv / DAILY_BALANCE.sas7bdat
-- Description: Daily end-of-day balance for each account.
--              Granularity: one row per account per calendar day.
-- Row count: 122,760 records
-- ============================================================
CREATE OR REPLACE TABLE DAILY_BALANCE (
    -- Foreign keys to CUST_ACCOUNTS
    CUSTOMER_ID         NUMBER(10, 0)       NOT NULL
        COMMENT 'Customer identifier (FK to CUST_ACCOUNTS)',
    ACCOUNT_ID          VARCHAR(8)          NOT NULL
        COMMENT 'Account identifier (FK to CUST_ACCOUNTS)',

    -- Temporal grain
    DATE                DATE                NOT NULL
        COMMENT 'Calendar date of balance snapshot (SAS DATE9. -> ISO)',
    MONTH               VARCHAR(7)          NOT NULL
        COMMENT 'Year-month partition key (YYYY-MM format)',

    -- Measure
    END_OF_DAY_BALANCE  NUMBER(15, 2)       NOT NULL
        COMMENT 'Account balance at end of business day (SAS numeric 8.2)',

    -- Constraints
    CONSTRAINT pk_daily_balance PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, DATE),
    CONSTRAINT fk_daily_balance_account
        FOREIGN KEY (CUSTOMER_ID, ACCOUNT_ID)
        REFERENCES CUST_ACCOUNTS (CUSTOMER_ID, ACCOUNT_ID)
)
-- Clustering: time-series queries typically filter by date range and account
CLUSTER BY (DATE, CUSTOMER_ID)
COMMENT = 'Daily end-of-day balance per account, migrated from SAS.
Source: DAILY_BALANCE.sas7bdat. MONTH column retained for partition pruning.';


-- ============================================================
-- Table: MONTHLY_AMB
-- Source: MONTHLY_AMB.csv / MONTHLY_AMB.sas7bdat
-- Description: Monthly average balance computed from daily balances.
--              Pre-aggregated metric for reporting.
-- Row count: 1,980 records
-- ============================================================
CREATE OR REPLACE TABLE MONTHLY_AMB (
    -- Foreign keys to CUST_ACCOUNTS
    CUSTOMER_ID             NUMBER(10, 0)       NOT NULL
        COMMENT 'Customer identifier (FK to CUST_ACCOUNTS)',
    ACCOUNT_ID              VARCHAR(8)          NOT NULL
        COMMENT 'Account identifier (FK to CUST_ACCOUNTS)',

    -- Reporting period
    REPORTING_MONTH_YYYYMM  NUMBER(6, 0)        NOT NULL
        COMMENT 'Reporting month as integer YYYYMM (SAS numeric 6.)',

    -- Measures
    AVERAGE_MONTHLY_BALANCE NUMBER(15, 2)       NOT NULL
        COMMENT 'Average daily balance for the month (SAS numeric 8.2)',

    -- Metadata
    DATE_COMPUTED           DATE                NOT NULL
        COMMENT 'Date when AMB was calculated (typically 1st of next month)',

    -- Constraints
    CONSTRAINT pk_monthly_amb
        PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, REPORTING_MONTH_YYYYMM),
    CONSTRAINT fk_monthly_amb_account
        FOREIGN KEY (CUSTOMER_ID, ACCOUNT_ID)
        REFERENCES CUST_ACCOUNTS (CUSTOMER_ID, ACCOUNT_ID)
)
-- Clustering: reporting queries typically filter by reporting month
CLUSTER BY (REPORTING_MONTH_YYYYMM, CUSTOMER_ID)
COMMENT = 'Monthly average balance per account, migrated from SAS.
Source: MONTHLY_AMB.sas7bdat. Pre-aggregated from DAILY_BALANCE.';
