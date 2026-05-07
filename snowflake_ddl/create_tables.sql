-- ===========================================================================
-- Snowflake DDL for SAS-to-Snowflake Data Migration
-- Source: sample_data/ CSV files
-- ===========================================================================

-- ---------------------------------------------------------------------------
-- Database and Schema Setup
-- ---------------------------------------------------------------------------
CREATE DATABASE IF NOT EXISTS SAS_MIGRATION;
USE DATABASE SAS_MIGRATION;

CREATE SCHEMA IF NOT EXISTS BANKING;
USE SCHEMA BANKING;

-- ---------------------------------------------------------------------------
-- Table: CUST_ACCOUNTS
-- Description: Customer account master data with account types and status
-- Source: sample_data/CUST_ACCOUNTS.csv
-- Rows: ~1980
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE CUST_ACCOUNTS (
    CUSTOMER_ID     NUMBER(10, 0)   NOT NULL    COMMENT 'Unique customer identifier',
    ACCOUNT_ID      VARCHAR(8)      NOT NULL    COMMENT 'Unique account identifier (hex string)',
    ACCOUNT_TYPE    VARCHAR(10)     NOT NULL    COMMENT 'Account type: CHECKING, SAVINGS, or CREDIT',
    IS_ACTIVE       VARCHAR(10)     NOT NULL    COMMENT 'Account status: ACTIVE or INACTIVE',
    START_DATE      DATE            NOT NULL    COMMENT 'Account opening date',
    END_DATE        DATE            NULL        COMMENT 'Account closure date (NULL if still active)'
)
CLUSTER BY (CUSTOMER_ID)
COMMENT = 'Customer account master table migrated from SAS CUST_ACCOUNTS dataset'
;

-- Constraints
ALTER TABLE CUST_ACCOUNTS ADD CONSTRAINT PK_CUST_ACCOUNTS
    PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID);

ALTER TABLE CUST_ACCOUNTS ADD CONSTRAINT CHK_ACCOUNT_TYPE
    CHECK (ACCOUNT_TYPE IN ('CHECKING', 'SAVINGS', 'CREDIT'));

ALTER TABLE CUST_ACCOUNTS ADD CONSTRAINT CHK_IS_ACTIVE
    CHECK (IS_ACTIVE IN ('ACTIVE', 'INACTIVE'));

ALTER TABLE CUST_ACCOUNTS ADD CONSTRAINT CHK_DATE_RANGE
    CHECK (END_DATE IS NULL OR END_DATE >= START_DATE);

-- ---------------------------------------------------------------------------
-- Table: DAILY_BALANCE
-- Description: Daily end-of-day account balances
-- Source: sample_data/DAILY_BALANCE.csv
-- Rows: ~122,760
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE DAILY_BALANCE (
    CUSTOMER_ID         NUMBER(10, 0)   NOT NULL    COMMENT 'Customer identifier (FK to CUST_ACCOUNTS)',
    ACCOUNT_ID          VARCHAR(8)      NOT NULL    COMMENT 'Account identifier (FK to CUST_ACCOUNTS)',
    DATE                DATE            NOT NULL    COMMENT 'Balance date',
    END_OF_DAY_BALANCE  NUMBER(12, 2)   NOT NULL    COMMENT 'End-of-day balance amount',
    MONTH               VARCHAR(7)      NOT NULL    COMMENT 'Reporting month in YYYY-MM format'
)
CLUSTER BY (CUSTOMER_ID, DATE)
COMMENT = 'Daily end-of-day balance table migrated from SAS DAILY_BALANCE dataset'
;

ALTER TABLE DAILY_BALANCE ADD CONSTRAINT PK_DAILY_BALANCE
    PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, DATE);

ALTER TABLE DAILY_BALANCE ADD CONSTRAINT FK_DAILY_BALANCE_ACCOUNT
    FOREIGN KEY (CUSTOMER_ID, ACCOUNT_ID)
    REFERENCES CUST_ACCOUNTS (CUSTOMER_ID, ACCOUNT_ID);

-- ---------------------------------------------------------------------------
-- Table: MONTHLY_AMB
-- Description: Monthly Average Monthly Balance (AMB) computations
-- Source: sample_data/MONTHLY_AMB.csv
-- Rows: ~1980
-- ---------------------------------------------------------------------------
CREATE OR REPLACE TABLE MONTHLY_AMB (
    CUSTOMER_ID             NUMBER(10, 0)   NOT NULL    COMMENT 'Customer identifier (FK to CUST_ACCOUNTS)',
    ACCOUNT_ID              VARCHAR(8)      NOT NULL    COMMENT 'Account identifier (FK to CUST_ACCOUNTS)',
    REPORTING_MONTH_YYYYMM  NUMBER(6, 0)    NOT NULL    COMMENT 'Reporting month as YYYYMM integer',
    AVERAGE_MONTHLY_BALANCE NUMBER(12, 2)   NOT NULL    COMMENT 'Average monthly balance amount',
    DATE_COMPUTED           DATE            NOT NULL    COMMENT 'Date when AMB was computed'
)
CLUSTER BY (CUSTOMER_ID, REPORTING_MONTH_YYYYMM)
COMMENT = 'Monthly average balance table migrated from SAS MONTHLY_AMB dataset'
;

ALTER TABLE MONTHLY_AMB ADD CONSTRAINT PK_MONTHLY_AMB
    PRIMARY KEY (CUSTOMER_ID, ACCOUNT_ID, REPORTING_MONTH_YYYYMM);

ALTER TABLE MONTHLY_AMB ADD CONSTRAINT FK_MONTHLY_AMB_ACCOUNT
    FOREIGN KEY (CUSTOMER_ID, ACCOUNT_ID)
    REFERENCES CUST_ACCOUNTS (CUSTOMER_ID, ACCOUNT_ID);
