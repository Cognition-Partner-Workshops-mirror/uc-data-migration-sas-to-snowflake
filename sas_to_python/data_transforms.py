"""
Python/pandas equivalents of SAS data transformation macros.

Translated from ts-sas-legacy-codebase/Macro/ library:
- transpose.sas      -> transpose()
- subset_data.sas    -> subset_data()
- compare.sas        -> compare()
- dedup_string.sas   -> dedup_string()
- dedup_mstring.sas  -> dedup_mstring()
- export_csv.sas     -> export_csv()
- export_xlsx.sas    -> export_xlsx()
- export_dbms.sas    -> export_dbms()
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, Union

import pandas as pd


# ---------------------------------------------------------------------------
# transpose  (SAS: %transpose)
# ---------------------------------------------------------------------------
def transpose(
    data: pd.DataFrame,
    out: Optional[str] = None,
    by: Optional[list[str]] = None,
    var: Optional[list[str]] = None,
    prefix: Optional[str] = None,
    sort: bool = True,
    notsorted: bool = False,
    id_col: Optional[str] = None,
    id_label: Optional[str] = None,
    let: bool = False,
    copy: Optional[list[str]] = None,
    where: Optional[str] = None,
    name: str = "_NAME_",
    label: str = "_LABEL_",
    col: Optional[list[str]] = None,
) -> pd.DataFrame:
    """
    Transpose (unpivot) a DataFrame, equivalent to SAS PROC TRANSPOSE.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset.
    out : str, optional
        Not used in Python (kept for signature parity). Output is returned.
    by : list[str], optional
        Group-by variables. Each group is transposed independently.
    var : list[str], optional
        Variables to transpose. If None, all numeric columns are used.
    prefix : str, optional
        Prefix for transposed value columns (default 'COL').
    sort : bool, default True
        Whether to sort input data by `by` variables before transposing.
    notsorted : bool, default False
        If True, do not sort; preserve existing group order.
    id_col : str, optional
        Column whose values become output column names (like SAS ID statement).
    id_label : str, optional
        Column whose values become output column labels (requires id_col).
    let : bool, default False
        If True and id_col is set, keep only last occurrence of duplicate IDs.
    copy : list[str], optional
        Columns to copy directly without transposing.
    where : str, optional
        Filter expression applied to input data (pandas query syntax).
    name : str, default '_NAME_'
        Name for the column holding original variable names.
        Set to empty string to exclude this column.
    label : str, default '_LABEL_'
        Name for the column holding original variable labels.
        Set to empty string to exclude this column.
    col : list[str], optional
        Names to assign to the transposed value columns (COL1, COL2, ...).

    Returns
    -------
    pd.DataFrame
        Transposed dataset.
    """
    df = data.copy()

    # Apply where filter
    if where:
        df = df.query(where)

    # Determine variables to transpose
    if var is None:
        var = list(df.select_dtypes(include="number").columns)
        if by:
            var = [v for v in var if v not in by]
        if copy:
            var = [v for v in var if v not in copy]

    # Sort handling
    if notsorted:
        sort = False
    if sort and by:
        df = df.sort_values(by=by).reset_index(drop=True)

    # Handle ID-based transpose (pivot)
    if id_col:
        if let:
            df = df.drop_duplicates(
                subset=(by or []) + [id_col], keep="last"
            )
        pivot_index = by if by else df.index
        result = df.pivot_table(
            index=by or None,
            columns=id_col,
            values=var,
            aggfunc="first",
        )
        # Flatten MultiIndex columns
        if isinstance(result.columns, pd.MultiIndex):
            result.columns = [
                f"{v}_{c}" if len(var) > 1 else str(c)
                for v, c in result.columns
            ]
        result = result.reset_index()
        return result

    # Standard melt-based transpose (equivalent to PROC TRANSPOSE default)
    if by:
        groups = []
        for _, group_df in df.groupby(by, sort=False):
            melted = _melt_group(group_df, by, var, copy, name, prefix)
            groups.append(melted)
        result = pd.concat(groups, ignore_index=True)
    else:
        result = _melt_group(df, by or [], var, copy, name, prefix)

    # Handle _NAME_ column
    if not name:
        if "_NAME_" in result.columns:
            result = result.drop(columns=["_NAME_"])
    elif name != "_NAME_" and "_NAME_" in result.columns:
        result = result.rename(columns={"_NAME_": name})

    # Handle _LABEL_ column - drop by default since pandas has no native labels
    if not label:
        if "_LABEL_" in result.columns:
            result = result.drop(columns=["_LABEL_"])
    elif "_LABEL_" in result.columns and label != "_LABEL_":
        result = result.rename(columns={"_LABEL_": label})

    # Rename COL columns
    if col:
        col_prefix = prefix or "COL"
        rename_map = {}
        for i, new_name in enumerate(col, start=1):
            old_name = f"{col_prefix}{i}"
            if old_name in result.columns:
                rename_map[old_name] = new_name
        result = result.rename(columns=rename_map)

    return result.reset_index(drop=True)


def _melt_group(
    df: pd.DataFrame,
    by: list[str],
    var: list[str],
    copy: Optional[list[str]],
    name: str,
    prefix: Optional[str],
) -> pd.DataFrame:
    """Melt a single group for transpose."""
    col_prefix = prefix or "COL"

    # Build transposed rows
    if by:
        by_values = df[by].iloc[0].to_dict()
    else:
        by_values = {}

    copy_values = {}
    if copy:
        copy_values = df[copy].iloc[0].to_dict()

    # Each var becomes a row with its value(s)
    rows = []
    for v in var:
        row = {**by_values, **copy_values}
        row["_NAME_"] = v
        row["_LABEL_"] = v  # pandas has no native labels
        values = df[v].values
        for i, val in enumerate(values, start=1):
            row[f"{col_prefix}{i}"] = val
        rows.append(row)

    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# subset_data  (SAS: %subset_data)
# ---------------------------------------------------------------------------
def subset_data(
    data: pd.DataFrame,
    out: Optional[str] = None,
    where: Optional[str] = None,
    if_condition: Optional[str] = None,
    firstobs: Optional[int] = None,
    lastobs: Optional[int] = None,
    obs: Optional[str] = None,
    keep: Optional[list[str]] = None,
    drop: Optional[list[str]] = None,
    rename: Optional[dict[str, str]] = None,
) -> pd.DataFrame:
    """
    Subset a DataFrame by observations and variables, equivalent to SAS %subset_data.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset.
    out : str, optional
        Not used in Python (kept for signature parity).
    where : str, optional
        Filter expression (pandas query syntax).
    if_condition : str, optional
        Subsetting if expression (pandas query syntax).
    firstobs : int, optional
        First observation (1-based) to keep.
    lastobs : int, optional
        Last observation (1-based) to keep.
    obs : str, optional
        Observation ranges to keep, e.g. '1-5 or 11-15 or 20-30'.
        Uses 1-based indexing consistent with SAS.
    keep : list[str], optional
        Variables to keep in the output.
    drop : list[str], optional
        Variables to drop from the output.
    rename : dict[str, str], optional
        Mapping of old names to new names, e.g. {'Sex': 'Gender'}.

    Returns
    -------
    pd.DataFrame
        Subsetted dataset.
    """
    df = data.copy()

    # Apply rename first (SAS applies rename on input)
    if rename:
        df = df.rename(columns=rename)

    # Apply firstobs/lastobs (1-based to 0-based)
    if firstobs is not None or lastobs is not None:
        start = (firstobs - 1) if firstobs else 0
        end = lastobs if lastobs else len(df)
        df = df.iloc[start:end]

    # Parse and apply obs ranges
    if obs:
        mask = _parse_obs_ranges(obs, len(df))
        df = df.iloc[mask]

    # Apply where clause
    if where:
        df = df.query(where)

    # Apply if condition
    if if_condition:
        df = df.query(if_condition)

    # Apply keep/drop
    if keep:
        available = [c for c in keep if c in df.columns]
        df = df[available]
    if drop:
        df = df.drop(columns=[c for c in drop if c in df.columns])

    return df.reset_index(drop=True)


def _parse_obs_ranges(obs_str: str, n_obs: int) -> list[int]:
    """
    Parse SAS-style observation ranges like '1-5 or 11-15 or 20-30'.

    Returns list of 0-based indices.
    """
    indices = []
    # Split by 'or' (case insensitive)
    parts = re.split(r"\s+or\s+", obs_str, flags=re.IGNORECASE)
    for part in parts:
        part = part.strip()
        if "-" in part:
            start_str, end_str = part.split("-", 1)
            start = int(start_str.strip())
            end = int(end_str.strip())
            # 1-based to 0-based, clamped to dataset size
            for i in range(start - 1, min(end, n_obs)):
                if i not in indices:
                    indices.append(i)
        else:
            idx = int(part.strip()) - 1
            if 0 <= idx < n_obs and idx not in indices:
                indices.append(idx)
    return sorted(indices)


# ---------------------------------------------------------------------------
# compare  (SAS: %compare)
# ---------------------------------------------------------------------------
@dataclass
class CompareResult:
    """Result of comparing two DataFrames."""

    match: bool
    base_only_rows: pd.DataFrame
    comp_only_rows: pd.DataFrame
    value_diffs: pd.DataFrame
    base_only_cols: list[str] = field(default_factory=list)
    comp_only_cols: list[str] = field(default_factory=list)
    common_cols: list[str] = field(default_factory=list)
    n_obs_base: int = 0
    n_obs_comp: int = 0
    n_diffs: int = 0
    summary: str = ""


def compare(
    base: pd.DataFrame,
    comp: pd.DataFrame,
    by: Optional[list[str]] = None,
    criterion: float = 0.000001,
    method: str = "exact",
    maxprint: int = 50,
) -> CompareResult:
    """
    Compare two DataFrames, equivalent to SAS PROC COMPARE.

    Parameters
    ----------
    base : pd.DataFrame
        Base (reference) dataset.
    comp : pd.DataFrame
        Comparison dataset.
    by : list[str], optional
        Key columns that uniquely identify a record.
    criterion : float, default 0.000001
        Fuzz factor for numeric comparisons.
    method : str, default 'exact'
        Comparison method: 'exact', 'absolute', 'relative', 'percent'.
    maxprint : int, default 50
        Maximum number of differences to report.

    Returns
    -------
    CompareResult
        Object containing comparison results.
    """
    result = CompareResult(
        match=True,
        base_only_rows=pd.DataFrame(),
        comp_only_rows=pd.DataFrame(),
        value_diffs=pd.DataFrame(),
        n_obs_base=len(base),
        n_obs_comp=len(comp),
    )

    # Column comparison
    base_cols = set(base.columns)
    comp_cols = set(comp.columns)
    result.base_only_cols = sorted(base_cols - comp_cols)
    result.comp_only_cols = sorted(comp_cols - base_cols)
    result.common_cols = sorted(base_cols & comp_cols)

    if result.base_only_cols or result.comp_only_cols:
        result.match = False

    # If BY keys are specified, do a merge-based comparison
    if by:
        base_sorted = base.sort_values(by=by).reset_index(drop=True)
        comp_sorted = comp.sort_values(by=by).reset_index(drop=True)

        merged = base_sorted.merge(
            comp_sorted, on=by, how="outer", indicator=True, suffixes=("_base", "_comp")
        )

        # Rows only in base
        base_only_mask = merged["_merge"] == "left_only"
        if base_only_mask.any():
            result.base_only_rows = merged.loc[base_only_mask, by].reset_index(drop=True)
            result.match = False

        # Rows only in comp
        comp_only_mask = merged["_merge"] == "right_only"
        if comp_only_mask.any():
            result.comp_only_rows = merged.loc[comp_only_mask, by].reset_index(drop=True)
            result.match = False

        # Value differences for matching rows
        both_mask = merged["_merge"] == "both"
        if both_mask.any():
            both = merged[both_mask]
            compare_cols = [c for c in result.common_cols if c not in by]
            diffs = _find_value_diffs(both, compare_cols, criterion, method, by, maxprint)
            if not diffs.empty:
                result.value_diffs = diffs
                result.n_diffs = len(diffs)
                result.match = False
    else:
        # Positional comparison
        common_len = min(len(base), len(comp))
        if len(base) != len(comp):
            result.match = False

        compare_cols = [c for c in result.common_cols if c not in (by or [])]
        diffs_list = []

        for i in range(common_len):
            for col in compare_cols:
                base_val = base.iloc[i][col] if col in base.columns else None
                comp_val = comp.iloc[i][col] if col in comp.columns else None
                if not _values_equal(base_val, comp_val, criterion, method):
                    diffs_list.append({
                        "obs": i + 1,
                        "variable": col,
                        "base_value": base_val,
                        "comp_value": comp_val,
                    })
                    if len(diffs_list) >= maxprint:
                        break
            if len(diffs_list) >= maxprint:
                break

        if diffs_list:
            result.value_diffs = pd.DataFrame(diffs_list)
            result.n_diffs = len(diffs_list)
            result.match = False

    # Build summary
    lines = []
    lines.append(f"Base observations: {result.n_obs_base}")
    lines.append(f"Compare observations: {result.n_obs_comp}")
    lines.append(f"Common columns: {len(result.common_cols)}")
    if result.base_only_cols:
        lines.append(f"Columns only in base: {result.base_only_cols}")
    if result.comp_only_cols:
        lines.append(f"Columns only in compare: {result.comp_only_cols}")
    lines.append(f"Number of differences: {result.n_diffs}")
    lines.append(f"Match: {result.match}")
    result.summary = "\n".join(lines)

    return result


def _find_value_diffs(
    merged: pd.DataFrame,
    compare_cols: list[str],
    criterion: float,
    method: str,
    by: list[str],
    maxprint: int,
) -> pd.DataFrame:
    """Find value differences in merged DataFrame."""
    diffs_list = []
    for col in compare_cols:
        base_col = f"{col}_base"
        comp_col = f"{col}_comp"
        if base_col not in merged.columns or comp_col not in merged.columns:
            continue
        for idx, row in merged.iterrows():
            base_val = row[base_col]
            comp_val = row[comp_col]
            if not _values_equal(base_val, comp_val, criterion, method):
                diff_row = {c: row.get(c, row.get(f"{c}_base")) for c in by}
                diff_row["variable"] = col
                diff_row["base_value"] = base_val
                diff_row["comp_value"] = comp_val
                diffs_list.append(diff_row)
                if len(diffs_list) >= maxprint:
                    return pd.DataFrame(diffs_list)
    return pd.DataFrame(diffs_list)


def _values_equal(
    base_val: object, comp_val: object, criterion: float, method: str
) -> bool:
    """Compare two values with optional fuzz factor."""
    # Handle NaN/None
    base_na = pd.isna(base_val)
    comp_na = pd.isna(comp_val)
    if base_na and comp_na:
        return True
    if base_na or comp_na:
        return False

    # String comparison
    if isinstance(base_val, str) or isinstance(comp_val, str):
        return str(base_val) == str(comp_val)

    # Numeric comparison
    try:
        base_num = float(base_val)
        comp_num = float(comp_val)
    except (TypeError, ValueError):
        return base_val == comp_val

    if method.lower() == "exact":
        return base_num == comp_num
    elif method.lower() == "absolute":
        return abs(base_num - comp_num) <= criterion
    elif method.lower() == "relative":
        denom = max(abs(base_num), abs(comp_num))
        if denom == 0:
            return True
        return abs(base_num - comp_num) / denom <= criterion
    elif method.lower() == "percent":
        if base_num == 0:
            return comp_num == 0
        return abs((base_num - comp_num) / base_num) * 100 <= criterion
    return base_val == comp_val


# ---------------------------------------------------------------------------
# dedup_string  (SAS: %dedup_string)
# ---------------------------------------------------------------------------
def dedup_string(
    invar: str,
    dlm: str = " ",
) -> str:
    """
    Remove duplicate tokens from a string, equivalent to SAS %dedup_string.

    This operates at the data-step level in SAS - it processes a single string
    value and removes duplicate words/tokens preserving first occurrence order.

    Parameters
    ----------
    invar : str
        Input string containing potentially duplicate tokens.
    dlm : str, default ' '
        Delimiter separating tokens in the input string.

    Returns
    -------
    str
        String with duplicates removed (case-insensitive comparison,
        preserving original case of first occurrence).
    """
    if not invar:
        return ""

    tokens = invar.split(dlm) if dlm == " " else invar.split(dlm)
    # Remove empty tokens from splitting
    tokens = [t for t in tokens if t.strip()] if dlm == " " else tokens

    seen: set[str] = set()
    result: list[str] = []
    for token in tokens:
        token_upper = token.upper().strip() if dlm == " " else token.upper()
        if token_upper not in seen:
            seen.add(token_upper)
            result.append(token.strip() if dlm == " " else token)

    out_dlm = " " if dlm == " " else dlm
    return out_dlm.join(result)


# ---------------------------------------------------------------------------
# dedup_mstring  (SAS: %dedup_mstring)
# ---------------------------------------------------------------------------
def dedup_mstring(
    input_str: str,
    indlm: str = " ",
    dlm: Optional[str] = None,
) -> str:
    """
    Remove duplicate words from a string, equivalent to SAS %dedup_mstring.

    This is the macro-level (pure string) equivalent. It processes a string
    and removes duplicate tokens using configurable input/output delimiters.

    Parameters
    ----------
    input_str : str
        Input string with potentially duplicate tokens.
    indlm : str, default ' '
        Input delimiter(s) marking tokens. If multiple characters,
        each character is treated as a separate delimiter.
    dlm : str, optional
        Output delimiter. If not specified:
        - If len(indlm) == 1, uses indlm
        - If len(indlm) > 1, uses space

    Returns
    -------
    str
        String with duplicates removed.
    """
    if not input_str:
        return ""

    # Determine output delimiter
    if dlm is None:
        if len(indlm) == 1:
            dlm = indlm
        else:
            dlm = " "

    # Split by input delimiter(s)
    if len(indlm) == 1:
        tokens = input_str.split(indlm)
    else:
        # Multiple delimiter chars - split by any of them
        pattern = "[" + re.escape(indlm) + "]"
        tokens = re.split(pattern, input_str)

    # Deduplicate (case-insensitive match using indexw-like word boundary logic)
    seen: list[str] = []
    seen_upper: list[str] = []
    for token in tokens:
        token_stripped = token.strip()
        if not token_stripped:
            continue
        token_upper = token_stripped.upper()
        if token_upper not in seen_upper:
            seen.append(token_stripped)
            seen_upper.append(token_upper)

    return dlm.join(seen)


# ---------------------------------------------------------------------------
# export_csv  (SAS: %export_csv)
# ---------------------------------------------------------------------------
def export_csv(
    data: pd.DataFrame,
    path: Union[str, Path],
    replace: bool = False,
    label: bool = False,
    header: bool = True,
    lrecl: int = 32767,
    column_labels: Optional[dict[str, str]] = None,
) -> str:
    """
    Export a DataFrame to a CSV file, equivalent to SAS %export_csv.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset.
    path : str or Path
        Output file path or directory. If a directory, the filename
        defaults to 'output.csv'.
    replace : bool, default False
        Whether to overwrite an existing file.
    label : bool, default False
        Use column labels instead of names for the header row.
        Requires column_labels dict to be provided.
    header : bool, default True
        Whether to output a header row.
    lrecl : int, default 32767
        Not directly used in pandas (kept for signature parity).
    column_labels : dict[str, str], optional
        Mapping of column names to labels (used when label=True).

    Returns
    -------
    str
        Path to the created file.

    Raises
    ------
    FileExistsError
        If file exists and replace is False.
    """
    filepath = Path(path)
    if filepath.is_dir():
        filepath = filepath / "output.csv"

    if filepath.exists() and not replace:
        raise FileExistsError(
            f'"{filepath}" already exists. Specify replace=True to overwrite.'
        )

    # Determine header
    if header and label and column_labels:
        columns = [column_labels.get(c, c) for c in data.columns]
        data = data.copy()
        data.columns = columns

    data.to_csv(filepath, index=False, header=header)
    return str(filepath)


# ---------------------------------------------------------------------------
# export_xlsx  (SAS: %export_xlsx)
# ---------------------------------------------------------------------------
def export_xlsx(
    data: pd.DataFrame,
    path: Union[str, Path],
    replace: bool = False,
    label: bool = False,
    column_labels: Optional[dict[str, str]] = None,
) -> str:
    """
    Export a DataFrame to an XLSX file, equivalent to SAS %export_xlsx.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset.
    path : str or Path
        Output file path or directory.
    replace : bool, default False
        Whether to overwrite an existing file.
    label : bool, default False
        Use column labels instead of names for the header row.
    column_labels : dict[str, str], optional
        Mapping of column names to labels.

    Returns
    -------
    str
        Path to the created file.

    Raises
    ------
    FileExistsError
        If file exists and replace is False.
    """
    return export_dbms(
        data=data,
        path=path,
        dbms="xlsx",
        replace=replace,
        label=label,
        column_labels=column_labels,
    )


# ---------------------------------------------------------------------------
# export_dbms  (SAS: %export_dbms)
# ---------------------------------------------------------------------------
DBMS_EXTENSIONS = {
    "xlsx": ".xlsx",
    "xls": ".xls",
    "spss": ".sav",
    "stata": ".dta",
    "csv": ".csv",
}


def export_dbms(
    data: pd.DataFrame,
    path: Union[str, Path],
    dbms: str = "xlsx",
    replace: bool = False,
    label: bool = False,
    column_labels: Optional[dict[str, str]] = None,
    header: bool = True,
    lrecl: int = 32767,
) -> str:
    """
    Export a DataFrame to an external file, equivalent to SAS %export_dbms.

    Supports XLSX, XLS, SPSS, STATA, and CSV output formats.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset.
    path : str or Path
        Output file path or directory. If directory, filename is derived
        from 'output' + appropriate extension.
    dbms : str, default 'xlsx'
        Output format: 'xlsx', 'xls', 'spss', 'stata', or 'csv'.
    replace : bool, default False
        Whether to overwrite an existing file.
    label : bool, default False
        Use column labels instead of names.
    column_labels : dict[str, str], optional
        Mapping of column names to labels.
    header : bool, default True
        Whether to include a header row (CSV only).
    lrecl : int, default 32767
        Record length (CSV only, kept for parity).

    Returns
    -------
    str
        Path to the created file.

    Raises
    ------
    FileExistsError
        If file exists and replace is False.
    ValueError
        If dbms format is not supported.
    """
    dbms = dbms.lower()
    if dbms not in DBMS_EXTENSIONS:
        raise ValueError(
            f"Unsupported DBMS format: '{dbms}'. "
            f"Supported: {list(DBMS_EXTENSIONS.keys())}"
        )

    filepath = Path(path)
    if filepath.is_dir():
        filepath = filepath / f"output{DBMS_EXTENSIONS[dbms]}"
    elif not filepath.suffix:
        filepath = Path(f"{filepath}{DBMS_EXTENSIONS[dbms]}")

    # Check if file exists
    if filepath.exists() and not replace:
        raise FileExistsError(
            f'"{filepath}" already exists. Specify replace=True to overwrite.'
        )

    # Apply labels if requested
    df = data.copy()
    if label and column_labels:
        df.columns = [column_labels.get(c, c) for c in df.columns]

    # Ensure parent directory exists
    filepath.parent.mkdir(parents=True, exist_ok=True)

    # Export based on format
    if dbms in ("xlsx", "xls"):
        df.to_excel(filepath, index=False, engine="openpyxl")
    elif dbms == "csv":
        df.to_csv(filepath, index=False, header=header)
    elif dbms == "stata":
        # Stata requires specific column name conventions
        df_stata = df.copy()
        df_stata.columns = [
            re.sub(r"[^a-zA-Z0-9_]", "_", c)[:32] for c in df_stata.columns
        ]
        df_stata.to_stata(filepath, write_index=False)
    elif dbms == "spss":
        try:
            import pyreadstat

            pyreadstat.write_sav(df, filepath)
        except ImportError:
            raise ImportError(
                "pyreadstat is required for SPSS export. "
                "Install with: pip install pyreadstat"
            )

    # Delete .bak file if it exists (matching SAS behavior)
    bak_path = Path(f"{filepath}.bak")
    if bak_path.exists():
        bak_path.unlink()

    return str(filepath)
