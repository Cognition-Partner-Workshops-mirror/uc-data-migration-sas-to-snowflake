"""
Pytest tests for SAS-to-Python macro translations.

Each test validates that the Python function produces the same results
as the original SAS macro for representative sample inputs.
"""

import os
import tempfile

import pandas as pd
import numpy as np
import pytest

from sas_to_python.transpose import transpose
from sas_to_python.subset_data import subset_data
from sas_to_python.compare import compare, compare_libraries
from sas_to_python.dedup_string import dedup_string
from sas_to_python.dedup_mstring import dedup_mstring
from sas_to_python.export_csv import export_csv
from sas_to_python.export_xlsx import export_xlsx
from sas_to_python.export_dbms import export_dbms


# ============================================================
# Test data fixtures (mirroring SAS sashelp.class and similar)
# ============================================================


@pytest.fixture
def class_data():
    """Mimic SAS sashelp.class dataset."""
    return pd.DataFrame({
        "Name": ["Alfred", "Alice", "Barbara", "Carol", "Henry",
                 "James", "Jane", "Janet", "Jeffrey", "John",
                 "Joyce", "Judy", "Louise", "Mary", "Philip",
                 "Robert", "Ronald", "Thomas", "William"],
        "Sex": ["M", "F", "F", "F", "M",
                "M", "F", "F", "M", "M",
                "F", "F", "F", "F", "M",
                "M", "M", "M", "M"],
        "Age": [14, 13, 13, 14, 14,
                12, 12, 15, 13, 12,
                11, 14, 12, 15, 16,
                12, 15, 11, 15],
        "Height": [69.0, 56.5, 65.3, 62.8, 63.5,
                   57.3, 59.8, 62.5, 62.5, 59.0,
                   51.3, 64.3, 56.3, 66.5, 72.0,
                   64.8, 67.0, 57.5, 66.5],
        "Weight": [112.5, 84.0, 98.0, 102.5, 102.5,
                   83.0, 84.5, 112.5, 84.0, 99.5,
                   50.5, 90.0, 77.0, 112.0, 150.0,
                   128.0, 133.0, 85.0, 112.0],
    })


@pytest.fixture
def vitals_data():
    """Dataset for testing transpose (mirroring clinical trial vitals)."""
    return pd.DataFrame({
        "studyid": ["STUDY1"] * 6,
        "usubjid": ["SUBJ01"] * 3 + ["SUBJ02"] * 3,
        "visit": ["V1", "V2", "V3"] * 2,
        "diabp": [80, 82, 78, 90, 88, 85],
        "sysbp": [120, 122, 118, 140, 138, 135],
        "pulse": [72, 74, 70, 80, 78, 76],
    })


# ============================================================
# Tests: transpose
# ============================================================


class TestTranspose:
    """Tests for the transpose function (mirrors SAS %transpose)."""

    def test_basic_melt_by_group(self, vitals_data):
        """Transpose vitals by subject and visit (wide-to-long)."""
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp", "pulse"],
            label="",
        )
        # Should have 18 rows (6 obs * 3 variables)
        assert len(result) == 18
        # Should have BY vars + _NAME_ + COL1
        assert "studyid" in result.columns
        assert "usubjid" in result.columns
        assert "_NAME_" in result.columns
        assert "COL1" in result.columns

    def test_melt_with_col_rename(self, vitals_data):
        """Test COL= parameter to rename value column."""
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp", "pulse"],
            col=["measures"],
            name="name",
            label="",
        )
        assert "measures" in result.columns
        assert "name" in result.columns
        assert "COL1" not in result.columns
        assert "_NAME_" not in result.columns

    def test_melt_drop_name_and_label(self, vitals_data):
        """Test dropping _NAME_ and _LABEL_ columns."""
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp"],
            name="",
            label="",
        )
        assert "_NAME_" not in result.columns
        assert "_LABEL_" not in result.columns

    def test_notsorted_preserves_order(self, vitals_data):
        """NOTSORTED=Y should not sort the input dataset."""
        # Shuffle the data
        shuffled = vitals_data.sample(frac=1, random_state=42).reset_index(drop=True)
        result = transpose(
            data=shuffled,
            by=["studyid", "usubjid", "visit"],
            var=["diabp"],
            notsorted=True,
            label="",
        )
        # Result should maintain the shuffled order of BY groups
        assert len(result) == len(shuffled)

    def test_pivot_with_id(self, vitals_data):
        """Test long-to-wide with ID= parameter."""
        # First melt, then pivot back using visit as ID
        long_data = pd.DataFrame({
            "usubjid": ["SUBJ01", "SUBJ01", "SUBJ02", "SUBJ02"],
            "visit": ["V1", "V2", "V1", "V2"],
            "value": [80, 82, 90, 88],
        })
        result = transpose(
            data=long_data,
            by=["usubjid"],
            var=["value"],
            id_col="visit",
        )
        assert "V1" in result.columns
        assert "V2" in result.columns
        assert len(result) == 2

    def test_no_by_transposes_all(self, class_data):
        """Without BY, all numeric columns are transposed."""
        result = transpose(
            data=class_data,
            var=["Age", "Height", "Weight"],
            label="",
        )
        # 3 variables * 19 observations -> different structure
        assert "_NAME_" in result.columns or "COL1" in result.columns

    def test_where_filter(self, vitals_data):
        """WHERE= should filter input before transposing."""
        result = transpose(
            data=vitals_data,
            by=["studyid", "usubjid", "visit"],
            var=["diabp", "sysbp"],
            where='usubjid == "SUBJ01"',
            label="",
        )
        # Only SUBJ01 rows (3 visits * 2 vars = 6 rows)
        assert len(result) == 6


