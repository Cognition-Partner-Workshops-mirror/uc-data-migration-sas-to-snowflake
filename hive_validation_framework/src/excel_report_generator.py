"""
Excel Report Generator Module
===============================
Generates a structured Excel validation report using pandas and openpyxl.
The report contains separate sheets for:
  - Summary (validation status, counts, timestamp)
  - Source Count
  - Target Count
  - Mismatch Rows (column-level value differences)
  - Missing Rows (in source but not in target)
  - Extra Rows (in target but not in source)

Usage:
    from src.excel_report_generator import generate_validation_report

    report_path = generate_validation_report(
        source_count=150000,
        target_count=149985,
        mismatch_rows=mismatch_df,
        missing_rows=missing_df,
        extra_rows=extra_df,
        output_dir="reports",
    )
"""

import logging
from datetime import datetime
from typing import Optional
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

logger = logging.getLogger(__name__)

# Styling constants for the Excel report
HEADER_FONT = Font(bold=True, color="FFFFFF", size=11)
HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
PASS_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
FAIL_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
PASS_FONT = Font(bold=True, color="006100")
FAIL_FONT = Font(bold=True, color="9C0006")
THIN_BORDER = Border(
    left=Side(style="thin"),
    right=Side(style="thin"),
    top=Side(style="thin"),
    bottom=Side(style="thin"),
)


def generate_validation_report(
    source_count: int,
    target_count: int,
    mismatch_rows: Optional[pd.DataFrame] = None,
    missing_rows: Optional[pd.DataFrame] = None,
    extra_rows: Optional[pd.DataFrame] = None,
    output_dir: str = "reports",
    report_name: str = "finance_customer_validation",
) -> str:
    """
    Generate a comprehensive Excel validation report with all validation results.

    Args:
        source_count: Total number of records in source table
        target_count: Total number of records in target table
        mismatch_rows: DataFrame of column-level mismatch records (or None if no mismatches)
        missing_rows: DataFrame of records in source but not target (or None)
        extra_rows: DataFrame of records in target but not source (or None)
        output_dir: Directory to save the report file
        report_name: Base name for the report file

    Returns:
        Absolute path to the generated Excel report file
    """
    # Ensure DataFrames are initialized (empty if None)
    if mismatch_rows is None:
        mismatch_rows = pd.DataFrame()
    if missing_rows is None:
        missing_rows = pd.DataFrame()
    if extra_rows is None:
        extra_rows = pd.DataFrame()

    # Generate report filename with execution timestamp
    execution_timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    report_filename = f"{report_name}_{execution_timestamp}.xlsx"
    report_filepath = output_path / report_filename

    logger.info("Generating Excel validation report: %s", report_filepath)

    # Determine overall validation status based on results
    validation_status = _determine_validation_status(
        source_count, target_count, mismatch_rows, missing_rows, extra_rows
    )

    # Write all sheets to the Excel workbook
    with pd.ExcelWriter(str(report_filepath), engine="openpyxl") as writer:
        # Sheet 1: Summary with validation status and counts
        _write_summary_sheet(
            writer, source_count, target_count,
            mismatch_rows, missing_rows, extra_rows,
            validation_status, execution_timestamp,
        )

        # Sheet 2: Source Count details
        _write_count_sheet(writer, "Source_Count", source_count, "finance_db.source_customer")

        # Sheet 3: Target Count details
        _write_count_sheet(writer, "Target_Count", target_count, "finance_db.target_customer")

        # Sheet 4: Mismatch Rows (column-level value differences)
        _write_data_sheet(writer, "Mismatch_Rows", mismatch_rows, "Column-level value mismatches")

        # Sheet 5: Missing Rows (source only)
        _write_data_sheet(writer, "Missing_Rows", missing_rows, "Records in source but not in target")

        # Sheet 6: Extra Rows (target only)
        _write_data_sheet(writer, "Extra_Rows", extra_rows, "Records in target but not in source")

    # Apply formatting after writing data
    _apply_formatting(str(report_filepath))

    logger.info("Report generated successfully: %s", report_filepath)
    logger.info(
        "Validation Status: %s | Source: %d | Target: %d | Mismatches: %d | Missing: %d | Extra: %d",
        validation_status, source_count, target_count,
        len(mismatch_rows), len(missing_rows), len(extra_rows),
    )

    return str(report_filepath.resolve())


