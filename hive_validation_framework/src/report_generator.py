"""
Report Generator Module
========================
Generates Excel-based mismatch reports from validation results.
Creates multi-sheet workbooks with summary dashboards and detailed
mismatch data for each validation type.
"""

import logging
from datetime import datetime
from typing import Any, Dict, List
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


class ReportGenerator:
    """Generates Excel validation reports from collected results."""

    def __init__(self, reporting_config: Dict[str, Any], base_dir: str = "."):
        """
        Initialize ReportGenerator with output configuration.

        Args:
            reporting_config: Dict with output_dir, file pattern, and limits
            base_dir: Base directory for resolving relative output paths
        """
        self.output_dir = Path(base_dir) / reporting_config.get("output_dir", "reports")
        self.report_file_pattern = reporting_config.get(
            "report_file_pattern",
            "validation_report_{validation_name}_{timestamp}.xlsx",
        )
        self.max_mismatch_rows = reporting_config.get("max_mismatch_rows", 100000)
        self.include_summary = reporting_config.get("include_summary", True)
        self.include_samples = reporting_config.get("include_samples", True)
        self.sample_size = reporting_config.get("sample_size", 100)

        # Create output directory if it doesn't exist
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_report(
        self,
        validation_name: str,
        record_count_result: Dict[str, Any],
        key_level_result: Dict[str, Any],
        column_level_result: Dict[str, Any],
    ) -> str:
        """
        Generate a comprehensive Excel report for a single validation run.
        Creates separate sheets for summary, record counts, key mismatches,
        and column-level mismatches.

        Args:
            validation_name: Name identifier for this validation
            record_count_result: Results from RecordCountValidator
            key_level_result: Results from KeyLevelValidator
            column_level_result: Results from ColumnLevelValidator

        Returns:
            Absolute path to the generated Excel report file
        """
        # Generate report file name with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_filename = self.report_file_pattern.format(
            validation_name=validation_name, timestamp=timestamp
        )
        report_path = self.output_dir / report_filename

        logger.info("Generating validation report: %s", report_path)

        # Create Excel workbook with multiple sheets
        with pd.ExcelWriter(str(report_path), engine="openpyxl") as writer:
            # Sheet 1: Summary Dashboard
            if self.include_summary:
                self._write_summary_sheet(
                    writer, validation_name, record_count_result,
                    key_level_result, column_level_result
                )

            # Sheet 2: Record Count Details
            self._write_record_count_sheet(writer, record_count_result)

            # Sheet 3: Key-Level Mismatches (source-only records)
            self._write_key_mismatch_sheet(
                writer, key_level_result, "Source_Only", "source_only_records"
            )

            # Sheet 4: Key-Level Mismatches (target-only records)
            self._write_key_mismatch_sheet(
                writer, key_level_result, "Target_Only", "target_only_records"
            )

            # Sheet 5: Column-Level Mismatches
            self._write_column_mismatch_sheet(writer, column_level_result)

        logger.info("Report generated successfully: %s", report_path)
        return str(report_path)

    def _write_summary_sheet(
        self,
        writer: pd.ExcelWriter,
        validation_name: str,
        record_count_result: Dict[str, Any],
        key_level_result: Dict[str, Any],
        column_level_result: Dict[str, Any],
    ) -> None:
        """
        Write the summary dashboard sheet with overall validation status.

        Args:
            writer: ExcelWriter instance
            validation_name: Name of the validation
            record_count_result: Record count validation results
            key_level_result: Key-level validation results
            column_level_result: Column-level validation results
        """
        summary_data = {
            "Validation Name": [validation_name],
            "Run Timestamp": [datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
            "Record Count Status": [record_count_result.get("status", "N/A")],
            "Source Count": [record_count_result.get("source_count", 0)],
            "Target Count": [record_count_result.get("target_count", 0)],
            "Count Difference": [record_count_result.get("count_difference", 0)],
            "Key-Level Status": [key_level_result.get("status", "N/A")],
            "Source-Only Records": [key_level_result.get("source_only_count", 0)],
            "Target-Only Records": [key_level_result.get("target_only_count", 0)],
            "Column-Level Status": [column_level_result.get("status", "N/A")],
            "Mismatched Records": [
                column_level_result.get("mismatched_record_count", 0)
            ],
            "Overall Status": [
                self._determine_overall_status(
                    record_count_result, key_level_result, column_level_result
                )
            ],
        }

        df_summary = pd.DataFrame(summary_data).T
        df_summary.columns = ["Value"]
        df_summary.index.name = "Metric"
        df_summary.to_excel(writer, sheet_name="Summary")
        logger.debug("Summary sheet written")

    def _write_record_count_sheet(
        self, writer: pd.ExcelWriter, result: Dict[str, Any]
    ) -> None:
        """
        Write record count comparison details to a sheet.

        Args:
            writer: ExcelWriter instance
            result: Record count validation results
        """
        count_data = {
            "Table Type": ["Source", "Target", "Difference"],
            "Record Count": [
                result.get("source_count", 0),
                result.get("target_count", 0),
                result.get("count_difference", 0),
            ],
            "Status": [
                result.get("status", "N/A"),
                result.get("status", "N/A"),
                result.get("status", "N/A"),
            ],
        }

        df_counts = pd.DataFrame(count_data)
        df_counts.to_excel(writer, sheet_name="Record_Counts", index=False)
        logger.debug("Record counts sheet written")

    def _write_key_mismatch_sheet(
        self,
        writer: pd.ExcelWriter,
        result: Dict[str, Any],
        sheet_name: str,
        records_key: str,
    ) -> None:
        """
        Write key-level mismatch records to a sheet.

        Args:
            writer: ExcelWriter instance
            result: Key-level validation results
            sheet_name: Name for the Excel sheet
            records_key: Key in result dict containing the mismatch records
        """
        records = result.get(records_key, [])

        if records:
            # Limit rows to configured maximum
            limited_records = records[: self.max_mismatch_rows]
            df_mismatches = pd.DataFrame(limited_records)
            # Remove the mismatch_type column as it's implicit from sheet name
            if "mismatch_type" in df_mismatches.columns:
                df_mismatches = df_mismatches.drop(columns=["mismatch_type"])
        else:
            # Create empty DataFrame with a message
            df_mismatches = pd.DataFrame({"Message": ["No mismatches found"]})

        df_mismatches.to_excel(writer, sheet_name=sheet_name, index=False)
        logger.debug(
            "%s sheet written with %d records", sheet_name, len(records)
        )

    def _write_column_mismatch_sheet(
        self, writer: pd.ExcelWriter, result: Dict[str, Any]
    ) -> None:
        """
        Write column-level mismatch details to a sheet, showing source
        and target values side-by-side for each mismatched record.

        Args:
            writer: ExcelWriter instance
            result: Column-level validation results
        """
        records = result.get("mismatch_records", [])

        if records:
            # Limit to configured maximum rows
            limited_records = records[: self.max_mismatch_rows]
            df_mismatches = pd.DataFrame(limited_records)
        else:
            df_mismatches = pd.DataFrame(
                {"Message": ["No column-level mismatches found"]}
            )

        df_mismatches.to_excel(
            writer, sheet_name="Column_Mismatches", index=False
        )

        # Write per-column mismatch summary if available
        mismatched_columns = result.get("mismatched_columns", {})
        if mismatched_columns:
            df_col_summary = pd.DataFrame(
                [
                    {"Column": col, "Mismatch_Count": count}
                    for col, count in mismatched_columns.items()
                ]
            )
            df_col_summary.to_excel(
                writer, sheet_name="Column_Summary", index=False
            )

        logger.debug("Column mismatches sheet written with %d records", len(records))

    @staticmethod
    def _determine_overall_status(
        record_count_result: Dict[str, Any],
        key_level_result: Dict[str, Any],
        column_level_result: Dict[str, Any],
    ) -> str:
        """
        Determine overall validation status from all three validator results.
        Returns FAIL if any individual validation failed.

        Args:
            record_count_result: Record count validation results
            key_level_result: Key-level validation results
            column_level_result: Column-level validation results

        Returns:
            "PASS" if all validations passed, "FAIL" otherwise
        """
        statuses = [
            record_count_result.get("status", "FAIL"),
            key_level_result.get("status", "FAIL"),
            column_level_result.get("status", "FAIL"),
        ]
        return "PASS" if all(s == "PASS" for s in statuses) else "FAIL"