# ============================================================
# Tests: subset_data
# ============================================================


class TestSubsetData:
    """Tests for the subset_data function (mirrors SAS %subset_data)."""

    def test_obs_range(self, class_data):
        """Test OBS= parameter with range notation."""
        # SAS: obs=%str(1-5 or 11-15)
        result = subset_data(class_data, obs="1-5 or 11-15")
        assert len(result) == 10  # 5 + 5 observations

    def test_obs_range_exceeds_dataset(self, class_data):
        """OBS range beyond dataset size should not error."""
        # SAS: obs=%str(1-5 or 11-15 or 20-30)
        result = subset_data(class_data, obs="1-5 or 11-15 or 20-30")
        # Only 19 obs total, so 5 + 5 + 0 (20-30 exceeds)
        assert len(result) == 10

    def test_rename_and_where(self, class_data):
        """Test RENAME + WHERE with renamed column name."""
        result = subset_data(
            class_data,
            rename={"Sex": "Gender"},
            where='Gender == "F"',
        )
        assert "Gender" in result.columns
        assert "Sex" not in result.columns
        assert all(result["Gender"] == "F")

    def test_keep_columns(self, class_data):
        """Test KEEP= parameter."""
        result = subset_data(
            class_data,
            keep=["Name", "Age"],
        )
        assert list(result.columns) == ["Name", "Age"]

    def test_drop_columns(self, class_data):
        """Test DROP= parameter."""
        result = subset_data(
            class_data,
            drop=["Height", "Weight"],
        )
        assert "Height" not in result.columns
        assert "Weight" not in result.columns
        assert "Name" in result.columns

    def test_firstobs_lastobs(self, class_data):
        """Test FIRSTOBS= and LASTOBS= parameters."""
        result = subset_data(class_data, firstobs=3, lastobs=7)
        assert len(result) == 5  # Rows 3 through 7
        assert result.iloc[0]["Name"] == "Barbara"  # 3rd row (0-indexed: 2)

    def test_if_condition(self, class_data):
        """Test IF= subsetting condition."""
        result = subset_data(class_data, if_condition="Age > 14")
        assert all(result["Age"] > 14)

    def test_combined_rename_keep(self, class_data):
        """Rename + Keep together (common SAS pattern)."""
        result = subset_data(
            class_data,
            rename={"Sex": "Gender"},
            keep=["Name", "Age", "Gender"],
        )
        assert list(result.columns) == ["Name", "Age", "Gender"]
        assert len(result) == 19


# ============================================================
# Tests: compare
# ============================================================


class TestCompare:
    """Tests for the compare function (mirrors SAS %compare)."""

    def test_identical_datasets(self, class_data):
        """Comparing identical datasets should report no differences."""
        result = compare(base=class_data, comp=class_data.copy())
        assert result.datasets_match is True
        assert result.n_diffs == 0

    def test_value_difference(self, class_data):
        """Detect value differences in matched rows."""
        comp = class_data.copy()
        comp.loc[comp["Name"] == "John", "Age"] = 99
        result = compare(base=class_data, comp=comp, by=["Name"])
        assert result.datasets_match is False
        assert result.n_diffs > 0
        assert "Age" in result.value_diffs["column"].values

    def test_column_differences(self, class_data):
        """Detect structural differences (missing columns)."""
        comp = class_data.drop(columns=["Sex"])
        result = compare(base=class_data, comp=comp, by=["Name"])
        assert "Sex" in result.base_only_columns
        assert result.datasets_match is False

    def test_row_differences(self, class_data):
        """Detect rows present in one dataset but not the other."""
        comp = class_data[class_data["Name"] != "John"].reset_index(drop=True)
        result = compare(base=class_data, comp=comp, by=["Name"])
        assert not result.base_only_rows.empty
        assert "John" in result.base_only_rows["Name"].values

    def test_numeric_tolerance_absolute(self):
        """Test absolute comparison method with criterion."""
        base = pd.DataFrame({"id": [1, 2], "val": [1.0, 2.0]})
        comp = pd.DataFrame({"id": [1, 2], "val": [1.0000001, 2.0000001]})
        # With criterion=0.000001, should match
        result = compare(base=base, comp=comp, by=["id"],
                        method="absolute", criterion=0.001)
        assert result.datasets_match is True

    def test_library_comparison(self):
        """Test library-level comparison."""
        base_lib = {
            "class": pd.DataFrame({"a": [1, 2]}),
            "shoes": pd.DataFrame({"b": [3, 4]}),
        }
        comp_lib = {
            "class": pd.DataFrame({"a": [1, 2]}),
            "shoes": pd.DataFrame({"b": [3, 5]}),
            "extra": pd.DataFrame({"c": [6]}),
        }
        results = compare_libraries(base_lib, comp_lib)
        summary = results["summary"]
        assert len(summary) == 3  # class, shoes, extra
        assert results["class"].datasets_match is True
        assert results["shoes"].datasets_match is False


