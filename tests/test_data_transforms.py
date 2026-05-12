"""
Tests for SAS-to-Python data transformation macros.

Each test validates that the Python function produces the same results
as the original SAS macro would for equivalent sample inputs.
"""

import numpy as np
import pandas as pd
import pytest

from sas_macros.data_transforms import (
    compare,
    dedup_mstring,
    dedup_string,
    subset_data,
    transpose,
)


# ========================================================================
# transpose  (SAS %transpose → PROC TRANSPOSE)
# ========================================================================

class TestTranspose:
    """Tests mirroring the SAS %transpose usage examples."""

    @pytest.fixture()
    def vital_signs(self) -> pd.DataFrame:
        """Sample clinical-trial vital signs dataset (from SAS docs example)."""
        return pd.DataFrame({
            "studyid": ["S1", "S1", "S1", "S2", "S2", "S2"],
            "usubjid": ["P1", "P1", "P1", "P2", "P2", "P2"],
            "visit":   [1, 2, 3, 1, 2, 3],
            "diabp":   [80, 82, 78, 90, 88, 85],
            "sysbp":   [120, 118, 122, 140, 138, 135],
            "weight":  [70, 71, 70, 85, 84, 86],
        })

    def test_basic_transpose_by_group(self, vital_signs: pd.DataFrame):
        """Transpose with BY variables — matches SAS example 1."""
        result = transpose(
            data=vital_signs,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp", "weight"],
        )
        # Each group should produce 3 rows (one per VAR variable)
        assert len(result) == 6  # 2 groups × 3 vars
        # _NAME_ column should contain the transposed variable names
        assert "_NAME_" in result.columns
        assert set(result["_NAME_"]) == {"diabp", "sysbp", "weight"}
        # COL1..COL3 should be present (3 visits)
        assert "COL1" in result.columns
        assert "COL3" in result.columns

    def test_transpose_rename_col(self, vital_signs: pd.DataFrame):
        """Rename COL columns — matches SAS col= parameter."""
        result = transpose(
            data=vital_signs,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp"],
            col=["visit1", "visit2", "visit3"],
            name="measure",
            label="",
        )
        # COL columns should be renamed
        assert "visit1" in result.columns
        assert "visit2" in result.columns
        # _NAME_ renamed to 'measure'
        assert "measure" in result.columns
        # _LABEL_ should be absent (label="")
        assert "_LABEL_" not in result.columns

    def test_transpose_no_by(self):
        """Transpose without BY — all rows become a single group."""
        df = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        result = transpose(data=df, var=["a", "b"])
        assert len(result) == 2  # 2 var variables
        assert result.loc[result["_NAME_"] == "a", "COL1"].values[0] == 1
        assert result.loc[result["_NAME_"] == "b", "COL3"].values[0] == 6

    def test_transpose_with_where_filter(self, vital_signs: pd.DataFrame):
        """WHERE filter applied before transpose."""
        result = transpose(
            data=vital_signs,
            by=["studyid", "usubjid"],
            var=["diabp"],
            where="visit <= 2",
        )
        # Only 2 visits per group should remain → COL1, COL2
        assert "COL1" in result.columns
        assert "COL2" in result.columns
        assert "COL3" not in result.columns

    def test_transpose_notsorted(self, vital_signs: pd.DataFrame):
        """NOTSORTED preserves original group order."""
        # Reverse the dataframe so groups appear in reverse order
        df = vital_signs.iloc[::-1].reset_index(drop=True)
        result = transpose(
            data=df,
            by=["studyid", "usubjid"],
            var=["diabp"],
            notsorted=True,
        )
        # S2/P2 should appear first because it's first in reversed data
        assert result.iloc[0]["studyid"] == "S2"

    def test_transpose_id_col(self):
        """Using id_col to name output columns from a variable's values."""
        df = pd.DataFrame({
            "name": ["Alice", "Alice", "Bob", "Bob"],
            "subject": ["Math", "Eng", "Math", "Eng"],
            "score": [90, 85, 78, 92],
        })
        result = transpose(
            data=df,
            by=["name"],
            var=["score"],
            id_col="subject",
            name="",
        )
        assert "Math" in result.columns
        assert "Eng" in result.columns
        assert len(result) == 2  # Alice and Bob

    def test_transpose_copy_columns(self, vital_signs: pd.DataFrame):
        """COPY columns are carried forward without transposing."""
        result = transpose(
            data=vital_signs,
            by=["studyid"],
            var=["diabp"],
            copy=["usubjid"],
        )
        assert "usubjid" in result.columns

    def test_col_id_mutual_exclusion(self, vital_signs: pd.DataFrame):
        """col and id_col cannot both be specified."""
        with pytest.raises(ValueError, match="Only one"):
            transpose(
                data=vital_signs,
                by=["studyid"],
                var=["diabp"],
                col=["v1"],
                id_col="visit",
            )

    def test_transpose_default_var_numeric_only(self):
        """Without var=, only numeric columns are transposed."""
        df = pd.DataFrame({
            "grp": ["A", "A"],
            "x": [1, 2],
            "y": [3, 4],
            "label": ["foo", "bar"],
        })
        result = transpose(data=df, by=["grp"])
        names = result["_NAME_"].unique()
        assert "x" in names
        assert "y" in names
        # 'label' is character → should NOT be transposed
        assert "label" not in names


