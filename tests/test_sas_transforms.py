"""
Pytest tests for python_migration.sas_transforms.

Each test validates that the Python function produces the same results
as the original SAS macro would for equivalent sample inputs.
"""

from __future__ import annotations

import os
import tempfile

import pandas as pd
import pytest

from python_migration.sas_transforms import (
    compare,
    dedup_mstring,
    dedup_string,
    export_csv,
    export_dbms,
    export_xlsx,
    subset_data,
    transpose,
)

# ---------------------------------------------------------------------------
# Fixtures — reusable sample datasets
# ---------------------------------------------------------------------------

@pytest.fixture
def class_df() -> pd.DataFrame:
    """Mimics SAS sashelp.class dataset."""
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
def vitals_df() -> pd.DataFrame:
    """Long-format dataset for transpose testing (clinical trial vitals)."""
    return pd.DataFrame({
        "subject": ["S01", "S01", "S01", "S02", "S02", "S02"],
        "visit": ["V1", "V1", "V1", "V1", "V1", "V1"],
        "param": ["SYSBP", "DIABP", "PULSE", "SYSBP", "DIABP", "PULSE"],
        "value": [120.0, 80.0, 72.0, 130.0, 85.0, 68.0],
    })


# =========================================================================
# transpose tests
# =========================================================================

class TestTranspose:
    """Tests for the transpose() function (mirrors %transpose macro)."""

    def test_basic_transpose_numeric_columns(self, class_df: pd.DataFrame):
        """SAS: %transpose(data=class, by=Sex, var=Age Height Weight)
        Transposes Age, Height, Weight by Sex. Each variable becomes a row
        per group with its value in COL1.
        """
        result = transpose(class_df, by=["Sex"], var=["Age", "Height", "Weight"])

        # Should have _NAME_ column with variable names
        assert "_NAME_" in result.columns
        # Each Sex group should have 3 rows (one per var)
        for sex in ["F", "M"]:
            group = result[result["Sex"] == sex]
            assert set(group["_NAME_"]) == {"Age", "Height", "Weight"}

    def test_transpose_drop_name_label(self, class_df: pd.DataFrame):
        """SAS: %transpose(data=class, by=Sex, var=Age, name=, label=)
        Drops _NAME_ and _LABEL_ columns from output.
        """
        result = transpose(
            class_df, by=["Sex"], var=["Age"], name="", label=""
        )
        assert "_NAME_" not in result.columns
        assert "_LABEL_" not in result.columns

    def test_transpose_rename_col(self, class_df: pd.DataFrame):
        """SAS: %transpose(data=class, by=Name, var=Height Weight, col=ht wt)
        Renames COL1->ht, COL2->wt (though with BY one row per var,
        COL1 is the only value column).
        """
        result = transpose(
            class_df, by=["Name"], var=["Height", "Weight"], col=["measures"]
        )
        assert "measures" in result.columns
        assert "COL1" not in result.columns

    def test_transpose_rename_name(self, class_df: pd.DataFrame):
        """SAS: %transpose(data=class, by=Name, var=Height, name=param)"""
        result = transpose(class_df, by=["Name"], var=["Height"], name="param")
        assert "param" in result.columns
        assert "_NAME_" not in result.columns

    def test_transpose_no_by(self, class_df: pd.DataFrame):
        """Transpose without BY — all observations become rows.
        SAS PROC TRANSPOSE without BY melts every observation for each
        VAR column into the long form: nobs × nvars rows.
        """
        result = transpose(class_df, var=["Age", "Height", "Weight"])
        # 19 observations × 3 variables = 57 rows
        assert len(result) == 57
        assert set(result["_NAME_"]) == {"Age", "Height", "Weight"}

    def test_transpose_with_where(self, class_df: pd.DataFrame):
        """SAS WHERE= option filters before transposing."""
        result = transpose(
            class_df, by=["Sex"], var=["Age"], where='Sex == "F"'
        )
        assert all(result["Sex"] == "F")

    def test_transpose_notsorted(self, class_df: pd.DataFrame):
        """notsorted=True should not change the input order."""
        result = transpose(
            class_df, by=["Sex"], var=["Age"], notsorted=True
        )
        assert len(result) > 0


# =========================================================================
# subset_data tests
# =========================================================================

