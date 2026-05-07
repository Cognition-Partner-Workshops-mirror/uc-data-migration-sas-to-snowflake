"""
Python equivalent of SAS %export_xlsx macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/export_xlsx.sas
Purpose: Export a SAS dataset to an XLSX (Excel) file. Wrapper around
         %export_dbms with DBMS=XLSX.

SAS constructs translated:
  - PROC EXPORT with DBMS=XLSX -> pandas/openpyxl .to_excel()
  - LABEL option -> use column labels as header names
  - REPLACE option -> overwrite check
  - .bak file cleanup -> not needed in Python (no backup files)
"""

import os
import pandas as pd
from typing import Optional


def export_xlsx(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    labels: Optional[dict] = None,
) -> str:
    """
    Export a DataFrame to an XLSX (Excel) file.

    Mirrors the SAS %export_xlsx macro which wraps %export_dbms
    to write a SAS dataset as an Excel spreadsheet.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset to export. Equivalent to DATA= parameter.
    path : str
        Output file path or directory. If a directory, the filename
        defaults to 'output.xlsx'. Equivalent to PATH= parameter.
    replace : bool, default False
        If True, overwrite existing file. If False and file exists,
        raises FileExistsError. Equivalent to REPLACE= parameter.
    label : bool, default False
        If True, use labels dict as column headers instead of names.
        Equivalent to LABEL= parameter.
    labels : dict, optional
        Mapping of column names to labels. Used when label=True.
        Simulates SAS dataset variable labels.

    Returns
    -------
    str
        The full path of the output file created.

    Raises
    ------
    FileExistsError
        If file exists and replace=False.
    FileNotFoundError
        If the output directory does not exist.
    """
    # Determine output file path
    if os.path.isdir(path):
        filepath = os.path.join(path, "output.xlsx")
    else:
        filepath = path
        # Ensure parent directory exists
        parent_dir = os.path.dirname(filepath)
        if parent_dir and not os.path.isdir(parent_dir):
            raise FileNotFoundError(
                f"The directory '{parent_dir}' does not exist. No output created."
            )

    # Check if file exists and REPLACE behavior
    if os.path.exists(filepath) and not replace:
        raise FileExistsError(
            f"'{filepath}' already exists. Specify replace=True to overwrite."
        )

    # Determine header: use labels if label=True
    if label and labels:
        # Rename columns to labels for the export
        export_df = data.rename(
            columns={col: labels.get(col, col) for col in data.columns}
        )
    else:
        export_df = data

    # Write XLSX (mirrors PROC EXPORT DBMS=XLSX)
    export_df.to_excel(filepath, index=False, engine="openpyxl")

    return filepath
