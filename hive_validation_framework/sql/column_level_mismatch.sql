-- ============================================================================
-- Column-Level Mismatch Query
-- For records that exist in both source and target (matched by key columns),
-- identifies column-level value differences.
-- Placeholders {source_db}, {source_table}, {target_db}, {target_table},
-- {key_columns}, {compare_columns}, {source_filter}, {target_filter},
-- {key_join_condition}, {column_comparison_clause} are replaced at runtime.
-- ============================================================================

SELECT
    {key_columns_select},
    {column_comparison_select}
FROM {source_db}.{source_table} src
INNER JOIN {target_db}.{target_table} tgt
    ON {key_join_condition}
WHERE 1=1
    {source_filter_aliased}
    {target_filter_aliased}
    AND (
        {column_comparison_clause}
    );
