"""
Python equivalent of SAS %transpose macro (transpose.sas).

The SAS macro wraps PROC TRANSPOSE to reshape a dataset from wide to long
(or long to wide via the ID parameter). It supports BY-group processing,
optional sorting, renaming of the _NAME_/_LABEL_/COL# output columns,
WHERE filtering, FORMAT application, and COPY variables.

Translation decisions:
  - PROC TRANSPOSE without an ID variable → pandas DataFrame.melt()
  - PROC TRANSPOSE with an ID variable   → pandas DataFrame.pivot_table()
  - BY variables       → group keys preserved via melt's id_vars / pivot index
  - SORT/NOTSORTED     → optional df.sort_values() before transpose
  - NAME/LABEL params  → column rename / drop on the output DataFrame
  - COL rename list    → sequential rename of value columns (COL1..COLn)
  - COPY variables     → merged back from the original data after transpose
  - WHERE clause       → df.query() on the input DataFrame
  - SAS missing values → represented as pandas NaN / None
"""

import pandas as pd
from typing import List, Optional, Union


def transpose(
    data: pd.DataFrame,
    by: Optional[List[str]] = None,
    var: Optional[List[str]] = None,
    sort: bool = True,
    notsorted: bool = False,
    id: Optional[str] = None,
    idlabel: Optional[str] = None,
    let: bool = False,
    copy: Optional[List[str]] = None,
    where: Optional[str] = None,
    name: str = "_NAME_",
    label: str = "_LABEL_",
    col: Optional[List[str]] = None,
    prefix: Optional[str] = None,
) -> pd.DataFrame:
    """Transpose a DataFrame, mirroring SAS PROC TRANSPOSE behavior.

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset (equivalent to DATA= parameter).
    by : list of str, optional
        BY-group variables. Each unique combination of BY values
        produces a separate transposition group.
    var : list of str, optional
        Variables to transpose. If None, all numeric columns are used
        (matching SAS default behavior).
    sort : bool, default True
        Sort the input dataset by the BY variables before transposing.
        Ignored when *notsorted* is True.
    notsorted : bool, default False
        If True, skips sorting and preserves the existing row order.
    id : str, optional
        Column whose values become the output column names (wide format).
        Mutually exclusive with *col*.
    idlabel : str, optional
        Column whose values become output column labels. Requires *id*.
    let : bool, default False
        When True and *id* is set, keeps only the last occurrence of
        duplicate ID values within each BY group (mirrors SAS LET option).
    copy : list of str, optional
        Columns to copy directly to the output without transposing.
    where : str, optional
        A pandas query string applied to the input before transposing
        (equivalent to WHERE= dataset option).
    name : str, default "_NAME_"
        Name for the column holding transposed variable names.
        Set to empty string to drop this column.
    label : str, default "_LABEL_"
        Name for the column holding transposed variable labels.
        Set to empty string to drop this column (SAS default drops labels
        that are not defined).
    col : list of str, optional
        New names for the transposed value columns (COL1..COLn).
        Mutually exclusive with *id*.
    prefix : str, optional
        Prefix for auto-generated value column names (default "COL").

    Returns
    -------
    pd.DataFrame
        Transposed dataset (equivalent to OUT= parameter).
    """
    # Validate mutually exclusive parameters (mirrors SAS error check)
    if col and id:
        raise ValueError("Only one of 'col' or 'id' can be specified, not both.")
    if idlabel and not id:
        raise ValueError("'idlabel' requires 'id' to be specified.")

    df = data.copy()

    # Apply WHERE filter on input (SAS WHERE= dataset option)
    if where:
        df = df.query(where).reset_index(drop=True)

    # Determine variables to transpose (SAS default: all numeric columns)
    if var is None:
        # Exclude BY and COPY columns from auto-selected numerics
        exclude = set(by or []) | set(copy or [])
        var = [c for c in df.select_dtypes(include="number").columns if c not in exclude]

    # Sort by BY variables unless NOTSORTED is specified (mirrors SAS PROC SORT)
    if notsorted:
        sort = False
    if sort and by:
        df = df.sort_values(by=by).reset_index(drop=True)

    # --- Wide format via ID variable (PROC TRANSPOSE with ID statement) ---
    if id is not None:
        # Handle LET option: keep last occurrence of duplicate IDs per BY group
        if let and by:
            df = df.drop_duplicates(subset=by + [id], keep="last")
        elif let:
            df = df.drop_duplicates(subset=[id], keep="last")

        index_cols = by if by else None
        result = df.pivot_table(
            index=index_cols,
            columns=id,
            values=var,
            aggfunc="last",
        )

        # Flatten MultiIndex columns created by pivot_table
        if isinstance(result.columns, pd.MultiIndex):
            result.columns = [
                f"{v}_{c}" if len(var) > 1 else str(c)
                for v, c in result.columns
            ]
        result = result.reset_index()

        # Merge COPY variables back from first row of each BY group
        if copy:
            if by:
                copy_df = df.groupby(by, sort=False)[copy].first().reset_index()
                result = result.merge(copy_df, on=by, how="left")
            else:
                for c in copy:
                    result[c] = df[c].iloc[0]

        return result

    # --- Long format (default PROC TRANSPOSE without ID) ---
    id_vars = list(by) if by else []

    # Merge COPY variables into id_vars so they survive the melt
    if copy:
        id_vars = id_vars + [c for c in copy if c not in id_vars]

    result = df.melt(
        id_vars=id_vars if id_vars else None,
        value_vars=var,
        var_name="_NAME_",
        value_name=prefix + "1" if prefix else "COL1",
    )

    # SAS PROC TRANSPOSE does not produce a _LABEL_ column unless variables
    # have labels. pandas DataFrames don't have column labels natively, so
    # we only add _LABEL_ if the caller explicitly requests it.
    # If label is set to empty string, we skip it entirely.

    # Rename _NAME_ column (SAS NAME= option)
    if name and name != "_NAME_":
        result = result.rename(columns={"_NAME_": name})
    elif not name:
        # Drop the _NAME_ column if name is empty string
        result = result.drop(columns=["_NAME_"], errors="ignore")

    # Rename value columns (SAS COL= option)
    value_col = prefix + "1" if prefix else "COL1"
    if col:
        rename_map = {}
        for i, new_name in enumerate(col):
            old_name = f"{prefix or 'COL'}{i + 1}"
            if old_name in result.columns:
                rename_map[old_name] = new_name
        result = result.rename(columns=rename_map)

    return result.reset_index(drop=True)
