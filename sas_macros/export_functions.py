"""
Python equivalents of SAS export macros.

Translated from the legacy SAS macro library (ts-sas-legacy-codebase/Macro/).
    export_csv.sas  → export_csv()    (wrapper around export_dlm / PROC EXPORT csv)
    export_xlsx.sas → export_xlsx()   (wrapper around export_dbms / PROC EXPORT xlsx)
    export_dbms.sas → export_dbms()   (general PROC EXPORT replacement)

Each function takes a pandas DataFrame and writes it to a file, mirroring
the SAS macro parameters (DATA, PATH, REPLACE, LABEL, HEADER, DBMS).
"""

from __future__ import annotations

import os
from typing import Optional

import pandas as pd


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _resolve_bool(value) -> bool:
    """Convert SAS-style boolean aliases to Python bool.

    Accepts: True/False, 0/1, and SAS string aliases
    (Y/YES/T/TRUE/ON → True; N/NO/F/FALSE/OFF → False).
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    s = str(value).strip().upper()
    if s in ("1", "Y", "YES", "T", "TRUE", "ON"):
        return True
    if s in ("0", "N", "NO", "F", "FALSE", "OFF"):
        return False
    raise ValueError(f"Cannot interpret '{value}' as boolean")


def _derive_output_path(
    path: str, dataset_name: str, extension: str
) -> str:
    """Build full output file path when only a directory is given.

    Mirrors the SAS macro logic: if *path* is a directory, the output
    file is ``<path>/<dataset_name>.<extension>``.
    """
    if os.path.isdir(path):
        return os.path.join(path, f"{dataset_name}.{extension}")
    # If path already has a file extension, use as-is
    return path


# ---------------------------------------------------------------------------
# export_dbms  (SAS: %export_dbms → PROC EXPORT for xlsx/xls/spss/stata)
# ---------------------------------------------------------------------------

# Extension map matching SAS DBMS= keyword to file extension
_DBMS_EXT = {
    "XLSX": "xlsx",
    "XLS": "xls",
    "SPSS": "sav",
    "STATA": "dta",
    "CSV": "csv",
}


def export_dbms(
    data: pd.DataFrame,
    path: str,
    dbms: str = "XLSX",
    replace: bool = False,
    label: bool = False,
    dataset_name: Optional[str] = None,
) -> str:
    """Export *data* to an external file, mirroring SAS ``%export_dbms``.

    Parameters
    ----------
    data : DataFrame
        Dataset to export (SAS DATA=).
    path : str
        Output directory or full file path (SAS PATH=).
        If a directory, the filename is derived from *dataset_name*.
    dbms : str
        Output format: ``"XLSX"``, ``"XLS"``, ``"CSV"``, ``"SPSS"``,
        or ``"STATA"`` (SAS DBMS=).  Default ``"XLSX"``.
    replace : bool
        Overwrite existing file (SAS REPLACE=).  Default ``False``.
    label : bool
        Use column labels (from ``DataFrame.attrs`` or ``.columns``)
        as header names (SAS LABEL=).  Default ``False``.
    dataset_name : str, optional
        Logical dataset name used when *path* is a directory.
        Defaults to ``"output"``.

    Returns
    -------
    str
        Absolute path of the written file.

    Raises
    ------
    FileExistsError
        If the file exists and *replace* is ``False``.
    ValueError
        If *dbms* is not a supported format.
    """
    replace = _resolve_bool(replace)
    label_flag = _resolve_bool(label)

    dbms_upper = dbms.upper()
    if dbms_upper not in _DBMS_EXT:
        raise ValueError(
            f"Unsupported DBMS '{dbms}'. Choose from: {list(_DBMS_EXT.keys())}"
        )

    ext = _DBMS_EXT[dbms_upper]
    ds_name = dataset_name or "output"
    out_path = _derive_output_path(path, ds_name, ext)

    # --- Check existence / replace semantics ---
    if os.path.exists(out_path) and not replace:
        raise FileExistsError(
            f'"{out_path}" already exists. Specify replace=True to overwrite.'
        )

    # --- Prepare header: use labels if requested ---
    df = data.copy()
    if label_flag:
        # Attempt to use attrs-based labels (a common pandas pattern)
        col_labels = data.attrs.get("labels", {})
        if col_labels:
            df.columns = [col_labels.get(c, c) for c in df.columns]

    # --- Write based on DBMS ---
    if dbms_upper in ("XLSX", "XLS"):
        df.to_excel(out_path, index=False, engine="openpyxl")
    elif dbms_upper == "CSV":
        df.to_csv(out_path, index=False)
    elif dbms_upper == "SPSS":
        # pyreadstat required for SPSS export
        import pyreadstat
        pyreadstat.write_sav(df, out_path)
    elif dbms_upper == "STATA":
        df.to_stata(out_path, write_index=False)

    # --- Clean up .bak file if present (mirrors SAS macro behaviour) ---
    bak_path = out_path + ".bak"
    if os.path.exists(bak_path):
        os.remove(bak_path)

    return os.path.abspath(out_path)


# ---------------------------------------------------------------------------
# export_csv  (SAS: %export_csv → wrapper calling %export_dlm with dbms=csv)
# ---------------------------------------------------------------------------

def export_csv(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    header: bool = True,
    lrecl: int = 32767,
    dataset_name: Optional[str] = None,
) -> str:
    """Export *data* to a CSV file, mirroring SAS ``%export_csv``.

    This is a convenience wrapper around :func:`export_dbms` with
    ``dbms="CSV"`` and additional CSV-specific options.

    Parameters
    ----------
    data : DataFrame
        Dataset to export.
    path : str
        Output directory or file path.
    replace : bool
        Overwrite if exists (default ``False``).
    label : bool
        Use column labels as header (default ``False``).
    header : bool
        Write a header row (default ``True``).  SAS HEADER= option.
    lrecl : int
        Maximum line length — informational only; pandas does not
        enforce a fixed record length.  Kept for signature parity.
    dataset_name : str, optional
        Logical dataset name (used when *path* is a directory).

    Returns
    -------
    str
        Absolute path of the written file.
    """
    header_flag = _resolve_bool(header)

    ds_name = dataset_name or "output"
    out_path = _derive_output_path(path, ds_name, "csv")

    if os.path.exists(out_path) and not _resolve_bool(replace):
        raise FileExistsError(
            f'"{out_path}" already exists. Specify replace=True to overwrite.'
        )

    df = data.copy()
    if _resolve_bool(label):
        col_labels = data.attrs.get("labels", {})
        if col_labels:
            df.columns = [col_labels.get(c, c) for c in df.columns]

    df.to_csv(out_path, index=False, header=header_flag)

    return os.path.abspath(out_path)


# ---------------------------------------------------------------------------
# export_xlsx  (SAS: %export_xlsx → wrapper calling %export_dbms with dbms=xlsx)
# ---------------------------------------------------------------------------

def export_xlsx(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    dataset_name: Optional[str] = None,
) -> str:
    """Export *data* to an XLSX file, mirroring SAS ``%export_xlsx``.

    Convenience wrapper around :func:`export_dbms` with ``dbms="XLSX"``.

    Parameters
    ----------
    data : DataFrame
        Dataset to export.
    path : str
        Output directory or file path.
    replace : bool
        Overwrite if exists (default ``False``).
    label : bool
        Use column labels as header (default ``False``).
    dataset_name : str, optional
        Logical dataset name (used when *path* is a directory).

    Returns
    -------
    str
        Absolute path of the written file.
    """
    return export_dbms(
        data=data,
        path=path,
        dbms="XLSX",
        replace=replace,
        label=label,
        dataset_name=dataset_name,
    )
