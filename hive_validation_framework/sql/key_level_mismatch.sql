-- ============================================================================
-- Key-Level Mismatch Query
-- Identifies records present in source but missing in target (and vice versa)
-- based on primary key columns.
-- Placeholders {source_db}, {source_table}, {target_db}, {target_table},
-- {key_columns}, {source_filter}, {target_filter} are replaced at runtime.
-- ============================================================================

-- Records in SOURCE but not in TARGET (orphan source records)
SELECT
    'SOURCE_ONLY' AS mismatch_type,
    {key_columns_select}
FROM {source_db}.{source_table} src
WHERE 1=1
    {source_filter}
    AND NOT EXISTS (
        SELECT 1
        FROM {target_db}.{target_table} tgt
        WHERE 1=1
            {target_filter}
            AND {key_join_condition}
    )

UNION ALL

-- Records in TARGET but not in SOURCE (orphan target records)
SELECT
    'TARGET_ONLY' AS mismatch_type,
    {key_columns_select_tgt}
FROM {target_db}.{target_table} tgt
WHERE 1=1
    {target_filter}
    AND NOT EXISTS (
        SELECT 1
        FROM {source_db}.{source_table} src
        WHERE 1=1
            {source_filter}
            AND {key_join_condition}
    );