def _determine_validation_status(
    source_count: int,
    target_count: int,
    mismatch_rows: pd.DataFrame,
    missing_rows: pd.DataFrame,
    extra_rows: pd.DataFrame,
) -> str:
    """
    Determine overall validation status based on all checks.
    Returns PASS only if counts match and no mismatches/missing/extra records exist.

    Args:
        source_count: Source table record count
        target_count: Target table record count
        mismatch_rows: DataFrame of mismatched records
        missing_rows: DataFrame of missing records
        extra_rows: DataFrame of extra records

    Returns:
        "PASS" if all validations pass, "FAIL" otherwise
    """
    # Check count match
    if source_count != target_count:
        return "FAIL"

    # Check for any data-level issues
    if len(mismatch_rows) > 0 or len(missing_rows) > 0 or len(extra_rows) > 0:
        return "FAIL"

    return "PASS"


def _write_summary_sheet(
    writer: pd.ExcelWriter,
    source_count: int,
    target_count: int,
    mismatch_rows: pd.DataFrame,
    missing_rows: pd.DataFrame,
    extra_rows: pd.DataFrame,
    validation_status: str,
    execution_timestamp: str,
) -> None:
    """
    Write the Summary sheet with overall validation status, execution timestamp,
    counts, and mismatch statistics.

    Args:
        writer: ExcelWriter instance
        source_count: Source record count
        target_count: Target record count
        mismatch_rows: DataFrame of mismatches
        missing_rows: DataFrame of missing records
        extra_rows: DataFrame of extra records
        validation_status: Overall PASS/FAIL status
        execution_timestamp: Formatted timestamp of execution
    """
    # Calculate count difference
    count_difference = source_count - target_count
    count_match_status = "PASS" if count_difference == 0 else "FAIL"
    mismatch_status = "PASS" if len(mismatch_rows) == 0 else "FAIL"
    missing_status = "PASS" if len(missing_rows) == 0 else "FAIL"
    extra_status = "PASS" if len(extra_rows) == 0 else "FAIL"

    # Build summary data as a structured table
    summary_data = {
        "Metric": [
            "Execution Timestamp",
            "Source Table",
            "Target Table",
            "Overall Validation Status",
            "",
            "Source Record Count",
            "Target Record Count",
            "Count Difference",
            "Count Match Status",
            "",
            "Mismatch Rows (Column Differences)",
            "Mismatch Status",
            "",
            "Missing Rows (Source Only)",
            "Missing Status",
            "",
            "Extra Rows (Target Only)",
            "Extra Status",
        ],
        "Value": [
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "finance_db.source_customer",
            "finance_db.target_customer",
            validation_status,
            "",
            f"{source_count:,}",
            f"{target_count:,}",
            f"{count_difference:,}",
            count_match_status,
            "",
            f"{len(mismatch_rows):,}",
            mismatch_status,
            "",
            f"{len(missing_rows):,}",
            missing_status,
            "",
            f"{len(extra_rows):,}",
            extra_status,
        ],
    }

    df_summary = pd.DataFrame(summary_data)
    df_summary.to_excel(writer, sheet_name="Summary", index=False, startrow=1)

    # Add title row
    worksheet = writer.sheets["Summary"]
    worksheet.cell(row=1, column=1, value="Hive Validation Report - Summary")

    logger.debug("Summary sheet written")


