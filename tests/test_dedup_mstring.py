"""
Tests for sas_transforms.dedup_mstring — Python equivalent of SAS %dedup_mstring macro.

Each test mirrors a SAS usage scenario from the macro header documentation
to validate that the Python function produces equivalent results.
"""

import pytest
from sas_transforms.dedup_mstring import dedup_mstring


class TestDedupMstringBasic:
    """Basic deduplication with space delimiter."""

    def test_space_delimited(self):
        """SAS: %let oldstring=C A B B A G E 3 2 1 1 2 3;
              %put %dedup_mstring(&oldstring);
              → "C A B G E 3 2 1"
        """
        result = dedup_mstring("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_multiple_spaces_collapsed(self):
        """SAS: %let oldstring=C  A  B  B  A  G  E  3 2 1 1 2 3;
        Multiple input spaces are collapsed to single output delimiter.
        """
        result = dedup_mstring("C  A  B  B  A  G  E  3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_empty_string(self):
        """Empty input returns empty string."""
        result = dedup_mstring("")
        assert result == ""

    def test_no_duplicates(self):
        """String with unique tokens returns unchanged."""
        result = dedup_mstring("A B C D E")
        assert result == "A B C D E"


class TestDedupMstringCommaDelimiter:
    """Comma-delimited input (common SAS macro variable pattern)."""

    def test_comma_input_space_output(self):
        """SAS: %dedup_mstring(%superq(oldstring), indlm=%str(,), dlm=%str( ))
        Comma-separated input, space-separated output.
        """
        result = dedup_mstring(
            "C, A, B, B, A, G, E, 3, 2, 1, 1, 2, 3",
            indlm=",",
            dlm=" ",
        )
        assert result == "C A B G E 3 2 1"

    def test_comma_input_comma_output(self):
        """SAS: %dedup_mstring(%superq(oldstring), indlm=%str(,))
        Single-char indlm without explicit dlm → output uses indlm (comma).
        """
        result = dedup_mstring(
            "C, A, B, B, A, G, E",
            indlm=",",
        )
        # SAS %scan strips leading/trailing blanks from tokens;
        # single-char indlm → output delimiter is the same character (comma)
        assert result == "C,A,B,G,E"


class TestDedupMstringMultipleDelimiters:
    """Multiple delimiter characters in input."""

    def test_mixed_delimiters(self):
        """SAS: %let oldstring=C^A^B^B^A#G#E#3|2|1*1*2*3;
              %put %dedup_mstring(&oldstring, indlm=^#|*);
              → "C A B G E 3 2 1"
        Multiple delimiter chars, output defaults to space.
        """
        result = dedup_mstring("C^A^B^B^A#G#E#3|2|1*1*2*3", indlm="^#|*")
        assert result == "C A B G E 3 2 1"

    def test_mixed_delimiters_comma_output(self):
        """SAS: %dedup_mstring(&oldstring, indlm=^#|*, dlm=%str(,))
        Multiple input delimiters, comma output delimiter.
        """
        result = dedup_mstring(
            "C^A^B^B^A#G#E#3|2|1*1*2*3",
            indlm="^#|*",
            dlm=",",
        )
        assert result == "C,A,B,G,E,3,2,1"


class TestDedupMstringQuotedStrings:
    """Complex strings including quoted values and macro keywords."""

    def test_quoted_strings(self):
        """SAS: %let oldstring='PERSON', "ORGANISATION",AND,OR,NOT, 'PERSON', 'ORGANISATION';
        Quoted strings and SAS macro keywords treated as tokens.
        """
        result = dedup_mstring(
            "'PERSON', \"ORGANISATION\",AND,OR,NOT, 'PERSON', 'ORGANISATION'",
            indlm=",",
        )
        # 'PERSON' appears twice → deduplicated
        # "ORGANISATION" and 'ORGANISATION' differ in quotes → both kept
        assert "'PERSON'" in result
        assert "AND" in result


class TestDedupMstringCaseInsensitive:
    """Case-insensitive deduplication matching SAS INDEXW behavior."""

    def test_case_insensitive(self):
        """SAS: dedup uses case-insensitive matching.
        First occurrence case preserved.
        """
        result = dedup_mstring("Hello hello HELLO World world")
        assert result == "Hello World"
