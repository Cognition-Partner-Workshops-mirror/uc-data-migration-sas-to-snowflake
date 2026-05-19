"""
Python translation of SAS %subset_data macro.

SAS Original: ts-sas-legacy-codebase/Macro/subset_data.sas
Purpose: Subset a DataFrame by observations (rows) and variables (columns),
         with support for renaming, where clauses, and observation ranges.

SAS Constructs Mapped:
  - DATA step SET with FIRSTOBS=/OBS= options -> iloc slicing
  - WHERE statement -> DataFrame.query()
  - Subsetting IF -> boolean mask
  - KEEP/DROP dataset options -> column selection/exclusion
  - RENAME dataset option -> DataFrame.rename()
  - OBS= range parsing (e.g., "1-5 or 11-15") -> custom range parser
"""

import re
import pandas as pd
from typing import Optional, List, Dict


def _parse_obs_ranges(obs_str: str) -> List[range]:
    """Parse SAS-style observation range string into Python ranges.

    Converts strings like '1-5 or 11-15 or 20-30' into a list of
    Python range objects. Single numbers like '7' become range(6, 7).

    Note: SAS uses 1-based indexing; we convert to 0-based internally.

    Args:
        obs_str: SAS-style observation range (e.g., '1-5 or 11-15').

    Returns:
        List of Python range objects (0-based).
    """
    ranges = []
    # Split on 'or' (case-insensitive), then parse each segment
    parts = re.split(r"\s+or\s+", obs_str.strip(), flags=re.IGNORECASE)
    for part in parts:
        part = part.strip()
        match = re.match(r"(\d+)\s*-\s*(\d+)", part)
        if match:
            # Range: convert from 1-based to 0-based
            start = int(match.group(1)) - 1
            end = int(match.group(2))
            ranges.append(range(start, end))
        elif re.match(r"^\d+$", part):
            # Single number: convert from 1-based to 0-based
            idx = int(part) - 1
            ranges.append(range(idx, idx + 1))
    return ranges


def subset_data(
    data: pd.DataFrame,
    where: Optional[str] = None,
    if_condition: Optional[str] = None,
    firstobs: Optional[int] = None,
    lastobs: Optional[int] = None,
    obs: Optional[str] = None,
    keep: Optional[List[str]] = None,
    drop: Optional[List[str]] = None,
    rename: Optional[Dict[str, str]] = None,
) -> pd.DataFrame:
    """Subset a DataFrame by observations and variables, with optional renaming.

    Args:
        data: Input DataFrame (equivalent to DATA= parameter).
        where: pandas query string to filter rows (WHERE= in SAS).
        if_condition: pandas eval expression for subsetting if (IF= in SAS).
        firstobs: First observation to keep, 1-based (FIRSTOBS= in SAS).
        lastobs: Last observation to keep, 1-based (LASTOBS= in SAS).
        obs: Observation range string like '1-5 or 11-15' (OBS= in SAS).
        keep: List of column names to keep (KEEP= in SAS).
        drop: List of column names to drop (DROP= in SAS).
        rename: Dict mapping old column names to new names (RENAME= in SAS).

    Returns:
        Subsetted DataFrame (equivalent to OUT= parameter).
    """
    df = data.copy()

    # Apply rename first (SAS applies rename before WHERE in dataset options)
    if rename:
        df = df.rename(columns=rename)

    # Apply FIRSTOBS/LASTOBS (1-based, like SAS dataset options)
    if firstobs is not None or lastobs is not None:
        start = (firstobs - 1) if firstobs else 0
        end = lastobs if lastobs else len(df)
        df = df.iloc[start:end]

    # Apply OBS range selection (non-contiguous observation ranges)
    if obs:
        ranges = _parse_obs_ranges(obs)
        # Collect indices from all ranges, clamped to DataFrame size
        indices = []
        for r in ranges:
            for i in r:
                if 0 <= i < len(data):
                    indices.append(i)
        df = data.iloc[indices].copy()
        # Re-apply rename after re-slicing from original data
        if rename:
            df = df.rename(columns=rename)

    # Apply WHERE clause (SQL-like filter)
    if where:
        df = df.query(where)

    # Apply subsetting IF (evaluated as a boolean expression)
    if if_condition:
        mask = df.eval(if_condition)
        df = df.loc[mask]

    # Apply KEEP (select specific columns)
    if keep:
        available = [c for c in keep if c in df.columns]
        df = df[available]

    # Apply DROP (exclude specific columns)
    if drop:
        df = df.drop(columns=[c for c in drop if c in df.columns])

    return df.reset_index(drop=True)
