"""
Python translation of SAS %dedup_mstring macro.

SAS Original: ts-sas-legacy-codebase/Macro/dedup_mstring.sas
Purpose: Remove duplicate words from a macro variable string, returning
         a deduplicated r-value string. Unlike %dedup_string (DATA step),
         this is a "pure macro" that runs at compile time on macro variables.

SAS Constructs Mapped:
  - %SCAN() for tokenization with INDLM -> str.split() with delimiter
  - INDEXW() for word search -> set lookup
  - %SUPERQ() macro quoting -> Python handles strings natively
  - INDLM (input delimiter) vs DLM (output delimiter) -> separate params
  - Multiple input delimiters (e.g., '^#|*') -> regex split
  - Macro quoting functions (%STR, %QUOTE, %BQUOTE) -> not needed in Python
"""

import re
from typing import Optional


def dedup_mstring(
    input_str: str,
    indlm: str = " ",
    dlm: Optional[str] = None,
    case_sensitive: bool = False,
) -> str:
    """Remove duplicate words from a string with configurable delimiters.

    Mirrors the SAS %dedup_mstring macro which operates on macro variable
    strings at compile time. Supports multiple input delimiters and a
    separate output delimiter.

    SAS delimiter rules applied:
      - If DLM not specified and len(INDLM) == 1: output uses INDLM
      - If DLM not specified and len(INDLM) > 1: output uses space
      - If DLM specified: always uses DLM

    Args:
        input_str: The input string containing potentially duplicate words.
        indlm: Input delimiter(s). Multiple characters are treated as
                alternative delimiters (e.g., '^#|*' splits on any of those).
        dlm: Output delimiter. If None, follows SAS default rules above.
        case_sensitive: If False (default), dedup is case-insensitive.

    Returns:
        String with duplicate words removed, joined by the output delimiter.
    """
    if not input_str:
        return ""

    # Determine output delimiter following SAS rules
    if dlm is None:
        if len(indlm) == 1:
            dlm = indlm
        else:
            dlm = " "

    # Tokenize: if single delimiter, use split; if multiple, use regex
    if len(indlm) == 1:
        tokens = input_str.split(indlm)
    else:
        # Escape regex special chars and split on any of the delimiter chars
        pattern = "[" + re.escape(indlm) + "]"
        tokens = re.split(pattern, input_str)

    # Deduplicate preserving first-occurrence order
    seen = set()
    result = []
    for token in tokens:
        token = token.strip()
        if not token:
            continue
        lookup_key = token.upper() if not case_sensitive else token
        if lookup_key not in seen:
            seen.add(lookup_key)
            result.append(token)

    return dlm.join(result)
