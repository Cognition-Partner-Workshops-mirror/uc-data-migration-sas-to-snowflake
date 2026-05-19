"""
Python translation of SAS %dedup_string macro.

SAS Original: ts-sas-legacy-codebase/Macro/dedup_string.sas
Purpose: Remove duplicate tokens from a data-step string variable,
         preserving first-occurrence order.

SAS Constructs Mapped:
  - DATA step hash object for dedup -> Python set for seen tracking
  - SCAN() function for tokenization -> str.split() with delimiter
  - INDEXW() for case-insensitive word search -> set lookup
  - CATX() for re-joining tokens -> delimiter.join()
  - INVAR/OUTVAR pattern (in-place or new variable) -> return new string
"""


def dedup_string(
    input_str: str,
    dlm: str = " ",
    case_sensitive: bool = False,
) -> str:
    """Remove duplicate tokens from a string, preserving first-occurrence order.

    Mirrors the SAS %dedup_string macro which operates inside a DATA step
    on string variables. The SAS macro uses SCAN() for tokenization and
    INDEXW() (case-insensitive by default via UPCASE) for dedup checking.

    Args:
        input_str: The input string containing potentially duplicate tokens.
        dlm: Delimiter separating tokens (default: space, matching SAS default).
        case_sensitive: If False (default), dedup is case-insensitive
                        (matching SAS UPCASE behavior).

    Returns:
        String with duplicate tokens removed, joined by the delimiter.
    """
    if not input_str:
        return ""

    tokens = input_str.split(dlm)
    seen = set()
    result = []

    for token in tokens:
        # Skip empty tokens from consecutive delimiters
        if not token.strip():
            continue
        # SAS UPCASE comparison: case-insensitive dedup by default
        lookup_key = token.upper() if not case_sensitive else token
        if lookup_key not in seen:
            seen.add(lookup_key)
            result.append(token)

    return dlm.join(result)


def dedup_string_column(
    series: "pd.Series",
    dlm: str = " ",
    case_sensitive: bool = False,
) -> "pd.Series":
    """Apply dedup_string to an entire pandas Series (column).

    Convenience wrapper for applying the dedup operation to a DataFrame
    column, matching the SAS pattern of calling %dedup_string inside
    a DATA step that processes all rows.

    Args:
        series: pandas Series of strings to deduplicate.
        dlm: Delimiter separating tokens.
        case_sensitive: If False, dedup is case-insensitive.

    Returns:
        New Series with duplicates removed from each string.
    """
    return series.apply(
        lambda x: dedup_string(str(x), dlm, case_sensitive) if pd.notna(x) else x
    )


# Required for type hints when used as column operation
import pandas as pd
