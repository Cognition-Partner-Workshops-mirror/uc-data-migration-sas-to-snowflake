"""
Python equivalent of SAS %subset_data macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/subset_data.sas
Purpose: Subset a dataset by observations (rows) and variables (columns),
         with support for renaming, WHERE filters, and observation ranges.

SAS constructs translated:
  - DATA step SET with FIRSTOBS=/OBS= -> pandas .iloc[] slicing
  - WHERE statement -> pandas .query()
  - Subsetting IF -> pandas boolean indexing
  - RENAME= dataset option -> pandas .rename()
  - KEEP/DROP statements -> column selection/exclusion
  - OBS= parameter with "or" ranges -> custom row selection logic
"""

import pandas as pd
import re
from typing import Optional, List


def _parse_obs_ranges(obs_str: str, nrows: int) -> List[int]:
    """
    Parse a SAS-style observation range string into a list of 0-based row indices.

    SAS format: "1-5 or 11-15 or 20-30" or "1 or 5 or 10"
    Supports single numbers and ranges separated by "or" keyword.

    Parameters
    ----------
    obs_str : str
        Observation range specification (1-based, SAS-style).
    nrows : int
        Total number of rows in the dataset (for bounds checking).

    Returns
    -------
    list of int
        0-based row indices to keep.
    """
    indices = []
    # Split on "or" (case-insensitive)
    parts = re.split(r"\s+or\s+", obs_str.strip(), flags=re.IGNORECASE)
    for part in parts:
        part = part.strip()
        # Check if it's a range (e.g., "1-5")
        range_match = re.match(r"(\d+)\s*-\s*(\d+)", part)
        if range_match:
            start = int(range_match.group(1))
            end = int(range_match.group(2))
            # Convert 1-based to 0-based, clamp to nrows
            for i in range(max(0, start - 1), min(nrows, end)):
                indices.append(i)
        else:
            # Single number
            num_match = re.match(r"(\d+)", part)
            if num_match:
                idx = int(num_match.group(1)) - 1  # Convert to 0-based
                if 0 <= idx < nrows:
                    indices.append(idx)
    return sorted(set(indices))


def subset_data(
    data: pd.DataFrame,
    where: Optional[str] = None,
    if_condition: Optional[str] = None,
    firstobs: Optional[int] = None,
    lastobs: Optional[int] = None,
    obs: Optional[str] = None,
    keep: Optional[List[str]] = None,
    drop: Optional[List[str]] = None,
    rename: Optional[dict] = None,
) -> pd.DataFrame:
    """
    Subset a dataset by observations and variables, with optional rename.

    Mirrors the SAS %subset_data macro logic:
    1. Apply RENAME (SAS processes rename on input)
    2. Apply FIRSTOBS/LASTOBS or OBS row selection
    3. Apply WHERE clause (operates on renamed columns)
    4. Apply subsetting IF condition
    5. Apply KEEP/DROP column selection

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset (equivalent to DATA= parameter).
    where : str, optional
        pandas query expression for row filtering.
        Equivalent to WHERE= parameter. Uses renamed column names.
    if_condition : str, optional
        pandas eval expression for subsetting IF.
        Equivalent to IF= parameter (e.g., "not Age.isna()").
    firstobs : int, optional
        First observation to keep (1-based). Equivalent to FIRSTOBS=.
    lastobs : int, optional
        Last observation to keep (1-based). Equivalent to LASTOBS=.
    obs : str, optional
        Non-contiguous observation range string (1-based).
        Format: "1-5 or 11-15 or 20". Equivalent to OBS=.
    keep : list of str, optional
        Columns to keep in output. Equivalent to KEEP=.
    drop : list of str, optional
        Columns to drop from output. Equivalent to DROP=.
    rename : dict, optional
        Column rename mapping {old_name: new_name}.
        Equivalent to RENAME= (e.g., {"Sex": "Gender"}).

    Returns
    -------
    pd.DataFrame
        Subset output dataset (equivalent to OUT= parameter).
    """
    df = data.copy()

    # Step 1: Apply RENAME on input (SAS applies rename at SET time)
    if rename:
        df = df.rename(columns=rename)

    # Step 2: Apply FIRSTOBS/LASTOBS row slicing
    if firstobs is not None or lastobs is not None:
        start = (firstobs - 1) if firstobs else 0  # Convert 1-based to 0-based
        end = lastobs if lastobs else len(df)
        df = df.iloc[start:end].reset_index(drop=True)

    # Step 3: Apply OBS= non-contiguous range selection
    if obs:
        row_indices = _parse_obs_ranges(obs, len(df))
        df = df.iloc[row_indices].reset_index(drop=True)

    # Step 4: Apply WHERE clause (post-rename, pre-IF)
    if where:
        df = df.query(where).reset_index(drop=True)

    # Step 5: Apply subsetting IF condition
    if if_condition:
        mask = df.eval(if_condition)
        df = df[mask].reset_index(drop=True)

    # Step 6: Apply KEEP/DROP column selection
    if keep:
        available = [c for c in keep if c in df.columns]
        df = df[available]
    elif drop:
        df = df.drop(columns=[c for c in drop if c in df.columns])

    return df
