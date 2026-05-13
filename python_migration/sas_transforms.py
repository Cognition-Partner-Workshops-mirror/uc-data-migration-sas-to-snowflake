"""
Python/pandas equivalents of SAS data-transformation macros.

Translated from the ts-sas-legacy-codebase Macro/ library.
Each function preserves the original SAS macro's intent:
  - input dataset  -> pandas DataFrame
  - parameters     -> Python keyword arguments
  - output dataset -> returned pandas DataFrame
"""

from __future__ import annotations

import os
import re
from typing import Dict, List, Optional, Sequence, Union

import pandas as pd


# ---------------------------------------------------------------------------
# transpose  (transpose.sas)
# ---------------------------------------------------------------------------
# SAS PROC TRANSPOSE wrapper: sorts by BY vars, pivots VAR columns,
# optionally renames _NAME_/_LABEL_/COL# columns.

def transpose(
    data: pd.DataFrame,
    by: Optional[List[str]] = None,
    var: Optional[List[str]] = None,
    name: str = "_NAME_",
    label: str = "_LABEL_",
    col: Optional[List[str]] = None,
    id: Optional[str] = None,
    id_label: Optional[str] = None,
    copy: Optional[List[str]] = None,
    sort: bool = True,
    notsorted: bool = False,
    let: bool = False,
    prefix: str = "COL",
    where: Optional[str] = None,
) -> pd.DataFrame:
    """Transpose *data* from long to wide (or wide to long).

    Mirrors SAS ``%transpose`` macro behaviour:
    - Sorts by *by* columns unless *notsorted* or *sort=False*.
    - Pivots columns listed in *var* (all numeric if omitted).
    - Renames ``_NAME_`` / ``_LABEL_`` / ``COL#`` per parameters.
    - Supports *id* variable to name output columns.
    - Supports *copy* to carry columns through without transposing.

    Parameters
    ----------
    data : DataFrame
        Input dataset.
    by : list[str], optional
        Grouping columns (like SAS BY statement).
    var : list[str], optional
        Columns to transpose. Defaults to all numeric columns.
    name : str
        Name for the ``_NAME_`` column.  Pass ``""`` to drop it.
    label : str
        Name for the ``_LABEL_`` column.  Pass ``""`` to drop it.
    col : list[str], optional
        Rename COL1..COLn to these names.
    id : str, optional
        Column whose values become output column names.
    id_label : str, optional
        Column whose values label the output columns (requires *id*).
    copy : list[str], optional
        Columns copied through without transposing.
    sort : bool
        Sort *data* by *by* columns before transposing (default True).
    notsorted : bool
        If True, skip sorting and preserve input order.
    let : bool
        When True and *id* is set, keep only the last occurrence of
        each id value per group (mirrors SAS ``LET`` option).
    prefix : str
        Prefix for auto-generated value columns (default ``"COL"``).
    where : str, optional
        pandas query string applied to *data* before transposing.

    Returns
    -------
    DataFrame
        Transposed dataset.
    """
    # Work on a copy so we don't mutate the caller's frame
    df = data.copy()

    # Optional pre-filter (mirrors SAS WHERE= dataset option)
    if where:
        df = df.query(where)

    # Determine columns to transpose
    if var is None:
        # SAS default: all numeric columns not in BY or COPY
        exclude = set(by or []) | set(copy or [])
        var = [c for c in df.select_dtypes("number").columns if c not in exclude]

    # Sort by BY columns unless notsorted / sort=False
    if notsorted:
        sort = False
    if sort and by:
        df = df.sort_values(by).reset_index(drop=True)

    # If id is specified, pivot using id values as column names
    if id is not None:
        if let:
            # SAS LET: keep last occurrence per group+id
            df = df.drop_duplicates(subset=(by or []) + [id], keep="last")

        # Melt then pivot to match PROC TRANSPOSE id semantics
        id_vals = df[id]
        melted = df.melt(
            id_vars=(by or []) + [id] + (copy or []),
            value_vars=var,
            var_name="_NAME_",
            value_name="_VALUE_",
        )
        result = melted.pivot_table(
            index=(by or []) + (copy or []),
            columns=id,
            values="_VALUE_",
            aggfunc="first",
        ).reset_index()
        # Flatten MultiIndex columns
        result.columns = [
            str(c) if not isinstance(c, tuple) else c
            for c in result.columns
        ]
        return result

    # Standard transpose (no id): melt VAR columns, then number them
    by_cols = by or []
    copy_cols = copy or []
    id_vars = by_cols + copy_cols

    melted = df.melt(
        id_vars=id_vars if id_vars else None,
        value_vars=var,
        var_name="_NAME_",
        value_name="_VALUE_",
    )

    # Group by BY columns and build wide columns COL1..COLn
    if by_cols:
        groups = melted.groupby(by_cols, sort=False)
        rows = []
        for key, grp in groups:
            if not isinstance(key, tuple):
                key = (key,)
            row: dict = dict(zip(by_cols, key))
            # Carry copy columns (take first value in group)
            for cc in copy_cols:
                row[cc] = grp[cc].iloc[0] if cc in grp.columns else None
            row["_NAME_"] = list(grp["_NAME_"])
            for i, val in enumerate(grp["_VALUE_"].values, start=1):
                row[f"{prefix}{i}"] = val
            rows.append(row)
        result = pd.DataFrame(rows)
        # Explode _NAME_ into separate rows per original var
        # Actually PROC TRANSPOSE with BY creates one row per var per group
        # Re-do: each var becomes a row within each BY group
        rows2 = []
        for key, grp in groups:
            if not isinstance(key, tuple):
                key = (key,)
            for _, r in grp.iterrows():
                row2: dict = dict(zip(by_cols, key))
                for cc in copy_cols:
                    row2[cc] = r.get(cc)
                row2["_NAME_"] = r["_NAME_"]
                row2[f"{prefix}1"] = r["_VALUE_"]
                rows2.append(row2)
        result = pd.DataFrame(rows2)
    else:
        result = pd.DataFrame(
            {
                "_NAME_": melted["_NAME_"].values,
                f"{prefix}1": melted["_VALUE_"].values,
            }
        )
        # Carry copy columns
        for cc in copy_cols:
            if cc in melted.columns:
                result[cc] = melted[cc].values

    # Rename / drop _NAME_ and _LABEL_ per parameters
    if name == "":
        result.drop(columns=["_NAME_"], inplace=True, errors="ignore")
    elif name != "_NAME_" and "_NAME_" in result.columns:
        result.rename(columns={"_NAME_": name}, inplace=True)

    # _LABEL_ is not generated in pandas; only drop request matters
    if "_LABEL_" in result.columns and label == "":
        result.drop(columns=["_LABEL_"], inplace=True, errors="ignore")

    # Rename COL# columns if col list provided
    if col:
        for i, new_name in enumerate(col, start=1):
            old_name = f"{prefix}{i}"
            if old_name in result.columns:
                result.rename(columns={old_name: new_name}, inplace=True)

    return result.reset_index(drop=True)


