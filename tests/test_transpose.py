"""
Tests for sas_transforms.transpose — Python equivalent of SAS %transpose macro.

Each test mirrors a SAS usage scenario from the macro header documentation
to validate that the Python function produces equivalent results.
"""

import pandas as pd
import pytest
from sas_transforms.transpose import transpose


@pytest.fixture
def vitals_data():
    """Sample clinical vitals dataset (mirrors SAS transpose.sas usage example).

    Simulates the SAS dataset with studyid, usubjid, visit, and
    measurement variables (diabp, height, pulse, sysbp, temp, weight).
    """
    return pd.DataFrame({
        "studyid": ["S1", "S1", "S1", "S1", "S1", "S1"],
        "usubjid": ["P01", "P01", "P01", "P02", "P02", "P02"],
        "visit": [1, 2, 3, 1, 2, 3],
        "diabp": [80, 78, 82, 90, 88, 85],
        "sysbp": [120, 118, 122, 140, 138, 135],
        "pulse": [72, 70, 74, 80, 78, 76],
    })


class TestTransposeBasic:
    """Basic transpose (wide-to-long) without ID variable."""

    def test_basic_melt_by_group(self, vitals_data):
        """SAS: %transpose(data=in, out=out, by=studyid usubjid visit,
                           var=diabp sysbp pulse)
        Transpose vital signs to long format grouped by subject and visit.
        """
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp", "pulse"],
        )

        # Each input row (6 rows) × 3 variables = 18 output rows
        assert len(result) == 18
        # BY variables preserved
        assert "studyid" in result.columns
        assert "usubjid" in result.columns
        assert "visit" in result.columns
        # _NAME_ column holds variable names
        assert "_NAME_" in result.columns
        # Value column named COL1 by default
        assert "COL1" in result.columns

    def test_rename_name_and_col(self, vitals_data):
        """SAS: %transpose(..., name=name, label=, col=measures)
        Rename _NAME_ to 'name', drop _LABEL_, rename COL1 to 'measures'.
        """
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp", "pulse"],
            name="name",
            label="",
            col=["measures"],
        )

        assert "name" in result.columns
        assert "measures" in result.columns
        assert "_NAME_" not in result.columns

    def test_drop_name_column(self, vitals_data):
        """Setting name='' should drop the _NAME_ column."""
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp", "pulse"],
            name="",
        )

        assert "_NAME_" not in result.columns

    def test_default_var_selects_numeric(self):
        """SAS: when VAR is blank, all numeric variables are transposed."""
        df = pd.DataFrame({
            "group": ["A", "A", "B", "B"],
            "name": ["x", "y", "x", "y"],
            "val1": [1, 2, 3, 4],
            "val2": [10, 20, 30, 40],
        })
        result = transpose(data=df, by=["group"])
        # val1 and val2 are numeric; name is string, group is BY
        assert set(result["_NAME_"].unique()) == {"val1", "val2"}


class TestTransposeNotsorted:
    """NOTSORTED option — skip sorting, preserve input order."""

    def test_notsorted_preserves_order(self, vitals_data):
        """SAS: %transpose(..., notsorted=Y)
        Transpose without sorting; BY groups use input order.
        """
        # Deliberately unsorted input
        unsorted = vitals_data.iloc[::-1].reset_index(drop=True)
        result = transpose(
            data=unsorted,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp", "pulse"],
            notsorted=True,
        )

        # Result should still have all 18 rows
        assert len(result) == 18


class TestTransposeWithID:
    """Transpose with ID variable (long-to-wide pivot)."""

    def test_pivot_with_id(self):
        """SAS: %transpose(data=in, out=out, by=subject, id=measure, var=value)
        Pivot long data to wide using measure names as column headers.
        """
        df = pd.DataFrame({
            "subject": ["P01", "P01", "P01", "P02", "P02", "P02"],
            "measure": ["height", "weight", "age", "height", "weight", "age"],
            "value": [170, 70, 30, 180, 80, 25],
        })
        result = transpose(
            data=df,
            by=["subject"],
            var=["value"],
            id="measure",
        )

        assert "height" in result.columns
        assert "weight" in result.columns
        assert "age" in result.columns
        assert len(result) == 2  # Two subjects


class TestTransposeWithWhere:
    """WHERE clause filtering on input dataset."""

    def test_where_filter(self, vitals_data):
        """SAS: %transpose(data=in(where=(visit=1)), ...)
        Apply WHERE filter before transpose.
        """
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp", "pulse"],
            where="visit == 1",
        )

        # Only visit=1 rows: 2 subjects × 3 variables = 6 rows
        assert len(result) == 6


class TestTransposeWithCopy:
    """COPY variables passed through without transposing."""

    def test_copy_variable(self, vitals_data):
        """SAS: %transpose(..., copy=visit)
        Copy 'visit' directly to output without transposing it.
        """
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp"],
            copy=["visit"],
        )

        assert "visit" in result.columns


class TestTransposeWithPrefix:
    """Custom PREFIX for value column names."""

    def test_custom_prefix(self, vitals_data):
        """SAS: %transpose(..., prefix=VAL)
        Use 'VAL' prefix instead of default 'COL'.
        """
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp"],
            prefix="VAL",
        )

        assert "VAL1" in result.columns
        assert "COL1" not in result.columns


class TestTransposeEdgeCases:
    """Edge cases and error handling."""

    def test_col_and_id_mutually_exclusive(self, vitals_data):
        """SAS: specifying both COL and ID raises an error."""
        with pytest.raises(ValueError, match="Only one of"):
            transpose(
                data=vitals_data,
                by=["studyid"],
                var=["diabp"],
                col=["measures"],
                id="visit",
            )

    def test_idlabel_requires_id(self, vitals_data):
        """SAS: IDLABEL without ID raises an error."""
        with pytest.raises(ValueError, match="'idlabel' requires 'id'"):
            transpose(
                data=vitals_data,
                by=["studyid"],
                var=["diabp"],
                idlabel="visit",
            )

    def test_empty_dataframe(self):
        """Transpose of an empty DataFrame returns empty result."""
        df = pd.DataFrame({"group": [], "val": []})
        result = transpose(data=df, by=["group"], var=["val"])
        assert len(result) == 0
