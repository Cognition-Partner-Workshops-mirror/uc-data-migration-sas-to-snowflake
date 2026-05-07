"""
Python equivalent of SAS %compare macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/compare.sas
Purpose: Compare two datasets (or two collections of datasets) and report
         differences in structure and values.

SAS constructs translated:
  - PROC COMPARE -> pandas DataFrame comparison with tolerance
  - BY/ID statement -> merge on key columns for row matching
  - MAXPRINT -> limit on reported differences
  - CRITERION -> numeric tolerance for floating-point comparison
  - METHOD=EXACT/ABSOLUTE/RELATIVE/PERCENT -> comparison methods
  - Library comparison -> comparing dict-of-DataFrames
"""

import pandas as pd
import numpy as np
from typing import Optional, List, Dict, Union
from dataclasses import dataclass, field


@dataclass
class CompareResult:
    """
    Results of a dataset comparison, mirroring PROC COMPARE output.

    Attributes
    ----------
    datasets_match : bool
        True if base and compare datasets are identical.
    common_columns : list of str
        Columns present in both datasets.
    base_only_columns : list of str
        Columns only in the base dataset.
    comp_only_columns : list of str
        Columns only in the compare dataset.
    base_only_rows : pd.DataFrame
        Rows only in base (not matched by keys).
    comp_only_rows : pd.DataFrame
        Rows only in compare (not matched by keys).
    value_diffs : pd.DataFrame
        DataFrame showing value-level differences for matched rows.
    n_obs_base : int
        Number of observations in base.
    n_obs_comp : int
        Number of observations in compare.
    n_diffs : int
        Total number of value differences found.
    """

    datasets_match: bool = True
    common_columns: List[str] = field(default_factory=list)
    base_only_columns: List[str] = field(default_factory=list)
    comp_only_columns: List[str] = field(default_factory=list)
    base_only_rows: pd.DataFrame = field(default_factory=pd.DataFrame)
    comp_only_rows: pd.DataFrame = field(default_factory=pd.DataFrame)
    value_diffs: pd.DataFrame = field(default_factory=pd.DataFrame)
    n_obs_base: int = 0
    n_obs_comp: int = 0
    n_diffs: int = 0


def compare(
    base: pd.DataFrame,
    comp: pd.DataFrame,
    by: Optional[List[str]] = None,
    criterion: float = 0.000001,
    method: str = "exact",
    maxprint: int = 50,
) -> CompareResult:
    """
    Compare two DataFrames, reporting structural and value differences.

    Mirrors PROC COMPARE behavior:
    - Identifies columns unique to each dataset
    - Identifies rows unique to each dataset (via BY keys)
    - Compares values for matched rows on common columns
    - Applies numeric tolerance per the specified method

    Parameters
    ----------
    base : pd.DataFrame
        Base (reference) dataset. Equivalent to BASE= parameter.
    comp : pd.DataFrame
        Compare (test) dataset. Equivalent to COMP= parameter.
    by : list of str, optional
        Key columns for row matching (equivalent to BY=/ID= in PROC COMPARE).
        If None, rows are compared positionally.
    criterion : float, default 0.000001
        Numeric tolerance threshold. Equivalent to CRITERION= parameter.
    method : str, default "exact"
        Comparison method: "exact", "absolute", "relative", "percent".
        - exact: values must be bit-for-bit identical
        - absolute: abs(base - comp) <= criterion
        - relative: abs(base - comp) / max(abs(base), abs(comp)) <= criterion
        - percent: abs(base - comp) / abs(base) * 100 <= criterion
    maxprint : int, default 50
        Maximum number of differences to include in value_diffs.

    Returns
    -------
    CompareResult
        Object containing all comparison results.
    """
    result = CompareResult()
    result.n_obs_base = len(base)
    result.n_obs_comp = len(comp)

    # Identify column differences (SAS: listbasevar/listcompvar)
    base_cols = set(base.columns)
    comp_cols = set(comp.columns)
    result.common_columns = sorted(base_cols & comp_cols)
    result.base_only_columns = sorted(base_cols - comp_cols)
    result.comp_only_columns = sorted(comp_cols - base_cols)

    if result.base_only_columns or result.comp_only_columns:
        result.datasets_match = False

    # Merge datasets to identify matched/unmatched rows
    if by:
        # Sort both datasets by BY variables (SAS PROC COMPARE requirement)
        base_sorted = base.sort_values(by=by).reset_index(drop=True)
        comp_sorted = comp.sort_values(by=by).reset_index(drop=True)

        # Identify rows not in both datasets (SAS merge with in= flags)
        merged = base_sorted[by].merge(
            comp_sorted[by], on=by, how="outer", indicator=True
        )
        base_only_keys = merged[merged["_merge"] == "left_only"][by]
        comp_only_keys = merged[merged["_merge"] == "right_only"][by]

        if not base_only_keys.empty:
            result.base_only_rows = base_sorted.merge(base_only_keys, on=by)
            result.datasets_match = False
        if not comp_only_keys.empty:
            result.comp_only_rows = comp_sorted.merge(comp_only_keys, on=by)
            result.datasets_match = False

        # Get matched rows for value comparison
        both_keys = merged[merged["_merge"] == "both"][by]
        base_matched = base_sorted.merge(both_keys, on=by)
        comp_matched = comp_sorted.merge(both_keys, on=by)
    else:
        # Positional comparison: compare row-by-row up to min length
        min_len = min(len(base), len(comp))
        base_matched = base.iloc[:min_len].reset_index(drop=True)
        comp_matched = comp.iloc[:min_len].reset_index(drop=True)

        if len(base) > min_len:
            result.base_only_rows = base.iloc[min_len:].reset_index(drop=True)
            result.datasets_match = False
        if len(comp) > min_len:
            result.comp_only_rows = comp.iloc[min_len:].reset_index(drop=True)
            result.datasets_match = False

    # Compare values on common columns for matched rows
    compare_cols = [c for c in result.common_columns if c not in (by or [])]
    diffs_list = []

    for col in compare_cols:
        if col not in base_matched.columns or col not in comp_matched.columns:
            continue

        base_vals = base_matched[col].reset_index(drop=True)
        comp_vals = comp_matched[col].reset_index(drop=True)

        # Determine if column is numeric
        is_numeric = pd.api.types.is_numeric_dtype(base_vals)

        for i in range(len(base_vals)):
            bv = base_vals.iloc[i]
            cv = comp_vals.iloc[i]

            # Handle NaN/missing: both NaN = match, one NaN = diff
            b_missing = pd.isna(bv)
            c_missing = pd.isna(cv)
            if b_missing and c_missing:
                continue
            if b_missing or c_missing:
                diff_row = {"row": i + 1, "column": col, "base": bv, "compare": cv}
                if by:
                    for k in by:
                        diff_row[k] = base_matched[k].iloc[i]
                diffs_list.append(diff_row)
                continue

            # Compare values based on method
            values_match = False
            if is_numeric:
                method_lower = method.lower()
                if method_lower == "exact":
                    values_match = (bv == cv)
                elif method_lower == "absolute":
                    values_match = abs(bv - cv) <= criterion
                elif method_lower == "relative":
                    denom = max(abs(bv), abs(cv))
                    values_match = (abs(bv - cv) / denom <= criterion) if denom != 0 else (bv == cv)
                elif method_lower == "percent":
                    values_match = (abs(bv - cv) / abs(bv) * 100 <= criterion) if bv != 0 else (bv == cv)
            else:
                values_match = (bv == cv)

            if not values_match:
                diff_row = {"row": i + 1, "column": col, "base": bv, "compare": cv}
                if by:
                    for k in by:
                        diff_row[k] = base_matched[k].iloc[i]
                diffs_list.append(diff_row)

            # Respect maxprint limit
            if len(diffs_list) >= maxprint:
                break
        if len(diffs_list) >= maxprint:
            break

    if diffs_list:
        result.value_diffs = pd.DataFrame(diffs_list)
        result.n_diffs = len(diffs_list)
        result.datasets_match = False

    return result


