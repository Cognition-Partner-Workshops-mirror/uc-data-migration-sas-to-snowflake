"""
Tests for sas_transforms.dedup_string — Python equivalent of SAS %dedup_string macro.

Each test mirrors a SAS usage scenario from the macro header documentation
to validate that the Python function produces equivalent results.
"""

import pandas as pd
import numpy as np
import pytest
from sas_transforms.dedup_string import dedup_string


class TestDedupStringBasic:
    """Basic deduplication with space delimiter."""

    def test_space_delimited_dedup(self):
        """SAS: oldstring="C A B B A G E 3 2 1 1 2 3"
              → newstring="C A B G E 3 2 1"
        Remove duplicates preserving first-occurrence order.
        """
        result = dedup_string("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_no_duplicates(self):
        """String with no duplicates is returned unchanged."""
        result = dedup_string("A B C D")
        assert result == "A B C D"

    def test_all_duplicates(self):
        """All tokens identical → single token returned."""
        result = dedup_string("X X X X X")
        assert result == "X"

    def test_case_insensitive(self):
        """SAS uses UPCASE() for comparison — 'a' and 'A' are duplicates.
        Preserves the case of the first occurrence.
        """
        result = dedup_string("Hello hello HELLO world World")
        assert result == "Hello world"

    def test_empty_string(self):
        """Empty string returns empty string."""
        result = dedup_string("")
        assert result == ""

    def test_single_token(self):
        """Single token returns that token."""
        result = dedup_string("SOLO")
        assert result == "SOLO"


class TestDedupStringCustomDelimiter:
    """Deduplication with custom delimiters."""

    def test_pipe_delimiter(self):
        """SAS: oldstring="C|A|B|B|A|G|E|3|2|1|1|2|3", dlm=|
              → "C A B G E 3 2 1" (output always space-delimited)
        """
        result = dedup_string("C|A|B|B|A|G|E|3|2|1|1|2|3", dlm="|")
        assert result == "C A B G E 3 2 1"

    def test_comma_delimiter(self):
        """Comma-separated input deduplication."""
        result = dedup_string("red,blue,red,green,blue", dlm=",")
        assert result == "red blue green"


class TestDedupStringSeries:
    """Element-wise deduplication on pandas Series."""

    def test_series_dedup(self):
        """Apply dedup_string to a pandas Series (column-level operation).
        This mirrors the SAS data step usage where the macro is called
        inside a data step processing multiple observations.
        """
        series = pd.Series([
            "A B A C",
            "X Y X Y Z",
            "ONE ONE ONE",
        ])
        result = dedup_string(series)
        expected = pd.Series(["A B C", "X Y Z", "ONE"])
        pd.testing.assert_series_equal(result, expected)

    def test_series_with_nan(self):
        """NaN values in Series are preserved (SAS missing value handling)."""
        series = pd.Series(["A B A", np.nan, "X X Y"])
        result = dedup_string(series)
        assert result.iloc[0] == "A B"
        assert pd.isna(result.iloc[1])
        assert result.iloc[2] == "X Y"
