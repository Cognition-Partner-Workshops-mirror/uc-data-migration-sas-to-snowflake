"""Tests for the export macro translations (export_csv, export_xlsx, export_dbms).

Validates that the Python export functions produce equivalent results
to the SAS %export_csv, %export_xlsx, and %export_dbms macros.
"""

import os
import pandas as pd
import pytest
from python_macros.export_csv import export_csv
from python_macros.export_xlsx import export_xlsx
from python_macros.export_dbms import export_dbms


@pytest.fixture
def sample_df():
    """Sample DataFrame for export tests."""
    return pd.DataFrame({
        "Name": ["Alfred", "Alice", "Barbara"],
        "Age": [14, 13, 13],
        "Height": [69.0, 56.5, 65.3],
        "Weight": [112.5, 84.0, 98.0],
    })


@pytest.fixture
def labels_dict():
    """Column labels mapping (equivalent to SAS variable labels)."""
    return {
        "Name": "Student Name",
        "Age": "Age in Years",
        "Height": "Height (inches)",
        "Weight": "Weight (lbs)",
    }


class TestExportCSV:
    """Tests for the export_csv function."""

    def test_basic_csv_export(self, sample_df, tmp_path):
        """Export DataFrame to CSV with default settings.

        SAS equivalent:
            %export_csv(data=class, path="&path")
        """
        out_path = str(tmp_path / "test.csv")
        result = export_csv(sample_df, out_path, replace=True)
        assert os.path.exists(result)
        # Verify contents
        df_read = pd.read_csv(result)
        assert len(df_read) == 3
        assert list(df_read.columns) == ["Name", "Age", "Height", "Weight"]

    def test_csv_with_labels(self, sample_df, labels_dict, tmp_path):
        """Export CSV using column labels as headers.

        SAS equivalent:
            %export_csv(data=class, path="&path", label=Y)
        """
        out_path = str(tmp_path / "labeled.csv")
        result = export_csv(
            sample_df, out_path, replace=True, label=True, labels=labels_dict
        )
        df_read = pd.read_csv(result)
        assert "Student Name" in df_read.columns
        assert "Age in Years" in df_read.columns

    def test_csv_no_header(self, sample_df, tmp_path):
        """Export CSV without header row.

        SAS equivalent:
            %export_csv(data=class, path="&path", header=N)
        """
        out_path = str(tmp_path / "noheader.csv")
        export_csv(sample_df, out_path, replace=True, header=False)
        with open(out_path) as f:
            first_line = f.readline().strip()
        # First line should be data, not headers
        assert "Alfred" in first_line

    def test_csv_no_replace_error(self, sample_df, tmp_path):
        """Raise error when file exists and replace=False.

        SAS equivalent: PROC EXPORT without REPLACE option.
        """
        out_path = str(tmp_path / "existing.csv")
        export_csv(sample_df, out_path, replace=True)
        with pytest.raises(FileExistsError):
            export_csv(sample_df, out_path, replace=False)

    def test_csv_directory_path(self, sample_df, tmp_path):
        """Export to directory auto-generates filename.

        SAS equivalent:
            %export_csv(data=class, path="&dir")
        """
        result = export_csv(sample_df, str(tmp_path), replace=True)
        assert result.endswith("output.csv")
        assert os.path.exists(result)

    def test_csv_nonexistent_dir(self, sample_df, tmp_path):
        """Raise error for non-existent directory.

        SAS equivalent error: directory does not exist.
        """
        out_path = str(tmp_path / "nonexistent" / "test.csv")
        with pytest.raises(FileNotFoundError):
            export_csv(sample_df, out_path)


class TestExportXLSX:
    """Tests for the export_xlsx function."""

    def test_basic_xlsx_export(self, sample_df, tmp_path):
        """Export DataFrame to XLSX with default settings.

        SAS equivalent:
            %export_xlsx(data=class, path="&path")
        """
        out_path = str(tmp_path / "test.xlsx")
        result = export_xlsx(sample_df, out_path, replace=True)
        assert os.path.exists(result)
        df_read = pd.read_excel(result)
        assert len(df_read) == 3

    def test_xlsx_with_labels(self, sample_df, labels_dict, tmp_path):
        """Export XLSX using column labels.

        SAS equivalent:
            %export_xlsx(data=class, path="&path", label=Y)
        """
        out_path = str(tmp_path / "labeled.xlsx")
        result = export_xlsx(
            sample_df, out_path, replace=True, label=True, labels=labels_dict
        )
        df_read = pd.read_excel(result)
        assert "Student Name" in df_read.columns

    def test_xlsx_no_replace_error(self, sample_df, tmp_path):
        """Raise error when file exists and replace=False."""
        out_path = str(tmp_path / "existing.xlsx")
        export_xlsx(sample_df, out_path, replace=True)
        with pytest.raises(FileExistsError):
            export_xlsx(sample_df, out_path, replace=False)

    def test_xlsx_auto_extension(self, sample_df, tmp_path):
        """Auto-add .xlsx extension if missing."""
        out_path = str(tmp_path / "noext")
        result = export_xlsx(sample_df, out_path, replace=True)
        assert result.endswith(".xlsx")


class TestExportDBMS:
    """Tests for the export_dbms function."""

    def test_xlsx_export(self, sample_df, tmp_path):
        """Export using DBMS=XLSX (default).

        SAS equivalent:
            %export_dbms(data=class, path="&path")
        """
        out_path = str(tmp_path / "test.xlsx")
        result = export_dbms(sample_df, out_path, dbms="XLSX", replace=True)
        assert os.path.exists(result)
        df_read = pd.read_excel(result)
        assert len(df_read) == 3

    def test_directory_with_dataset_name(self, sample_df, tmp_path):
        """Auto-name file from dataset_name when path is directory.

        SAS equivalent:
            %export_dbms(data=sashelp.class, path="&dir")
            -> creates class.xlsx
        """
        result = export_dbms(
            sample_df, str(tmp_path), dbms="XLSX",
            replace=True, dataset_name="class"
        )
        assert result.endswith("class.xlsx")

    def test_with_labels(self, sample_df, labels_dict, tmp_path):
        """Export with column labels.

        SAS equivalent:
            %export_dbms(data=class, path="&path", label=Y)
        """
        out_path = str(tmp_path / "labeled.xlsx")
        result = export_dbms(
            sample_df, out_path, replace=True, label=True, labels=labels_dict
        )
        df_read = pd.read_excel(result)
        assert "Student Name" in df_read.columns

    def test_invalid_dbms(self, sample_df, tmp_path):
        """Raise error for unsupported DBMS type."""
        with pytest.raises(ValueError, match="Unsupported DBMS"):
            export_dbms(sample_df, str(tmp_path / "test"), dbms="PARQUET")

    def test_stata_export(self, sample_df, tmp_path):
        """Export as Stata .dta file.

        SAS equivalent:
            %export_dbms(data=class, path="&path", dbms=STATA)
        """
        out_path = str(tmp_path / "test.dta")
        result = export_dbms(sample_df, out_path, dbms="STATA", replace=True)
        assert os.path.exists(result)
        assert result.endswith(".dta")

    def test_no_replace_error(self, sample_df, tmp_path):
        """Raise error when file exists and replace=False."""
        out_path = str(tmp_path / "existing.xlsx")
        export_dbms(sample_df, out_path, replace=True)
        with pytest.raises(FileExistsError):
            export_dbms(sample_df, out_path, replace=False)
