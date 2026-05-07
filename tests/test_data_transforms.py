"""
Pytest tests for SAS-to-Python data transformation functions.

These tests validate that the Python functions produce equivalent results
to the original SAS macros for sample inputs.
"""

import os
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from sas_to_python.data_transforms import (
    compare,
    dedup_mstring,
    dedup_string,
    export_csv,
    export_dbms,
    export_xlsx,
    subset_data,
    transpose,
)


# ===========================================================================
# Fixtures
# ===========================================================================
@pytest.fixture
def sample_class_df():
    """Equivalent to sashelp.class dataset."""
    return pd.DataFrame(
        {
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
        }
    )


@pytest.fixture
def sample_vitals_df():
    """Sample clinical vitals dataset for transpose testing."""
    return pd.DataFrame(
        {
            "studyid": ["STUDY1"] * 6,
            "usubjid": ["SUBJ001"] * 3 + ["SUBJ002"] * 3,
            "visit": ["V1", "V1", "V1", "V1", "V1", "V1"],
            "diabp": [80, 82, 78, 75, 77, 79],
            "sysbp": [120, 125, 118, 110, 115, 112],
            "pulse": [72, 74, 70, 68, 69, 71],
        }
    )


@pytest.fixture
def tmp_dir():
    """Provide a temporary directory for export tests."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield tmpdir


# ===========================================================================
# Tests: transpose
# ===========================================================================
class TestTranspose:
    """Tests for the transpose function (SAS %transpose)."""

    def test_basic_transpose_by_group(self, sample_vitals_df):
        """Test basic transpose with BY variables."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp", "pulse"],
        )
        # Should have 2 subjects * 3 variables = 6 rows
        assert len(result) == 6
        assert "_NAME_" in result.columns
        assert "studyid" in result.columns
        assert "usubjid" in result.columns

    def test_transpose_name_rename(self, sample_vitals_df):
        """Test transpose with _NAME_ renamed."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp", "pulse"],
            name="measure",
        )
        assert "measure" in result.columns
        assert "_NAME_" not in result.columns

    def test_transpose_drop_name(self, sample_vitals_df):
        """Test transpose with _NAME_ dropped."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp", "pulse"],
            name="",
        )
        assert "_NAME_" not in result.columns

    def test_transpose_drop_label(self, sample_vitals_df):
        """Test transpose with _LABEL_ dropped."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp", "pulse"],
            label="",
        )
        assert "_LABEL_" not in result.columns

    def test_transpose_col_rename(self, sample_vitals_df):
        """Test renaming COL columns."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp", "pulse"],
            col=["val1", "val2", "val3"],
        )
        assert "val1" in result.columns
        assert "val2" in result.columns
        assert "val3" in result.columns
        assert "COL1" not in result.columns

    def test_transpose_with_where(self, sample_vitals_df):
        """Test transpose with where filter."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp"],
            where='usubjid == "SUBJ001"',
        )
        # Only SUBJ001 data, 2 variables
        assert len(result) == 2
        assert all(result["usubjid"] == "SUBJ001")

    def test_transpose_notsorted(self, sample_vitals_df):
        """Test transpose with notsorted option."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp"],
            notsorted=True,
        )
        assert len(result) == 2  # 2 subjects

    def test_transpose_no_by(self):
        """Test transpose without BY variables."""
        df = pd.DataFrame({"a": [1, 2], "b": [3, 4], "c": [5, 6]})
        result = transpose(data=df, var=["a", "b", "c"])
        assert "_NAME_" in result.columns
        assert len(result) == 3

    def test_transpose_with_prefix(self, sample_vitals_df):
        """Test transpose with custom prefix."""
        result = transpose(
            data=sample_vitals_df,
            by=["studyid", "usubjid"],
            var=["diabp", "sysbp"],
            prefix="VALUE",
        )
        value_cols = [c for c in result.columns if c.startswith("VALUE")]
        assert len(value_cols) > 0

    def test_transpose_id_column(self):
        """Test transpose with ID column (pivot)."""
        df = pd.DataFrame(
            {
                "name": ["Alice", "Alice", "Bob", "Bob"],
                "subject": ["Math", "Science", "Math", "Science"],
                "score": [90, 85, 78, 92],
            }
        )
        result = transpose(
            data=df,
            by=["name"],
            var=["score"],
            id_col="subject",
        )
        assert "Math" in result.columns or "score_Math" in result.columns
        assert len(result) == 2