class TestSubsetData:
    """Tests for the subset_data() function (mirrors %subset_data macro)."""

    def test_obs_range(self, class_df: pd.DataFrame):
        """SAS: %subset_data(data=class, obs=%str(1-5 or 11-15))
        Keeps obs 1-5 and 11-15 (1-based).
        """
        result = subset_data(class_df, obs="1-5 or 11-15")
        # 5 from range 1-5, 5 from range 11-15 = 10
        assert len(result) == 10

    def test_where_clause(self, class_df: pd.DataFrame):
        """SAS: %subset_data(data=class, where=%str(Sex=="F"))"""
        result = subset_data(class_df, where='Sex == "F"')
        assert all(result["Sex"] == "F")
        assert len(result) == 9  # 9 females in sashelp.class

    def test_rename_and_keep(self, class_df: pd.DataFrame):
        """SAS: %subset_data(data=class, rename=%str(Sex=Gender), keep=Name Age Gender)
        Renames Sex to Gender, then keeps only Name, Age, Gender.
        """
        result = subset_data(
            class_df,
            rename={"Sex": "Gender"},
            keep=["Name", "Age", "Gender"],
        )
        assert "Gender" in result.columns
        assert "Sex" not in result.columns
        assert list(result.columns) == ["Name", "Age", "Gender"]

    def test_firstobs_lastobs(self, class_df: pd.DataFrame):
        """SAS: %subset_data(data=class, firstobs=3, lastobs=7)"""
        result = subset_data(class_df, firstobs=3, lastobs=7)
        assert len(result) == 5
        # First record should be "Barbara" (3rd in sashelp.class)
        assert result.iloc[0]["Name"] == "Barbara"

    def test_drop_columns(self, class_df: pd.DataFrame):
        """SAS: %subset_data(data=class, drop=Height Weight)"""
        result = subset_data(class_df, drop=["Height", "Weight"])
        assert "Height" not in result.columns
        assert "Weight" not in result.columns
        assert "Name" in result.columns

    def test_if_condition(self, class_df: pd.DataFrame):
        """SAS: %subset_data(data=class, if=%str(Age > 13))"""
        result = subset_data(class_df, if_cond="Age > 13")
        assert all(result["Age"] > 13)

    def test_combined_where_and_keep(self, class_df: pd.DataFrame):
        """Filter + column selection combined."""
        result = subset_data(
            class_df, where='Sex == "M"', keep=["Name", "Age"]
        )
        assert list(result.columns) == ["Name", "Age"]
        assert len(result) == 10  # 10 males


# =========================================================================
# compare tests
# =========================================================================

class TestCompare:
    """Tests for the compare() function (mirrors %compare macro)."""

    def test_identical_datasets(self, class_df: pd.DataFrame):
        """Two identical DataFrames should compare as equal."""
        report = compare(class_df, class_df.copy())
        assert report["equal"] is True
        assert len(report["base_only_columns"]) == 0
        assert len(report["comp_only_columns"]) == 0
        assert len(report["value_diffs"]) == 0

    def test_value_difference(self, class_df: pd.DataFrame):
        """SAS example: change John's Age to 99 in the compare dataset."""
        comp = class_df.copy()
        comp.loc[comp["Name"] == "John", "Age"] = 99

        report = compare(class_df, comp, by=["Name"])
        assert report["equal"] is False
        diffs = report["value_diffs"]
        assert len(diffs) == 1
        assert diffs.iloc[0]["column"] == "Age"

    def test_column_difference(self, class_df: pd.DataFrame):
        """Drop a column from comp -> appears in base_only_columns."""
        comp = class_df.drop(columns=["Sex"])
        report = compare(class_df, comp, by=["Name"])
        assert "Sex" in report["base_only_columns"]
        assert report["equal"] is False

    def test_obs_count_difference(self, class_df: pd.DataFrame):
        """Different row counts should be reported."""
        comp = class_df.head(10)
        report = compare(class_df, comp)
        assert report["base_nobs"] == 19
        assert report["comp_nobs"] == 10
        assert report["equal"] is False

    def test_absolute_method(self, class_df: pd.DataFrame):
        """Numeric fuzz: small difference within criterion passes."""
        comp = class_df.copy()
        # Add a tiny difference within default 1e-6 tolerance
        comp.loc[0, "Height"] = class_df.loc[0, "Height"] + 1e-7

        report = compare(class_df, comp, method="absolute")
        # Difference is within criterion so should still be equal
        diffs = report["value_diffs"]
        height_diffs = diffs[diffs["column"] == "Height"] if len(diffs) > 0 else diffs
        assert len(height_diffs) == 0

    def test_absolute_method_fails(self, class_df: pd.DataFrame):
        """Numeric difference exceeding criterion is flagged."""
        comp = class_df.copy()
        comp.loc[0, "Height"] = class_df.loc[0, "Height"] + 0.01

        report = compare(class_df, comp, method="absolute", criterion=1e-6)
        diffs = report["value_diffs"]
        assert len(diffs) > 0


