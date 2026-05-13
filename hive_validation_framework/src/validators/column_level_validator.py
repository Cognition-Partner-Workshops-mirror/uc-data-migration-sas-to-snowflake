"""
Column-Level Validator
=======================
For records that match on key columns, compares individual column values
between source and target tables. Identifies specific columns where
values differ and reports detailed mismatch information.
"""

import logging
from typing import Any, Dict, List
from pathlib import Path

from src.beeline_executor import BeelineExecutor

logger = logging.getLogger(__name__)


class ColumnLevelValidator:
    """Validates column-level data accuracy between matched source/target records."""

    def __init__(self, executor: BeelineExecutor, sql_dir: str):
        """
        Initialize with Beeline executor and SQL template directory path.

        Args:
            executor: BeelineExecutor instance for running queries
            sql_dir: Path to directory containing SQL template files
        """
        self.executor = executor
        self.sql_dir = Path(sql_dir)

    def validate(self, validation_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute column-level comparison for matched records.
        Identifies columns where source and target values differ.

        Args:
            validation_config: Dict with source/target details, key_columns,
                             compare_columns, and tolerance settings

        Returns:
            Dict with validation results including:
                - validation_name: Name of the validation
                - validation_type: "column_level"
                - mismatched_record_count: Number of records with mismatches
                - mismatched_columns: Dict of column -> mismatch count
                - mismatch_records: List of detailed mismatch rows
                - status: "PASS" or "FAIL"
                - details: Human-readable summary
        """
        validation_name = validation_config.get("name", "unknown")
        logger.info("Starting column-level validation: %s", validation_name)

        # Build and execute the column comparison query
        sql = self._build_sql(validation_config)
        results = self.executor.execute_query(sql)

        # Analyze mismatches by column
        key_columns = validation_config.get("key_columns", [])
        compare_columns = validation_config.get("compare_columns", [])
        mismatched_columns = self._analyze_column_mismatches(
            results, compare_columns
        )

        mismatched_record_count = len(results)
        status = "PASS" if mismatched_record_count == 0 else "FAIL"

        # Build summary of which columns have mismatches
        column_summary = ", ".join(
            [f"{col}: {count}" for col, count in mismatched_columns.items() if count > 0]
        ) or "None"

        result = {
            "validation_name": validation_name,
            "validation_type": "column_level",
            "mismatched_record_count": mismatched_record_count,
            "mismatched_columns": mismatched_columns,
            "mismatch_records": results,
            "status": status,
            "details": (
                f"Records with mismatches: {mismatched_record_count:,}, "
                f"Column mismatches: {column_summary}"
            ),
        }

        logger.info(
            "Column-level validation [%s]: %s - %s",
            validation_name,
            status,
            result["details"],
        )
        return result

    def _build_sql(self, validation_config: Dict[str, Any]) -> str:
        """
        Load the column_level_mismatch.sql template and populate with
        table names, key columns, comparison columns, and filter logic.

        Args:
            validation_config: Validation parameters from config

        Returns:
            Populated SQL query string
        """
        sql_template_path = self.sql_dir / "column_level_mismatch.sql"
        with open(sql_template_path, "r", encoding="utf-8") as f:
            sql_template = f.read()

        source = validation_config["source"]
        target = validation_config["target"]
        key_columns = validation_config.get("key_columns", [])
        compare_columns = validation_config.get("compare_columns", [])
        case_insensitive = validation_config.get("case_insensitive", False)

        # Build key column SELECT with source alias
        key_columns_select = ", ".join([f"src.{col}" for col in key_columns])

        # Build JOIN condition on key columns
        key_join_condition = " AND ".join(
            [f"src.{col} = tgt.{col}" for col in key_columns]
        )

        # Build column comparison SELECT (shows both source and target values)
        column_comparison_select = self._build_comparison_select(
            compare_columns, case_insensitive
        )

        # Build WHERE clause for detecting any column difference
        column_comparison_clause = self._build_comparison_clause(
            compare_columns, case_insensitive
        )

        # Build aliased filter clauses for JOIN context
        source_filter = (
            f"AND src.{source['filter'].split(' ', 1)[0]} "
            if source.get("filter")
            else ""
        )
        # Use full filter with table alias prefix
        source_filter_aliased = (
            f"AND {self._alias_filter(source['filter'], 'src')}"
            if source.get("filter")
            else ""
        )
        target_filter_aliased = (
            f"AND {self._alias_filter(target['filter'], 'tgt')}"
            if target.get("filter")
            else ""
        )

        # Substitute placeholders in template
        sql = sql_template.format(
            source_db=source["database"],
            source_table=source["table"],
            target_db=target["database"],
            target_table=target["table"],
            key_columns_select=key_columns_select,
            key_join_condition=key_join_condition,
            column_comparison_select=column_comparison_select,
            column_comparison_clause=column_comparison_clause,
            source_filter_aliased=source_filter_aliased,
            target_filter_aliased=target_filter_aliased,
        )

        return sql

    def _build_comparison_select(
        self, compare_columns: List[str], case_insensitive: bool
    ) -> str:
        """
        Build SELECT expressions that show source and target values side-by-side
        for each comparison column.

        Args:
            compare_columns: List of column names to compare
            case_insensitive: Whether to apply case-insensitive comparison

        Returns:
            SQL SELECT fragment for comparison columns
        """
        select_parts = []
        for col in compare_columns:
            select_parts.append(f"src.{col} AS src_{col}")
            select_parts.append(f"tgt.{col} AS tgt_{col}")
        return ", ".join(select_parts)

    def _build_comparison_clause(
        self, compare_columns: List[str], case_insensitive: bool
    ) -> str:
        """
        Build WHERE clause conditions that detect value differences
        between source and target columns. Handles NULL comparisons safely.

        Args:
            compare_columns: List of column names to compare
            case_insensitive: Whether to use case-insensitive comparison

        Returns:
            SQL WHERE clause fragment (conditions joined with OR)
        """
        conditions = []
        for col in compare_columns:
            if case_insensitive:
                # Case-insensitive comparison using UPPER()
                condition = (
                    f"(COALESCE(UPPER(CAST(src.{col} AS STRING)), '') "
                    f"!= COALESCE(UPPER(CAST(tgt.{col} AS STRING)), ''))"
                )
            else:
                # Standard comparison with NULL-safe handling
                condition = (
                    f"(COALESCE(CAST(src.{col} AS STRING), '') "
                    f"!= COALESCE(CAST(tgt.{col} AS STRING), ''))"
                )
            conditions.append(condition)

        return "\n        OR ".join(conditions)

    @staticmethod
    def _alias_filter(filter_expr: str, alias: str) -> str:
        """
        Prefix column references in a filter expression with a table alias.
        Simple implementation that prefixes the first token if it looks like a column.

        Args:
            filter_expr: Filter expression (e.g., "load_date = '2024-01-01'")
            alias: Table alias to prepend (e.g., "src" or "tgt")

        Returns:
            Aliased filter expression (e.g., "src.load_date = '2024-01-01'")
        """
        if not filter_expr:
            return ""
        # Add alias prefix to column name (first token before operator)
        parts = filter_expr.strip().split(" ", 1)
        if len(parts) >= 2:
            return f"{alias}.{parts[0]} {parts[1]}"
        return f"{alias}.{filter_expr}"

    def _analyze_column_mismatches(
        self, results: List[Dict[str, str]], compare_columns: List[str]
    ) -> Dict[str, int]:
        """
        Count mismatches per column from the result set.
        Each result row has src_<col> and tgt_<col> pairs.

        Args:
            results: Query result rows with source/target column value pairs
            compare_columns: List of columns being compared

        Returns:
            Dict mapping column name to number of mismatches found
        """
        mismatch_counts = {col: 0 for col in compare_columns}

        for row in results:
            for col in compare_columns:
                src_val = row.get(f"src_{col}", "")
                tgt_val = row.get(f"tgt_{col}", "")
                if src_val != tgt_val:
                    mismatch_counts[col] += 1

        return mismatch_counts
