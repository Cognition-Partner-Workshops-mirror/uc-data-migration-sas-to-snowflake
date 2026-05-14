"""
Python equivalent of SAS %dedup_string macro (dedup_string.sas).

The SAS macro removes duplicate tokens from a data step string variable.
It scans the input string token by token, and appends each token to the
output only if it hasn't been seen before (case-insensitive comparison
via INDEXW + UPCASE).

Translation decisions:
  - SAS scan() + indexw() loop → Python split/join with seen-set tracking
  - Case-insensitive dedup matches SAS UPCASE() comparison behavior
  - Output delimiter is always a space (matching SAS catx(' ',...) behavior)
  - When applied to a DataFrame column, operates element-wise via .apply()
  - SAS hash object approach simplified to Python set for O(1) lookups
"""

import pandas as pd
from typing import Optional, Union


def dedup_string(
    invar: Union[str, pd.Series],
    dlm: str = " ",
) -> Union[str, pd.Series]:
    """Remove duplicate tokens from a string, preserving first-occurrence order.

    Mirrors SAS %dedup_string macro which uses case-insensitive comparison
    (INDEXW + UPCASE) to detect duplicates. The output joins unique tokens
    with a space delimiter (catx behavior).

    Parameters
    ----------
    invar : str or pd.Series
        Input string or Series of strings containing duplicate tokens
        (INVAR= parameter).
    dlm : str, default " "
        Delimiter used to split the input string into tokens
        (DLM= parameter). Default is space.

    Returns
    -------
    str or pd.Series
        Deduplicated string(s) with tokens joined by spaces.
        Matches SAS behavior where output delimiter is always a space
        via catx(' ', ...).
    """
    if isinstance(invar, pd.Series):
        # Element-wise application for DataFrame columns
        return invar.apply(lambda x: _dedup_single(x, dlm) if pd.notna(x) else x)

    return _dedup_single(invar, dlm)


def _dedup_single(value: str, dlm: str) -> str:
    """Deduplicate tokens in a single string value.

    Uses case-insensitive comparison to match SAS UPCASE()/INDEXW() behavior.
    Preserves the case of the first occurrence (SAS keeps original casing).
    """
    if not value or not isinstance(value, str):
        return value

    tokens = value.split(dlm)
    seen = set()
    result = []

    for token in tokens:
        # Skip empty tokens from consecutive delimiters
        if not token.strip():
            continue
        # Case-insensitive duplicate check (matches SAS upcase() comparison)
        token_upper = token.strip().upper()
        if token_upper not in seen:
            seen.add(token_upper)
            result.append(token.strip())

    # SAS catx(' ',...) always uses space as output delimiter
    return " ".join(result)