# ---------------------------------------------------------------------------
# subset_data  (subset_data.sas)
# ---------------------------------------------------------------------------
# SAS DATA step wrapper: filters rows by obs ranges, where, if; keeps/drops
# columns; renames variables.

def subset_data(
    data: pd.DataFrame,
    where: Optional[str] = None,
    if_cond: Optional[str] = None,
    firstobs: Optional[int] = None,
    lastobs: Optional[int] = None,
    obs: Optional[str] = None,
    keep: Optional[List[str]] = None,
    drop: Optional[List[str]] = None,
    rename: Optional[Dict[str, str]] = None,
) -> pd.DataFrame:
    """Subset *data* by rows and columns.

    Mirrors SAS ``%subset_data`` macro:
    - *obs* accepts range strings like ``"1-5 or 11-15"`` (1-based).
    - *where* / *if_cond* are pandas query expressions.
    - *rename* is applied before other filters so column references
      should use the renamed names (matching SAS behaviour).

    Parameters
    ----------
    data : DataFrame
        Input dataset.
    where : str, optional
        Pandas query expression for row filtering.
    if_cond : str, optional
        Additional pandas query expression (applied after *where*).
    firstobs : int, optional
        First observation to keep (1-based, inclusive).
    lastobs : int, optional
        Last observation to keep (1-based, inclusive).
    obs : str, optional
        Observation ranges, e.g. ``"1-5 or 11-15 or 20-30"``.
        Each range is 1-based and inclusive on both ends.
    keep : list[str], optional
        Columns to keep.
    drop : list[str], optional
        Columns to drop.
    rename : dict[str, str], optional
        ``{old_name: new_name}`` column renames.

    Returns
    -------
    DataFrame
        Subsetted dataset.
    """
    df = data.copy()

    # Apply rename first (SAS behaviour: rename happens on SET statement)
    if rename:
        df = df.rename(columns=rename)

    # Apply firstobs / lastobs (1-based inclusive)
    if firstobs is not None or lastobs is not None:
        start = (firstobs or 1) - 1  # convert to 0-based
        end = lastobs if lastobs is not None else len(df)
        df = df.iloc[start:end]

    # Parse OBS ranges like "1-5 or 11-15 or 20-30"
    if obs is not None:
        obs_str = obs.strip()
        # Split on 'or' (case-insensitive)
        parts = re.split(r"\s+or\s+", obs_str, flags=re.IGNORECASE)
        mask = pd.Series(False, index=df.index)
        for part in parts:
            part = part.strip()
            m = re.match(r"(\d+)\s*-\s*(\d+)", part)
            if m:
                lo, hi = int(m.group(1)), int(m.group(2))
                # 1-based range -> 0-based positional
                positions = range(lo - 1, min(hi, len(data)))
                # Map positional indices to the current df index
                valid = [data.index[p] for p in positions if p < len(data)]
                mask = mask | df.index.isin(valid)
            else:
                # Single observation number
                idx = int(part) - 1
                if idx < len(data):
                    mask = mask | (df.index == data.index[idx])
        df = df.loc[mask]

    # Apply where clause
    if where:
        df = df.query(where)

    # Apply subsetting if
    if if_cond:
        df = df.query(if_cond)

    # Keep / Drop columns
    if keep:
        df = df[[c for c in keep if c in df.columns]]
    if drop:
        df = df.drop(columns=[c for c in drop if c in df.columns])

    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# compare  (compare.sas)