# =========================================================================
# dedup_string tests
# =========================================================================

class TestDedupString:
    """Tests for the dedup_string() function (mirrors %dedup_string macro)."""

    def test_basic_dedup(self):
        """SAS: oldstring="C A B B A G E 3 2 1 1 2 3" -> "C A B G E 3 2 1" """
        result = dedup_string("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_custom_delimiter(self):
        """SAS: dedup with pipe delimiter -> space-separated output."""
        result = dedup_string("C|A|B|B|A|G|E|3|2|1|1|2|3", dlm="|")
        assert result == "C A B G E 3 2 1"

    def test_no_duplicates(self):
        """Input with no duplicates is returned unchanged."""
        result = dedup_string("A B C D")
        assert result == "A B C D"

    def test_all_duplicates(self):
        """All tokens are the same."""
        result = dedup_string("X X X X")
        assert result == "X"

    def test_empty_string(self):
        """Empty input returns empty."""
        assert dedup_string("") == ""

    def test_case_insensitive(self):
        """SAS uses UPCASE for comparison — 'a' and 'A' are duplicates."""
        result = dedup_string("a A b B")
        assert result == "a b"

    def test_case_sensitive(self):
        """When case_sensitive=True, 'a' and 'A' are distinct."""
        result = dedup_string("a A b B", case_sensitive=True)
        assert result == "a A b B"


# =========================================================================
# dedup_mstring tests
# =========================================================================

class TestDedupMstring:
    """Tests for the dedup_mstring() function (mirrors %dedup_mstring macro)."""

    def test_basic_space_delimited(self):
        """SAS: %dedup_mstring(C A B B A G E 3 2 1 1 2 3) -> "C A B G E 3 2 1" """
        result = dedup_mstring("C A B B A G E 3 2 1 1 2 3")
        assert result == "C A B G E 3 2 1"

    def test_comma_delimited(self):
        """SAS: indlm=%str(,) with comma-separated input.
        Tokens are stripped; output delimiter is the indlm (comma).
        """
        result = dedup_mstring("C, A, B, B, A, G, E", indlm=",")
        # Tokens are stripped, output uses the indlm char (comma, no spaces)
        assert result == "C,A,B,G,E"

    def test_comma_with_space_output(self):
        """SAS: indlm=%str(,), dlm=%str( ) -> space-separated output."""
        result = dedup_mstring("C, A, B, B, A, G, E", indlm=",", dlm=" ")
        assert result == "C A B G E"

    def test_multiple_input_delimiters(self):
        """SAS: indlm=^#|* — multiple characters as delimiters."""
        result = dedup_mstring("C^A^B^B^A#G#E#3|2|1*1*2*3", indlm="^#|*")
        assert result == "C A B G E 3 2 1"

    def test_empty_string(self):
        assert dedup_mstring("") == ""

    def test_single_token(self):
        assert dedup_mstring("hello") == "hello"

    def test_output_delimiter_comma(self):
        """SAS: dlm=%str(,) for comma output."""
        result = dedup_mstring("A B A C B", dlm=",")
        assert result == "A,B,C"


# =========================================================================
# export_csv tests
# =========================================================================

class TestExportCsv:
    """Tests for the export_csv() function (mirrors %export_csv macro)."""

    def test_basic_export(self, class_df: pd.DataFrame):
        """Export to CSV and verify contents match."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "class.csv")
            result_path = export_csv(class_df, path)
            assert os.path.exists(result_path)
            loaded = pd.read_csv(result_path)
            assert len(loaded) == len(class_df)
            assert list(loaded.columns) == list(class_df.columns)

    def test_no_header(self, class_df: pd.DataFrame):
        """header=False omits the header row."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "noheader.csv")
            export_csv(class_df, path, header=False)
            with open(path) as f:
                first_line = f.readline().strip()
            # First line should be data, not column names
            assert first_line.startswith("Alfred")

    def test_replace_false_raises(self, class_df: pd.DataFrame):
        """If file exists and replace=False, raise FileExistsError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "exists.csv")
            export_csv(class_df, path)
            with pytest.raises(FileExistsError):
                export_csv(class_df, path, replace=False)

    def test_replace_true_overwrites(self, class_df: pd.DataFrame):
        """replace=True overwrites the existing file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "replace.csv")
            export_csv(class_df, path)
            # Should not raise
            export_csv(class_df.head(5), path, replace=True)
            loaded = pd.read_csv(path)
            assert len(loaded) == 5

    def test_label_renames_headers(self, class_df: pd.DataFrame):
        """label=True with labels dict renames CSV headers."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "labeled.csv")
            labels = {"Age": "Age In Years", "Sex": "Gender"}
            export_csv(class_df, path, label=True, labels=labels)
            loaded = pd.read_csv(path)
            assert "Age In Years" in loaded.columns
            assert "Gender" in loaded.columns

    def test_directory_path(self, class_df: pd.DataFrame):
        """When path is a directory, file is created inside it."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = export_csv(class_df, tmpdir)
            assert os.path.exists(result_path)
            assert result_path.endswith(".csv")


