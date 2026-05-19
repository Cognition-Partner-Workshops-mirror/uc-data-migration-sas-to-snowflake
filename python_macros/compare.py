"""
Python translation of SAS %compare macro.

SAS Original: ts-sas-legacy-codebase/Macro/compare.sas
Purpose: Compare two DataFrames (or two dicts of DataFrames representing libraries),
         reporting differences in structure and values, mirroring PROC COMPARE.

SAS Constructs Mapped:
  - PROC COMPARE BASE=/COMP= -> DataFrame comparison
  - BY statement -> merge on key columns for row-level comparison
  - Library comparison (LIBREF) -> dict-of-DataFrames comparison
  - FILTER= with regex -> fnmatch/regex filtering of dataset names
  - CRITERION= for numeric fuzz factor -> numpy.isclose with atol
  - METHOD=EXACT/ABSOLUTE/RELATIVE/PERCENT -> comparison method selection
  - MAXPRINT= -> limit number of differences reported
"""

import re
import numpy as np
import pandas as pd
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Union


@dataclass
class ComparisonResult:
    """Result of comparing two DataFrames or libraries.

    Attributes:
        matched: Whether the datasets are identical.
        summary: Human-readable summary of differences.
        base_only_cols: Columns only in the base dataset.
        comp_only_cols: Columns only in the compare dataset.
        common_cols: Columns in both datasets.
        base_only_rows: Number of rows only in base (when using BY keys).
        comp_only_rows: Number of rows only in compare (when using BY keys).
        value_diffs: DataFrame of cell-level differences (column, base_val, comp_val).
        datasets_report: For library comparisons, a DataFrame listing dataset matches.
    """
    matched: bool = True
    summary: str = ""
    base_only_cols: List[str] = field(default_factory=list)
    comp_only_cols: List[str] = field(default_factory=list)
    common_cols: List[str] = field(default_factory=list)
    base_only_rows: int = 0
    comp_only_rows: int = 0
    value_diffs: Optional[pd.DataFrame] = None
    datasets_report: Optional[pd.DataFrame] = None


def _compare_values(
    base_val, comp_val, method: str = "EXACT", criterion: float = 0.000001
) -> bool:
    """Compare two values using the specified method and fuzz factor.

    Maps SAS PROC COMPARE METHOD= options to numpy comparison logic.
    """
    # Handle missing/NaN values: both NaN = match, one NaN = mismatch
    base_nan = pd.isna(base_val)
    comp_nan = pd.isna(comp_val)
    if base_nan and comp_nan:
        return True
    if base_nan or comp_nan:
        return False

    # Non-numeric comparison: direct equality
    if not isinstance(base_val, (int, float, np.integer, np.floating)):
        return base_val == comp_val

    if method == "EXACT":
        return base_val == comp_val
    elif method == "ABSOLUTE":
        return abs(base_val - comp_val) <= criterion
    elif method == "RELATIVE":
        denom = max(abs(base_val), abs(comp_val))
        if denom == 0:
            return True
        return abs(base_val - comp_val) / denom <= criterion
    elif method == "PERCENT":
        if base_val == 0:
            return comp_val == 0
        return abs((base_val - comp_val) / base_val) * 100 <= criterion
    return base_val == comp_val