# ---------------------------------------------------------------------------
# SAS PROC COMPARE wrapper: compares two DataFrames and returns a
# structured comparison report.

def compare(
    base: pd.DataFrame,
    comp: pd.DataFrame,
    by: Optional[List[str]] = None,
    criterion: float = 1e-6,
    method: str = "exact",
) -> Dict:
    """Compare two DataFrames, returning a structured diff report.

    Mirrors SAS ``%compare`` macro for dataset-level comparison:
    - Reports columns unique to each dataset.
    - Reports observation count differences.
    - Reports value-level differences with optional numeric fuzz.

    Parameters
    ----------
    base : DataFrame
        Base (reference) dataset.
    comp : DataFrame
        Compare (target) dataset.
    by : list[str], optional
        Key columns for row alignment.  When provided, both frames are
        sorted by these columns before comparison.
    criterion : float
        Numeric tolerance for the ``"absolute"`` method (default 1e-6).
    method : str
        ``"exact"`` (default) or ``"absolute"`` for numeric comparison.

    Returns
    -------
    dict
        ``{
            "common_columns": [...],
            "base_only_columns": [...],
            "comp_only_columns": [...],
            "base_nobs": int,
            "comp_nobs": int,
            "value_diffs": DataFrame | None,
            "equal": bool,
        }``
    """
    # Determine column differences
    base_cols = set(base.columns)
    comp_cols = set(comp.columns)
    common_cols = sorted(base_cols & comp_cols)
    base_only = sorted(base_cols - comp_cols)
    comp_only = sorted(comp_cols - base_cols)

    report: Dict = {
        "common_columns": common_cols,
        "base_only_columns": base_only,
        "comp_only_columns": comp_only,
        "base_nobs": len(base),
        "comp_nobs": len(comp),
        "value_diffs": None,
        "equal": False,
    }

    if not common_cols:
        return report

    # Align datasets on BY columns (if provided) or by position
    if by:
        b = base.sort_values(by).reset_index(drop=True)
        c = comp.sort_values(by).reset_index(drop=True)
    else:
        b = base.reset_index(drop=True)
        c = comp.reset_index(drop=True)

    # Trim to the shorter length for comparison (SAS compares matching obs)
    n = min(len(b), len(c))
    b = b.head(n)
    c = c.head(n)

    # Compare common columns
    diffs_records = []
    compare_cols = [col for col in common_cols if col not in (by or [])]
    for col_name in compare_cols:
        if col_name not in b.columns or col_name not in c.columns:
            continue
        bv = b[col_name]
        cv = c[col_name]

        for idx in range(n):
            base_val = bv.iloc[idx]
            comp_val = cv.iloc[idx]

            # Handle NaN/None equality
            both_missing = pd.isna(base_val) and pd.isna(comp_val)
            if both_missing:
                continue

            # One missing, one not
            if pd.isna(base_val) or pd.isna(comp_val):
                diffs_records.append({
                    "row": idx,
                    "column": col_name,
                    "base_value": base_val,
                    "comp_value": comp_val,
                })
                continue

            # Numeric comparison with tolerance
            if method == "absolute" and isinstance(base_val, (int, float)) and isinstance(comp_val, (int, float)):
                if abs(base_val - comp_val) > criterion:
                    diffs_records.append({
                        "row": idx,
                        "column": col_name,
                        "base_value": base_val,
                        "comp_value": comp_val,
                    })
            else:
                # Exact comparison
                if base_val != comp_val:
                    diffs_records.append({
                        "row": idx,
                        "column": col_name,
                        "base_value": base_val,
                        "comp_value": comp_val,
                    })

    if diffs_records:
        report["value_diffs"] = pd.DataFrame(diffs_records)
    else:
        report["value_diffs"] = pd.DataFrame(
            columns=["row", "column", "base_value", "comp_value"]
        )

    report["equal"] = (
        len(diffs_records) == 0
        and len(base_only) == 0
        and len(comp_only) == 0
        and len(base) == len(comp)
    )
    return report