# ========================================================================
# subset_data  (SAS %subset_data)
# ========================================================================

class TestSubsetData:
    """Tests mirroring the SAS %subset_data usage examples."""

    @pytest.fixture()
    def class_data(self) -> pd.DataFrame:
        """Approximate sashelp.class (19 rows)."""
        return pd.DataFrame({
            "Name": [f"Student{i}" for i in range(1, 20)],
            "Age": list(range(11, 30)),
            "Sex": (["M", "F"] * 10)[:19],
            "Height": [i * 2.5 + 50 for i in range(19)],
            "Weight": [i * 3.0 + 80 for i in range(19)],
        })

    def test_obs_ranges(self, class_data: pd.DataFrame):
        """SAS: obs=%str(1-5 or 11-15 or 20-30) → keeps obs 1-5, 11-15."""
        result = subset_data(class_data, obs="1-5 or 11-15 or 20-30")
        # 5 from range 1-5, 5 from 11-15, only 19 rows exist so 20-30 yields 0
        assert len(result) == 10

    def test_rename_and_keep(self, class_data: pd.DataFrame):
        """SAS: rename Sex=Gender, keep Name Age Gender."""
        result = subset_data(
            class_data,
            rename={"Sex": "Gender"},
            keep=["Name", "Age", "Gender"],
        )
        assert "Gender" in result.columns
        assert "Sex" not in result.columns
        assert list(result.columns) == ["Name", "Age", "Gender"]

    def test_where_filter(self, class_data: pd.DataFrame):
        """SAS: where=%str(Sex=="F") after rename."""
        result = subset_data(
            class_data,
            rename={"Sex": "Gender"},
            where='Gender == "F"',
        )
        assert all(result["Gender"] == "F")

    def test_firstobs_lastobs(self, class_data: pd.DataFrame):
        """SAS FIRSTOBS= and LASTOBS= (1-based, inclusive)."""
        result = subset_data(class_data, firstobs=3, lastobs=7)
        assert len(result) == 5  # rows 3-7 inclusive
        assert result.iloc[0]["Name"] == "Student3"

    def test_drop_columns(self, class_data: pd.DataFrame):
        """SAS DROP= removes columns."""
        result = subset_data(class_data, drop=["Height", "Weight"])
        assert "Height" not in result.columns
        assert "Weight" not in result.columns

    def test_if_condition(self, class_data: pd.DataFrame):
        """SAS subsetting IF applied after rename."""
        result = subset_data(class_data, if_cond="Age > 25")
        assert all(result["Age"] > 25)

    def test_single_obs(self, class_data: pd.DataFrame):
        """Single observation number in OBS range."""
        result = subset_data(class_data, obs="3")
        assert len(result) == 1
        assert result.iloc[0]["Name"] == "Student3"


# ========================================================================
# compare  (SAS %compare → PROC COMPARE)
# ========================================================================

class TestCompare:
    """Tests mirroring the SAS %compare usage examples."""

    def test_identical_datasets(self):
        """Two identical datasets → no differences."""
        df = pd.DataFrame({"name": ["Alice", "Bob"], "age": [30, 40]})
        result = compare(base=df, comp=df.copy(), by=["name"])
        assert result["datasets_equal"] is True
        assert len(result["value_diffs"]) == 0

    def test_value_difference(self):
        """SAS example: change John's age to 99 in comp."""
        base = pd.DataFrame({
            "name": ["Alice", "Bob", "John"],
            "age": [12, 13, 14],
            "height": [5.2, 5.5, 5.8],
        })
        comp = base.copy()
        comp.loc[comp["name"] == "John", "age"] = 99

        result = compare(base=base, comp=comp, by=["name"])
        assert not result["datasets_equal"]
        diffs = result["value_diffs"]
        assert len(diffs) == 1
        assert diffs.iloc[0]["column"] == "age"
        assert diffs.iloc[0]["base"] == 14
        assert diffs.iloc[0]["compare"] == 99

    def test_column_differences(self):
        """Base has 'sex' column, comp does not → reported in base_only_columns."""
        base = pd.DataFrame({"name": ["A"], "age": [10], "sex": ["M"]})
        comp = pd.DataFrame({"name": ["A"], "age": [10], "score": [90]})
        result = compare(base=base, comp=comp, by=["name"])
        assert "sex" in result["base_only_columns"]
        assert "score" in result["comp_only_columns"]

    def test_row_differences(self):
        """Rows present in only one dataset."""
        base = pd.DataFrame({"id": [1, 2, 3], "val": [10, 20, 30]})
        comp = pd.DataFrame({"id": [2, 3, 4], "val": [20, 30, 40]})
        result = compare(base=base, comp=comp, by=["id"])
        assert len(result["base_only_rows"]) == 1  # id=1
        assert len(result["comp_only_rows"]) == 1  # id=4

    def test_numeric_tolerance_absolute(self):
        """METHOD=ABSOLUTE with criterion allows small numeric differences."""
        base = pd.DataFrame({"id": [1], "val": [1.0000001]})
        comp = pd.DataFrame({"id": [1], "val": [1.0000002]})
        # With default exact method, these differ
        result_exact = compare(base=base, comp=comp, by=["id"], method="exact")
        assert not result_exact["datasets_equal"]
        # With absolute method and criterion=1e-6, these are equal
        result_abs = compare(
            base=base, comp=comp, by=["id"],
            method="absolute", criterion=1e-6,
        )
        assert result_abs["datasets_equal"]

    def test_missing_value_handling(self):
        """Both NaN → equal; one NaN → difference (SAS missing value semantics)."""
        base = pd.DataFrame({"id": [1, 2], "val": [np.nan, 10.0]})
        comp = pd.DataFrame({"id": [1, 2], "val": [np.nan, np.nan]})
        result = compare(base=base, comp=comp, by=["id"])
        diffs = result["value_diffs"]
        # Row 1 (both NaN) → equal, Row 2 (10 vs NaN) → different
        assert len(diffs) == 1
        assert diffs.iloc[0]["base"] == 10.0

    def test_no_by_comparison(self):
        """Compare without BY — positional row matching."""
        base = pd.DataFrame({"x": [1, 2, 3]})
        comp = pd.DataFrame({"x": [1, 9, 3]})
        result = compare(base=base, comp=comp)
        assert len(result["value_diffs"]) == 1
        assert result["value_diffs"].iloc[0]["row"] == 1