# ============================================================
# Tests: dedup_string
# ============================================================


class TestDedupString:
    """Tests for the dedup_string function (mirrors SAS %dedup_string)."""

    def test_basic_space_delimited(self):
        """Dedup space-delimited string with case-insensitive comparison."""
        df = pd.DataFrame({"text": ["C A B B A G E 3 2 1 1 2 3"]})
        result = dedup_string(df, invar="text")
        assert result["text"].iloc[0] == "C A B G E 3 2 1"

    def test_custom_delimiter(self):
        """Dedup with pipe delimiter."""
        df = pd.DataFrame({"text": ["C|A|B|B|A|G|E|3|2|1|1|2|3"]})
        result = dedup_string(df, invar="text", dlm="|")
        assert result["text"].iloc[0] == "C A B G E 3 2 1"

    def test_outvar_creates_new_column(self):
        """OUTVAR creates a new column, preserving original."""
        df = pd.DataFrame({"oldstring": ["A B B C A"]})
        result = dedup_string(df, invar="oldstring", outvar="newstring")
        assert result["oldstring"].iloc[0] == "A B B C A"  # Original preserved
        assert result["newstring"].iloc[0] == "A B C"

    def test_case_insensitive_dedup(self):
        """Case-insensitive: 'a' and 'A' are treated as duplicates."""
        df = pd.DataFrame({"text": ["Hello hello HELLO world World"]})
        result = dedup_string(df, invar="text")
        assert result["text"].iloc[0] == "Hello world"

    def test_missing_values(self):
        """NaN/missing values should be passed through unchanged."""
        df = pd.DataFrame({"text": [None, "", "A B A"]})
        result = dedup_string(df, invar="text")
        assert pd.isna(result["text"].iloc[0])
        assert result["text"].iloc[2] == "A B"

    def test_multiple_rows(self):
        """Dedup operates row-by-row."""
        df = pd.DataFrame({"text": ["A B A", "X Y X Y Z", "SINGLE"]})
        result = dedup_string(df, invar="text")
        assert result["text"].iloc[0] == "A B"
        assert result["text"].iloc[1] == "X Y Z"
        assert result["text"].iloc[2] == "SINGLE"


# ============================================================
# Tests: dedup_mstring
# ============================================================


