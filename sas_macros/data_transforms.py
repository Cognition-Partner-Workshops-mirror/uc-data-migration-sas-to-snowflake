"""
Python equivalents of SAS data-transformation macros.

Translated from the legacy SAS macro library (ts-sas-legacy-codebase/Macro/).
Each function preserves the original SAS macro's signature semantics:
    input dataset  → pandas DataFrame
    parameters     → Python keyword arguments
    output dataset → returned pandas DataFrame

SAS-specific constructs (PROC TRANSPOSE, PROC COMPARE, DATA step hash
objects, macro %scan/%indexw) are mapped to idiomatic pandas / Python.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------------
# transpose  (SAS: %transpose → PROC TRANSPOSE wrapper)
# ---------------------------------------------------------------------------

def transpose(
    data: pd.DataFrame,
    by: Optional[List[str]] = None,
    var: Optional[List[str]] = None,
    name: str = "_NAME_",
    label: str = "_LABEL_",
    col: Optional[List[str]] = None,
    prefix: str = "COL",
    sort: bool = True,
    notsorted: bool = False,
    id_col: Optional[str] = None,
    copy: Optional[List[str]] = None,
    where: Optional[str] = None,
    let: bool = False,
) -> pd.DataFrame:
    """Transpose *data*, mirroring SAS ``%transpose`` / ``PROC TRANSPOSE``.

    Parameters
    ----------
    data : DataFrame
        Input dataset (equivalent to SAS DATA= parameter).
    by : list of str, optional
        Grouping columns.  Rows within each group are transposed.
        Equivalent to SAS BY statement.
    var : list of str, optional
        Columns to transpose.  If *None*, all numeric columns are used
        (matches SAS default).
    name : str
        Name for the column that stores the original variable names
        (SAS _NAME_).  Pass ``""`` or ``None`` to drop it.
    label : str
        Name for the column that stores original variable labels
        (SAS _LABEL_).  Pass ``""`` or ``None`` to drop it.
        Since pandas DataFrames lack native labels, this column is
        always empty (kept for signature parity).
    col : list of str, optional
        Rename transposed value columns (COL1 … COLn).
    prefix : str
        Prefix for auto-generated value column names (default ``"COL"``).
    sort : bool
        Sort by *by* columns before transposing (default ``True``).
    notsorted : bool
        If ``True``, skip sorting and preserve original group order
        (SAS NOTSORTED option).
    id_col : str, optional
        Column whose values become output column names (SAS ID statement).
        Mutually exclusive with *col*.
    copy : list of str, optional
        Columns copied directly without transposing (SAS COPY statement).
    where : str, optional
        Row filter applied to *data* before transposing (SAS WHERE=).
    let : bool
        When using *id_col*, keep only the last occurrence of duplicate
        ID values within each group (SAS LET option).

    Returns
    -------
    DataFrame
        Transposed output dataset.
    """
    # --- Validate mutually exclusive options ---
    if col and id_col:
        raise ValueError("Only one of 'col' or 'id_col' may be specified, not both.")

    # --- Apply WHERE filter ---
    df = data.copy()
    if where:
        df = df.query(where)

    # --- Default VAR to all numeric columns ---
    if var is None:
        # Exclude BY and COPY columns from auto-selection
        exclude = set(by or []) | set(copy or [])
        var = [c for c in df.select_dtypes(include="number").columns if c not in exclude]

    # --- Sort if requested ---
    if notsorted:
        sort = False
    if sort and by:
        df = df.sort_values(by).reset_index(drop=True)

    # --- Handle COPY columns: extract first value per group ---
    copy_df = None
    if copy:
        if by:
            copy_df = df.groupby(by, sort=False)[copy].first().reset_index()
        else:
            copy_df = df[copy].head(1).reset_index(drop=True)

    # --- Transpose using id_col (SAS ID statement) ---
    if id_col:
        if let:
            # Keep last occurrence of each id value per group
            df = df.drop_duplicates(subset=(by or []) + [id_col], keep="last")
        index_cols = by if by else None
        result = df.pivot_table(
            index=index_cols,
            columns=id_col,
            values=var,
            aggfunc="first",
        )
        # Flatten multi-level column index produced by pivot_table
        if isinstance(result.columns, pd.MultiIndex):
            result.columns = [
                f"{v}_{c}" if len(var) > 1 else str(c)
                for v, c in result.columns
            ]
        result = result.reset_index()
    else:
        # --- Standard melt-style transpose (PROC TRANSPOSE default) ---
        if by:
            groups = df.groupby(by, sort=False)
        else:
            groups = [(None, df)]

        rows: list[dict] = []
        for key, grp in groups:
            # Build a dict per transposed variable
            for v in var:
                row: dict = {}
                # BY columns
                if by:
                    if len(by) == 1:
                        row[by[0]] = key
                    else:
                        for b, val in zip(by, key):
                            row[b] = val
                # _NAME_ column
                if name:
                    row[name] = v
                # Value columns COL1..COLn
                values = grp[v].values
                for idx, val in enumerate(values, start=1):
                    col_name = f"{prefix}{idx}"
                    row[col_name] = val
                rows.append(row)

        result = pd.DataFrame(rows)

        # --- Rename COL# columns if col= was specified ---
        if col and not result.empty:
            rename_map = {}
            for i, new_name in enumerate(col, start=1):
                old_name = f"{prefix}{i}"
                if old_name in result.columns:
                    rename_map[old_name] = new_name
            result = result.rename(columns=rename_map)

    # --- Drop _LABEL_ if not requested (pandas has no native labels) ---
    # We only add _LABEL_ if explicitly kept with a non-empty name
    if label:
        if label not in result.columns:
            # Insert empty label column after name column if present
            pos = list(result.columns).index(name) + 1 if name and name in result.columns else len(result.columns)
            result.insert(pos, label, "")
    # If label is empty/None, we simply never add it

    # --- Drop _NAME_ if empty string or None ---
    if not name and "_NAME_" in result.columns:
        result = result.drop(columns=["_NAME_"])

    # --- Merge COPY columns back ---
    if copy_df is not None:
        if by:
            result = result.merge(copy_df, on=by, how="left")
        else:
            for c in copy:
                result[c] = copy_df[c].iloc[0]

    return result.reset_index(drop=True)


# ---------------------------------------------------------------------------
# subset_data  (SAS: %subset_data → DATA step with subsetting)
# ---------------------------------------------------------------------------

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
    """Subset rows/columns of *data*, mirroring SAS ``%subset_data``.

    Parameters
    ----------
    data : DataFrame
        Input dataset (SAS DATA=).
    where : str, optional
        pandas query expression for row filtering (SAS WHERE=).
    if_cond : str, optional
        pandas query expression applied *after* rename (SAS IF=).
    firstobs : int, optional
        1-based first observation to keep (SAS FIRSTOBS=).
    lastobs : int, optional
        1-based last observation to keep (SAS OBS= / LASTOBS=).
    obs : str, optional
        Non-contiguous observation ranges, e.g. ``"1-5 or 11-15"``.
        Ranges are 1-based and inclusive, separated by ``or``.
    keep : list of str, optional
        Columns to keep (SAS KEEP=).
    drop : list of str, optional
        Columns to drop (SAS DROP=).
    rename : dict, optional
        ``{old_name: new_name}`` column renames (SAS RENAME=).
        Applied *before* WHERE/IF filters, matching SAS semantics.

    Returns
    -------
    DataFrame
    """
    df = data.copy()

    # --- Rename first (SAS applies rename at compile time) ---
    if rename:
        df = df.rename(columns=rename)

    # --- FIRSTOBS / LASTOBS (1-based, inclusive) ---
    if firstobs is not None or lastobs is not None:
        start = (firstobs - 1) if firstobs else 0
        end = lastobs if lastobs else len(df)
        df = df.iloc[start:end]

    # --- OBS ranges  e.g. "1-5 or 11-15 or 20" ---
    if obs is not None:
        mask = _parse_obs_ranges(obs, len(data))
        df = df.loc[mask]

    # --- WHERE filter ---
    if where:
        df = df.query(where)

    # --- IF filter ---
    if if_cond:
        df = df.query(if_cond)

    # --- KEEP / DROP ---
    if keep:
        df = df[[c for c in keep if c in df.columns]]
    if drop:
        df = df.drop(columns=[c for c in drop if c in df.columns])

    return df.reset_index(drop=True)


def _parse_obs_ranges(obs_str: str, n_rows: int) -> pd.Series:
    """Parse SAS-style observation ranges into a boolean mask.

    Handles ``"1-5 or 11-15 or 20-30"`` syntax.  Ranges are 1-based
    and inclusive; single numbers are treated as a range of length 1.
    """
    # Normalise whitespace and split on 'or'
    parts = re.split(r"\s+or\s+", obs_str.strip(), flags=re.IGNORECASE)
    indices: set[int] = set()
    for part in parts:
        part = part.strip()
        m = re.match(r"(\d+)\s*-\s*(\d+)", part)
        if m:
            lo, hi = int(m.group(1)), int(m.group(2))
            # Convert 1-based to 0-based
            indices.update(range(lo - 1, min(hi, n_rows)))
        else:
            idx = int(part) - 1
            if 0 <= idx < n_rows:
                indices.add(idx)
    mask = pd.Series(False, index=range(n_rows))
    mask.iloc[list(indices)] = True
    return mask


# ---------------------------------------------------------------------------
# compare  (SAS: %compare → PROC COMPARE)
# ---------------------------------------------------------------------------

def compare(
    base: pd.DataFrame,
    comp: pd.DataFrame,
    by: Optional[List[str]] = None,
    criterion: float = 1e-6,
    method: str = "exact",
) -> Dict[str, object]:
    """Compare two DataFrames, mirroring SAS ``%compare`` / ``PROC COMPARE``.

    Parameters
    ----------
    base : DataFrame
        Base (reference) dataset.
    comp : DataFrame
        Comparison dataset.
    by : list of str, optional
        Key columns that uniquely identify rows (SAS BY / ID statement).
        If provided, both datasets are sorted and merged on these keys.
    criterion : float
        Numeric tolerance for floating-point comparison (SAS CRITERION=).
    method : str
        ``"exact"`` (default) or ``"absolute"`` (SAS METHOD=).
        With ``"exact"``, *criterion* is ignored for the equality test.

    Returns
    -------
    dict with keys:
        ``"common_columns"``  – columns in both datasets
        ``"base_only_columns"``  – columns only in base
        ``"comp_only_columns"``  – columns only in comp
        ``"base_only_rows"``  – rows only in base (when BY is set)
        ``"comp_only_rows"``  – rows only in comp (when BY is set)
        ``"value_diffs"``  – DataFrame of cell-level differences
        ``"datasets_equal"``  – bool, True if no differences found
    """
    # --- Column comparison ---
    base_cols = set(base.columns)
    comp_cols = set(comp.columns)
    common = sorted(base_cols & comp_cols)
    base_only_cols = sorted(base_cols - comp_cols)
    comp_only_cols = sorted(comp_cols - base_cols)

    # --- Align rows ---
    if by:
        base_s = base.sort_values(by).reset_index(drop=True)
        comp_s = comp.sort_values(by).reset_index(drop=True)
        # Identify rows present in only one dataset
        merged = base_s[by].merge(comp_s[by], on=by, how="outer", indicator=True)
        base_only_rows = merged.loc[merged["_merge"] == "left_only", by].reset_index(drop=True)
        comp_only_rows = merged.loc[merged["_merge"] == "right_only", by].reset_index(drop=True)
        # Keep only shared rows for value comparison
        shared_keys = merged.loc[merged["_merge"] == "both", by]
        base_cmp = base_s.merge(shared_keys, on=by, how="inner").reset_index(drop=True)
        comp_cmp = comp_s.merge(shared_keys, on=by, how="inner").reset_index(drop=True)
    else:
        base_cmp = base.reset_index(drop=True)
        comp_cmp = comp.reset_index(drop=True)
        base_only_rows = pd.DataFrame()
        comp_only_rows = pd.DataFrame()
        # Truncate to the shorter length (PROC COMPARE behaviour)
        min_len = min(len(base_cmp), len(comp_cmp))
        base_cmp = base_cmp.iloc[:min_len]
        comp_cmp = comp_cmp.iloc[:min_len]

    # --- Value comparison on common columns ---
    compare_cols = [c for c in common if c not in (by or [])]
    diffs: list[dict] = []
    for col in compare_cols:
        bvals = base_cmp[col]
        cvals = comp_cmp[col]
        for i in range(len(bvals)):
            bv = bvals.iloc[i]
            cv = cvals.iloc[i]
            # Handle NaN / missing: both missing = equal
            b_missing = pd.isna(bv)
            c_missing = pd.isna(cv)
            if b_missing and c_missing:
                continue
            if b_missing != c_missing:
                diff_row = {"row": i, "column": col, "base": bv, "compare": cv}
                if by:
                    for b in by:
                        diff_row[b] = base_cmp[b].iloc[i]
                diffs.append(diff_row)
                continue
            # Numeric comparison
            if isinstance(bv, (int, float, np.integer, np.floating)):
                if method == "exact":
                    equal = bv == cv
                else:
                    equal = abs(float(bv) - float(cv)) <= criterion
            else:
                equal = bv == cv
            if not equal:
                diff_row = {"row": i, "column": col, "base": bv, "compare": cv}
                if by:
                    for b in by:
                        diff_row[b] = base_cmp[b].iloc[i]
                diffs.append(diff_row)

    value_diffs = pd.DataFrame(diffs) if diffs else pd.DataFrame(
        columns=["row", "column", "base", "compare"]
    )

    datasets_equal = (
        len(base_only_cols) == 0
        and len(comp_only_cols) == 0
        and len(base_only_rows) == 0
        and len(comp_only_rows) == 0
        and len(value_diffs) == 0
    )

    return {
        "common_columns": common,
        "base_only_columns": base_only_cols,
        "comp_only_columns": comp_only_cols,
        "base_only_rows": base_only_rows,
        "comp_only_rows": comp_only_rows,
        "value_diffs": value_diffs,
        "datasets_equal": datasets_equal,
    }


# ---------------------------------------------------------------------------
# dedup_string  (SAS: %dedup_string → DATA step hash deduplication)
# ---------------------------------------------------------------------------

def dedup_string(
    value: str,
    dlm: str = " ",
) -> str:
    """Remove duplicate tokens from *value*, preserving first-occurrence order.

    Mirrors SAS ``%dedup_string`` which uses hash objects and ``indexw``
    for case-insensitive, order-preserving deduplication within a DATA step.

    Parameters
    ----------
    value : str
        Input string with potential duplicate tokens.
    dlm : str
        Token delimiter (default space).

    Returns
    -------
    str
        Deduplicated string joined by *dlm*.
    """
    if not value:
        return ""
    tokens = value.split(dlm) if dlm != " " else value.split()
    seen: set[str] = set()
    result: list[str] = []
    for token in tokens:
        # SAS uses UPCASE comparison → case-insensitive dedup
        key = token.upper().strip()
        if key and key not in seen:
            seen.add(key)
            result.append(token.strip())
    return dlm.join(result) if dlm != " " else " ".join(result)


# ---------------------------------------------------------------------------
# dedup_mstring  (SAS: %dedup_mstring → pure-macro deduplication)
# ---------------------------------------------------------------------------

def dedup_mstring(
    value: str,
    indlm: str = " ",
    dlm: Optional[str] = None,
) -> str:
    """Remove duplicate tokens from a macro-variable-style string.

    Mirrors SAS ``%dedup_mstring`` — a *pure macro* implementation that
    uses ``%scan`` / ``indexw`` for compile-time string deduplication.

    Parameters
    ----------
    value : str
        Input string.
    indlm : str
        Input delimiter(s).  If multiple characters are supplied, each
        character is treated as a separate delimiter (SAS ``%scan`` semantics).
    dlm : str, optional
        Output delimiter.  Defaults to *indlm* if its length is 1, or
        space if *indlm* has multiple characters (matching SAS behaviour).

    Returns
    -------
    str
        Deduplicated string using *dlm* as separator.
    """
    if not value:
        return ""
    # Determine output delimiter
    if dlm is None:
        dlm = indlm if len(indlm) == 1 else " "

    # Split on any character in indlm (SAS multi-delimiter scan)
    pattern = "|".join(re.escape(c) for c in indlm)
    tokens = re.split(pattern, value)

    seen: set[str] = set()
    result: list[str] = []
    for token in tokens:
        t = token.strip()
        key = t.upper()
        if key and key not in seen:
            seen.add(key)
            result.append(t)
    return dlm.join(result)
