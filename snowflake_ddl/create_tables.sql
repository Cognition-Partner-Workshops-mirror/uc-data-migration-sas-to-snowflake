-- ============================================================================
-- Snowflake DDL for SAS-to-Snowflake Data Migration
-- Source: sample_data/ CSV files (originally SAS .sas7bdat datasets)
-- ============================================================================
-- Migration Notes:
--   - SAS numeric types -> Snowflake NUMBER/FLOAT based on precision needs
--   - SAS date values (stored as days since 1960-01-01) -> Snowflake DATE
--   - SAS character types -> Snowflake VARCHAR with appropriate lengths
--   - SAS missing values (. for numeric, '' for char) -> Snowflake NULL
--   - Clustering keys chosen based on common query patterns (customer lookups)
-- ============================================================================

-- Create schema for migrated SAS data
CREATE SCHEMA IF NOT EXISTS SAS_MIGRATION;

USE SCHEMA SAS_MIGRATION;

-- ============================================================================
-- Table: CUST_ACCOUNTS
-- Source: CUST_ACCOUNTS.sas7bdat / CUST_ACCOUNTS.csv
-- Description: Customer account master data with account types and status.
-- Row count: 1,980 rows | 1,000 unique customers | 3 account types
-- ============================================================================
CREATE OR REPLACE TABLE CUST_ACCOUNTS (
    customer_id       NUMBER(10, 0)   NOT NULL      -- Customer identifier (range: 1001-2000)
    ,account_id       VARCHAR(8)      NOT NULL      -- Unique account hash identifier
    ,account_type     VARCHAR(10)     NOT NULL      -- Account classification: CHECKING, CREDIT, SAVINGS
    ,is_active        VARCHAR(10)     NOT NULL      -- Account status: ACTIVE or INACTIVE
    ,start_date       DATE            NOT NULL      -- Account opening date
    ,end_date         DATE                          -- Account closure date (NULL if still active)

    -- Constraints
    ,CONSTRAINT pk_cust_accounts PRIMARY KEY (account_id)
    ,CONSTRAINT chk_account_type CHECK (account_type IN ('CHECKING', 'CREDIT', 'SAVINGS'))
    ,CONSTRAINT chk_is_active CHECK (is_active IN ('ACTIVE', 'INACTIVE'))
    ,CONSTRAINT chk_date_range CHECK (end_date IS NULL OR end_date >= start_date)
)
-- Clustering on customer_id for efficient customer-level queries
CLUSTER BY (customer_id)
COMMENT = 'Customer account master data migrated from SAS CUST_ACCOUNTS dataset';


-- ============================================================================
-- Table: DAILY_BALANCE
-- Source: DAILY_BALANCE.sas7bdat / DAILY_BALANCE.csv
-- Description: Daily end-of-day account balances for all customer accounts.
-- Row count: 122,760 rows | 62 distinct dates | ~2 months of data
-- ============================================================================
CREATE OR REPLACE TABLE DAILY_BALANCE (
    customer_id         NUMBER(10, 0)   NOT NULL    -- Customer identifier (FK to CUST_ACCOUNTS)
    ,account_id         VARCHAR(8)      NOT NULL    -- Account identifier (FK to CUST_ACCOUNTS)
    ,date               DATE            NOT NULL    -- Balance observation date
    ,end_of_day_balance NUMBER(12, 2)   NOT NULL    -- End-of-day account balance (range: 0.00 - 9,856.79)
    ,month              VARCHAR(7)      NOT NULL    -- Reporting month in YYYY-MM format

    -- Constraints
    ,CONSTRAINT pk_daily_balance PRIMARY KEY (account_id, date)
    ,CONSTRAINT fk_daily_balance_account FOREIGN KEY (account_id)
        REFERENCES CUST_ACCOUNTS(account_id)
    ,CONSTRAINT chk_balance_nonneg CHECK (end_of_day_balance >= 0)
)
-- Clustering on date and customer_id for time-series and customer queries
CLUSTER BY (date, customer_id)
COMMENT = 'Daily end-of-day account balances migrated from SAS DAILY_BALANCE dataset';


-- ============================================================================
-- Table: MONTHLY_AMB
-- Source: MONTHLY_AMB.sas7bdat / MONTHLY_AMB.csv
-- Description: Monthly average monetary balance per account.
-- Row count: 1,980 rows | 1 reporting month (202507)
-- ============================================================================
CREATE OR REPLACE TABLE MONTHLY_AMB (
    customer_id              NUMBER(10, 0)   NOT NULL  -- Customer identifier (FK to CUST_ACCOUNTS)
    ,account_id              VARCHAR(8)      NOT NULL  -- Account identifier (FK to CUST_ACCOUNTS)
    ,reporting_month_yyyymm  NUMBER(6, 0)    NOT NULL  -- Reporting period as YYYYMM integer
    ,average_monthly_balance NUMBER(12, 2)   NOT NULL  -- Computed average balance for the month
    ,date_computed           DATE            NOT NULL  -- Date when the AMB was calculated

    -- Constraints
    ,CONSTRAINT pk_monthly_amb PRIMARY KEY (account_id, reporting_month_yyyymm)
    ,CONSTRAINT fk_monthly_amb_account FOREIGN KEY (account_id)
        REFERENCES CUST_ACCOUNTS(account_id)
    ,CONSTRAINT chk_amb_positive CHECK (average_monthly_balance >= 0)
)
-- Clustering on reporting month for period-level aggregation queries
CLUSTER BY (reporting_month_yyyymm)
COMMENT = 'Monthly average monetary balances migrated from SAS MONTHLY_AMB dataset';
