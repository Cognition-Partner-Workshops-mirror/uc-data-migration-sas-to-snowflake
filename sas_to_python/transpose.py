"""
Python equivalent of SAS %transpose macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/transpose.sas
Purpose: Transpose (unpivot/pivot) a dataset with optional sorting,
         BY-group processing, variable renaming, and column naming.

SAS constructs translated:
  - PROC SORT -> pandas .sort_values()
  - PROC TRANSPOSE -> pandas .melt() (wide-to-long) or .pivot_table() (long-to-wide)
  - BY statement -> groupby semantics in melt/pivot
  - VAR statement -> value_vars in melt
  - ID statement -> pivot columns
  - NAME/LABEL options -> column rename/drop
  - COL parameter -> rename of value columns
  - NOTSORTED option -> preserve original order (no sort)
  - PREFIX option -> prefix for pivoted column names
"""

import pandas as pd
from typing import Optional, List


def transpose(
    data: pd.DataFrame,
    by: Optional[List[str]] = None,
    var: Optional[List[str]] = None,
    sort: bool = True,
    notsorted: bool = False,
    id_col: Optional[str] = None,
    idlabel: Optional[str] = None,
    let_duplicates: bool = False,
    copy: Optional[List[str]] = None,
    where: Optional[str] = None,
    prefix: Optional[str] = None,
    col: Optional[List[str]] = None,
    name: str = "_NAME_",
    label: str = "_LABEL_",
) -> pd.DataFrame:
    """
    Transpose the input dataset (wide-to-long or long-to-wide).

    Mirrors the SAS %transpose macro which wraps PROC TRANSPOSE.
    When id_col is None, performs wide-to-long (melt).
    When id_col is specified, performs long-to-wide (pivot).

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset (equivalent to DATA= parameter).
    by : list of str, optional
        BY-group variables. Rows are transposed within each BY group.
    var : list of str, optional
        Variables to transpose. If None, all numeric columns are used.
    sort : bool, default True
        Whether to sort input by BY variables before transposing.
        Equivalent to SORT=Y parameter.
    notsorted : bool, default False
        If True, do not sort and preserve original row order.
        Equivalent to NOTSORTED=Y (overrides sort=True).
    id_col : str, optional
        Column whose values become output column names (pivot).
        Equivalent to ID= parameter. Mutually exclusive with col.
    idlabel : str, optional
        Column whose values label the output columns (requires id_col).
    let_duplicates : bool, default False
        If True, keep only last occurrence of duplicate ID values.
        Equivalent to LET option.
    copy : list of str, optional
        Variables to copy directly without transposing.
    where : str, optional
        Filter condition applied to input data before transposing.
        Equivalent to WHERE= parameter.
    prefix : str, optional
        Prefix for transposed value columns (default COL or id values).
    col : list of str, optional
        Rename COL1..COLn to these names. Mutually exclusive with id_col.
    name : str, default "_NAME_"
        Name for the variable-name column. Set to "" to drop it.
    label : str, default "_LABEL_"
        Name for the variable-label column. Set to "" to drop it.

    Returns
    -------
    pd.DataFrame
        Transposed output dataset (equivalent to OUT= parameter).
    """
    # Validate mutual exclusivity of COL and ID
    if col and id_col:
        raise ValueError("Only one of 'col' or 'id_col' can be specified, not both.")

    if idlabel and not id_col:
        raise ValueError("'idlabel' requires 'id_col' to also be specified.")

    # Apply WHERE filter (SAS WHERE= dataset option)
    df = data.copy()
    if where:
        df = df.query(where).reset_index(drop=True)

    # Determine NOTSORTED behavior: if notsorted, skip sorting
    if notsorted:
        sort = False

    # Sort by BY variables if requested (equivalent to PROC SORT)
    if sort and by:
        df = df.sort_values(by=by).reset_index(drop=True)

    # Determine VAR columns: if not specified, use all numeric columns
    if var is None:
        if by:
            var = [c for c in df.select_dtypes(include="number").columns if c not in by]
        else:
            var = list(df.select_dtypes(include="number").columns)

    # Handle COPY variables: retain them alongside transposed output
    copy_data = None
    if copy and by:
        copy_data = df.groupby(by, sort=False)[copy].first().reset_index()

    # --- PIVOT (long-to-wide) when ID is specified ---
    if id_col:
        if let_duplicates:
            # Keep only last occurrence per BY-group + ID combination
            if by:
                df = df.drop_duplicates(subset=by + [id_col], keep="last")
            else:
                df = df.drop_duplicates(subset=[id_col], keep="last")

        # Perform pivot: values from VAR columns, columns from id_col
        index_cols = by if by else []
        pivot_df = df.pivot_table(
            index=index_cols if index_cols else None,
            columns=id_col,
            values=var,
            aggfunc="first",
        )

        # Flatten MultiIndex columns if multiple VAR variables
        if isinstance(pivot_df.columns, pd.MultiIndex):
            pref = prefix if prefix else ""
            pivot_df.columns = [f"{pref}{col_id}" for _, col_id in pivot_df.columns]
        else:
            if prefix:
                pivot_df.columns = [f"{prefix}{c}" for c in pivot_df.columns]

        result = pivot_df.reset_index()

        # Merge COPY variables back
        if copy_data is not None:
            result = result.merge(copy_data, on=by, how="left")

        return result

    # --- MELT (wide-to-long) when no ID specified ---
    id_vars = by if by else []

    # Include COPY variables in id_vars so they aren't melted
    if copy:
        id_vars = id_vars + [c for c in copy if c not in id_vars]

    result = df.melt(
        id_vars=id_vars,
        value_vars=var,
        var_name="_NAME_",
        value_name="COL1",
    )

    # Rename _NAME_ column per the name parameter
    if name == "":
        result = result.drop(columns=["_NAME_"])
    elif name != "_NAME_":
        result = result.rename(columns={"_NAME_": name})

    # SAS _LABEL_ column: in pandas we don't have column labels metadata,
    # so we drop it by default (label="" means drop, otherwise keep as copy of name)
    if label == "":
        pass  # No _LABEL_ column to add
    elif label != "_LABEL_":
        # Add label column as copy of name column (no separate label metadata in pandas)
        name_col = name if name else "_NAME_"
        if name_col in result.columns:
            result[label] = result[name_col]
    else:
        # Default: add _LABEL_ as copy of _NAME_ (SAS behavior when labels not set)
        name_col = name if name else "_NAME_"
        if name_col in result.columns:
            result["_LABEL_"] = result[name_col]

    # Rename COL1..COLn per the col parameter
    if col:
        # In melt mode there's only COL1; rename it
        col_mapping = {}
        for i, new_name in enumerate(col, start=1):
            old_name = f"COL{i}"
            if old_name in result.columns:
                col_mapping[old_name] = new_name
        result = result.rename(columns=col_mapping)
    elif prefix:
        # Apply prefix to value columns
        result = result.rename(columns={"COL1": f"{prefix}1"})

    return result
