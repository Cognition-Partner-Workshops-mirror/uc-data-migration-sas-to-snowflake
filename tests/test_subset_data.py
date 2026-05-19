"""Tests for the subset_data macro translation.

Validates that the Python subset_data() function produces equivalent results
to the SAS %subset_data macro for various subsetting scenarios.
"""

import pandas as pd
import pytest
from python_macros.subset_data import subset_data, _parse_obs_ranges


@pytest.fixture
def class_data():
    """Sample dataset mimicking sashelp.class (19 observations)."""
    return pd.DataFrame({
        "Name": [
            "Alfred", "Alice", "Barbara", "Carol", "Henry",
            "James", "Jane", "Janet", "Jeffrey", "John",
            "Joyce", "Judy", "Louise", "Mary", "Philip",
            "Robert", "Ronald", "Thomas", "William"
        ],
        "Sex": ["M", "F", "F", "F", "M", "M", "F", "F", "M", "M",
                "F", "F", "F", "F", "M", "M", "M", "M", "M"],
        "Age": [14, 13, 13, 14, 14, 12, 12, 15, 13, 12,
                11, 14, 12, 15, 16, 12, 15, 11, 15],
        "Height": [69.0, 56.5, 65.3, 62.8, 63.5, 57.3, 59.8, 62.5, 62.5, 59.0,
                   51.3, 64.3, 56.3, 66.5, 72.0, 64.8, 67.0, 57.5, 66.5],
        "Weight": [112.5, 84.0, 98.0, 102.5, 102.5, 83.0, 84.5, 112.5, 84.0, 99.5,
                   50.5, 90.0, 77.0, 112.0, 150.0, 128.0, 133.0, 85.0, 112.0],
    })


class TestObsRangeParsing:
    """Tests for the SAS observation range parser."""

    def test_single_range(self):
        """Parse '1-5' into a single range."""
        ranges = _parse_obs_ranges("1-5")
        assert len(ranges) == 1
        assert list(ranges[0]) == [0, 1, 2, 3, 4]

    def test_multiple_ranges(self):
        """Parse '1-5 or 11-15' into two ranges."""
        ranges = _parse_obs_ranges("1-5 or 11-15")
        assert len(ranges) == 2
        assert list(ranges[0]) == [0, 1, 2, 3, 4]
        assert list(ranges[1]) == [10, 11, 12, 13, 14]

    def test_single_number(self):
        """Parse '7' into a single-element range."""
        ranges = _parse_obs_ranges("7")
        assert len(ranges) == 1
        assert list(ranges[0]) == [6]

    def test_complex_range(self):
        """Parse '1-3 or 7 or 10-12' into mixed ranges."""
        ranges = _parse_obs_ranges("1-3 or 7 or 10-12")
        assert len(ranges) == 3


class TestSubsetByObservations:
    """Tests for row subsetting."""

    def test_obs_range(self, class_data):
        """Subset using observation ranges.

        SAS equivalent:
            %subset_data(data=class, out=result, obs=%str(1-5 or 11-15))
        """
        result = subset_data(class_data, obs="1-5 or 11-15")
        assert len(result) == 10  # 5 + 5

    def test_obs_exceeding_dataset(self, class_data):
        """Observation ranges exceeding dataset size are safely clamped.

        SAS equivalent:
            %subset_data(data=class, out=result, obs=%str(1-5 or 11-15 or 20-30))
        """
        result = subset_data(class_data, obs="1-5 or 11-15 or 20-30")
        assert len(result) == 10  # Only 19 rows, so 20-30 yields nothing

    def test_firstobs_lastobs(self, class_data):
        """Subset using FIRSTOBS and LASTOBS.

        SAS equivalent:
            %subset_data(data=class, out=result, firstobs=3, lastobs=7)
            Keeps observations 3-7 (1-based), which is Barbara through Jane.
        """
        result = subset_data(class_data, firstobs=3, lastobs=7)
        assert len(result) == 5
        assert result["Name"].iloc[0] == "Barbara"
        assert result["Name"].iloc[-1] == "Jane"


class TestSubsetByColumns:
    """Tests for column selection and exclusion."""

    def test_keep_columns(self, class_data):
        """Keep only specified columns.

        SAS equivalent:
            %subset_data(data=class, out=result, keep=Name Age)
        """
        result = subset_data(class_data, keep=["Name", "Age"])
        assert list(result.columns) == ["Name", "Age"]

    def test_drop_columns(self, class_data):
        """Drop specified columns.

        SAS equivalent:
            %subset_data(data=class, out=result, drop=Height Weight)
        """
        result = subset_data(class_data, drop=["Height", "Weight"])
        assert "Height" not in result.columns
        assert "Weight" not in result.columns
        assert "Name" in result.columns


class TestSubsetWithRenameAndFilter:
    """Tests for rename, where, and if conditions."""

    def test_rename_and_keep(self, class_data):
        """Rename a column and keep specific columns.

        SAS equivalent:
            %subset_data(data=class, out=result,
                         rename=%str(Sex=Gender), keep=Name Age Gender)
        """
        result = subset_data(
            class_data, rename={"Sex": "Gender"}, keep=["Name", "Age", "Gender"]
        )
        assert "Gender" in result.columns
        assert "Sex" not in result.columns
        assert list(result.columns) == ["Name", "Age", "Gender"]

    def test_where_clause(self, class_data):
        """Filter using a WHERE clause.

        SAS equivalent:
            %subset_data(data=class, out=result, where=%str(Sex=="F"))
        """
        result = subset_data(class_data, where='Sex == "F"')
        assert all(result["Sex"] == "F")
        assert len(result) == 9  # 9 females in sashelp.class

    def test_rename_then_where(self, class_data):
        """Rename is applied before WHERE (SAS dataset options behavior).

        SAS equivalent:
            %subset_data(data=class, out=result,
                         rename=%str(Sex=Gender), where=%str(Gender=="F"))
        """
        result = subset_data(
            class_data, rename={"Sex": "Gender"}, where='Gender == "F"'
        )
        assert "Gender" in result.columns
        assert len(result) == 9

    def test_if_condition(self, class_data):
        """Subsetting IF condition.

        SAS equivalent:
            %subset_data(data=class, out=result, if=%str(Age > 13))
        """
        result = subset_data(class_data, if_condition="Age > 13")
        assert all(result["Age"] > 13)

    def test_combined_operations(self, class_data):
        """Combine rename, where, keep, and obs.

        SAS equivalent:
            %subset_data(data=class, out=result,
                         rename=%str(Sex=Gender),
                         where=%str(Gender=="M"),
                         keep=Name Age Gender)
        """
        result = subset_data(
            class_data,
            rename={"Sex": "Gender"},
            where='Gender == "M"',
            keep=["Name", "Age", "Gender"],
        )
        assert all(result["Gender"] == "M")
        assert list(result.columns) == ["Name", "Age", "Gender"]
        assert len(result) == 10  # 10 males in sashelp.class