# ===========================================================================
# Tests: subset_data
# ===========================================================================
class TestSubsetData:
    """Tests for the subset_data function (SAS %subset_data)."""

    def test_obs_range(self, sample_class_df):
        """Test subsetting by observation range."""
        result = subset_data(data=sample_class_df, obs="1-5 or 11-15")
        # 5 + 5 = 10, but dataset has 19 rows so 11-15 gives 5
        assert len(result) == 10

    def test_obs_range_exceeds_dataset(self, sample_class_df):
        """Test obs range that exceeds dataset size."""
        result = subset_data(data=sample_class_df, obs="1-5 or 20-30")
        # Only 5 valid (1-5), 20-30 exceeds 19 rows
        assert len(result) == 5

    def test_rename(self, sample_class_df):
        """Test variable rename."""
        result = subset_data(
            data=sample_class_df,
            rename={"Sex": "Gender"},
        )
        assert "Gender" in result.columns
        assert "Sex" not in result.columns

    def test_keep(self, sample_class_df):
        """Test keep variables."""
        result = subset_data(
            data=sample_class_df,
            rename={"Sex": "Gender"},
            keep=["Name", "Age", "Gender"],
        )
        assert list(result.columns) == ["Name", "Age", "Gender"]

    def test_drop(self, sample_class_df):
        """Test drop variables."""
        result = subset_data(
            data=sample_class_df,
            drop=["Height", "Weight"],
        )
        assert "Height" not in result.columns
        assert "Weight" not in result.columns
        assert "Name" in result.columns

    def test_where(self, sample_class_df):
        """Test where clause."""
        result = subset_data(
            data=sample_class_df,
            rename={"Sex": "Gender"},
            where='Gender == "F"',
        )
        assert all(result["Gender"] == "F")
        assert len(result) == 9  # 9 females in the class dataset

    def test_firstobs_lastobs(self, sample_class_df):
        """Test firstobs and lastobs."""
        result = subset_data(
            data=sample_class_df,
            firstobs=3,
            lastobs=7,
        )
        assert len(result) == 5  # obs 3-7
        assert result.iloc[0]["Name"] == "Barbara"

    def test_if_condition(self, sample_class_df):
        """Test subsetting if condition."""
        result = subset_data(
            data=sample_class_df,
            if_condition="Age > 14",
        )
        assert all(result["Age"] > 14)

    def test_combined_operations(self, sample_class_df):
        """Test combining rename, keep, and where."""
        result = subset_data(
            data=sample_class_df,
            rename={"Sex": "Gender"},
            where='Gender == "M" and Age >= 14',
            keep=["Name", "Gender", "Age"],
        )
        assert all(result["Gender"] == "M")
        assert all(result["Age"] >= 14)
        assert list(result.columns) == ["Name", "Gender", "Age"]


# ===========================================================================
# Tests: compare
# ===========================================================================
class TestCompare:
    """Tests for the compare function (SAS PROC COMPARE)."""

    def test_identical_datasets(self, sample_class_df):
        """Test comparing identical datasets."""
        result = compare(base=sample_class_df, comp=sample_class_df, by=["Name"])
        assert result.match is True
        assert result.n_diffs == 0

    def test_different_values(self, sample_class_df):
        """Test detecting value differences."""
        comp_df = sample_class_df.copy()
        comp_df.loc[comp_df["Name"] == "John", "Age"] = 99
        result = compare(base=sample_class_df, comp=comp_df, by=["Name"])
        assert result.match is False
        assert result.n_diffs > 0
        assert "Age" in result.value_diffs["variable"].values

    def test_missing_columns(self, sample_class_df):
        """Test detecting column differences."""
        comp_df = sample_class_df.drop(columns=["Sex"])
        result = compare(base=sample_class_df, comp=comp_df, by=["Name"])
        assert result.match is False
        assert "Sex" in result.base_only_cols

    def test_extra_columns(self, sample_class_df):
        """Test detecting extra columns in compare dataset."""
        comp_df = sample_class_df.copy()
        comp_df["NewCol"] = "test"
        result = compare(base=sample_class_df, comp=comp_df, by=["Name"])
        assert "NewCol" in result.comp_only_cols

    def test_missing_rows(self, sample_class_df):
        """Test detecting rows only in one dataset."""
        comp_df = sample_class_df[sample_class_df["Name"] != "John"].copy()
        result = compare(base=sample_class_df, comp=comp_df, by=["Name"])
        assert result.match is False
        assert len(result.base_only_rows) == 1

    def test_fuzz_factor_absolute(self, sample_class_df):
        """Test numeric comparison with fuzz factor."""
        comp_df = sample_class_df.copy()
        comp_df.loc[0, "Height"] = sample_class_df.loc[0, "Height"] + 0.0000001
        result = compare(
            base=sample_class_df, comp=comp_df, by=["Name"],
            criterion=0.000001, method="absolute"
        )
        assert result.match is True

    def test_fuzz_factor_exact(self, sample_class_df):
        """Test exact comparison detects small differences."""
        comp_df = sample_class_df.copy()
        comp_df.loc[0, "Height"] = sample_class_df.loc[0, "Height"] + 0.0000001
        result = compare(
            base=sample_class_df, comp=comp_df, by=["Name"],
            method="exact"
        )
        assert result.match is False

    def test_no_by_positional(self):
        """Test positional comparison without BY variables."""
        base = pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]})
        comp = pd.DataFrame({"a": [1, 2, 99], "b": [4, 5, 6]})
        result = compare(base=base, comp=comp)
        assert result.match is False
        assert result.n_diffs == 1

    def test_summary_output(self, sample_class_df):
        """Test that summary string is generated."""
        result = compare(base=sample_class_df, comp=sample_class_df, by=["Name"])
        assert "Base observations: 19" in result.summary
        assert "Match: True" in result.summary


