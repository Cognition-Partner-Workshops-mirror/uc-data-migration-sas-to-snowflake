"""
Python equivalent of SAS %dedup_mstring macro (dedup_mstring.sas).

The SAS macro removes duplicate words from a macro variable string.
Unlike %dedup_string (which operates inside a DATA step on variables),
this is a "pure macro" that runs during compilation and returns an
r-value string.

Translation decisions:
  - SAS %scan/%indexw loop → Python split/join with seen-set tracking
  - Input delimiter (INDLM) can be multiple characters; each character is
    a separate delimiter (matching SAS %scan behavior with multi-char delimiters)
  - Output delimiter (DLM) defaults to INDLM if single-char, else space
  - Case-insensitive comparison matches SAS INDEXW behavior
  - Macro quoting (%str, %quote, %superq) not needed in Python
  - This function operates on plain strings (no DataFrame context)
"""

import re
from typing import Optional


def dedup_mstring(
    input_string: str,
    indlm: str = " ",
    dlm: Optional[str] = None,
) -> str:
    """Remove duplicate words from a string (macro-variable equivalent).

    Mirrors SAS %dedup_mstring macro behavior. Operates on plain strings
    (the SAS version operates on macro variable values at compile time).

    Parameters
    ----------
    input_string : str
        Input string containing possible duplicate tokens (IN parameter).
    indlm : str, default " "
        Input delimiter character(s). If multiple characters are given,
        each character acts as a separate delimiter (matching SAS %scan
        behavior). Default is space.
    dlm : str, optional
        Output delimiter for joining unique tokens (DLM= parameter).
        If not specified:
          - If len(indlm) == 1, uses indlm as output delimiter
          - If len(indlm) > 1, uses a space as output delimiter

    Returns
    -------
    str
        String with duplicate tokens removed, preserving first-occurrence order.
    """
    if not input_string:
        return ""

    # Determine output delimiter (mirrors SAS logic)
    if dlm is None:
        if len(indlm) == 1:
            dlm = indlm
        else:
            dlm = " "

    # Split input using any character in indlm as a delimiter
    # SAS %scan treats each character in the delimiter string as a separate
    # delimiter (not the whole string as a single delimiter)
    if len(indlm) == 1:
        tokens = input_string.split(indlm)
    else:
        # Build regex pattern that splits on any character in indlm
        pattern = "[" + re.escape(indlm) + "]"
        tokens = re.split(pattern, input_string)

    # Deduplicate with case-insensitive comparison (matching SAS INDEXW)
    seen = set()
    result = []

    for token in tokens:
        token = token.strip()
        if not token:
            continue
        token_upper = token.upper()
        if token_upper not in seen:
            seen.add(token_upper)
            result.append(token)

    return dlm.join(result)
