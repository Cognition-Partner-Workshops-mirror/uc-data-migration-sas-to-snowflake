-- ============================================================================
-- Extra Records Query
-- Identifies records present in TARGET but missing from SOURCE.
-- These are unexpected records that appeared in target without a source match.
-- Matched on composite key: (customer_id, account_id)
-- ============================================================================

SELECT
    tgt.customer_id,
    tgt.account_id,
    tgt.amount,
    tgt.status,
    tgt.txn_date
FROM finance_db.target_customer tgt
LEFT JOIN finance_db.source_customer src
    ON tgt.customer_id = src.customer_id
    AND tgt.account_id = src.account_id
WHERE src.customer_id IS NULL;
