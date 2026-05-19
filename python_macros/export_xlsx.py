"""
Python translation of SAS %export_xlsx macro.

SAS Original: ts-sas-legacy-codebase/Macro/export_xlsx.sas
Purpose: Export a DataFrame to an XLSX (Excel) file. This is a wrapper
         around %export_dbms in SAS; here it wraps pandas to_excel().

SAS Constructs Mapped:
  - PROC EXPORT with DBMS=XLSX -> pandas DataFrame.to_excel()
  - DATA= with dataset options -> pre-filtered DataFrame
  - PATH= (quoted physical path or fileref) -> output file path
  - REPLACE= option -> overwrite check
  - LABEL= option -> use column labels as headers
  - .bak file cleanup (SAS PROC EXPORT artifact) -> not needed in Python
"""

import os
import pandas as pd
from typing import Optional, Dict


def export_xlsx(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    labels: Optional[Dict[str, str]] = None,
    sheet_name: str = "Sheet1",
) -> str:
    """Export a DataFrame to an XLSX (Excel) file.

    Args:
        data: Input DataFrame to export (DATA= in SAS).
        path: Output file path. If a directory, filename defaults to
              'output.xlsx' (PATH= in SAS).
        replace: If True, overwrite existing file (REPLACE= in SAS).
        label: If True, use labels dict for column headers (LABEL= in SAS).
        labels: Dict mapping column names to display labels.
        sheet_name: Excel sheet name (default 'Sheet1').

    Returns:
        The resolved output file path.

    Raises:
        FileExistsError: If file exists and replace=False.
        FileNotFoundError: If the output directory does not exist.
    """
    # Resolve directory vs file path
    if os.path.isdir(path):
        path = os.path.join(path, "output.xlsx")
    else:
        parent_dir = os.path.dirname(path)
        if parent_dir and not os.path.isdir(parent_dir):
            raise FileNotFoundError(
                f"The directory '{parent_dir}' does not exist. No output created."
            )

    # Ensure .xlsx extension
    if not path.lower().endswith(".xlsx"):
        path += ".xlsx"

    # Check if file exists and replace is not set
    if os.path.exists(path) and not replace:
        raise FileExistsError(
            f"'{path}' already exists. Specify replace=True to overwrite."
        )

    # Prepare column headers using labels if requested
    header_names = None
    if label and labels:
        header_names = [labels.get(col, col) for col in data.columns]

    # Export to Excel
    df_out = data.copy()
    if header_names:
        df_out.columns = header_names

    df_out.to_excel(path, index=False, sheet_name=sheet_name)

    return path