def _write_count_sheet(
    writer: pd.ExcelWriter,
    sheet_name: str,
    count: int,
    table_name: str,
) -> None:
    """
    Write a count details sheet showing the record count for a single table.

    Args:
        writer: ExcelWriter instance
        sheet_name: Name of the sheet to create
        count: Record count value
        table_name: Fully qualified table name
    """
    count_data = {
        "Table": [table_name],
        "Record Count": [count],
        "Execution Timestamp": [datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
    }

    df_count = pd.DataFrame(count_data)
    df_count.to_excel(writer, sheet_name=sheet_name, index=False)
    logger.debug("%s sheet written: %d records", sheet_name, count)


def _write_data_sheet(
    writer: pd.ExcelWriter,
    sheet_name: str,
    data: pd.DataFrame,
    description: str,
    max_rows: int = 100000,
) -> None:
    """
    Write a data sheet containing mismatch/missing/extra row details.
    Includes a description header and limits output to max_rows.

    Args:
        writer: ExcelWriter instance
        sheet_name: Name of the sheet to create
        data: DataFrame with the records to write
        description: Description text added as header
        max_rows: Maximum number of data rows to write
    """
    if data.empty:
        # Write a message indicating no records found
        empty_data = {"Status": ["No records found"], "Description": [description]}
        df_empty = pd.DataFrame(empty_data)
        df_empty.to_excel(writer, sheet_name=sheet_name, index=False, startrow=1)
    else:
        # Limit rows if dataset is very large
        row_count = len(data)
        if row_count > max_rows:
            logger.warning(
                "%s: Truncating output from %d to %d rows",
                sheet_name, row_count, max_rows,
            )
            data = data.head(max_rows)

        # Write data starting at row 2 (row 1 reserved for description)
        data.to_excel(writer, sheet_name=sheet_name, index=False, startrow=1)

    # Add description in first row
    worksheet = writer.sheets[sheet_name]
    worksheet.cell(row=1, column=1, value=f"{description} | Count: {len(data):,}")

    logger.debug("%s sheet written: %d rows", sheet_name, len(data))


def _apply_formatting(report_filepath: str) -> None:
    """
    Apply professional formatting to the generated Excel report.
    Adds header styling, column auto-width, borders, and conditional
    formatting for PASS/FAIL status cells.

    Args:
        report_filepath: Path to the existing Excel file to format
    """
    wb = load_workbook(report_filepath)

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]

        # Auto-fit column widths based on content
        for column_cells in ws.columns:
            max_length = 0
            column_letter = get_column_letter(column_cells[0].column)
            for cell in column_cells:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))
            adjusted_width = min(max_length + 4, 50)
            ws.column_dimensions[column_letter].width = adjusted_width

        # Apply header formatting to first data row (row 2, since row 1 is title/description)
        header_row = 2
        for cell in ws[header_row]:
            if cell.value:
                cell.font = HEADER_FONT
                cell.fill = HEADER_FILL
                cell.alignment = Alignment(horizontal="center")
                cell.border = THIN_BORDER

        # Apply PASS/FAIL conditional formatting to Summary sheet
        if sheet_name == "Summary":
            for row in ws.iter_rows(min_row=3, max_row=ws.max_row):
                for cell in row:
                    if cell.value == "PASS":
                        cell.font = PASS_FONT
                        cell.fill = PASS_FILL
                    elif cell.value == "FAIL":
                        cell.font = FAIL_FONT
                        cell.fill = FAIL_FILL

        # Apply title formatting to row 1
        title_cell = ws.cell(row=1, column=1)
        if title_cell.value:
            title_cell.font = Font(bold=True, size=13)

    wb.save(report_filepath)
    logger.debug("Formatting applied to report: %s", report_filepath)


# ---------------------------------------------------------------------------
# Standalone execution for testing report generation
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    """
    Example usage demonstrating report generation with sample data.
    Run directly: python -m src.excel_report_generator
    """
    import logging
    logging.basicConfig(level=logging.INFO)

    # Sample data simulating validation results
    sample_mismatch = pd.DataFrame({
        "customer_id": [101, 102, 103],
        "account_id": [2001, 2002, 2003],
        "src_amount": [1500.00, 2300.50, 890.25],
        "tgt_amount": [1500.01, 2300.50, 891.00],
        "src_status": ["ACTIVE", "ACTIVE", "CLOSED"],
        "tgt_status": ["ACTIVE", "ACTIVE", "ACTIVE"],
        "src_txn_date": ["2024-01-15", "2024-01-16", "2024-01-17"],
        "tgt_txn_date": ["2024-01-15", "2024-01-16", "2024-01-17"],
    })

    sample_missing = pd.DataFrame({
        "customer_id": [201, 202],
        "account_id": [3001, 3002],
        "amount": [5000.00, 7500.00],
        "status": ["ACTIVE", "PENDING"],
        "txn_date": ["2024-01-10", "2024-01-11"],
    })

    sample_extra = pd.DataFrame({
        "customer_id": [301],
        "account_id": [4001],
        "amount": [3200.00],
        "status": ["ACTIVE"],
        "txn_date": ["2024-01-20"],
    })

    # Generate the report
    report_path = generate_validation_report(
        source_count=150000,
        target_count=149997,
        mismatch_rows=sample_mismatch,
        missing_rows=sample_missing,
        extra_rows=sample_extra,
        output_dir="reports",
        report_name="finance_customer_validation",
    )

    print(f"Report generated at: {report_path}")
