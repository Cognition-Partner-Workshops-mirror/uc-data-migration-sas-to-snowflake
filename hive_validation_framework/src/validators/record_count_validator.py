"""
Record Count Validator
=======================
Validates that source and target tables have matching record counts.
Reports count discrepancies with percentage difference calculations.
"""

import logging
from typing import Any, Dict, List
from pathlib import Path

from src.beeline_executor import BeelineExecutor

logger = logging.getLogger(__name__)


class RecordCountValidator:
    """Compares record counts between source and target Hive tables."""

    def __init__(self, executor: BeelineExecutor, sql_dir: str):
        """
        Initialize with Beeline executor and path to SQL template directory.

        Args:
            executor: BeelineExecutor instance for running queries
            sql_dir: Path to directory containing SQL template files
        """
        self.executor = executor
        self.sql_dir = Path(sql_dir)

    def validate(self, validation_config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute record count comparison between source and target tables.

        Args:
            validation_config: Dict containing source/target table details and filters

        Returns:
            Dict with validation results including:
                - validation_name: Name of the validation
                - validation_type: "record_count"
                - source_count: Number of records in source
                - target_count: Number of records in target
                - count_difference: Absolute difference
                - percentage_difference: Percentage difference
                - status: "PASS" or "FAIL"
                - details: Human-readable summary
        """
        validation_name = validation_config.get("name", "unknown")
        logger.info("Starting record count validation: %s", validation_name)

        # Load and populate SQL template
        sql = self._build_sql(validation_config)

        # Execute the count query through Beeline
        results = self.executor.execute_query(sql)

        # Parse results into source and target counts
        source_count, target_count = self._parse_counts(results)

        # Calculate difference metrics
        count_diff = abs(source_count - target_count)
        pct_diff = (
            (count_diff / source_count * 100) if source_count > 0 else 0.0
        )

        # Determine pass/fail status
        status = "PASS" if count_diff == 0 else "FAIL"

        result = {
            "validation_name": validation_name,
            "validation_type": "record_count",
            "source_count": source_count,
            "target_count": target_count,
            "count_difference": count_diff,
            "percentage_difference": round(pct_diff, 4),
            "status": status,
            "details": (
                f"Source: {source_count:,} rows, Target: {target_count:,} rows, "
                f"Difference: {count_diff:,} ({pct_diff:.4f}%)"
            ),
        }

        logger.info(
            "Record count validation [%s]: %s - %s",
            validation_name,
            status,
            result["details"],
        )
        return result

    def _build_sql(self, validation_config: Dict[str, Any]) -> str:
        """
        Load the record_count.sql template and substitute placeholders
        with actual table names and filter conditions.

        Args:
            validation_config: Validation parameters from config

        Returns:
            Populated SQL query string
        """
        sql_template_path = self.sql_dir / "record_count.sql"
        with open(sql_template_path, "r", encoding="utf-8") as f:
            sql_template = f.read()

        source = validation_config["source"]
        target = validation_config["target"]

        # Build filter clauses (prepend AND if filter is specified)
        source_filter = f"AND {source['filter']}" if source.get("filter") else ""
        target_filter = f"AND {target['filter']}" if target.get("filter") else ""

        # Substitute all placeholders in the SQL template
        sql = sql_template.format(
            source_db=source["database"],
            source_table=source["table"],
            target_db=target["database"],
            target_table=target["table"],
            source_filter=source_filter,
            target_filter=target_filter,
        )

        return sql

    def _parse_counts(self, results: List[Dict[str, str]]) -> tuple:
        """
        Extract source and target counts from query results.

        Args:
            results: Parsed Beeline output rows

        Returns:
            Tuple of (source_count, target_count)
        """
        source_count = 0
        target_count = 0

        for row in results:
            table_type = row.get("table_type", "").strip().upper()
            count_value = int(row.get("record_count", "0").strip())

            if table_type == "SOURCE":
                source_count = count_value
            elif table_type == "TARGET":
                target_count = count_value

        return source_count, target_count