# ========================================================================
# dedup_string  (SAS %dedup_string)
# ========================================================================

class TestDedupString:
    """Tests mirroring the SAS %dedup_string usage examples."""

    def test_space_delimited(self):
        """SAS: oldstring="C A B B A G E 3 2 1 1 2 3" → "C A B G E 3 2 1"."""
        result = dedup_string("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_pipe_delimited(self):
        """SAS: oldstring with | delimiter."""
        result = dedup_string("C|A|B|B|A|G|E|3|2|1|1|2|3", dlm="|")
        assert result == "C|A|B|G|E|3|2|1"

    def test_case_insensitive_dedup(self):
        """SAS uses UPCASE → 'abc' and 'ABC' are duplicates."""
        result = dedup_string("abc ABC def DEF")
        assert result == "abc def"

    def test_empty_string(self):
        """Edge case: empty input."""
        assert dedup_string("") == ""

    def test_no_duplicates(self):
        """No duplicates → output same as input."""
        assert dedup_string("A B C") == "A B C"

    def test_all_duplicates(self):
        """All tokens identical."""
        assert dedup_string("X X X X") == "X"


# ========================================================================
# dedup_mstring  (SAS %dedup_mstring)
# ========================================================================

class TestDedupMstring:
    """Tests mirroring the SAS %dedup_mstring usage examples."""

    def test_space_delimited(self):
        """SAS: %let oldstring=C A B B A G E 3 2 1 1 2 3 → C A B G E 3 2 1."""
        result = dedup_mstring("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_comma_delimited(self):
        """SAS: comma-separated input with comma output delimiter."""
        result = dedup_mstring(
            "C, A, B, B, A, G, E, 3, 2, 1, 1, 2, 3",
            indlm=",",
        )
        # Default output dlm = indlm when len(indlm)==1
        assert result == "C,A,B,G,E,3,2,1"

    def test_comma_input_space_output(self):
        """SAS: comma input, space output delimiter."""
        result = dedup_mstring(
            "C, A, B, B, A, G, E",
            indlm=",",
            dlm=" ",
        )
        assert result == "C A B G E"

    def test_multi_delimiter(self):
        """SAS: multiple input delimiters (^#|*), space output."""
        result = dedup_mstring(
            "C^A^B^B^A#G#E#3|2|1*1*2*3",
            indlm="^#|*",
        )
        # Multiple delimiters → default output delimiter is space
        assert result == "C A B G E 3 2 1"

    def test_multi_delimiter_comma_output(self):
        """SAS: multiple input delimiters, comma output."""
        result = dedup_mstring(
            "C^A^B^B^A#G#E#3|2|1*1*2*3",
            indlm="^#|*",
            dlm=",",
        )
        assert result == "C,A,B,G,E,3,2,1"

    def test_empty_string(self):
        """Edge case: empty input."""
        assert dedup_mstring("") == ""

    def test_quoted_strings(self):
        """SAS example with quoted tokens and macro keywords."""
        result = dedup_mstring(
            "'PERSON', \"ORGANISATION\",AND,OR,NOT, 'PERSON', 'ORGANISATION'",
            indlm=",",
        )
        # First occurrence of 'PERSON' and first "ORGANISATION" kept
        # 'ORGANISATION' (single-quoted) is different from "ORGANISATION" (double-quoted)
        # because SAS treats all characters as significant
        tokens = [t.strip() for t in result.split(",")]
        assert tokens[0] == "'PERSON'"
        assert tokens[1] == '"ORGANISATION"'
        assert "AND" in tokens
