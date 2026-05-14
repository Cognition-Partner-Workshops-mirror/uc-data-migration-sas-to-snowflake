"""
Python equivalent of SAS %export_csv macro (export_csv.sas).

The SAS macro is a wrapper around %export_dlm, which itself wraps a
DATA step with PUT statements to write a delimited file. It exports
a SAS dataset to a CSV (comma-separated values) file.

Translation decisions:
  - SAS PROC EXPORT/DATA step PUT → pandas DataFrame.to_csv()
  - LABEL=Y option → use column labels as header names; since pandas
    DataFrames don't have built-in column labels, we accept an optional
    labels dict mapping column names to label strings
  - HEADER=N option → suppress header row via header=False in to_csv()
  - REPLACE=N → check if file exists before writing; raise error if it does
  - LRECL → not directly applicable in Python (no fixed record length);
    documented but not enforced
  - PATH can be a directory (auto-generates filename from dataset name)
    or a full file path
"""

import os
import pandas as pd
from typing import Dict, Optional


def export_csv(
    data: pd.DataFrame,
    path: str,
    dataset_name: str = "data",
    replace: bool = False,
    label: bool = False,
    labels: Optional[Dict[str, str]] = None,
    header: bool = True,
) -> str:
    """Export a DataFrame to a CSV file.

    Mirrors SAS %export_csv macro behavior (wrapper around %export_dlm
    for CSV output).

    Parameters
    ----------
    data : pd.DataFrame
        Dataset to export (DATA= parameter).
    path : str
        Output directory or file path (PATH= parameter).
        If a directory, the filename is derived from *dataset_name*.
    dataset_name : str, default "data"
        Name used to generate the output filename when *path* is a directory.
        Corresponds to the SAS dataset name.
    replace : bool, default False
        Whether to overwrite an existing file (REPLACE= parameter).
    label : bool, default False
        Use column labels instead of column names for the header row
        (LABEL= parameter). Requires *labels* dict.
    labels : dict, optional
        Mapping of column names to label strings. Used when label=True.
    header : bool, default True
        Whether to write a header row (HEADER= parameter).

    Returns
    -------
    str
        Absolute path to the created CSV file.

    Raises
    ------
    FileExistsError
        If the output file exists and replace=False.
    FileNotFoundError
        If the output directory does not exist.
    """
    # Determine output file path
    output_path = _resolve_path(path, dataset_name, extension=".csv")

    # Check if directory exists
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.isdir(output_dir):
        raise FileNotFoundError(
            f'The directory "{output_dir}" does not exist. No output created.'
        )

    # Check REPLACE option
    if os.path.exists(output_path) and not replace:
        raise FileExistsError(
            f'"{output_path}" already exists. Specify replace=True to overwrite.'
        )

    # Build header names (LABEL= option uses column labels instead of names)
    if header and label and labels:
        # Use label if available, fall back to column name
        header_names = [labels.get(col, col) for col in data.columns]
    elif header:
        header_names = True
    else:
        header_names = False

    # Write CSV (mirrors SAS %export_dlm with DLM=comma)
    data.to_csv(output_path, index=False, header=header_names)

    return output_path


def _resolve_path(path: str, dataset_name: str, extension: str) -> str:
    """Resolve output path — if directory, append dataset_name + extension."""
    if os.path.isdir(path):
        return os.path.join(path, f"{dataset_name}{extension}")
    # If path doesn't have the expected extension, it's treated as a full path
    return path
