"""Tests for the dedup_mstring macro translation.

Validates that the Python dedup_mstring() function produces equivalent results
to the SAS %dedup_mstring macro for macro variable string deduplication.
"""

import pytest
from python_macros.dedup_mstring import dedup_mstring


class TestDedupMstring:
    """Tests for the dedup_mstring function."""

    def test_basic_space_delimited(self):
        """Basic dedup with default space delimiter.

        SAS equivalent:
            %let oldstring=C A B B A G E 3 2 1 1 2 3;
            %put %dedup_mstring(&oldstring);
            -> C A B G E 3 2 1
        """
        result = dedup_mstring("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_comma_delimiter(self):
        """Dedup with comma as input and output delimiter.

        SAS equivalent:
            %let oldstring=%str(C, A, B, B, A, G, E);
            %put %dedup_mstring(%superq(oldstring),indlm=%str(,));
            -> C, A, B, G, E (SAS %SCAN strips whitespace around tokens)
        """
        result = dedup_mstring("C,A,B,B,A,G,E", indlm=",")
        assert result == "C,A,B,G,E"

    def test_multiple_input_delimiters(self):
        """Multiple delimiter characters for input tokenization.

        SAS equivalent:
            %let oldstring=C^A^B^B^A#G#E#3|2|1*1*2*3;
            %put %dedup_mstring(&oldstring,indlm=^#|*);
            -> C A B G E 3 2 1
        """
        result = dedup_mstring("C^A^B^B^A#G#E#3|2|1*1*2*3", indlm="^#|*")
        assert result == "C A B G E 3 2 1"

    def test_multiple_input_delims_with_custom_output(self):
        """Multiple input delimiters with comma output delimiter.

        SAS equivalent:
            %let newstring=%dedup_mstring(&oldstring,indlm=^#|*,dlm=%str(,));
            -> C,A,B,G,E,3,2,1
        """
        result = dedup_mstring(
            "C^A^B^B^A#G#E#3|2|1*1*2*3", indlm="^#|*", dlm=","
        )
        assert result == "C,A,B,G,E,3,2,1"

    def test_output_delimiter_override(self):
        """Explicit output delimiter overrides input delimiter.

        SAS equivalent:
            %put %dedup_mstring(%superq(oldstring),indlm=%str(,),dlm=%str( ));
            -> C A B G E
        """
        result = dedup_mstring("C,A,B,B,A,G,E", indlm=",", dlm=" ")
        assert result == "C A B G E"

    def test_single_input_dlm_used_as_output(self):
        """When INDLM length==1 and DLM not specified, INDLM is used for output.

        SAS rules: if len(indlm)==1, output delimiter = indlm.
        """
        result = dedup_mstring("A|B|A|C", indlm="|")
        assert result == "A|B|C"

    def test_multi_input_dlm_space_output(self):
        """When INDLM length>1 and DLM not specified, space is used for output.

        SAS rules: if len(indlm)>1, output delimiter = space.
        """
        result = dedup_mstring("A^B#A^C", indlm="^#")
        assert result == "A B C"

    def test_case_insensitive_default(self):
        """Default case-insensitive dedup."""
        result = dedup_mstring("apple Apple APPLE banana")
        assert result == "apple banana"

    def test_case_sensitive(self):
        """Case-sensitive dedup when explicitly requested."""
        result = dedup_mstring("apple Apple APPLE banana", case_sensitive=True)
        assert result == "apple Apple APPLE banana"

    def test_empty_string(self):
        """Empty input returns empty output."""
        assert dedup_mstring("") == ""

    def test_quoted_strings_as_tokens(self):
        """Complex string with quoted tokens and macro keywords.

        SAS equivalent:
            %let oldstring='PERSON', "ORGANISATION",AND,OR,NOT, 'PERSON', 'ORGANISATION';
            %let newstring=%dedup_mstring(%quote(&oldstring),indlm=%str(,));
        """
        result = dedup_mstring(
            "'PERSON', \"ORGANISATION\",AND,OR,NOT, 'PERSON', 'ORGANISATION'",
            indlm=","
        )
        # 'PERSON' appears twice -> deduplicated
        assert result.count("'PERSON'") == 1
        assert "AND" in result
        assert "OR" in result