# ---------------------------------------------------------------------------
# dedup_string  (dedup_string.sas)
# ---------------------------------------------------------------------------
# SAS DATA-step macro: removes duplicate tokens from a string,
# preserving first-occurrence order.

def dedup_string(
    value: str,
    dlm: str = " ",
    case_sensitive: bool = False,
) -> str:
    """Remove duplicate tokens from *value*, preserving first-occurrence order.

    Mirrors SAS ``%dedup_string`` macro (data-step level):
    - Tokenises *value* on *dlm*.
    - Compares tokens case-insensitively by default (SAS ``upcase``).
    - Returns the de-duplicated string joined with spaces.

    Parameters
    ----------
    value : str
        Input string with potential duplicate tokens.
    dlm : str
        Delimiter used to split tokens (default space).
    case_sensitive : bool
        If False (default), comparison is case-insensitive (SAS default).

    Returns
    -------
    str
        De-duplicated string with tokens separated by spaces.
    """
    if not value:
        return ""
    tokens = value.split(dlm)
    seen: set = set()
    result: list = []
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        key = token if case_sensitive else token.upper()
        if key not in seen:
            seen.add(key)
            result.append(token)
    # SAS dedup_string always outputs space-separated
    return " ".join(result)


# ---------------------------------------------------------------------------
# dedup_mstring  (dedup_mstring.sas)
# ---------------------------------------------------------------------------
# SAS "pure macro" implementation: removes duplicate words from a macro
# variable string, with configurable input/output delimiters.

