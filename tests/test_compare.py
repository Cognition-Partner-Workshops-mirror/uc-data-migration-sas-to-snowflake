"""Tests for the compare macro translation.

Validates that the Python compare() function produces equivalent results
to the SAS %compare macro (PROC COMPARE) for dataset and library comparisons.
"""

import pandas as pd
import numpy as np
import pytest
from python_macros.compare import compare, ComparisonResult


@pytest.fixture
def base_class():
    """Base dataset mimicking sashelp.class."""
    return pd.DataFrame({
        "Name": ["Alfred", "Alice", "Barbara", "Carol", "John"],
        "Sex": ["M", "F", "F", "F", "M"],
        "Age": [14, 13, 13, 14, 12],
        "Height": [69.0, 56.5, 65.3, 62.8, 59.0],
        "Weight": [112.5, 84.0, 98.0, 102.5, 99.5],
    })


@pytest.fixture
def comp_class(base_class):
    """Modified compare dataset (John's Age changed to 99, Sex dropped)."""
    df = base_class.copy()
    df.loc[df["Name"] == "John", "Age"] = 99
    df = df.drop(columns=["Sex"])
    return df


class TestDatasetComparison:
    """Tests for comparing two DataFrames (dataset-level)."""

    def test_identical_datasets(self, base_class):
        """Identical datasets should match.

        SAS equivalent:
            %compare(base=class, comp=class, by=Name)
        """
        result = compare(base_class, base_class.copy(), by=["Name"])
        assert result.matched is True
        assert "identical" in result.summary.lower()

    def test_column_differences(self, base_class, comp_class):
        """Detect columns only in base or compare.

        SAS equivalent:
            %compare(base=base, comp=comp, by=Name)
        """
        result = compare(base_class, comp_class, by=["Name"])
        assert result.matched is False
        assert "Sex" in result.base_only_cols
        assert len(result.comp_only_cols) == 0

    def test_value_differences_with_by(self, base_class, comp_class):
        """Detect value-level differences with BY key.

        SAS equivalent:
            %compare(base=base, comp=comp, by=Name)
        """
        result = compare(base_class, comp_class, by=["Name"])
        assert result.matched is False
        assert result.value_diffs is not None
        # John's Age changed from 12 to 99
        age_diff = result.value_diffs[result.value_diffs["column"] == "Age"]
        assert len(age_diff) == 1
        assert age_diff.iloc[0]["base_value"] == 12
        assert age_diff.iloc[0]["comp_value"] == 99

    def test_positional_comparison(self, base_class):
        """Compare without BY keys (positional matching).

        SAS equivalent:
            %compare(base=base, comp=comp)
        """
        comp = base_class.copy()
        comp.loc[0, "Age"] = 999
        result = compare(base_class, comp)
        assert result.matched is False
        assert result.value_diffs is not None

    def test_row_count_differences(self, base_class):
        """Detect row count differences.

        SAS equivalent:
            %compare(base=base, comp=comp, by=Name)
        """
        comp = base_class.iloc[:3].copy()
        result = compare(base_class, comp, by=["Name"])
        assert result.matched is False
        assert result.base_only_rows == 2

    def test_numeric_fuzz_factor(self):
        """Numeric comparison with CRITERION fuzz factor.

        SAS equivalent:
            %compare(base=base, comp=comp, criterion=0.01, method=ABSOLUTE)
        """
        base = pd.DataFrame({"key": ["A"], "val": [1.000]})
        comp = pd.DataFrame({"key": ["A"], "val": [1.005]})

        # With tight criterion, should differ
        result_tight = compare(base, comp, by=["key"], criterion=0.001, method="ABSOLUTE")
        assert result_tight.matched is False

        # With loose criterion, should match
        result_loose = compare(base, comp, by=["key"], criterion=0.01, method="ABSOLUTE")
        assert result_loose.matched is True

    def test_nan_handling(self):
        """Both NaN values should match (SAS missing value behavior).

        In SAS, missing values compared to missing values are considered equal.
        """
        base = pd.DataFrame({"key": ["A", "B"], "val": [1.0, np.nan]})
        comp = pd.DataFrame({"key": ["A", "B"], "val": [1.0, np.nan]})
        result = compare(base, comp, by=["key"])
        assert result.matched is True

    def test_nan_vs_value_mismatch(self):
        """NaN vs actual value should be a mismatch."""
        base = pd.DataFrame({"key": ["A"], "val": [np.nan]})
        comp = pd.DataFrame({"key": ["A"], "val": [1.0]})
        result = compare(base, comp, by=["key"])
        assert result.matched is False


