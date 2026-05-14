"""
Tests for sas_transforms.compare — Python equivalent of SAS %compare macro.

Each test mirrors a SAS usage scenario from the macro header documentation
to validate that the Python function produces equivalent results.
"""

import pandas as pd
import numpy as np
import pytest
from sas_transforms.compare import compare, CompareResult


@pytest.fixture
def base_class():
    """Base dataset mirroring SAS example: sashelp.class with label change."""
    return pd.DataFrame({
        "Name": ["Alfred", "Alice", "Barbara", "John", "Mary"],
        "Sex": ["M", "F", "F", "M", "F"],
        "Age": [14, 13, 13, 12, 15],
        "Height": [69.0, 56.5, 65.3, 59.0, 66.5],
        "Weight": [112.5, 84.0, 98.0, 99.5, 112.0],
    })


@pytest.fixture
def comp_class():
    """Compare dataset: John's age changed to 99, Sex column dropped."""
    return pd.DataFrame({
        "Name": ["Alfred", "Alice", "Barbara", "John", "Mary"],
        "Age": [14, 13, 13, 99, 15],
        "Height": [69.0, 56.5, 65.3, 59.0, 66.5],
        "Weight": [112.5, 84.0, 98.0, 99.5, 112.0],
    })


class TestDatasetComparison:
    """Compare two datasets with BY-group processing."""

    def test_identical_datasets(self, base_class):
        """Two identical datasets should report no differences."""
        result = compare(base=base_class, comp=base_class.copy(), by=["Name"])

        assert result.datasets_equal is True
        assert result.n_diffs == 0
        assert result.base_only_vars == []
        assert result.comp_only_vars == []

    def test_value_difference(self, base_class, comp_class):
        """SAS: %compare(base=base, comp=comp, by=name)
        Detects John's Age changed from 12 to 99 and Sex column dropped.
        """
        result = compare(base=base_class, comp=comp_class, by=["Name"])

        assert result.datasets_equal is False
        # Sex is only in base (dropped from comp)
        assert "Sex" in result.base_only_vars
        # Age difference for John
        assert result.n_diffs > 0
        # Check the specific value diff
        age_diffs = result.value_diffs[result.value_diffs["variable"] == "Age"]
        assert len(age_diffs) == 1
        john_diff = age_diffs.iloc[0]
        assert john_diff["Name"] == "John"
        assert john_diff["base_value"] == 12
        assert john_diff["comp_value"] == 99

    def test_missing_column_detection(self, base_class, comp_class):
        """Detect columns present in base but absent in compare (and vice versa)."""
        result = compare(base=base_class, comp=comp_class, by=["Name"])

        assert "Sex" in result.base_only_vars
        assert result.comp_only_vars == []


class TestPositionalComparison:
    """Compare datasets without BY variables (positional row matching)."""

    def test_positional_no_by(self, base_class):
        """Without BY variables, rows are compared by position."""
        comp = base_class.copy()
        comp.loc[3, "Age"] = 99  # Change John's age

        result = compare(base=base_class, comp=comp)

        assert result.datasets_equal is False
        assert result.n_diffs > 0

    def test_different_row_counts(self):
        """Datasets with different observation counts flagged as unequal."""
        base = pd.DataFrame({"x": [1, 2, 3]})
        comp = pd.DataFrame({"x": [1, 2]})

        result = compare(base=base, comp=comp)

        assert result.datasets_equal is False
        assert result.base_nobs == 3
        assert result.comp_nobs == 2


class TestNumericTolerance:
    """Numeric comparison with fuzz factor (CRITERION= / METHOD=)."""

    def test_exact_method_catches_tiny_diff(self):
        """METHOD=EXACT catches even tiny floating-point differences."""
        base = pd.DataFrame({"x": [1.0000001]})
        comp = pd.DataFrame({"x": [1.0000002]})

        result = compare(base=base, comp=comp, method="exact")
        assert result.datasets_equal is False

    def test_absolute_method_within_criterion(self):
        """METHOD=ABSOLUTE ignores differences within criterion tolerance."""
        base = pd.DataFrame({"x": [1.0]})
        comp = pd.DataFrame({"x": [1.0000005]})

        result = compare(base=base, comp=comp, method="absolute", criterion=0.000001)
        assert result.datasets_equal is True

    def test_absolute_method_exceeds_criterion(self):
        """METHOD=ABSOLUTE flags differences exceeding criterion."""
        base = pd.DataFrame({"x": [1.0]})
        comp = pd.DataFrame({"x": [1.01]})

        result = compare(base=base, comp=comp, method="absolute", criterion=0.001)
        assert result.datasets_equal is False