class TestDedupMstring:
    """Tests for the dedup_mstring function (mirrors SAS %dedup_mstring)."""

    def test_basic_space_delimited(self):
        """Dedup space-delimited macro string."""
        result = dedup_mstring("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_comma_delimiter(self):
        """Dedup comma-delimited string with comma output.
        SAS %SCAN strips leading/trailing spaces from tokens."""
        result = dedup_mstring("C, A, B, B, A, G, E", indlm=",")
        assert result == "C,A,B,G,E"

    def test_multiple_input_delimiters(self):
        """Multiple input delimiter characters with space output."""
        result = dedup_mstring("C^A^B^B^A#G#E#3|2|1*1*2*3", indlm="^#|*")
        assert result == "C A B G E 3 2 1"

    def test_custom_output_delimiter(self):
        """Explicit output delimiter."""
        result = dedup_mstring(
            "C^A^B^B^A#G#E", indlm="^#", dlm=","
        )
        assert result == "C,A,B,G,E"

    def test_single_indlm_used_as_outdlm(self):
        """When indlm is single char and dlm not specified, indlm is used."""
        result = dedup_mstring("A,B,C,A,B", indlm=",")
        assert result == "A,B,C"

    def test_empty_string(self):
        """Empty input returns empty output."""
        assert dedup_mstring("") == ""

    def test_no_duplicates(self):
        """String with no duplicates returns unchanged."""
        result = dedup_mstring("A B C D E")
        assert result == "A B C D E"

    def test_case_sensitive(self):
        """Unlike dedup_string, macro version is case-sensitive."""
        result = dedup_mstring("Hello hello HELLO")
        assert result == "Hello hello HELLO"


# ============================================================
# Tests: export_csv
# ============================================================


class TestExportCsv:
    """Tests for the export_csv function (mirrors SAS %export_csv)."""

    def test_basic_export(self, class_data):
        """Export DataFrame to CSV file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.csv")
            result_path = export_csv(class_data, path=filepath, replace=True)
            assert os.path.exists(result_path)
            # Read back and verify
            loaded = pd.read_csv(result_path)
            assert len(loaded) == 19
            assert list(loaded.columns) == list(class_data.columns)

    def test_export_to_directory(self, class_data):
        """Export to directory (auto-generates filename)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = export_csv(class_data, path=tmpdir, replace=True)
            assert os.path.exists(result_path)
            assert result_path.endswith(".csv")

    def test_no_header(self, class_data):
        """HEADER=N should omit header row."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "noheader.csv")
            export_csv(class_data, path=filepath, header=False, replace=True)
            loaded = pd.read_csv(filepath, header=None)
            # First row should be data, not headers
            assert loaded.iloc[0, 0] == "Alfred"

    def test_label_header(self, class_data):
        """LABEL=Y should use labels as header names."""
        labels = {"Name": "Student Name", "Age": "Age In Years"}
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "labeled.csv")
            export_csv(class_data, path=filepath, label=True,
                      labels=labels, replace=True)
            loaded = pd.read_csv(filepath)
            assert "Student Name" in loaded.columns
            assert "Age In Years" in loaded.columns

    def test_replace_false_raises(self, class_data):
        """Should raise if file exists and replace=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.csv")
            export_csv(class_data, path=filepath, replace=True)
            with pytest.raises(FileExistsError):
                export_csv(class_data, path=filepath, replace=False)

    def test_nonexistent_directory_raises(self, class_data):
        """Should raise if output directory doesn't exist."""
        with pytest.raises(FileNotFoundError):
            export_csv(class_data, path="/nonexistent/dir/file.csv")


# ============================================================
# Tests: export_xlsx
# ============================================================


class TestExportXlsx:
    """Tests for the export_xlsx function (mirrors SAS %export_xlsx)."""

    def test_basic_export(self, class_data):
        """Export DataFrame to XLSX file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.xlsx")
            result_path = export_xlsx(class_data, path=filepath, replace=True)
            assert os.path.exists(result_path)
            loaded = pd.read_excel(result_path)
            assert len(loaded) == 19

    def test_label_export(self, class_data):
        """LABEL=Y uses labels as column headers in XLSX."""
        labels = {"Name": "Full Name", "Sex": "Gender"}
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "labeled.xlsx")
            export_xlsx(class_data, path=filepath, label=True,
                       labels=labels, replace=True)
            loaded = pd.read_excel(filepath)
            assert "Full Name" in loaded.columns
            assert "Gender" in loaded.columns

    def test_replace_false_raises(self, class_data):
        """Should raise if file exists and replace=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.xlsx")
            export_xlsx(class_data, path=filepath, replace=True)
            with pytest.raises(FileExistsError):
                export_xlsx(class_data, path=filepath, replace=False)


# ============================================================
# Tests: export_dbms
# ============================================================


class TestExportDbms:
    """Tests for the export_dbms function (mirrors SAS %export_dbms)."""

    def test_xlsx_export(self, class_data):
        """Export to XLSX format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.xlsx")
            result_path = export_dbms(class_data, path=filepath,
                                      dbms="xlsx", replace=True)
            assert os.path.exists(result_path)
            loaded = pd.read_excel(result_path)
            assert len(loaded) == 19

    def test_stata_export(self, class_data):
        """Export to Stata .dta format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.dta")
            result_path = export_dbms(class_data, path=filepath,
                                      dbms="stata", replace=True)
            assert os.path.exists(result_path)

    def test_directory_path_auto_extension(self, class_data):
        """Directory path should auto-generate filename with extension."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = export_dbms(class_data, path=tmpdir,
                                      dbms="xlsx", replace=True)
            assert result_path.endswith(".xlsx")
            assert os.path.exists(result_path)

    def test_invalid_dbms_raises(self, class_data):
        """Invalid DBMS value should raise ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with pytest.raises(ValueError):
                export_dbms(class_data, path=tmpdir, dbms="invalid")

    def test_label_export(self, class_data):
        """LABEL=Y should rename columns in output."""
        labels = {"Name": "Student", "Age": "Years"}
        with tempfile.TemporaryDirectory() as tmpdir:
            filepath = os.path.join(tmpdir, "test.xlsx")
            export_dbms(class_data, path=filepath, dbms="xlsx",
                       label=True, labels=labels, replace=True)
            loaded = pd.read_excel(filepath)
            assert "Student" in loaded.columns
