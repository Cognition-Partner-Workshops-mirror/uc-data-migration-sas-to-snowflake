"""
Python equivalent of SAS %export_dbms macro (export_dbms.sas).

The SAS macro wraps PROC EXPORT to write a SAS dataset to an external file.
It supports XLSX, XLS, SPSS (.sav), and STATA (.dta) output formats, with
path/fileref resolution, directory validation, replace protection, label
renaming, and .bak file cleanup.

Translation decisions:
  - PROC EXPORT dbms=xlsx → DataFrame.to_excel(engine='openpyxl')
  - PROC EXPORT dbms=xls  → DataFrame.to_excel(engine='xlsxwriter' or openpyxl)
  - PROC EXPORT dbms=spss → not implemented (requires pyreadstat)
  - PROC EXPORT dbms=stata → DataFrame.to_stata()
  - SAS fileref concept → not applicable; paths are always filesystem paths
  - REPLACE option       → check os.path.exists() before writing
  - LABEL option         → rename columns to labels before export
  - .bak file cleanup    → not applicable (pandas doesn't create backups)
  - Directory vs file path detection mirrors SAS logic
"""

import os
import pandas as pd
from typing import Dict, Optional


# Mapping of DBMS types to file extensions (mirrors SAS export_dbms logic)
_DBMS_EXTENSIONS = {
    "xlsx": ".xlsx",
    "xls": ".xls",
    "spss": ".sav",
    "stata": ".dta",
}


def export_dbms(
    data: pd.DataFrame,
    path: str,
    dataset_name: str = "data",
    dbms: str = "xlsx",
    replace: bool = False,
    label: bool = False,
    labels: Optional[Dict[str, str]] = None,
) -> str:
    """Export a DataFrame to an external file (XLSX, XLS, SPSS, STATA).

    Mirrors SAS %export_dbms macro behavior. This is the general-purpose
    export function; use export_csv() or export_xlsx() for format-specific
    convenience wrappers.

    Parameters
    ----------
    data : pd.DataFrame
        Dataset to export (DATA= parameter).
    path : str
        Output directory or file path (PATH= parameter).
        If a directory, the filename is derived from *dataset_name* with
        the appropriate extension for the *dbms* type.
    dataset_name : str, default "data"
        Name used to generate the output filename when *path* is a directory.
    dbms : str, default "xlsx"
        Output format: "xlsx", "xls", "spss", or "stata"
        (DBMS= parameter).
    replace : bool, default False
        Whether to overwrite an existing file (REPLACE= parameter).
    label : bool, default False
        Use column labels instead of column names for the header
        (LABEL= parameter). Requires *labels* dict.
    labels : dict, optional
        Mapping of column names to label strings. Used when label=True.

    Returns
    -------
    str
        Absolute path to the created output file.

    Raises
    ------
    ValueError
        If *dbms* is not a supported format.
    FileExistsError
        If the output file exists and replace=False.
    FileNotFoundError
        If the output directory does not exist.
    """
    dbms = dbms.lower()
    if dbms not in _DBMS_EXTENSIONS:
        raise ValueError(
            f"Unsupported DBMS type '{dbms}'. "
            f"Valid values: {', '.join(_DBMS_EXTENSIONS.keys())}"
        )

    # Resolve output path (directory → auto-generate filename)
    extension = _DBMS_EXTENSIONS[dbms]
    output_path = _resolve_path(path, dataset_name, extension)

    # Validate output directory exists (mirrors SAS directory check)
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.isdir(output_dir):
        raise FileNotFoundError(
            f'The directory "{output_dir}" does not exist. No output created.'
        )

    # Check REPLACE option (mirrors SAS file-exists + REPLACE protection)
    if os.path.exists(output_path) and not replace:
        raise FileExistsError(
            f'"{output_path}" already exists. Specify replace=True to overwrite.'
        )

    # Apply LABEL option (rename columns to labels before export)
    if label and labels:
        rename_map = {col: labels.get(col, col) for col in data.columns}
        write_df = data.rename(columns=rename_map)
    else:
        write_df = data

    # Write file based on DBMS type (mirrors SAS PROC EXPORT dispatcher)
    if dbms in ("xlsx", "xls"):
        write_df.to_excel(output_path, index=False, engine="openpyxl")
    elif dbms == "stata":
        # Stata export — column names must be valid Stata identifiers
        write_df.to_stata(output_path, write_index=False)
    elif dbms == "spss":
        # SPSS export requires pyreadstat
        try:
            import pyreadstat
            pyreadstat.write_sav(write_df, output_path)
        except ImportError:
            raise ImportError(
                "pyreadstat is required for SPSS export. "
                "Install it with: pip install pyreadstat"
            )

    return output_path


def _resolve_path(path: str, dataset_name: str, extension: str) -> str:
    """Resolve output path — if directory, append dataset_name + extension."""
    if os.path.isdir(path):
        return os.path.join(path, f"{dataset_name}{extension}")
    return path
