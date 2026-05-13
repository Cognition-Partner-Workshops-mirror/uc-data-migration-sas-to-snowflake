-- ============================================================================
-- Source Count Query
-- Returns the total record count from the source table.
-- Used to validate data completeness before migration comparison.
-- ============================================================================

SELECT
    COUNT(*) AS source_record_count
FROM finance_db.source_customer
WHERE 1=1
    {source_filter};
