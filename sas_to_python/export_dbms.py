"""
Python equivalent of SAS %export_dbms macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/export_dbms.sas
Purpose: Generic export wrapper for PROC EXPORT supporting multiple
         output formats: XLSX, XLS, SPSS, STATA.

SAS constructs translated:
  - PROC EXPORT DBMS=XLSX -> openpyxl .to_excel()
  - PROC EXPORT DBMS=SPSS -> pyreadstat.write_sav()
  - PROC EXPORT DBMS=STATA -> pandas .to_stata()
  - LABEL option -> column label renaming
  - REPLACE option -> file overwrite control
  - .bak file cleanup -> not applicable in Python
  - Directory vs. file path detection -> os.path logic
"""

import os
import pandas as pd
from typing import Optional


# Map SAS DBMS values to file extensions
_DBMS_EXTENSIONS = {
    "xlsx": ".xlsx",
    "xls": ".xls",
    "spss": ".sav",
    "stata": ".dta",
}


def export_dbms(
    data: pd.DataFrame,
    path: str,
    dbms: str = "xlsx",
    replace: bool = False,
    label: bool = False,
    labels: Optional[dict] = None,
) -> str:
    """
    Export a DataFrame to an external file (XLSX, XLS, SPSS, or STATA).

    Mirrors the SAS %export_dbms macro which wraps PROC EXPORT to
    support multiple output file formats.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset to export. Equivalent to DATA= parameter.
    path : str
        Output file path or directory. If a directory, filename is
        derived from 'output' + appropriate extension.
        Equivalent to PATH= parameter.
    dbms : str, default "xlsx"
        Output format: "xlsx", "xls", "spss", or "stata".
        Equivalent to DBMS= parameter.
    replace : bool, default False
        If True, overwrite existing file. If False and file exists,
        raises FileExistsError. Equivalent to REPLACE= parameter.
    label : bool, default False
        If True, use labels dict as column headers/names.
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
    ValueError
        If dbms is not a supported format.
    FileExistsError
        If file exists and replace=False.
    FileNotFoundError
        If the output directory does not exist.
    """
    dbms_lower = dbms.lower()
    if dbms_lower not in _DBMS_EXTENSIONS:
        raise ValueError(
            f"Unsupported DBMS format '{dbms}'. "
            f"Valid options: {list(_DBMS_EXTENSIONS.keys())}"
        )

    ext = _DBMS_EXTENSIONS[dbms_lower]

    # Determine output file path
    if os.path.isdir(path):
        filepath = os.path.join(path, f"output{ext}")
    else:
        filepath = path
        # If no extension provided, append the correct one
        if not os.path.splitext(filepath)[1]:
            filepath = filepath + ext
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

    # Prepare export DataFrame with labels if requested
    if label and labels:
        export_df = data.rename(
            columns={col: labels.get(col, col) for col in data.columns}
        )
    else:
        export_df = data

    # Export based on DBMS type
    if dbms_lower in ("xlsx", "xls"):
        # XLS format uses xlwt (legacy), XLSX uses openpyxl
        engine = "openpyxl" if dbms_lower == "xlsx" else "xlwt"
        export_df.to_excel(filepath, index=False, engine=engine)

    elif dbms_lower == "spss":
        # SPSS .sav format via pyreadstat
        try:
            import pyreadstat
            pyreadstat.write_sav(export_df, filepath)
        except ImportError:
            raise ImportError(
                "pyreadstat is required for SPSS export. "
                "Install with: pip install pyreadstat"
            )

    elif dbms_lower == "stata":
        # Stata .dta format via pandas
        export_df.to_stata(filepath, write_index=False)

    return filepath