class TestMissingValueHandling:
    """SAS missing value (.) behavior — NaN in Python."""

    def test_both_missing_not_a_diff(self):
        """SAS convention: both values missing → not a difference."""
        base = pd.DataFrame({"x": [np.nan, 1.0]})
        comp = pd.DataFrame({"x": [np.nan, 1.0]})

        result = compare(base=base, comp=comp)
        assert result.datasets_equal is True

    def test_one_missing_is_a_diff(self):
        """One value missing, other present → difference detected."""
        base = pd.DataFrame({"x": [np.nan, 1.0]})
        comp = pd.DataFrame({"x": [5.0, 1.0]})

        result = compare(base=base, comp=comp)
        assert result.datasets_equal is False
        assert result.n_diffs == 1


class TestLibraryComparison:
    """Compare two libraries (dicts of DataFrames)."""

    def test_matching_libraries(self):
        """Two identical libraries report no differences."""
        lib_base = {
            "class": pd.DataFrame({"Name": ["A", "B"], "Age": [10, 20]}),
            "shoes": pd.DataFrame({"Region": ["X"], "Sales": [100]}),
        }
        lib_comp = {
            "class": pd.DataFrame({"Name": ["A", "B"], "Age": [10, 20]}),
            "shoes": pd.DataFrame({"Region": ["X"], "Sales": [100]}),
        }

        results = compare(base=lib_base, comp=lib_comp, by=["Name"])

        assert all(r.datasets_equal for r in results.values())

    def test_library_extra_dataset(self):
        """SAS: dataset in compare library but not in base library."""
        lib_base = {
            "class": pd.DataFrame({"Name": ["A"], "Age": [10]}),
        }
        lib_comp = {
            "class": pd.DataFrame({"Name": ["A"], "Age": [10]}),
            "stocks": pd.DataFrame({"Ticker": ["AAPL"], "Price": [150]}),
        }

        results = compare(base=lib_base, comp=lib_comp)

        assert results["class"].datasets_equal is True
        assert results["stocks"].datasets_equal is False
        assert results["stocks"].base_nobs == 0

    def test_library_with_value_diffs(self):
        """Library comparison detects value differences in matching datasets."""
        lib_base = {
            "class": pd.DataFrame({
                "Name": ["A", "B"],
                "Height": [60.0, 70.0],
            }),
        }
        lib_comp = {
            "class": pd.DataFrame({
                "Name": ["A", "B"],
                "Height": [60.0, 75.0],  # B's height changed
            }),
        }

        results = compare(base=lib_base, comp=lib_comp, by=["Name"])
        assert results["class"].datasets_equal is False
        assert results["class"].n_diffs == 1


class TestByGroupUnmatched:
    """Records in one dataset but not the other (BY-group mismatch)."""

    def test_extra_records_in_base(self):
        """Records in base but not in compare flagged as base_only_rows."""
        base = pd.DataFrame({"id": [1, 2, 3], "val": [10, 20, 30]})
        comp = pd.DataFrame({"id": [1, 2], "val": [10, 20]})

        result = compare(base=base, comp=comp, by=["id"])

        assert result.datasets_equal is False
        assert result.base_only_rows is not None
        assert len(result.base_only_rows) == 1
        assert result.base_only_rows["id"].iloc[0] == 3

    def test_extra_records_in_comp(self):
        """Records in compare but not in base flagged as comp_only_rows."""
        base = pd.DataFrame({"id": [1], "val": [10]})
        comp = pd.DataFrame({"id": [1, 2], "val": [10, 20]})

        result = compare(base=base, comp=comp, by=["id"])

        assert result.comp_only_rows is not None
        assert len(result.comp_only_rows) == 1
