"""Tests for the dedup_string macro translation.

Validates that the Python dedup_string() function produces equivalent results
to the SAS %dedup_string macro for data-step string deduplication.
"""

import pandas as pd
import pytest
from python_macros.dedup_string import dedup_string, dedup_string_column


class TestDedupString:
    """Tests for the dedup_string function."""

    def test_basic_dedup(self):
        """Remove duplicates from a space-delimited string.

        SAS equivalent:
            %dedup_string(invar=oldstring, outvar=newstring)
            where oldstring = "C A B B A G E 3 2 1 1 2 3"
        """
        result = dedup_string("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_custom_delimiter(self):
        """Dedup with pipe delimiter.

        SAS equivalent:
            %dedup_string(invar=oldstring, outvar=newstring, dlm=|)
            where oldstring = "C|A|B|B|A|G|E|3|2|1|1|2|3"
        """
        result = dedup_string("C|A|B|B|A|G|E|3|2|1|1|2|3", dlm="|")
        assert result == "C|A|B|G|E|3|2|1"

    def test_case_insensitive_default(self):
        """Default case-insensitive dedup (matches SAS UPCASE behavior).

        SAS equivalent:
            %dedup_string(invar=s) where s = "apple Apple APPLE banana"
        """
        result = dedup_string("apple Apple APPLE banana")
        # First occurrence is kept, so "apple" stays
        assert result == "apple banana"

    def test_case_sensitive(self):
        """Case-sensitive dedup when explicitly requested."""
        result = dedup_string("apple Apple APPLE banana", case_sensitive=True)
        assert result == "apple Apple APPLE banana"

    def test_empty_string(self):
        """Empty string returns empty string."""
        assert dedup_string("") == ""

    def test_no_duplicates(self):
        """String with no duplicates returns unchanged."""
        result = dedup_string("A B C D E")
        assert result == "A B C D E"

    def test_all_duplicates(self):
        """All identical tokens collapsed to one."""
        result = dedup_string("X X X X X")
        assert result == "X"

    def test_preserves_first_occurrence(self):
        """First occurrence order is preserved (matches SAS behavior)."""
        result = dedup_string("Z Y X Y Z")
        assert result == "Z Y X"


class TestDedupStringColumn:
    """Tests for the dedup_string_column function (pandas Series operation)."""

    def test_column_dedup(self):
        """Dedup strings across a pandas column.

        Mirrors the SAS pattern of calling %dedup_string inside a DATA step.
        """
        series = pd.Series(["A B A", "C D C D", "E"])
        result = dedup_string_column(series)
        assert result.iloc[0] == "A B"
        assert result.iloc[1] == "C D"
        assert result.iloc[2] == "E"

    def test_column_with_nan(self):
        """NaN values are preserved (SAS missing value handling)."""
        series = pd.Series(["A B A", None, "C C"])
        result = dedup_string_column(series)
        assert result.iloc[0] == "A B"
        assert pd.isna(result.iloc[1])
        assert result.iloc[2] == "C"