def dedup_mstring(
    value: str,
    indlm: str = " ",
    dlm: Optional[str] = None,
) -> str:
    """Remove duplicate words from *value* (macro-variable level).

    Mirrors SAS ``%dedup_mstring`` macro:
    - *indlm* may contain multiple characters; each acts as a delimiter.
    - If *dlm* is None, it defaults to *indlm* when ``len(indlm)==1``,
      else a space.
    - Comparison is case-sensitive (matching SAS ``indexw`` on unquoted text).
    - Leading/trailing whitespace around tokens is stripped.

    Parameters
    ----------
    value : str
        Input string.
    indlm : str
        Input delimiter character(s) (default space).
    dlm : str, optional
        Output delimiter.  Defaults per SAS rules described above.

    Returns
    -------
    str
        De-duplicated string joined with *dlm*.
    """
    if not value:
        return ""

    # Resolve output delimiter per SAS rules
    if dlm is None:
        dlm = indlm if len(indlm) == 1 else " "

    # Build regex pattern from input delimiter characters
    # Each character in indlm is an independent delimiter
    pattern = "[" + re.escape(indlm) + "]+"
    tokens = re.split(pattern, value)

    seen: set = set()
    result: list = []
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        if token not in seen:
            seen.add(token)
            result.append(token)
    return dlm.join(result)


# ---------------------------------------------------------------------------
# export_csv  (export_csv.sas)
# ---------------------------------------------------------------------------
# SAS %export_csv wrapper: exports a DataFrame to CSV.

def export_csv(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    header: bool = True,
    labels: Optional[Dict[str, str]] = None,
) -> str:
    """Export *data* to a CSV file.

    Mirrors SAS ``%export_csv`` (wrapper around ``%export_dlm``):
    - If *path* is a directory, the filename defaults to ``data.csv``
      (caller should pass a meaningful name).
    - *replace* controls overwrite behaviour.
    - *label* uses column labels from *labels* dict as header names.
    - *header* controls whether a header row is written.

    Parameters
    ----------
    data : DataFrame
        Dataset to export.
    path : str
        Output file path or directory.
    replace : bool
        Overwrite existing file (default False).
    label : bool
        Use *labels* mapping for header names (default False).
    header : bool
        Write a header row (default True).
    labels : dict[str, str], optional
        ``{column_name: label}`` mapping (used when *label=True*).

    Returns
    -------
    str
        Path to the written file.
    """
    # Resolve path: if directory, append a default filename
    if os.path.isdir(path):
        path = os.path.join(path, "output.csv")

    # Check existence / replace
    if os.path.exists(path) and not replace:
        raise FileExistsError(
            f'"{path}" already exists. Specify replace=True to overwrite.'
        )

    # Apply labels as column headers if requested
    df = data.copy()
    if label and labels:
        df = df.rename(columns=labels)

    df.to_csv(path, index=False, header=header)
    return path


# ---------------------------------------------------------------------------
# export_xlsx  (export_xlsx.sas)
# ---------------------------------------------------------------------------
# SAS %export_xlsx wrapper: exports a DataFrame to XLSX.

