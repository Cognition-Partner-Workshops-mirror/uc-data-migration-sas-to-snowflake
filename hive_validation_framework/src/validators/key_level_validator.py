"""
Key-Level Validator
====================
Identifies records that exist in one table but not the other,
based on primary key column comparisons. Reports orphan records
in both source-only and target-only categories.
"""

import logging
from typing import Any, Dict, List
from pathlib import Path

from src.beeline_executor import BeelineExecutor

logger = logging.getLogger(__name__)


class KeyLevelValidator:
    """Validates key-level record matching between source and target tables."""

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
        Execute key-level mismatch detection between source and target.
        Finds records present in source but missing from target and vice versa.

        Args:
            validation_config: Dict with source/target details and key_columns

        Returns:
            Dict with validation results including:
                - validation_name: Name of the validation
                - validation_type: "key_level"
                - source_only_count: Records only in source
                - target_only_count: Records only in target
                - source_only_records: List of orphan source key values
                - target_only_records: List of orphan target key values
                - status: "PASS" or "FAIL"
                - details: Human-readable summary
        """
        validation_name = validation_config.get("name", "unknown")
        logger.info("Starting key-level validation: %s", validation_name)

        # Build and execute the key mismatch query
        sql = self._build_sql(validation_config)
        results = self.executor.execute_query(sql)

        # Separate results into source-only and target-only mismatches
        source_only_records = []
        target_only_records = []

        for row in results:
            mismatch_type = row.get("mismatch_type", "").strip().upper()
            if mismatch_type == "SOURCE_ONLY":
                source_only_records.append(row)
            elif mismatch_type == "TARGET_ONLY":
                target_only_records.append(row)

        source_only_count = len(source_only_records)
        target_only_count = len(target_only_records)
        total_mismatches = source_only_count + target_only_count

        # Determine pass/fail status
        status = "PASS" if total_mismatches == 0 else "FAIL"

        result = {
            "validation_name": validation_name,
            "validation_type": "key_level",
            "source_only_count": source_only_count,
            "target_only_count": target_only_count,
            "source_only_records": source_only_records,
            "target_only_records": target_only_records,
            "total_mismatches": total_mismatches,
            "status": status,
            "details": (
                f"Source-only: {source_only_count:,} records, "
                f"Target-only: {target_only_count:,} records, "
                f"Total key mismatches: {total_mismatches:,}"
            ),
        }

        logger.info(
            "Key-level validation [%s]: %s - %s",
            validation_name,
            status,
            result["details"],
        )
        return result

    def _build_sql(self, validation_config: Dict[str, Any]) -> str:
        """
        Load the key_level_mismatch.sql template and populate placeholders
        with table names, key columns, and filter conditions.

        Args:
            validation_config: Validation parameters from config

        Returns:
            Populated SQL query string
        """
        sql_template_path = self.sql_dir / "key_level_mismatch.sql"
        with open(sql_template_path, "r", encoding="utf-8") as f:
            sql_template = f.read()

        source = validation_config["source"]
        target = validation_config["target"]
        key_columns = validation_config.get("key_columns", [])

        # Build key column SELECT expressions for source alias
        key_columns_select = ", ".join([f"src.{col}" for col in key_columns])
        # Build key column SELECT expressions for target alias
        key_columns_select_tgt = ", ".join([f"tgt.{col}" for col in key_columns])

        # Build JOIN condition on key columns (src.col = tgt.col AND ...)
        key_join_condition = " AND ".join(
            [f"src.{col} = tgt.{col}" for col in key_columns]
        )

        # Build filter clauses
        source_filter = f"AND {source['filter']}" if source.get("filter") else ""
        target_filter = f"AND {target['filter']}" if target.get("filter") else ""

        # Substitute placeholders in template
        sql = sql_template.format(
            source_db=source["database"],
            source_table=source["table"],
            target_db=target["database"],
            target_table=target["table"],
            key_columns_select=key_columns_select,
            key_columns_select_tgt=key_columns_select_tgt,
            key_join_condition=key_join_condition,
            source_filter=source_filter,
            target_filter=target_filter,
        )

        return sql
