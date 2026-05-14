"""
Python equivalent of SAS %export_xlsx macro (export_xlsx.sas).

The SAS macro is a wrapper around %export_dbms, which itself wraps
PROC EXPORT to write a SAS dataset to an XLSX (Excel) file.

Translation decisions:
  - PROC EXPORT dbms=xlsx → pandas DataFrame.to_excel() with openpyxl engine
  - LABEL=Y option → column labels as header (via labels dict)
  - REPLACE=N → check file existence before writing
  - PATH as directory → auto-generate filename from dataset name
  - SAS .bak file cleanup → not applicable in Python
"""

import os
import pandas as pd
from typing import Dict, Optional


def export_xlsx(
    data: pd.DataFrame,
    path: str,
    dataset_name: str = "data",
    replace: bool = False,
    label: bool = False,
    labels: Optional[Dict[str, str]] = None,
) -> str:
    """Export a DataFrame to an XLSX (Excel) file.

    Mirrors SAS %export_xlsx macro behavior (wrapper around %export_dbms
    for XLSX output).

    Parameters
    ----------
    data : pd.DataFrame
        Dataset to export (DATA= parameter).
    path : str
        Output directory or file path (PATH= parameter).
        If a directory, the filename is derived from *dataset_name*.
    dataset_name : str, default "data"
        Name used to generate the output filename when *path* is a directory.
    replace : bool, default False
        Whether to overwrite an existing file (REPLACE= parameter).
    label : bool, default False
        Use column labels instead of column names for the header row
        (LABEL= parameter). Requires *labels* dict.
    labels : dict, optional
        Mapping of column names to label strings. Used when label=True.

    Returns
    -------
    str
        Absolute path to the created XLSX file.

    Raises
    ------
    FileExistsError
        If the output file exists and replace=False.
    FileNotFoundError
        If the output directory does not exist.
    """
    # Determine output file path
    output_path = _resolve_path(path, dataset_name, extension=".xlsx")

    # Check if directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.isdir(output_dir):
        raise FileNotFoundError(
            f'The directory "{output_dir}" does not exist. No output created.'
        )

    # Check REPLACE option (mirrors SAS file-exists + REPLACE check)
    if os.path.exists(output_path) and not replace:
        raise FileExistsError(
            f'"{output_path}" already exists. Specify replace=True to overwrite.'
        )

    # Build header names (LABEL= option)
    if label and labels:
        # Rename columns to labels before writing
        rename_map = {col: labels.get(col, col) for col in data.columns}
        write_df = data.rename(columns=rename_map)
    else:
        write_df = data

    # Write XLSX (mirrors SAS PROC EXPORT dbms=xlsx)
    write_df.to_excel(output_path, index=False, engine="openpyxl")

    return output_path


def _resolve_path(path: str, dataset_name: str, extension: str) -> str:
    """Resolve output path — if directory, append dataset_name + extension."""
    if os.path.isdir(path):
        return os.path.join(path, f"{dataset_name}{extension}")
    return path
