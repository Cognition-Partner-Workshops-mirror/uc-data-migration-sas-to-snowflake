"""
Python translation of SAS %export_dbms macro.

SAS Original: ts-sas-legacy-codebase/Macro/export_dbms.sas
Purpose: Export a DataFrame to various external file formats (XLSX, XLS,
         SPSS, Stata). Unified export function wrapping PROC EXPORT.

SAS Constructs Mapped:
  - PROC EXPORT with DBMS= option -> pandas/pyreadstat export
  - DBMS=XLSX -> openpyxl via to_excel()
  - DBMS=XLS -> xlwt via to_excel() (legacy format)
  - DBMS=SPSS -> pyreadstat.write_sav()
  - DBMS=STATA -> pandas to_stata()
  - PATH= directory auto-naming -> derive filename from dataset name
  - REPLACE= option -> file existence check
  - LABEL= option -> use column labels as headers/variable labels
  - .bak file cleanup -> not needed in Python (SAS PROC EXPORT artifact)
"""

import os
import pandas as pd
from typing import Optional, Dict


# Map DBMS types to file extensions
_DBMS_EXTENSIONS = {
    "XLSX": ".xlsx",
    "XLS": ".xls",
    "SPSS": ".sav",
    "STATA": ".dta",
}


def export_dbms(
    data: pd.DataFrame,
    path: str,
    dbms: str = "XLSX",
    replace: bool = False,
    label: bool = False,
    labels: Optional[Dict[str, str]] = None,
    dataset_name: Optional[str] = None,
) -> str:
    """Export a DataFrame to an external file (XLSX, XLS, SPSS, or Stata).

    This is the main export function, equivalent to the SAS %export_dbms
    macro which wraps PROC EXPORT. The SAS %export_csv and %export_xlsx
    macros are thin wrappers around this.

    Args:
        data: Input DataFrame to export (DATA= in SAS).
        path: Output directory or file path (PATH= in SAS).
              If a directory, filename is derived from dataset_name.
        dbms: Output format - 'XLSX', 'XLS', 'SPSS', or 'STATA'
              (DBMS= in SAS). Default is 'XLSX'.
        replace: If True, overwrite existing file (REPLACE= in SAS).
        label: If True, use labels for column headers/names (LABEL= in SAS).
        labels: Dict mapping column names to display labels.
        dataset_name: Name used for auto-generated filename when path is
                      a directory (derived from SAS dataset name in original).

    Returns:
        The resolved output file path.

    Raises:
        ValueError: If dbms is not a supported format.
        FileExistsError: If file exists and replace=False.
        FileNotFoundError: If the output directory does not exist.
    """
    dbms = dbms.upper()
    if dbms not in _DBMS_EXTENSIONS:
        raise ValueError(
            f"Unsupported DBMS '{dbms}'. Must be one of: {list(_DBMS_EXTENSIONS.keys())}"
        )

    ext = _DBMS_EXTENSIONS[dbms]

    # Resolve directory vs file path
    if os.path.isdir(path):
        # Auto-generate filename from dataset_name or default
        name = dataset_name or "output"
        path = os.path.join(path, f"{name}{ext}")
    else:
        # Ensure parent directory exists
        parent_dir = os.path.dirname(path)
        if parent_dir and not os.path.isdir(parent_dir):
            raise FileNotFoundError(
                f"The directory '{parent_dir}' does not exist. No output created."
            )
        # Add extension if missing
        if not path.lower().endswith(ext):
            path += ext

    # Check if file exists and replace is not set
    if os.path.exists(path) and not replace:
        raise FileExistsError(
            f"'{path}' already exists. Specify replace=True to overwrite."
        )

    # Prepare labeled columns if requested
    df_out = data.copy()
    col_labels = {}
    if label and labels:
        col_labels = {col: labels.get(col, col) for col in data.columns}

    # Export based on DBMS type
    if dbms in ("XLSX", "XLS"):
        if col_labels:
            df_out.columns = [col_labels.get(c, c) for c in df_out.columns]
        engine = "openpyxl" if dbms == "XLSX" else "xlwt"
        df_out.to_excel(path, index=False, engine=engine)

    elif dbms == "SPSS":
        try:
            import pyreadstat
        except ImportError:
            raise ImportError(
                "pyreadstat is required for SPSS export. "
                "Install with: pip install pyreadstat"
            )
        # pyreadstat uses column_labels for SPSS variable labels
        pyreadstat.write_sav(
            df_out, path,
            column_labels=col_labels if col_labels else None
        )

    elif dbms == "STATA":
        if col_labels:
            # Stata uses variable labels set on the DataFrame
            df_out.columns = [col_labels.get(c, c) for c in df_out.columns]
        df_out.to_stata(path, write_index=False)

    return path
