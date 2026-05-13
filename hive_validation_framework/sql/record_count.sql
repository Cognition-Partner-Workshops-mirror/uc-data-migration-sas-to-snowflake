-- ============================================================================
-- Record Count Validation Query
-- Compares row counts between source and target tables.
-- Placeholders {source_db}, {source_table}, {target_db}, {target_table},
-- {source_filter}, and {target_filter} are replaced at runtime.
-- ============================================================================

SELECT
    'SOURCE' AS table_type,
    '{source_db}.{source_table}' AS table_name,
    COUNT(*) AS record_count
FROM {source_db}.{source_table}
WHERE 1=1
    {source_filter}

UNION ALL

SELECT
    'TARGET' AS table_type,
    '{target_db}.{target_table}' AS table_name,
    COUNT(*) AS record_count
FROM {target_db}.{target_table}
WHERE 1=1
    {target_filter};
