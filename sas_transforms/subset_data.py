"""
Python equivalent of SAS %subset_data macro (subset_data.sas).

The SAS macro subsets a dataset by:
  - Observation ranges (OBS= like "1-5 or 11-15 or 20-30")
  - FIRSTOBS / LASTOBS boundaries
  - WHERE clause (SAS WHERE statement)
  - Subsetting IF (evaluated row-by-row with _N_ context)
  - KEEP / DROP variable lists
  - RENAME variable mapping

Translation decisions:
  - OBS ranges → parsed into Python slice/mask operations on row index (_N_)
  - WHERE      → pandas DataFrame.query()
  - IF         → pandas DataFrame.eval() / .query()
  - KEEP/DROP  → column selection via df[cols] / df.drop(columns=cols)
  - RENAME     → df.rename(columns={old: new})
  - SAS _N_ is 1-based; we match that convention in observation filtering
  - FIRSTOBS/LASTOBS are 1-based inclusive boundaries (SAS convention)
"""

import re
import pandas as pd
from typing import Dict, List, Optional, Union


def _parse_obs_ranges(obs_str: str) -> list:
    """Parse SAS-style observation range string into list of (start, end) tuples.

    Handles formats like "1-5 or 11-15 or 20-30" and single numbers.
    All values are 1-based inclusive, matching SAS _N_ convention.
    """
    # Normalize whitespace around operators
    obs_str = obs_str.strip()

    # Split on 'or' (case-insensitive)
    parts = re.split(r"\s+or\s+", obs_str, flags=re.IGNORECASE)
    ranges = []
    for part in parts:
        part = part.strip()
        if "-" in part:
            # Range like "1-5"
            start_str, end_str = part.split("-", 1)
            ranges.append((int(start_str.strip()), int(end_str.strip())))
        else:
            # Single observation number
            n = int(part)
            ranges.append((n, n))
    return ranges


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
    """Subset a DataFrame by observations and variables.

    Mirrors SAS %subset_data macro behavior. Operations are applied in this
    order (matching SAS DATA step processing):
      1. RENAME (applied at input via dataset option)
      2. FIRSTOBS / LASTOBS (observation boundaries)
      3. OBS ranges (non-contiguous observation selection)
      4. WHERE clause (evaluated on renamed columns)
      5. Subsetting IF
      6. KEEP / DROP variable selection

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset (DATA= parameter).
    where : str, optional
        Pandas query expression for row filtering (WHERE= parameter).
    if_cond : str, optional
        Pandas query expression evaluated row-by-row (IF= parameter).
    firstobs : int, optional
        First observation to keep, 1-based (FIRSTOBS= parameter).
    lastobs : int, optional
        Last observation to keep, 1-based inclusive (LASTOBS= parameter).
    obs : str, optional
        Observation range string like "1-5 or 11-15" (OBS= parameter).
        Uses 1-based indexing matching SAS _N_.
    keep : list of str, optional
        Columns to keep in the output (KEEP= parameter).
    drop : list of str, optional
        Columns to drop from the output (DROP= parameter).
    rename : dict, optional
        Column rename mapping {old_name: new_name} (RENAME= parameter).
        Applied before WHERE/IF so filters use the new names.

    Returns
    -------
    pd.DataFrame
        Subsetted dataset (OUT= parameter).
    """
    df = data.copy()

    # Step 1: RENAME (SAS applies rename at input via dataset option)
    if rename:
        df = df.rename(columns=rename)

    # Step 2: FIRSTOBS / LASTOBS (1-based inclusive observation boundaries)
    if firstobs is not None or lastobs is not None:
        start_idx = (firstobs - 1) if firstobs else 0
        end_idx = lastobs if lastobs else len(df)
        df = df.iloc[start_idx:end_idx].reset_index(drop=True)

    # Step 3: OBS ranges (non-contiguous observation selection)
    if obs is not None:
        ranges = _parse_obs_ranges(obs)
        mask = pd.Series(False, index=df.index)
        for start, end in ranges:
            # Convert 1-based to 0-based; _N_ in SAS is 1-based
            row_numbers = df.index + 1  # 1-based row numbers
            mask = mask | ((row_numbers >= start) & (row_numbers <= end))
        df = df[mask].reset_index(drop=True)

    # Step 4: WHERE clause (pandas query expression)
    if where:
        df = df.query(where).reset_index(drop=True)

    # Step 5: Subsetting IF (pandas query expression)
    if if_cond:
        df = df.query(if_cond).reset_index(drop=True)

    # Step 6: KEEP / DROP variable selection
    if keep:
        # Only keep columns that exist in the DataFrame
        existing_keep = [c for c in keep if c in df.columns]
        df = df[existing_keep]
    if drop:
        existing_drop = [c for c in drop if c in df.columns]
        df = df.drop(columns=existing_drop)

    return df