def compare(
    base: Union[pd.DataFrame, Dict[str, pd.DataFrame]],
    comp: Union[pd.DataFrame, Dict[str, pd.DataFrame]],
    by: Optional[List[str]] = None,
    filter_pattern: Optional[str] = None,
    maxprint: int = 50,
    criterion: float = 0.000001,
    method: str = "EXACT",
) -> ComparisonResult:
    """Compare two DataFrames or two libraries (dicts of DataFrames).

    Args:
        base: Base DataFrame or dict of DataFrames (BASE= in SAS).
        comp: Compare DataFrame or dict of DataFrames (COMP= in SAS).
        by: Key columns for row-level alignment (BY= in SAS).
        filter_pattern: Regex pattern to filter dataset names in library mode.
        maxprint: Maximum number of value differences to report.
        criterion: Fuzz factor for numeric comparisons (CRITERION= in SAS).
        method: Comparison method - EXACT, ABSOLUTE, RELATIVE, or PERCENT.

    Returns:
        ComparisonResult with detailed difference information.
    """
    # Library comparison mode: compare dicts of DataFrames
    if isinstance(base, dict) and isinstance(comp, dict):
        return _compare_libraries(
            base, comp, by=by, filter_pattern=filter_pattern,
            maxprint=maxprint, criterion=criterion, method=method
        )

    # Dataset comparison mode
    result = ComparisonResult()
    base_cols = set(base.columns)
    comp_cols = set(comp.columns)

    result.base_only_cols = sorted(base_cols - comp_cols)
    result.comp_only_cols = sorted(comp_cols - base_cols)
    result.common_cols = sorted(base_cols & comp_cols)

    if result.base_only_cols or result.comp_only_cols:
        result.matched = False

    # Row-level comparison using BY keys
    if by:
        merged = base.merge(
            comp, on=by, how="outer", suffixes=("_base", "_comp"), indicator=True
        )
        result.base_only_rows = int((merged["_merge"] == "left_only").sum())
        result.comp_only_rows = int((merged["_merge"] == "right_only").sum())

        if result.base_only_rows > 0 or result.comp_only_rows > 0:
            result.matched = False

        # Compare values in common columns for matched rows
        both = merged[merged["_merge"] == "both"]
        common_value_cols = [
            c for c in result.common_cols if c not in by
        ]
        diffs = []
        for col in common_value_cols:
            base_col = f"{col}_base"
            comp_col = f"{col}_comp"
            if base_col not in both.columns or comp_col not in both.columns:
                continue
            for idx, row in both.iterrows():
                if not _compare_values(
                    row[base_col], row[comp_col], method, criterion
                ):
                    key_vals = {k: row[k] for k in by}
                    diffs.append({
                        **key_vals,
                        "column": col,
                        "base_value": row[base_col],
                        "comp_value": row[comp_col],
                    })
                    if len(diffs) >= maxprint:
                        break
            if len(diffs) >= maxprint:
                break

        if diffs:
            result.matched = False
            result.value_diffs = pd.DataFrame(diffs)
    else:
        # No BY keys: positional comparison
        min_rows = min(len(base), len(comp))
        if len(base) != len(comp):
            result.matched = False
            result.base_only_rows = max(0, len(base) - len(comp))
            result.comp_only_rows = max(0, len(comp) - len(base))

        diffs = []
        for col in result.common_cols:
            for i in range(min_rows):
                if not _compare_values(
                    base[col].iloc[i], comp[col].iloc[i], method, criterion
                ):
                    diffs.append({
                        "row": i + 1,
                        "column": col,
                        "base_value": base[col].iloc[i],
                        "comp_value": comp[col].iloc[i],
                    })
                    if len(diffs) >= maxprint:
                        break
            if len(diffs) >= maxprint:
                break

        if diffs:
            result.matched = False
            result.value_diffs = pd.DataFrame(diffs)

    # Build summary
    parts = []
    if result.matched:
        parts.append("Datasets are identical.")
    else:
        if result.base_only_cols:
            parts.append(f"Columns only in base: {result.base_only_cols}")
        if result.comp_only_cols:
            parts.append(f"Columns only in compare: {result.comp_only_cols}")
        if result.base_only_rows:
            parts.append(f"Rows only in base: {result.base_only_rows}")
        if result.comp_only_rows:
            parts.append(f"Rows only in compare: {result.comp_only_rows}")
        if result.value_diffs is not None:
            parts.append(f"Value differences found: {len(result.value_diffs)}")
    result.summary = " | ".join(parts)

    return result


def _compare_libraries(
    base: Dict[str, pd.DataFrame],
    comp: Dict[str, pd.DataFrame],
    by: Optional[List[str]] = None,
    filter_pattern: Optional[str] = None,
    maxprint: int = 50,
    criterion: float = 0.000001,
    method: str = "EXACT",
) -> ComparisonResult:
    """Compare two library-like dicts of DataFrames.

    Mirrors SAS library-level PROC COMPARE: identifies matched/unmatched
    datasets, then recursively compares each matched pair.
    """
    result = ComparisonResult()
    base_names = set(base.keys())
    comp_names = set(comp.keys())

    # Apply filter pattern if specified (regex match on dataset names)
    # In SAS, the FILTER option restricts which datasets are considered
    if filter_pattern:
        pattern = re.compile(filter_pattern, re.IGNORECASE)
        base_names = {n for n in base_names if pattern.search(n)}
        comp_names = {n for n in comp_names if pattern.search(n)}

    matched_names = base_names & comp_names
    base_only = sorted(base_names - comp_names)
    comp_only = sorted(comp_names - base_names)

    # Build datasets report (equivalent to SAS library comparison report)
    rows = []
    for name in sorted(base_names | comp_names):
        in_base = name in base_names
        in_comp = name in comp_names
        rows.append({
            "dataset": name,
            "in_base": in_base,
            "in_comp": in_comp,
            "matched": "MATCHED" if (in_base and in_comp) else "NO MATCH",
            "base_nobs": len(base[name]) if in_base else None,
            "comp_nobs": len(comp[name]) if in_comp else None,
        })
    result.datasets_report = pd.DataFrame(rows)

    if base_only or comp_only:
        result.matched = False

    # Compare each matched dataset pair
    dataset_results = {}
    for name in sorted(matched_names):
        ds_result = compare(
            base[name], comp[name],
            by=by, maxprint=maxprint,
            criterion=criterion, method=method
        )
        dataset_results[name] = ds_result
        if not ds_result.matched:
            result.matched = False

    # Build summary
    parts = [f"Library comparison: {len(matched_names)} matched datasets"]
    if base_only:
        parts.append(f"Base-only datasets: {base_only}")
    if comp_only:
        parts.append(f"Compare-only datasets: {comp_only}")
    for name, ds_result in dataset_results.items():
        if not ds_result.matched:
            parts.append(f"  {name}: {ds_result.summary}")
    result.summary = " | ".join(parts)

    return result
