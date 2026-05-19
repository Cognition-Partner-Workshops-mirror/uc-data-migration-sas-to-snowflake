"""
Python translation of SAS %export_csv macro.

SAS Original: ts-sas-legacy-codebase/Macro/export_csv.sas
Purpose: Export a DataFrame to a CSV file. This is a wrapper around
         %export_dlm in SAS; here it wraps pandas to_csv().

SAS Constructs Mapped:
  - PROC EXPORT with DBMS=CSV -> pandas DataFrame.to_csv()
  - DATA= with dataset options (where clause) -> pre-filtered DataFrame
  - PATH= (quoted physical path or fileref) -> output file path
  - REPLACE= option -> overwrite check
  - LABEL= option -> use column labels as headers
  - HEADER= option -> include/exclude header row
  - LRECL= option -> not directly applicable (pandas handles line length)
"""

import os
import pandas as pd
from typing import Optional, Dict


def export_csv(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    header: bool = True,
    labels: Optional[Dict[str, str]] = None,
    lrecl: int = 32767,
) -> str:
    """Export a DataFrame to a CSV file.

    Args:
        data: Input DataFrame to export (DATA= in SAS).
        path: Output file path. If a directory, the filename defaults
              to 'output.csv' (PATH= in SAS).
        replace: If True, overwrite existing file (REPLACE= in SAS).
        label: If True, use labels dict for column headers instead of
               column names (LABEL= in SAS).
        header: If True, write column headers (HEADER= in SAS).
        labels: Dict mapping column names to display labels. Used when
                label=True. If a column has no label, its name is used.
        lrecl: Logical record length (informational; pandas handles
               line length automatically).

    Returns:
        The resolved output file path.

    Raises:
        FileExistsError: If file exists and replace=False.
        FileNotFoundError: If the output directory does not exist.
    """
    # Resolve directory vs file path
    if os.path.isdir(path):
        path = os.path.join(path, "output.csv")
    else:
        # Ensure the parent directory exists
        parent_dir = os.path.dirname(path)
        if parent_dir and not os.path.isdir(parent_dir):
            raise FileNotFoundError(
                f"The directory '{parent_dir}' does not exist. No output created."
            )

    # Check if file exists and replace is not set
    if os.path.exists(path) and not replace:
        raise FileExistsError(
            f"'{path}' already exists. Specify replace=True to overwrite."
        )

    # Prepare column headers
    columns = None
    if label and labels:
        # Use labels for columns that have them, fall back to column name
        columns = [labels.get(col, col) for col in data.columns]

    # Export to CSV
    data.to_csv(
        path,
        index=False,
        header=columns if columns else header,
    )

    return path
