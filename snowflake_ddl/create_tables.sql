-- ==========================================================================
-- Snowflake DDL for SAS-to-Snowflake migration sample datasets.
--
-- Tables:
--   CUST_ACCOUNTS  — Customer account master (1 980 rows)
--   DAILY_BALANCE  — End-of-day balance per account (122 760 rows)
--   MONTHLY_AMB    — Average Monthly Balance per account (1 980 rows)
--
-- Conventions:
--   - All column names are UPPER_CASE (Snowflake default).
--   - DATE/TIMESTAMP columns use native Snowflake date types instead of
--     the VARCHAR storage typical in SAS.
--   - Clustering keys are chosen for common query patterns.
-- ==========================================================================

-- --------------------------------------------------------------------------
-- 1. CUST_ACCOUNTS
-- --------------------------------------------------------------------------
-- One row per customer-account relationship.  ACCOUNT_ID is a hex UUID
-- fragment unique across the dataset.

CREATE OR REPLACE TABLE CUST_ACCOUNTS (
    CUSTOMER_ID   INTEGER       NOT NULL   COMMENT 'Unique customer identifier (1001–2000)',
    ACCOUNT_ID    VARCHAR(8)    NOT NULL   COMMENT 'Hex account identifier (unique per row)',
    ACCOUNT_TYPE  VARCHAR(10)   NOT NULL   COMMENT 'CHECKING | SAVINGS | CREDIT',
    IS_ACTIVE     VARCHAR(8)    NOT NULL   COMMENT 'ACTIVE | INACTIVE',
    START_DATE    DATE          NOT NULL   COMMENT 'Account opening date (YYYY-MM-DD)',
    END_DATE      DATE                     COMMENT 'Account closure date; NULL if still active',

    -- Constraints
    CONSTRAINT pk_cust_accounts PRIMARY KEY (ACCOUNT_ID),
    CONSTRAINT chk_account_type CHECK (ACCOUNT_TYPE IN ('CHECKING', 'SAVINGS', 'CREDIT')),
    CONSTRAINT chk_is_active    CHECK (IS_ACTIVE IN ('ACTIVE', 'INACTIVE'))
)
-- Cluster by customer for efficient join/filter patterns
CLUSTER BY (CUSTOMER_ID)
COMMENT = 'Customer account master migrated from SAS CUST_ACCOUNTS dataset';


-- --------------------------------------------------------------------------
-- 2. DAILY_BALANCE
-- --------------------------------------------------------------------------
-- One row per account per calendar day.  ~62 days × 1 980 accounts.

CREATE OR REPLACE TABLE DAILY_BALANCE (
    CUSTOMER_ID         INTEGER       NOT NULL   COMMENT 'FK to CUST_ACCOUNTS.CUSTOMER_ID',
    ACCOUNT_ID          VARCHAR(8)    NOT NULL   COMMENT 'FK to CUST_ACCOUNTS.ACCOUNT_ID',
    DATE                DATE          NOT NULL   COMMENT 'Calendar date of the balance snapshot',
    END_OF_DAY_BALANCE  NUMBER(12,2)  NOT NULL   COMMENT 'End-of-day balance in base currency',
    MONTH               VARCHAR(7)    NOT NULL   COMMENT 'Reporting month (YYYY-MM)',

    -- Constraints
    CONSTRAINT pk_daily_balance PRIMARY KEY (ACCOUNT_ID, DATE),
    CONSTRAINT fk_daily_balance_account
        FOREIGN KEY (ACCOUNT_ID) REFERENCES CUST_ACCOUNTS (ACCOUNT_ID)
)
-- Cluster by date then account for time-range queries
CLUSTER BY (DATE, ACCOUNT_ID)
COMMENT = 'Daily end-of-day balances migrated from SAS DAILY_BALANCE dataset';


-- --------------------------------------------------------------------------
-- 3. MONTHLY_AMB
-- --------------------------------------------------------------------------
-- One row per account per reporting month (pre-aggregated average).

CREATE OR REPLACE TABLE MONTHLY_AMB (
    CUSTOMER_ID              INTEGER       NOT NULL   COMMENT 'FK to CUST_ACCOUNTS.CUSTOMER_ID',
    ACCOUNT_ID               VARCHAR(8)    NOT NULL   COMMENT 'FK to CUST_ACCOUNTS.ACCOUNT_ID',
    REPORTING_MONTH_YYYYMM   INTEGER       NOT NULL   COMMENT 'Reporting month as YYYYMM integer',
    AVERAGE_MONTHLY_BALANCE  NUMBER(12,2)  NOT NULL   COMMENT 'Average daily balance for the month',
    DATE_COMPUTED            DATE          NOT NULL   COMMENT 'Date the AMB was calculated',

    -- Constraints
    CONSTRAINT pk_monthly_amb PRIMARY KEY (ACCOUNT_ID, REPORTING_MONTH_YYYYMM),
    CONSTRAINT fk_monthly_amb_account
        FOREIGN KEY (ACCOUNT_ID) REFERENCES CUST_ACCOUNTS (ACCOUNT_ID)
)
-- Cluster by reporting month for period-based analytics
CLUSTER BY (REPORTING_MONTH_YYYYMM)
COMMENT = 'Monthly Average Balance migrated from SAS MONTHLY_AMB dataset';
