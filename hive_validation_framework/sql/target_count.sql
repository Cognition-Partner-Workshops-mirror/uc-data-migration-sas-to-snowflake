-- ============================================================================
-- Target Count Query
-- Returns the total record count from the target table.
-- Used to validate data completeness after migration.
-- ============================================================================

SELECT
    COUNT(*) AS target_record_count
FROM finance_db.target_customer
WHERE 1=1
    {target_filter};
