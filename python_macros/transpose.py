"""
Python translation of SAS %transpose macro.

SAS Original: ts-sas-legacy-codebase/Macro/transpose.sas
Purpose: Transpose (unpivot/pivot) a pandas DataFrame, mirroring PROC TRANSPOSE behavior.

SAS Constructs Mapped:
  - PROC TRANSPOSE with BY/VAR/ID/COPY options -> pandas melt/pivot operations
  - PROC SORT before transpose -> DataFrame.sort_values()
  - _NAME_/_LABEL_ system variables -> explicit column handling
  - COL1..COLn output naming -> column rename dict
  - NOTSORTED option -> preserve original group order
"""

import pandas as pd
from typing import Optional, List


def transpose(
    data: pd.DataFrame,
    by: Optional[List[str]] = None,
    var: Optional[List[str]] = None,
    id_col: Optional[str] = None,
    id_label: Optional[str] = None,
    copy: Optional[List[str]] = None,
    prefix: str = "COL",
    sort: bool = True,
    notsorted: bool = False,
    let: bool = False,
    where: Optional[str] = None,
    col_names: Optional[List[str]] = None,
    name: str = "_NAME_",
    label: Optional[str] = "_LABEL_",
) -> pd.DataFrame:
    """Transpose a DataFrame, mirroring SAS PROC TRANSPOSE behavior.

    Args:
        data: Input DataFrame (equivalent to DATA= parameter).
        by: Group-by columns for transposing within groups.
        var: Columns to transpose. If None, all numeric columns are used.
        id_col: Column whose values become output column names (ID= in SAS).
        id_label: Column whose values label output columns (IDLABEL= in SAS).
        copy: Columns to copy directly without transposing (COPY= in SAS).
        prefix: Prefix for transposed value columns (default 'COL').
        sort: Whether to sort by `by` columns before transposing (SORT= in SAS).
        notsorted: If True, preserve original group order and skip sorting.
        let: If True, allow duplicate ID values (keep last occurrence).
        where: Query string to filter input data before transposing.
        col_names: Rename transposed value columns COL1..COLn to these names.
        name: Name for the _NAME_ column. Set to None/empty to drop it.
        label: Name for the _LABEL_ column. Set to None/empty to drop it.

    Returns:
        Transposed DataFrame (equivalent to OUT= parameter).
    """
    # Apply where filter if specified
    df = data.copy()
    if where:
        df = df.query(where)

    # If notsorted is set, skip sorting
    if notsorted:
        sort = False

    # Determine var columns: default to all numeric if not specified
    if var is None:
        var = list(df.select_dtypes(include="number").columns)
        # Exclude by columns from var
        if by:
            var = [v for v in var if v not in by]

    # Sort by the by-group columns if requested
    if sort and by:
        df = df.sort_values(by=by).reset_index(drop=True)

    # Handle COPY columns - extract them before transpose
    copy_data = None
    if copy and by:
        # Keep first value per by-group for copied columns
        copy_data = df.groupby(by, sort=False)[copy].first().reset_index()

    # Perform the transpose using ID column (pivot) or melt (no ID)
    if id_col:
        # Pivot: ID column values become output column names
        if let:
            # Keep last occurrence of duplicate ID values
            df = df.drop_duplicates(subset=(by or []) + [id_col], keep="last")

        # Use pivot_table for by-group pivoting
        if by:
            result = df.pivot_table(
                index=by, columns=id_col, values=var, aggfunc="first"
            )
            # Flatten multi-level columns if multiple var columns
            if len(var) > 1:
                result.columns = [
                    f"{v}_{c}" for v, c in result.columns
                ]
            else:
                result.columns = list(result.columns.get_level_values(-1))
            result = result.reset_index()
        else:
            result = df.set_index(id_col)[var].T
            result = result.reset_index()
            if name:
                result = result.rename(columns={"index": name})
            else:
                result = result.drop(columns=["index"], errors="ignore")
    else:
        # Melt: standard unpivot (long format)
        # Use a temporary value_name to avoid conflicts with existing columns
        _tmp_val = "__transpose_value__"
        if by:
            result = df.melt(id_vars=by, value_vars=var, value_name=_tmp_val)
        else:
            result = df.melt(value_vars=var, value_name=_tmp_val)

        # Rename the 'variable' column to _NAME_ equivalent
        if name:
            result = result.rename(columns={"variable": name})
        else:
            result = result.drop(columns=["variable"], errors="ignore")

        # Rename temporary value column to COL1 or the prefix
        value_col_name = f"{prefix}1"
        result = result.rename(columns={_tmp_val: value_col_name})

        # Apply col_names renaming if specified
        if col_names:
            for i, new_name in enumerate(col_names):
                old_name = f"{prefix}{i + 1}"
                if old_name in result.columns:
                    result = result.rename(columns={old_name: new_name})

    # Drop _LABEL_ column if label is None/empty (SAS default behavior)
    if not label:
        result = result.drop(columns=["_LABEL_"], errors="ignore")

    # Merge back COPY columns if present
    if copy_data is not None and by:
        result = result.merge(copy_data, on=by, how="left")

    return result.reset_index(drop=True)