def export_xlsx(
    data: pd.DataFrame,
    path: str,
    replace: bool = False,
    label: bool = False,
    labels: Optional[Dict[str, str]] = None,
) -> str:
    """Export *data* to an XLSX file.

    Mirrors SAS ``%export_xlsx`` (wrapper around ``%export_dbms``):
    - If *path* is a directory, derives filename from the DataFrame name
      attribute or defaults to ``output.xlsx``.
    - *replace* controls overwrite behaviour.
    - *label* uses *labels* dict for header names.

    Parameters
    ----------
    data : DataFrame
        Dataset to export.
    path : str
        Output file path or directory.
    replace : bool
        Overwrite existing file (default False).
    label : bool
        Use *labels* mapping for header names (default False).
    labels : dict[str, str], optional
        ``{column_name: label}`` mapping.

    Returns
    -------
    str
        Path to the written file.
    """
    if os.path.isdir(path):
        path = os.path.join(path, "output.xlsx")

    if os.path.exists(path) and not replace:
        raise FileExistsError(
            f'"{path}" already exists. Specify replace=True to overwrite.'
        )

    df = data.copy()
    if label and labels:
        df = df.rename(columns=labels)

    df.to_excel(path, index=False, engine="openpyxl")
    return path


# ---------------------------------------------------------------------------
# export_dbms  (export_dbms.sas)
# ---------------------------------------------------------------------------
# SAS %export_dbms wrapper: exports to XLSX, XLS, SPSS, or Stata.

# Supported format -> (extension, pandas writer method)
_DBMS_MAP = {
    "xlsx":  (".xlsx",  "to_excel"),
    "xls":   (".xls",   "to_excel"),
    "spss":  (".sav",   "to_spss"),    # requires pyreadstat
    "stata": (".dta",   "to_stata"),
}


def export_dbms(
    data: pd.DataFrame,
    path: str,
    dbms: str = "xlsx",
    replace: bool = False,
    label: bool = False,
    labels: Optional[Dict[str, str]] = None,
) -> str:
    """Export *data* to an external file (XLSX, XLS, SPSS, or Stata).

    Mirrors SAS ``%export_dbms`` macro:
    - Determines output extension from *dbms*.
    - If *path* is a directory, derives filename from the data or defaults.
    - Cleans up ``.bak`` files (SAS PROC EXPORT artefact).

    Parameters
    ----------
    data : DataFrame
        Dataset to export.
    path : str
        Output file path or directory.
    dbms : str
        Format: ``"xlsx"`` (default), ``"xls"``, ``"spss"``, ``"stata"``.
    replace : bool
        Overwrite existing file (default False).
    label : bool
        Use *labels* mapping for header names (default False).
    labels : dict[str, str], optional
        ``{column_name: label}`` mapping.

    Returns
    -------
    str
        Path to the written file.

    Raises
    ------
    ValueError
        If *dbms* is not one of the supported formats.
    FileExistsError
        If file exists and *replace* is False.
    """
    dbms_lower = dbms.lower()
    if dbms_lower not in _DBMS_MAP:
        raise ValueError(
            f"Unsupported DBMS '{dbms}'. Choose from: {list(_DBMS_MAP.keys())}"
        )
    ext, writer = _DBMS_MAP[dbms_lower]

    # Resolve directory to a filename
    if os.path.isdir(path):
        path = os.path.join(path, f"output{ext}")

    # Ensure correct extension
    if not path.lower().endswith(ext):
        path = path + ext

    if os.path.exists(path) and not replace:
        raise FileExistsError(
            f'"{path}" already exists. Specify replace=True to overwrite.'
        )

    df = data.copy()
    if label and labels:
        df = df.rename(columns=labels)

    # Write using the appropriate pandas method
    if writer == "to_excel":
        engine = "openpyxl" if dbms_lower == "xlsx" else "xlwt"
        df.to_excel(path, index=False, engine=engine)
    elif writer == "to_stata":
        df.to_stata(path, write_index=False)
    elif writer == "to_spss":
        # pyreadstat required
        import pyreadstat
        pyreadstat.write_sav(df, path)

    # Clean up .bak file (mirrors SAS macro behaviour)
    bak_path = path + ".bak"
    if os.path.exists(bak_path):
        os.remove(bak_path)

    return path
