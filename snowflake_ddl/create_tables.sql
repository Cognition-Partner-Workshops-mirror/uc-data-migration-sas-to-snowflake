-- =============================================================================
-- Snowflake DDL for SAS-to-Snowflake Migration
-- Source: sample_data/ CSV files (CUST_ACCOUNTS, DAILY_BALANCE, MONTHLY_AMB)
-- =============================================================================
-- Column types chosen to match SAS data types with Snowflake best practices:
--   SAS character → VARCHAR with appropriate length
--   SAS numeric   → NUMBER(precision, scale) or FLOAT
--   SAS date      → DATE
--   SAS missing   → NULL (Snowflake native NULL handling)
-- Clustering keys reflect common query patterns (customer lookups, date ranges).
-- =============================================================================

-- ---------------------------------------------------------------------------
-- CUST_ACCOUNTS: Customer account master data
-- Source: CUST_ACCOUNTS.csv (1,980 rows)
-- SAS equivalent: CUST_ACCOUNTS dataset with customer/account relationships
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS CUST_ACCOUNTS (
    -- Customer identifier (SAS numeric → Snowflake INTEGER)
    CUSTOMER_ID     INTEGER       NOT NULL
        COMMENT 'Unique customer identifier linking to all account records',

    -- Account identifier (SAS character → VARCHAR; hex-format UUIDs up to 8 chars)
    ACCOUNT_ID      VARCHAR(36)   NOT NULL
        COMMENT 'Unique account identifier (hex string)',

    -- Account type (SAS character → VARCHAR; CHECKING, SAVINGS, CREDIT)
    ACCOUNT_TYPE    VARCHAR(20)   NOT NULL
        COMMENT 'Account classification: CHECKING, SAVINGS, or CREDIT',

    -- Active status (SAS character → VARCHAR; ACTIVE or INACTIVE)
    -- Stored as VARCHAR rather than BOOLEAN to preserve SAS source fidelity
    IS_ACTIVE       VARCHAR(10)   NOT NULL
        COMMENT 'Account status: ACTIVE or INACTIVE',

    -- Account open date (SAS date → Snowflake DATE)
    START_DATE      DATE          NOT NULL
        COMMENT 'Date the account was opened (YYYY-MM-DD)',

    -- Account close date (SAS date → Snowflake DATE, nullable for open accounts)
    -- SAS missing value (.) maps to Snowflake NULL
    END_DATE        DATE          NULL
        COMMENT 'Date the account was closed; NULL if still active',

    -- Primary key constraint (customer can have multiple accounts)
    CONSTRAINT pk_cust_accounts PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID)
)
-- Clustering on CUSTOMER_ID for fast customer lookups, then ACCOUNT_TYPE
-- for filtered queries by account type
CLUSTER BY (CUSTOMER_ID, ACCOUNT_TYPE)
COMMENT = 'Customer account master data migrated from SAS CUST_ACCOUNTS dataset. '
          'Each row represents one account belonging to a customer.';


-- ---------------------------------------------------------------------------
-- DAILY_BALANCE: Daily end-of-day account balances
-- Source: DAILY_BALANCE.csv (122,760 rows)
-- SAS equivalent: DAILY_BALANCE dataset with daily balance snapshots
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS DAILY_BALANCE (
    -- Customer identifier (foreign key to CUST_ACCOUNTS)
    CUSTOMER_ID         INTEGER         NOT NULL
        COMMENT 'Customer identifier (FK to CUST_ACCOUNTS)',

    -- Account identifier (foreign key to CUST_ACCOUNTS)
    ACCOUNT_ID          VARCHAR(36)     NOT NULL
        COMMENT 'Account identifier (FK to CUST_ACCOUNTS)',

    -- Balance date (SAS date → Snowflake DATE)
    DATE                DATE            NOT NULL
        COMMENT 'Date of the end-of-day balance snapshot',

    -- End-of-day balance (SAS numeric → NUMBER with 2 decimal places for currency)
    END_OF_DAY_BALANCE  NUMBER(18, 2)   NOT NULL
        COMMENT 'Account balance at end of business day',

    -- Reporting month (SAS character YYYY-MM → VARCHAR for grouping)
    MONTH               VARCHAR(7)      NOT NULL
        COMMENT 'Reporting month in YYYY-MM format for partitioning',

    -- Composite primary key on account + date
    CONSTRAINT pk_daily_balance PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, DATE)
)
-- Clustering on date and customer for time-series and customer-based queries
CLUSTER BY (DATE, CUSTOMER_ID)
COMMENT = 'Daily end-of-day balance snapshots migrated from SAS DAILY_BALANCE dataset. '
          'One row per account per calendar day.';


-- ---------------------------------------------------------------------------
-- MONTHLY_AMB: Monthly Average Monthly Balance (AMB) computations
-- Source: MONTHLY_AMB.csv (1,980 rows)
-- SAS equivalent: MONTHLY_AMB dataset with computed average balances
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS MONTHLY_AMB (
    -- Customer identifier (foreign key to CUST_ACCOUNTS)
    CUSTOMER_ID                 INTEGER         NOT NULL
        COMMENT 'Customer identifier (FK to CUST_ACCOUNTS)',

    -- Account identifier (foreign key to CUST_ACCOUNTS)
    ACCOUNT_ID                  VARCHAR(36)     NOT NULL
        COMMENT 'Account identifier (FK to CUST_ACCOUNTS)',

    -- Reporting month (SAS numeric YYYYMM → INTEGER to preserve SAS format)
    -- Stored as INTEGER rather than VARCHAR to match SAS numeric storage
    REPORTING_MONTH_YYYYMM      INTEGER         NOT NULL
        COMMENT 'Reporting month as YYYYMM integer (e.g., 202507)',

    -- Average monthly balance (SAS numeric → NUMBER with 2 decimal places)
    AVERAGE_MONTHLY_BALANCE     NUMBER(18, 2)   NOT NULL
        COMMENT 'Computed average of daily balances for the reporting month',

    -- Date the AMB was computed (SAS date → Snowflake DATE)
    DATE_COMPUTED               DATE            NOT NULL
        COMMENT 'Date when the average balance was calculated',

    -- Composite primary key on account + reporting month
    CONSTRAINT pk_monthly_amb PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, REPORTING_MONTH_YYYYMM)
)
-- Clustering on reporting month for period-based queries
CLUSTER BY (REPORTING_MONTH_YYYYMM, CUSTOMER_ID)
COMMENT = 'Monthly average balance computations migrated from SAS MONTHLY_AMB dataset. '
          'One row per account per reporting month.';
