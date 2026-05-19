"""Tests for the transpose macro translation.

Validates that the Python transpose() function produces equivalent results
to the SAS %transpose macro for various PROC TRANSPOSE scenarios.
"""

import pandas as pd
import pytest
from python_macros.transpose import transpose


@pytest.fixture
def sample_data():
    """Sample dataset mimicking SAS clinical trial vitals data."""
    return pd.DataFrame({
        "studyid": ["S1", "S1", "S1", "S1", "S2", "S2", "S2", "S2"],
        "usubjid": ["P1", "P1", "P1", "P1", "P2", "P2", "P2", "P2"],
        "visit": [1, 1, 2, 2, 1, 1, 2, 2],
        "param": ["HEIGHT", "WEIGHT", "HEIGHT", "WEIGHT",
                   "HEIGHT", "WEIGHT", "HEIGHT", "WEIGHT"],
        "value": [170.0, 70.0, 171.0, 71.0, 165.0, 60.0, 166.0, 61.0],
    })


@pytest.fixture
def numeric_data():
    """Simple numeric dataset for basic transpose tests."""
    return pd.DataFrame({
        "name": ["Alice", "Bob", "Carol"],
        "age": [30, 25, 35],
        "height": [165, 180, 155],
        "weight": [55, 80, 50],
    })


class TestBasicTranspose:
    """Tests for basic melt (unpivot) operations."""

    def test_transpose_all_numeric_no_by(self, numeric_data):
        """Transpose all numeric columns without BY groups.

        SAS equivalent:
            %transpose(data=numeric_data, out=result)
        """
        result = transpose(numeric_data, name="_NAME_")
        # Should have one row per numeric value
        assert "_NAME_" in result.columns
        assert "COL1" in result.columns
        # 3 numeric cols * 3 rows = 9 value rows
        assert len(result) == 9

    def test_transpose_specific_vars(self, numeric_data):
        """Transpose only specified VAR columns.

        SAS equivalent:
            %transpose(data=numeric_data, var=age height)
        """
        result = transpose(numeric_data, var=["age", "height"], name="_NAME_")
        assert set(result["_NAME_"].unique()) == {"age", "height"}
        assert len(result) == 6  # 2 vars * 3 rows

    def test_transpose_with_by_groups(self, sample_data):
        """Transpose within BY groups.

        SAS equivalent:
            %transpose(data=sample_data, by=studyid usubjid visit, var=value)
        """
        result = transpose(
            sample_data, by=["studyid", "usubjid", "visit"],
            var=["value"], name="_NAME_"
        )
        # Melting 'value' column within by-groups
        assert "studyid" in result.columns
        assert "_NAME_" in result.columns
        # 4 by-groups * 1 var column = at least 4 rows (2 obs per group melted)
        assert len(result) == 8

    def test_drop_name_column(self, numeric_data):
        """Drop _NAME_ column when name=None.

        SAS equivalent:
            %transpose(data=numeric_data, var=age height, name=)
        """
        result = transpose(numeric_data, var=["age", "height"], name=None)
        assert "_NAME_" not in result.columns

    def test_drop_label_column(self, numeric_data):
        """Drop _LABEL_ column when label=None.

        SAS equivalent:
            %transpose(data=numeric_data, var=age height, label=)
        """
        result = transpose(numeric_data, var=["age", "height"], label=None)
        assert "_LABEL_" not in result.columns


class TestTransposeWithID:
    """Tests for pivot (wide format) operations using ID column."""

    def test_transpose_with_id_and_by(self, sample_data):
        """Use ID column to name output columns within BY groups.

        SAS equivalent:
            %transpose(data=sample_data, by=studyid usubjid visit,
                       var=value, id=param)
        """
        result = transpose(
            sample_data, by=["studyid", "usubjid", "visit"],
            var=["value"], id_col="param"
        )
        assert "HEIGHT" in result.columns
        assert "WEIGHT" in result.columns
        # 4 unique by-group combinations
        assert len(result) == 4

    def test_transpose_let_duplicates(self):
        """Allow duplicate ID values with LET option.

        SAS equivalent:
            %transpose(data=input, by=grp, var=val, id=id_col, let=Y)
        """
        df = pd.DataFrame({
            "grp": ["A", "A", "A"],
            "id_col": ["X", "X", "Y"],
            "val": [1, 2, 3],
        })
        result = transpose(df, by=["grp"], var=["val"], id_col="id_col", let=True)
        # With LET, last occurrence of duplicate ID is kept
        assert "X" in result.columns
        assert "Y" in result.columns


class TestTransposeOptions:
    """Tests for sorting, filtering, and renaming options."""

    def test_col_rename(self, numeric_data):
        """Rename COL1..COLn using col_names parameter.

        SAS equivalent:
            %transpose(data=numeric_data, var=age height, col=measures)
        """
        result = transpose(
            numeric_data, var=["age", "height"],
            col_names=["measures"], name="_NAME_"
        )
        assert "measures" in result.columns

    def test_where_filter(self, numeric_data):
        """Apply WHERE filter before transposing.

        SAS equivalent:
            %transpose(data=numeric_data, var=age, where=age > 25)
        """
        result = transpose(
            numeric_data, var=["age"], where="age > 25", name="_NAME_"
        )
        # Only Alice (30) and Carol (35) pass the filter
        assert len(result) == 2

    def test_notsorted_preserves_order(self):
        """NOTSORTED option preserves original group order.

        SAS equivalent:
            %transpose(data=input, by=grp, var=val, notsorted=Y)
        """
        df = pd.DataFrame({
            "grp": ["B", "B", "A", "A"],
            "val": [1, 2, 3, 4],
        })
        result = transpose(df, by=["grp"], var=["val"], notsorted=True, name="_NAME_")
        # Groups should be B, A (original order preserved)
        assert result["grp"].iloc[0] == "B"

    def test_sort_by_default(self):
        """Default behavior sorts by BY columns before transposing.

        SAS equivalent:
            %transpose(data=input, by=grp, var=val)
        """
        df = pd.DataFrame({
            "grp": ["B", "A", "B", "A"],
            "val": [1, 3, 2, 4],
        })
        result = transpose(df, by=["grp"], var=["val"], sort=True, name="_NAME_")
        # Groups should be A, B (sorted)
        assert result["grp"].iloc[0] == "A"
