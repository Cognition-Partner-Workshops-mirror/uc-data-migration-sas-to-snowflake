-- ============================================================================
-- Missing Records Query
-- Identifies records present in SOURCE but missing from TARGET.
-- These are records that failed to migrate or were lost during migration.
-- Matched on composite key: (customer_id, account_id)
-- ============================================================================

SELECT
    src.customer_id,
    src.account_id,
    src.amount,
    src.status,
    src.txn_date
FROM finance_db.source_customer src
LEFT JOIN finance_db.target_customer tgt
    ON src.customer_id = tgt.customer_id
    AND src.account_id = tgt.account_id
WHERE tgt.customer_id IS NULL;