def compare_libraries(
    base_lib: Dict[str, pd.DataFrame],
    comp_lib: Dict[str, pd.DataFrame],
    by: Optional[Dict[str, List[str]]] = None,
    filter_pattern: Optional[str] = None,
    criterion: float = 0.000001,
    method: str = "exact",
) -> Dict[str, Union[CompareResult, pd.DataFrame]]:
    """
    Compare two collections (libraries) of datasets.

    Mirrors the SAS %compare macro library-level comparison.

    Parameters
    ----------
    base_lib : dict of {name: DataFrame}
        Base library (collection of datasets).
    comp_lib : dict of {name: DataFrame}
        Compare library (collection of datasets).
    by : dict of {dataset_name: list of key columns}, optional
        Per-dataset key columns for row matching.
    filter_pattern : str, optional
        Regex pattern to filter dataset names.
    criterion : float, default 0.000001
        Numeric tolerance.
    method : str, default "exact"
        Comparison method.

    Returns
    -------
    dict
        "summary": DataFrame with library-level comparison report,
        plus per-dataset CompareResult entries.
    """
    import re as re_module

    base_names = set(base_lib.keys())
    comp_names = set(comp_lib.keys())

    # Apply filter if specified
    if filter_pattern:
        pattern = re_module.compile(filter_pattern, re_module.IGNORECASE)
        base_names = {n for n in base_names if pattern.search(n)}

    # Build summary report (matches SAS library comparison report)
    all_names = base_names | comp_names
    summary_rows = []
    for name in sorted(all_names):
        in_base = name in base_names
        in_comp = name in comp_names
        matched = "MATCHED" if (in_base and in_comp) else "NO MATCH"
        summary_rows.append({
            "in_base": int(in_base),
            "in_comp": int(in_comp),
            "matched": matched,
            "memname": name,
            "base_nobs": len(base_lib[name]) if in_base else None,
            "comp_nobs": len(comp_lib[name]) if in_comp else None,
        })

    results = {"summary": pd.DataFrame(summary_rows)}

    # Compare matched datasets
    matched_names = base_names & comp_names
    for name in sorted(matched_names):
        ds_by = by.get(name) if by else None
        results[name] = compare(
            base=base_lib[name],
            comp=comp_lib[name],
            by=ds_by,
            criterion=criterion,
            method=method,
        )

    return results
