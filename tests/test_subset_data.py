"""
Tests for sas_transforms.subset_data — Python equivalent of SAS %subset_data macro.

Each test mirrors a SAS usage scenario from the macro header documentation
to validate that the Python function produces equivalent results.
"""

import pandas as pd
import numpy as np
import pytest
from sas_transforms.subset_data import subset_data, _parse_obs_ranges


@pytest.fixture
def class_data():
    """Sample dataset mirroring SAS sashelp.class (19 observations).

    Includes Name, Sex, Age, Height, Weight to match SAS examples.
    """
    return pd.DataFrame({
        "Name": [
            "Alfred", "Alice", "Barbara", "Carol", "Henry",
            "James", "Jane", "Janet", "Jeffrey", "John",
            "Joyce", "Judy", "Louise", "Mary", "Philip",
            "Robert", "Ronald", "Thomas", "William",
        ],
        "Sex": [
            "M", "F", "F", "F", "M",
            "M", "F", "F", "M", "M",
            "F", "F", "F", "F", "M",
            "M", "M", "M", "M",
        ],
        "Age": [
            14, 13, 13, 14, 14,
            12, 12, 15, 13, 12,
            11, 14, 12, 15, 16,
            12, 15, 11, 15,
        ],
        "Height": [
            69.0, 56.5, 65.3, 62.8, 63.5,
            57.3, 59.8, 62.5, 62.5, 59.0,
            51.3, 64.3, 56.3, 66.5, 72.0,
            64.8, 67.0, 57.5, 66.5,
        ],
        "Weight": [
            112.5, 84.0, 98.0, 102.5, 102.5,
            83.0, 84.5, 112.5, 84.0, 99.5,
            50.5, 90.0, 77.0, 112.0, 150.0,
            128.0, 133.0, 85.0, 112.0,
        ],
    })


class TestObsRanges:
    """Tests for the OBS range parser (SAS-style observation selection)."""

    def test_simple_range(self):
        """SAS: obs=1-5"""
        assert _parse_obs_ranges("1-5") == [(1, 5)]

    def test_multiple_ranges(self):
        """SAS: obs=%str(1-5 or 11-15 or 20-30)"""
        result = _parse_obs_ranges("1-5 or 11-15 or 20-30")
        assert result == [(1, 5), (11, 15), (20, 30)]

    def test_single_observation(self):
        """SAS: obs=3"""
        assert _parse_obs_ranges("3") == [(3, 3)]


class TestSubsetByObservations:
    """Tests for observation-based subsetting."""

    def test_obs_range_1_to_5(self, class_data):
        """SAS: %subset_data(data=sashelp.class, out=class, obs=%str(1-5))
        Keep only observations 1 through 5.
        """
        result = subset_data(data=class_data, obs="1-5")
        assert len(result) == 5
        assert result["Name"].iloc[0] == "Alfred"
        assert result["Name"].iloc[4] == "Henry"

    def test_obs_non_contiguous(self, class_data):
        """SAS: %subset_data(..., obs=%str(1-5 or 11-15))
        Keep observations 1-5 and 11-15 (non-contiguous ranges).
        """
        result = subset_data(data=class_data, obs="1-5 or 11-15")
        assert len(result) == 10

    def test_obs_exceeds_dataset_rows(self, class_data):
        """SAS: obs=%str(1-5 or 11-15 or 20-30)
        Range 20-30 exceeds the 19-row dataset — no error, just returns what exists.
        """
        result = subset_data(data=class_data, obs="1-5 or 11-15 or 20-30")
        # 5 rows from 1-5 + 5 rows from 11-15 = 10 (rows 20-30 don't exist)
        assert len(result) == 10

    def test_firstobs_lastobs(self, class_data):
        """SAS: %subset_data(..., firstobs=5, lastobs=10)
        Keep observations 5 through 10 (1-based inclusive).
        """
        result = subset_data(data=class_data, firstobs=5, lastobs=10)
        assert len(result) == 6
        assert result["Name"].iloc[0] == "Henry"  # 5th row (1-based)


class TestSubsetByWhere:
    """Tests for WHERE-clause subsetting."""

    def test_where_filter(self, class_data):
        """SAS: %subset_data(..., where=%str(Sex=="F"))
        Keep only female records.
        """
        result = subset_data(
            data=class_data,
            where='Sex == "F"',
        )
        assert all(result["Sex"] == "F")
        assert len(result) == 9  # 9 females in sashelp.class

    def test_where_with_rename(self, class_data):
        """SAS: %subset_data(..., rename=%str(Sex=Gender), where=%str(Gender=="F"))
        Rename Sex to Gender, then filter by Gender.
        """
        result = subset_data(
            data=class_data,
            rename={"Sex": "Gender"},
            where='Gender == "F"',
        )
        assert "Gender" in result.columns
        assert "Sex" not in result.columns
        assert all(result["Gender"] == "F")


class TestSubsetByIf:
    """Tests for subsetting IF condition."""

    def test_if_condition(self, class_data):
        """SAS: %subset_data(..., if=%str(Age > 14))
        Keep records where Age > 14.
        """
        result = subset_data(data=class_data, if_cond="Age > 14")
        assert all(result["Age"] > 14)


class TestSubsetKeepDrop:
    """Tests for KEEP/DROP variable selection."""

    def test_keep_variables(self, class_data):
        """SAS: %subset_data(..., keep=Name Age Sex)
        Keep only Name, Age, Sex columns.
        """
        result = subset_data(data=class_data, keep=["Name", "Age", "Sex"])
        assert list(result.columns) == ["Name", "Age", "Sex"]

    def test_drop_variables(self, class_data):
        """SAS: %subset_data(..., drop=Height Weight)
        Drop Height and Weight columns.
        """
        result = subset_data(data=class_data, drop=["Height", "Weight"])
        assert "Height" not in result.columns
        assert "Weight" not in result.columns
        assert "Name" in result.columns


class TestSubsetRename:
    """Tests for RENAME variable mapping."""

    def test_rename(self, class_data):
        """SAS: %subset_data(..., rename=%str(Sex=Gender))
        Rename Sex to Gender.
        """
        result = subset_data(data=class_data, rename={"Sex": "Gender"})
        assert "Gender" in result.columns
        assert "Sex" not in result.columns


class TestSubsetCombined:
    """Tests combining multiple subset operations."""

    def test_combined_obs_rename_keep(self, class_data):
        """SAS: %subset_data(data=sashelp.class, out=class,
               obs=%str(1-5 or 11-15 or 20-30),
               rename=%str(Sex=Gender), keep=Name Age Gender)
        Full example from SAS macro header.
        """
        result = subset_data(
            data=class_data,
            obs="1-5 or 11-15 or 20-30",
            rename={"Sex": "Gender"},
            keep=["Name", "Age", "Gender"],
        )

        assert len(result) == 10
        assert list(result.columns) == ["Name", "Age", "Gender"]

    def test_empty_result(self, class_data):
        """Where clause that matches no rows returns empty DataFrame."""
        result = subset_data(data=class_data, where='Age > 100')
        assert len(result) == 0
