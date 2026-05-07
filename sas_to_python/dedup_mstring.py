"""
Python equivalent of SAS %dedup_mstring macro.

Original SAS macro: ts-sas-legacy-codebase/Macro/dedup_mstring.sas
Purpose: Remove duplicate words/tokens from a macro variable string,
         returning a new string with duplicates removed. This is a
         "pure macro" (compile-time) function — no DATA step context.

SAS constructs translated:
  - %SCAN with delimiter -> str.split(delimiter)
  - %INDEXW (word-boundary search) -> set-based membership check
  - COUNTC for token counting -> len(split())
  - %UNQUOTE for r-value return -> plain string return
  - Multiple input delimiters -> regex split
  - Single output delimiter -> join with specified delimiter
"""

from typing import Optional


def dedup_mstring(
    input_string: str,
    indlm: str = " ",
    dlm: Optional[str] = None,
) -> str:
    """
    Remove duplicate tokens from a string, preserving first occurrence order.

    Mirrors the SAS %dedup_mstring macro which is a pure macro function
    (no DATA step). It tokenizes a string by delimiter, removes duplicates
    using case-sensitive comparison, and returns the deduplicated string.

    Note: Unlike dedup_string (DATA step macro), this function does NOT
    do case-insensitive comparison — it matches SAS %INDEXW behavior which
    is case-sensitive for macro strings.

    Parameters
    ----------
    input_string : str
        Input string with potentially duplicate tokens.
        Equivalent to IN positional parameter.
    indlm : str, default " "
        Input delimiter(s) for tokenization. If multiple characters,
        each character is treated as a separate delimiter.
        Equivalent to INDLM= parameter.
    dlm : str, optional
        Output delimiter for reassembly. If None:
          - If len(indlm) == 1, uses indlm as output delimiter
          - If len(indlm) > 1, uses space as output delimiter
        Equivalent to DLM= parameter.

    Returns
    -------
    str
        Deduplicated string with tokens joined by output delimiter.

    Examples
    --------
    >>> dedup_mstring("C A B B A G E 3 2 1 1 2 3")
    'C A B G E 3 2 1'

    >>> dedup_mstring("C,A,B,B,A,G,E", indlm=",")
    'C,A,B,G,E'

    >>> dedup_mstring("C^A^B^B^A#G#E", indlm="^#", dlm=",")
    'C,A,B,G,E'
    """
    if not input_string:
        return ""

    # Determine output delimiter (mirrors SAS logic)
    if dlm is None:
        if len(indlm) == 1:
            dlm = indlm
        else:
            dlm = " "

    # Tokenize: if indlm has multiple chars, each char is a delimiter
    # This mirrors SAS %SCAN behavior with multi-character delimiter list
    if len(indlm) == 1:
        tokens = input_string.split(indlm)
    else:
        # Split on any character in indlm (SAS treats each char as a delimiter)
        import re
        pattern = "[" + re.escape(indlm) + "]"
        tokens = re.split(pattern, input_string)

    # Deduplicate preserving order (case-sensitive, matching SAS %INDEXW)
    seen = set()
    result_tokens = []
    for token in tokens:
        token_stripped = token.strip()
        if token_stripped and token_stripped not in seen:
            seen.add(token_stripped)
            result_tokens.append(token_stripped)

    return dlm.join(result_tokens)