# =========================================================================
# export_xlsx tests
# =========================================================================

class TestExportXlsx:
    """Tests for the export_xlsx() function (mirrors %export_xlsx macro)."""

    def test_basic_xlsx_export(self, class_df: pd.DataFrame):
        """Export to XLSX and verify row count."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "class.xlsx")
            result_path = export_xlsx(class_df, path)
            assert os.path.exists(result_path)
            loaded = pd.read_excel(result_path, engine="openpyxl")
            assert len(loaded) == len(class_df)

    def test_replace_false_raises(self, class_df: pd.DataFrame):
        """FileExistsError when file exists and replace=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "exists.xlsx")
            export_xlsx(class_df, path)
            with pytest.raises(FileExistsError):
                export_xlsx(class_df, path, replace=False)

    def test_label_renames_headers(self, class_df: pd.DataFrame):
        """label=True renames XLSX column headers."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "labeled.xlsx")
            labels = {"Height": "Height (in)", "Weight": "Weight (lbs)"}
            export_xlsx(class_df, path, label=True, labels=labels)
            loaded = pd.read_excel(path, engine="openpyxl")
            assert "Height (in)" in loaded.columns


# =========================================================================
# export_dbms tests
# =========================================================================

class TestExportDbms:
    """Tests for the export_dbms() function (mirrors %export_dbms macro)."""

    def test_xlsx_export(self, class_df: pd.DataFrame):
        """Default DBMS is xlsx."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "out.xlsx")
            result_path = export_dbms(class_df, path, dbms="xlsx", replace=True)
            assert result_path.endswith(".xlsx")
            loaded = pd.read_excel(result_path, engine="openpyxl")
            assert len(loaded) == len(class_df)

    def test_invalid_dbms_raises(self, class_df: pd.DataFrame):
        """Unsupported DBMS raises ValueError."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with pytest.raises(ValueError, match="Unsupported DBMS"):
                export_dbms(class_df, os.path.join(tmpdir, "x"), dbms="json")

    def test_directory_path_xlsx(self, class_df: pd.DataFrame):
        """Directory path auto-generates filename with .xlsx extension."""
        with tempfile.TemporaryDirectory() as tmpdir:
            result_path = export_dbms(class_df, tmpdir, dbms="xlsx")
            assert result_path.endswith(".xlsx")
            assert os.path.exists(result_path)

    def test_stata_export(self, class_df: pd.DataFrame):
        """Export to Stata .dta format."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "out.dta")
            result_path = export_dbms(class_df, path, dbms="stata", replace=True)
            assert result_path.endswith(".dta")
            assert os.path.exists(result_path)

    def test_replace_false_raises(self, class_df: pd.DataFrame):
        """FileExistsError when file exists and replace=False."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "out.xlsx")
            export_dbms(class_df, path, dbms="xlsx")
            with pytest.raises(FileExistsError):
                export_dbms(class_df, path, dbms="xlsx", replace=False)

    def test_bak_cleanup(self, class_df: pd.DataFrame):
        """Simulated .bak file is removed after export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = os.path.join(tmpdir, "out.xlsx")
            # Pre-create a .bak file to simulate SAS behaviour
            bak = path + ".bak"
            with open(bak, "w") as f:
                f.write("backup")
            export_dbms(class_df, path, dbms="xlsx", replace=True)
            assert not os.path.exists(bak), ".bak file should be cleaned up"
