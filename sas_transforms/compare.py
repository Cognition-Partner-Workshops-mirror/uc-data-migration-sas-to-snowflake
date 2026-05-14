"""
Python equivalent of SAS %compare macro (compare.sas).

The SAS macro wraps PROC COMPARE to compare two datasets (or two libraries
of datasets). It reports on:
  - Observation-level differences (records in one but not the other)
  - Variable-level differences (columns present/absent/different types)
  - Value-level differences (cell-by-cell comparison with numeric fuzz)

Translation decisions:
  - Library comparison → compare two dicts of {name: DataFrame}
  - Dataset comparison → compare two DataFrames directly
  - BY variables       → merge on these columns to align rows
  - CRITERION/METHOD   → numeric tolerance for float comparison
  - SAS missing (.)    → pandas NaN; two NaN values are considered equal
    (matching SAS behavior where both-missing is not a difference)
  - MAXPRINT           → not needed in Python; full results returned as dicts
  - CHECKOBS           → all unmatched records returned in the result
  - The result is a dict with structured comparison data, not printed output
"""

import pandas as pd
import numpy as np
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field


@dataclass
class CompareResult:
    """Structured result of a dataset comparison.

    Mirrors the information produced by SAS PROC COMPARE output.
    """
    # Whether the datasets are identical
    datasets_equal: bool = True

    # Observations summary
    base_nobs: int = 0
    comp_nobs: int = 0

    # Variables only in base / only in compare
    base_only_vars: List[str] = field(default_factory=list)
    comp_only_vars: List[str] = field(default_factory=list)
    common_vars: List[str] = field(default_factory=list)

    # Records only in base / only in compare (when BY is used)
    base_only_rows: Optional[pd.DataFrame] = None
    comp_only_rows: Optional[pd.DataFrame] = None

    # Value-level differences: list of {by_keys, variable, base_value, comp_value}
    value_diffs: Optional[pd.DataFrame] = None

    # Number of value differences found
    n_diffs: int = 0


def compare(
    base: Union[pd.DataFrame, Dict[str, pd.DataFrame]],
    comp: Union[pd.DataFrame, Dict[str, pd.DataFrame]],
    by: Optional[List[str]] = None,
    criterion: float = 0.000001,
    method: str = "exact",
    maxprint: int = 50,
) -> Union[CompareResult, Dict[str, CompareResult]]:
    """Compare two datasets or two libraries (dicts of DataFrames).

    Parameters
    ----------
    base : DataFrame or dict of DataFrames
        Base dataset or library (BASE= parameter).
    comp : DataFrame or dict of DataFrames
        Compare dataset or library (COMP= parameter).
    by : list of str, optional
        Key columns for aligning rows (BY= parameter).
        If None, rows are compared positionally.
    criterion : float, default 0.000001
        Numeric fuzz factor for float comparisons (CRITERION= parameter).
    method : str, default "exact"
        Comparison method: "exact", "absolute", "relative", "percent"
        (METHOD= parameter).
    maxprint : int, default 50
        Maximum number of value differences to record (MAXPRINT= parameter).

    Returns
    -------
    CompareResult or dict of CompareResult
        Structured comparison result(s).
    """
    # Library-level comparison (two dicts of DataFrames)
    if isinstance(base, dict) and isinstance(comp, dict):
        return _compare_libraries(base, comp, by=by, criterion=criterion,
                                  method=method, maxprint=maxprint)

    # Dataset-level comparison
    return _compare_datasets(base, comp, by=by, criterion=criterion,
                             method=method, maxprint=maxprint)


def _compare_libraries(
    base: Dict[str, pd.DataFrame],
    comp: Dict[str, pd.DataFrame],
    **kwargs,
) -> Dict[str, CompareResult]:
    """Compare two libraries (dicts of DataFrames), returning per-dataset results."""
    all_names = set(base.keys()) | set(comp.keys())
    results = {}

    for name in sorted(all_names):
        if name not in base:
            # Dataset only in compare library
            result = CompareResult(
                datasets_equal=False,
                comp_nobs=len(comp[name]),
                comp_only_vars=list(comp[name].columns),
            )
        elif name not in comp:
            # Dataset only in base library
            result = CompareResult(
                datasets_equal=False,
                base_nobs=len(base[name]),
                base_only_vars=list(base[name].columns),
            )
        else:
            # Dataset in both libraries — compare them
            # Filter BY vars to only those present in both datasets
            lib_kwargs = dict(kwargs)
            if lib_kwargs.get("by"):
                common_cols = set(base[name].columns) & set(comp[name].columns)
                valid_by = [b for b in lib_kwargs["by"] if b in common_cols]
                lib_kwargs["by"] = valid_by if valid_by else None
            result = _compare_datasets(base[name], comp[name], **lib_kwargs)
        results[name] = result

    return results