class TestLibraryComparison:
    """Tests for comparing two dicts of DataFrames (library-level)."""

    def test_matching_libraries(self, base_class):
        """Identical libraries should match.

        SAS equivalent:
            %compare(base=lib_base, comp=lib_comp)
        """
        lib_base = {"class": base_class, "shoes": pd.DataFrame({"a": [1]})}
        lib_comp = {"class": base_class.copy(), "shoes": pd.DataFrame({"a": [1]})}
        result = compare(lib_base, lib_comp)
        assert result.matched is True
        assert result.datasets_report is not None

    def test_library_dataset_differences(self, base_class):
        """Detect datasets only in one library.

        SAS equivalent with different datasets in each library.
        """
        lib_base = {"class": base_class, "cars": pd.DataFrame({"a": [1]})}
        lib_comp = {"class": base_class.copy(), "stocks": pd.DataFrame({"b": [2]})}
        result = compare(lib_base, lib_comp)
        assert result.matched is False
        # datasets_report should show unmatched datasets
        report = result.datasets_report
        assert any(report["matched"] == "NO MATCH")

    def test_library_filter(self, base_class):
        """Filter library datasets using regex pattern.

        SAS equivalent:
            %compare(base=lib_base, comp=lib_comp, filter=cla*|shoes)
        """
        lib_base = {
            "class": base_class,
            "shoes": pd.DataFrame({"a": [1]}),
            "stocks": pd.DataFrame({"b": [2]}),
        }
        lib_comp = {
            "class": base_class.copy(),
            "shoes": pd.DataFrame({"a": [1]}),
            "stocks": pd.DataFrame({"b": [3]}),
        }
        # Filter to only compare class and shoes
        result = compare(lib_base, lib_comp, filter_pattern="cla|shoes")
        assert result.matched is True  # class and shoes match

    def test_library_with_value_diffs(self, base_class, comp_class):
        """Library comparison with value differences in a dataset."""
        lib_base = {"class": base_class}
        lib_comp = {"class": comp_class}
        result = compare(lib_base, lib_comp)
        assert result.matched is False


class TestComparisonMethods:
    """Tests for different comparison methods (EXACT, ABSOLUTE, RELATIVE, PERCENT)."""

    def test_exact_method(self):
        """EXACT method requires identical values."""
        base = pd.DataFrame({"key": ["A"], "val": [1.0000001]})
        comp = pd.DataFrame({"key": ["A"], "val": [1.0000002]})
        result = compare(base, comp, by=["key"], method="EXACT")
        assert result.matched is False

    def test_relative_method(self):
        """RELATIVE method compares using relative difference."""
        base = pd.DataFrame({"key": ["A"], "val": [100.0]})
        comp = pd.DataFrame({"key": ["A"], "val": [100.00001]})
        result = compare(
            base, comp, by=["key"], method="RELATIVE", criterion=0.001
        )
        assert result.matched is True

    def test_percent_method(self):
        """PERCENT method compares using percentage difference."""
        base = pd.DataFrame({"key": ["A"], "val": [100.0]})
        comp = pd.DataFrame({"key": ["A"], "val": [101.0]})

        # 1% difference, criterion=0.5 -> should fail
        result_tight = compare(
            base, comp, by=["key"], method="PERCENT", criterion=0.5
        )
        assert result_tight.matched is False

        # 1% difference, criterion=1.5 -> should pass
        result_loose = compare(
            base, comp, by=["key"], method="PERCENT", criterion=1.5
        )
        assert result_loose.matched is True
