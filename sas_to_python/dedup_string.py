"""
Python equivalent of SAS %dedup_string macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/dedup_string.sas
Purpose: Remove duplicate tokens from a string value within a DATA step,
         preserving first-occurrence order. Uses case-insensitive comparison.

SAS constructs translated:
  - DATA step hash/indexw-based deduplication -> Python ordered set logic
  - SCAN function iteration -> str.split()
  - INDEXW (case-insensitive word search) -> case-folded set membership
  - CATX for reassembly -> delimiter.join()
  - INVAR/OUTVAR pattern -> in-place or new-column operation on DataFrame
"""

import pandas as pd
from typing import Optional


def dedup_string(
    data: pd.DataFrame,
    invar: str,
    outvar: Optional[str] = None,
    dlm: str = " ",
) -> pd.DataFrame:
    """
    Remove duplicate tokens from a string column, preserving first occurrence.

    Mirrors the SAS %dedup_string macro which operates within a DATA step
    to deduplicate space/delimiter-separated tokens in a string variable.
    Comparison is case-insensitive (matches SAS UPCASE/INDEXW behavior).

    Parameters
    ----------
    data : pd.DataFrame
        Input dataset containing the string column.
    invar : str
        Name of the input column containing delimited strings.
        Equivalent to INVAR= parameter.
    outvar : str, optional
        Name of the output column for deduplicated strings.
        If None, the input column is modified in-place.
        Equivalent to OUTVAR= parameter.
    dlm : str, default " "
        Delimiter used to tokenize the string.
        Equivalent to DLM= parameter.

    Returns
    -------
    pd.DataFrame
        Dataset with deduplicated string column.

    Examples
    --------
    >>> import pandas as pd
    >>> df = pd.DataFrame({"text": ["C A B B A G E 3 2 1 1 2 3"]})
    >>> result = dedup_string(df, invar="text")
    >>> result["text"].iloc[0]
    'C A B G E 3 2 1'
    """
    df = data.copy()

    # Default outvar to invar (in-place dedup, same as SAS default)
    if outvar is None:
        outvar = invar

    def _dedup_row(value):
        """Deduplicate tokens in a single string value."""
        if pd.isna(value) or str(value).strip() == "":
            return value

        tokens = str(value).split(dlm)
        seen_upper = set()
        result_tokens = []

        for token in tokens:
            token_stripped = token.strip()
            if not token_stripped:
                continue
            # Case-insensitive comparison (mirrors SAS UPCASE/INDEXW)
            upper_token = token_stripped.upper()
            if upper_token not in seen_upper:
                seen_upper.add(upper_token)
                result_tokens.append(token_stripped)

        # Reassemble with single space (mirrors SAS CATX behavior)
        return " ".join(result_tokens)

    df[outvar] = df[invar].apply(_dedup_row)
    return df