# ===========================================================================
# Tests: dedup_string
# ===========================================================================
class TestDedupString:
    """Tests for the dedup_string function (SAS %dedup_string)."""

    def test_basic_dedup(self):
        """Test basic deduplication with spaces."""
        result = dedup_string("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_case_insensitive(self):
        """Test case-insensitive deduplication."""
        result = dedup_string("Hello hello HELLO world World")
        assert result == "Hello world"

    def test_custom_delimiter(self):
        """Test deduplication with custom delimiter."""
        result = dedup_string("C|A|B|B|A|G|E|3|2|1|1|2|3", dlm="|")
        assert result == "C|A|B|G|E|3|2|1"

    def test_no_duplicates(self):
        """Test string with no duplicates."""
        result = dedup_string("A B C D E")
        assert result == "A B C D E"

    def test_all_duplicates(self):
        """Test string where all items are same."""
        result = dedup_string("X X X X X")
        assert result == "X"

    def test_empty_string(self):
        """Test empty input."""
        result = dedup_string("")
        assert result == ""

    def test_single_token(self):
        """Test single token input."""
        result = dedup_string("HELLO")
        assert result == "HELLO"


# ===========================================================================
# Tests: dedup_mstring
# ===========================================================================
class TestDedupMstring:
    """Tests for the dedup_mstring function (SAS %dedup_mstring)."""

    def test_basic_dedup_space_delimiter(self):
        """Test basic dedup with space delimiter."""
        result = dedup_mstring("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_comma_delimiter(self):
        """Test dedup with comma input delimiter."""
        result = dedup_mstring("C, A, B, B, A, G, E", indlm=",")
        # Tokens are stripped of whitespace during processing
        assert result == "C,A,B,G,E"

    def test_custom_output_delimiter(self):
        """Test custom output delimiter."""
        result = dedup_mstring("C A B B A G E", indlm=" ", dlm=",")
        assert result == "C,A,B,G,E"

    def test_multiple_input_delimiters(self):
        """Test multiple input delimiters."""
        result = dedup_mstring("C^A^B^B^A#G#E#3|2|1*1*2*3", indlm="^#|*")
        assert result == "C A B G E 3 2 1"

    def test_multiple_input_delim_with_output(self):
        """Test multiple input delimiters with custom output delimiter."""
        result = dedup_mstring("C^A^B^B^A#G#E", indlm="^#", dlm=",")
        assert result == "C,A,B,G,E"

    def test_preserves_first_occurrence(self):
        """Test that first occurrence is preserved."""
        result = dedup_mstring("first FIRST First", indlm=" ")
        assert result == "first"

    def test_empty_string(self):
        """Test empty input."""
        result = dedup_mstring("")
        assert result == ""

    def test_single_delimiter_passthrough(self):
        """Test single char delimiter passed to output."""
        result = dedup_mstring("A|B|B|C", indlm="|")
        assert result == "A|B|C"


# ===========================================================================
# Tests: export_csv
# ===========================================================================
class TestExportCsv:
    """Tests for the export_csv function (SAS %export_csv)."""

    def test_basic_export(self, sample_class_df, tmp_dir):
        """Test basic CSV export."""
        filepath = os.path.join(tmp_dir, "class.csv")
        result = export_csv(data=sample_class_df, path=filepath)
        assert os.path.exists(result)
        loaded = pd.read_csv(result)
        assert len(loaded) == 19
        assert list(loaded.columns) == list(sample_class_df.columns)

    def test_export_to_directory(self, sample_class_df, tmp_dir):
        """Test export to directory (auto filename)."""
        result = export_csv(data=sample_class_df, path=tmp_dir)
        assert os.path.exists(result)
        assert result.endswith("output.csv")

    def test_no_header(self, sample_class_df, tmp_dir):
        """Test export without header."""
        filepath = os.path.join(tmp_dir, "noheader.csv")
        export_csv(data=sample_class_df, path=filepath, header=False)
        with open(filepath) as f:
            first_line = f.readline().strip()
        # First line should be data, not column names
        assert "Name" not in first_line

    def test_replace_false(self, sample_class_df, tmp_dir):
        """Test that replace=False raises error on existing file."""
        filepath = os.path.join(tmp_dir, "exists.csv")
        export_csv(data=sample_class_df, path=filepath)
        with pytest.raises(FileExistsError):
            export_csv(data=sample_class_df, path=filepath, replace=False)

    def test_replace_true(self, sample_class_df, tmp_dir):
        """Test that replace=True overwrites existing file."""
        filepath = os.path.join(tmp_dir, "replace.csv")
        export_csv(data=sample_class_df, path=filepath)
        smaller = sample_class_df.head(5)
        export_csv(data=smaller, path=filepath, replace=True)
        loaded = pd.read_csv(filepath)
        assert len(loaded) == 5

    def test_label_header(self, sample_class_df, tmp_dir):
        """Test export with labels as header."""
        filepath = os.path.join(tmp_dir, "labeled.csv")
        labels = {"Name": "Student Name", "Age": "Age In Years"}
        export_csv(
            data=sample_class_df, path=filepath,
            label=True, column_labels=labels
        )
        loaded = pd.read_csv(filepath)
        assert "Student Name" in loaded.columns
        assert "Age In Years" in loaded.columns


# ===========================================================================
# Tests: export_xlsx
# ===========================================================================
class TestExportXlsx:
    """Tests for the export_xlsx function (SAS %export_xlsx)."""

    def test_basic_export(self, sample_class_df, tmp_dir):
        """Test basic XLSX export."""
        filepath = os.path.join(tmp_dir, "class.xlsx")
        result = export_xlsx(data=sample_class_df, path=filepath)
        assert os.path.exists(result)
        loaded = pd.read_excel(result)
        assert len(loaded) == 19

    def test_replace_false(self, sample_class_df, tmp_dir):
        """Test that replace=False raises error."""
        filepath = os.path.join(tmp_dir, "exists.xlsx")
        export_xlsx(data=sample_class_df, path=filepath)
        with pytest.raises(FileExistsError):
            export_xlsx(data=sample_class_df, path=filepath, replace=False)

    def test_replace_true(self, sample_class_df, tmp_dir):
        """Test overwrite with replace=True."""
        filepath = os.path.join(tmp_dir, "replace.xlsx")
        export_xlsx(data=sample_class_df, path=filepath)
        smaller = sample_class_df.head(3)
        export_xlsx(data=smaller, path=filepath, replace=True)
        loaded = pd.read_excel(filepath)
        assert len(loaded) == 3

    def test_export_to_directory(self, sample_class_df, tmp_dir):
        """Test export to directory."""
        result = export_xlsx(data=sample_class_df, path=tmp_dir)
        assert result.endswith(".xlsx")
        assert os.path.exists(result)


# ===========================================================================
# Tests: export_dbms
# ===========================================================================
class TestExportDbms:
    """Tests for the export_dbms function (SAS %export_dbms)."""

    def test_xlsx_export(self, sample_class_df, tmp_dir):
        """Test XLSX export via export_dbms."""
        filepath = os.path.join(tmp_dir, "test.xlsx")
        result = export_dbms(data=sample_class_df, path=filepath, dbms="xlsx")
        assert os.path.exists(result)

    def test_csv_export(self, sample_class_df, tmp_dir):
        """Test CSV export via export_dbms."""
        filepath = os.path.join(tmp_dir, "test.csv")
        result = export_dbms(data=sample_class_df, path=filepath, dbms="csv")
        loaded = pd.read_csv(result)
        assert len(loaded) == 19

    def test_stata_export(self, sample_class_df, tmp_dir):
        """Test Stata export via export_dbms."""
        filepath = os.path.join(tmp_dir, "test.dta")
        result = export_dbms(data=sample_class_df, path=filepath, dbms="stata")
        assert os.path.exists(result)

    def test_invalid_dbms(self, sample_class_df, tmp_dir):
        """Test invalid dbms raises ValueError."""
        filepath = os.path.join(tmp_dir, "test.xyz")
        with pytest.raises(ValueError, match="Unsupported DBMS format"):
            export_dbms(data=sample_class_df, path=filepath, dbms="invalid")

    def test_directory_path_auto_extension(self, sample_class_df, tmp_dir):
        """Test auto extension when directory path given."""
        result = export_dbms(data=sample_class_df, path=tmp_dir, dbms="xlsx")
        assert result.endswith(".xlsx")

    def test_label_columns(self, sample_class_df, tmp_dir):
        """Test label option renames columns."""
        filepath = os.path.join(tmp_dir, "labeled.xlsx")
        labels = {"Name": "Student Name", "Age": "Age In Years"}
        export_dbms(
            data=sample_class_df, path=filepath, dbms="xlsx",
            label=True, column_labels=labels
        )
        loaded = pd.read_excel(filepath)
        assert "Student Name" in loaded.columns
