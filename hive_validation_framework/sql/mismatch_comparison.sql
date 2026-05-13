-- ============================================================================
-- Mismatch Comparison Query (Column-Level)
-- For records that exist in both source and target (matched by key columns),
-- identifies rows where column values differ between source and target.
-- Reports source and target values side-by-side for each mismatched record.
-- ============================================================================

SELECT
    src.customer_id,
    src.account_id,
    src.amount      AS src_amount,
    tgt.amount      AS tgt_amount,
    src.status      AS src_status,
    tgt.status      AS tgt_status,
    src.txn_date    AS src_txn_date,
    tgt.txn_date    AS tgt_txn_date
FROM finance_db.source_customer src
INNER JOIN finance_db.target_customer tgt
    ON src.customer_id = tgt.customer_id
    AND src.account_id = tgt.account_id
WHERE
    -- Detect any column-level value difference (NULL-safe comparison)
    COALESCE(CAST(src.amount AS STRING), '') != COALESCE(CAST(tgt.amount AS STRING), '')
    OR COALESCE(CAST(src.status AS STRING), '') != COALESCE(CAST(tgt.status AS STRING), '')
    OR COALESCE(CAST(src.txn_date AS STRING), '') != COALESCE(CAST(tgt.txn_date AS STRING), '');
