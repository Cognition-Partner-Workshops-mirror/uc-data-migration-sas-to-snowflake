"""
Python equivalent of SAS %export_csv macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/export_csv.sas
Purpose: Export a SAS dataset to a CSV file. Wrapper around %export_dlm
         with CSV-specific defaults.

SAS constructs translated:
  - PROC EXPORT with DBMS=CSV -> pandas .to_csv()
  - DATA step PUT with DSD and DLM -> csv quoting behavior
  - LABEL option -> use column labels as header names
  - HEADER=N -> skip header row
  - REPLACE option -> overwrite check
  - LRECL -> not directly applicable (pandas handles line length)
  - WHERE dataset option -> pre-filter DataFrame before export
"""

import os
import pandas as pd
from typing import Optional


def export_csv(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    header: bool = True,
    labels: Optional[dict] = None,
    lrecl: int = 32767,
) -> str:
    """
    Export a DataFrame to a CSV file.

    Mirrors the SAS %export_csv macro which wraps %export_dlm
    to write a SAS dataset as a comma-separated values file.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset to export. Equivalent to DATA= parameter.
    path : str
        Output file path or directory. If a directory, the filename
        defaults to 'output.csv'. Equivalent to PATH= parameter.
    replace : bool, default False
        If True, overwrite existing file. If False and file exists,
        raises FileExistsError. Equivalent to REPLACE= parameter.
    label : bool, default False
        If True, use labels dict as column headers instead of names.
        Equivalent to LABEL= parameter.
    header : bool, default True
        If True, write column header row. Equivalent to HEADER= parameter.
    labels : dict, optional
        Mapping of column names to labels. Used when label=True.
        Simulates SAS dataset variable labels.
    lrecl : int, default 32767
        Logical record length (informational; pandas handles internally).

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
        filepath = os.path.join(path, "output.csv")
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

    # Determine header: use labels if label=True, else column names
    if header and label and labels:
        # Replace column names with labels for header row
        header_names = [labels.get(col, col) for col in data.columns]
    elif header:
        header_names = True
    else:
        header_names = False

    # Write CSV (mirrors SAS DATA step PUT with DSD DLM=",")
    data.to_csv(filepath, index=False, header=header_names)

    return filepath
