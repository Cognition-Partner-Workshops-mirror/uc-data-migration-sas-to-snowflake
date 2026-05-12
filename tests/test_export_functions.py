"""
Tests for SAS-to-Python export macros.

Validates that export_csv, export_xlsx, and export_dbms produce correct
output files matching the behaviour of the original SAS PROC EXPORT macros.
"""

import os

import pandas as pd
import pytest

from sas_macros.export_functions import export_csv, export_dbms, export_xlsx


@pytest.fixture()
def sample_data() -> pd.DataFrame:
    """Small dataset similar to sashelp.class."""
    return pd.DataFrame({
        "Name": ["Alice", "Bob", "Charlie"],
        "Age": [12, 13, 14],
        "Height": [5.2, 5.5, 5.8],
        "Weight": [100.5, 120.3, 130.7],
    })


@pytest.fixture()
def output_dir(tmp_path):
    """Temporary output directory."""
    return str(tmp_path)


# ========================================================================
# export_csv
# ========================================================================

class TestExportCsv:
    """Tests for export_csv (SAS %export_csv → %export_dlm csv)."""

    def test_basic_csv_export(self, sample_data, output_dir):
        """Write CSV with header — verify round-trip."""
        path = export_csv(sample_data, output_dir, dataset_name="class")
        assert os.path.exists(path)
        assert path.endswith(".csv")
        # Round-trip: read back and compare
        df_back = pd.read_csv(path)
        pd.testing.assert_frame_equal(df_back, sample_data)

    def test_csv_no_header(self, sample_data, output_dir):
        """SAS HEADER=N — CSV without header row."""
        path = export_csv(
            sample_data, output_dir,
            header=False, dataset_name="noheader",
        )
        # First line should be data, not column names
        with open(path) as f:
            first_line = f.readline().strip()
        assert first_line.startswith("Alice")

    def test_csv_replace_false(self, sample_data, output_dir):
        """Refuse to overwrite when replace=False (SAS default)."""
        export_csv(sample_data, output_dir, dataset_name="test")
        with pytest.raises(FileExistsError):
            export_csv(sample_data, output_dir, dataset_name="test")

    def test_csv_replace_true(self, sample_data, output_dir):
        """Overwrite when replace=True."""
        export_csv(sample_data, output_dir, dataset_name="test")
        # Should succeed with replace=True
        path = export_csv(
            sample_data, output_dir,
            replace=True, dataset_name="test",
        )
        assert os.path.exists(path)

    def test_csv_explicit_filepath(self, sample_data, output_dir):
        """Explicit file path (not just directory)."""
        filepath = os.path.join(output_dir, "explicit.csv")
        path = export_csv(sample_data, filepath)
        assert path.endswith("explicit.csv")

    def test_csv_with_where_filtered_data(self, sample_data, output_dir):
        """Export pre-filtered data (SAS data set options)."""
        filtered = sample_data[sample_data["Age"] > 12]
        path = export_csv(filtered, output_dir, dataset_name="filtered")
        df_back = pd.read_csv(path)
        assert len(df_back) == 2


# ========================================================================
# export_xlsx
# ========================================================================

class TestExportXlsx:
    """Tests for export_xlsx (SAS %export_xlsx → %export_dbms xlsx)."""

    def test_basic_xlsx_export(self, sample_data, output_dir):
        """Write XLSX — verify round-trip."""
        path = export_xlsx(sample_data, output_dir, dataset_name="class")
        assert os.path.exists(path)
        assert path.endswith(".xlsx")
        df_back = pd.read_excel(path)
        pd.testing.assert_frame_equal(df_back, sample_data)

    def test_xlsx_replace_false(self, sample_data, output_dir):
        """Refuse to overwrite without replace=True."""
        export_xlsx(sample_data, output_dir, dataset_name="test")
        with pytest.raises(FileExistsError):
            export_xlsx(sample_data, output_dir, dataset_name="test")

    def test_xlsx_replace_true(self, sample_data, output_dir):
        """Overwrite when replace=True."""
        export_xlsx(sample_data, output_dir, dataset_name="test")
        path = export_xlsx(
            sample_data, output_dir,
            replace=True, dataset_name="test",
        )
        assert os.path.exists(path)


# ========================================================================
# export_dbms  (general-purpose PROC EXPORT wrapper)
# ========================================================================

class TestExportDbms:
    """Tests for export_dbms (SAS %export_dbms → PROC EXPORT)."""

    def test_default_xlsx(self, sample_data, output_dir):
        """Default DBMS is XLSX."""
        path = export_dbms(sample_data, output_dir, dataset_name="default")
        assert path.endswith(".xlsx")

    def test_csv_via_dbms(self, sample_data, output_dir):
        """DBMS=CSV produces a .csv file."""
        path = export_dbms(
            sample_data, output_dir,
            dbms="CSV", dataset_name="csvtest",
        )
        assert path.endswith(".csv")
        df_back = pd.read_csv(path)
        pd.testing.assert_frame_equal(df_back, sample_data)

    def test_invalid_dbms(self, sample_data, output_dir):
        """Unsupported DBMS raises ValueError."""
        with pytest.raises(ValueError, match="Unsupported DBMS"):
            export_dbms(sample_data, output_dir, dbms="PARQUET")

    def test_label_mode(self, sample_data, output_dir):
        """LABEL=Y uses column labels from attrs as header."""
        df = sample_data.copy()
        df.attrs["labels"] = {
            "Name": "Student Name",
            "Age": "Age In Years",
            "Height": "Height (ft)",
            "Weight": "Weight (lbs)",
        }
        path = export_dbms(
            df, output_dir,
            dbms="CSV", label=True, dataset_name="labeled",
        )
        df_back = pd.read_csv(path)
        assert "Student Name" in df_back.columns
        assert "Age In Years" in df_back.columns

    def test_explicit_filepath(self, sample_data, output_dir):
        """Explicit file path with extension."""
        filepath = os.path.join(output_dir, "myfile.xlsx")
        path = export_dbms(sample_data, filepath, replace=True)
        assert os.path.basename(path) == "myfile.xlsx"

    def test_bak_file_cleanup(self, sample_data, output_dir):
        """Macro deletes .bak files — verify we do the same."""
        filepath = os.path.join(output_dir, "test.xlsx")
        export_dbms(sample_data, filepath)
        # Simulate .bak file that PROC EXPORT creates
        bak_path = filepath + ".bak"
        with open(bak_path, "w") as f:
            f.write("backup")
        # Re-export with replace should clean up .bak
        export_dbms(sample_data, filepath, replace=True)
        assert not os.path.exists(bak_path)