def _compare_datasets(
    base: pd.DataFrame,
    comp: pd.DataFrame,
    by: Optional[List[str]] = None,
    criterion: float = 0.000001,
    method: str = "exact",
    maxprint: int = 50,
) -> CompareResult:
    """Compare two DataFrames, producing a structured comparison result."""
    result = CompareResult()
    result.base_nobs = len(base)
    result.comp_nobs = len(comp)

    # Variable comparison (SAS reports columns only in base/compare)
    base_cols = set(base.columns)
    comp_cols = set(comp.columns)
    result.base_only_vars = sorted(base_cols - comp_cols)
    result.comp_only_vars = sorted(comp_cols - base_cols)
    result.common_vars = sorted(base_cols & comp_cols)

    if result.base_only_vars or result.comp_only_vars:
        result.datasets_equal = False

    # Align rows using BY variables or positional matching
    if by:
        # Sort both datasets by BY keys (mirrors SAS PROC SORT before COMPARE)
        base_sorted = base.sort_values(by=by).reset_index(drop=True)
        comp_sorted = comp.sort_values(by=by).reset_index(drop=True)

        # Find records only in base / only in compare
        merged = base_sorted.merge(
            comp_sorted, on=by, how="outer", indicator=True, suffixes=("_base", "_comp")
        )
        base_only_mask = merged["_merge"] == "left_only"
        comp_only_mask = merged["_merge"] == "right_only"

        if base_only_mask.any():
            result.base_only_rows = merged.loc[base_only_mask, by].reset_index(drop=True)
            result.datasets_equal = False
        if comp_only_mask.any():
            result.comp_only_rows = merged.loc[comp_only_mask, by].reset_index(drop=True)
            result.datasets_equal = False

        # Value comparison on matched rows
        both_mask = merged["_merge"] == "both"
        if both_mask.any():
            compare_vars = [v for v in result.common_vars if v not in by]
            diffs = _compare_values(
                merged[both_mask], compare_vars, by, criterion, method, maxprint
            )
            if diffs is not None and len(diffs) > 0:
                result.value_diffs = diffs
                result.n_diffs = len(diffs)
                result.datasets_equal = False
    else:
        # Positional comparison (no BY variables)
        min_rows = min(len(base), len(comp))
        if len(base) != len(comp):
            result.datasets_equal = False

        compare_vars = [v for v in result.common_vars]
        if min_rows > 0:
            # Create a merged frame for positional comparison
            merged = pd.DataFrame()
            for v in compare_vars:
                merged[f"{v}_base"] = base[v].iloc[:min_rows].reset_index(drop=True)
                merged[f"{v}_comp"] = comp[v].iloc[:min_rows].reset_index(drop=True)

            diffs_list = []
            for v in compare_vars:
                base_vals = merged[f"{v}_base"]
                comp_vals = merged[f"{v}_comp"]
                diff_mask = _values_differ(base_vals, comp_vals, criterion, method)
                if diff_mask.any():
                    for idx in diff_mask[diff_mask].index:
                        if len(diffs_list) >= maxprint:
                            break
                        diffs_list.append({
                            "row": idx + 1,  # 1-based like SAS _N_
                            "variable": v,
                            "base_value": base_vals.iloc[idx],
                            "comp_value": comp_vals.iloc[idx],
                        })

            if diffs_list:
                result.value_diffs = pd.DataFrame(diffs_list)
                result.n_diffs = len(diffs_list)
                result.datasets_equal = False

    return result


def _compare_values(
    merged: pd.DataFrame,
    compare_vars: List[str],
    by: List[str],
    criterion: float,
    method: str,
    maxprint: int,
) -> Optional[pd.DataFrame]:
    """Compare cell values in merged DataFrame, collecting differences."""
    diffs_list = []

    for v in compare_vars:
        base_col = f"{v}_base"
        comp_col = f"{v}_comp"

        if base_col not in merged.columns or comp_col not in merged.columns:
            continue

        base_vals = merged[base_col]
        comp_vals = merged[comp_col]
        diff_mask = _values_differ(base_vals, comp_vals, criterion, method)

        if diff_mask.any():
            for idx in diff_mask[diff_mask].index:
                if len(diffs_list) >= maxprint:
                    break
                row_data = {"variable": v}
                # Include BY key values to identify the row
                for b in by:
                    row_data[b] = merged.loc[idx, b]
                row_data["base_value"] = base_vals.loc[idx]
                row_data["comp_value"] = comp_vals.loc[idx]
                diffs_list.append(row_data)

    return pd.DataFrame(diffs_list) if diffs_list else None


def _values_differ(
    base_vals: pd.Series,
    comp_vals: pd.Series,
    criterion: float,
    method: str,
) -> pd.Series:
    """Determine which value pairs differ, respecting numeric tolerance.

    SAS treats two missing values as equal (not a difference).
    """
    # Both NaN → not different (SAS convention)
    both_missing = base_vals.isna() & comp_vals.isna()

    # One NaN, one not → different
    one_missing = base_vals.isna() ^ comp_vals.isna()

    # For non-missing pairs, check by type
    # Numeric comparison with tolerance
    if pd.api.types.is_numeric_dtype(base_vals) and pd.api.types.is_numeric_dtype(comp_vals):
        if method == "exact":
            not_equal = base_vals != comp_vals
        elif method == "absolute":
            not_equal = (base_vals - comp_vals).abs() > criterion
        elif method == "relative":
            # Relative to the base value
            denom = base_vals.abs().replace(0, np.nan)
            not_equal = ((base_vals - comp_vals).abs() / denom) > criterion
        elif method == "percent":
            denom = base_vals.abs().replace(0, np.nan)
            not_equal = ((base_vals - comp_vals).abs() / denom * 100) > criterion
        else:
            not_equal = base_vals != comp_vals
    else:
        # String / categorical comparison (exact match)
        not_equal = base_vals.astype(str) != comp_vals.astype(str)

    # Combine: different if (one_missing) or (both present and not_equal)
    # but not different if both_missing
    return (one_missing | (not_equal & ~both_missing)) & ~both_missing
