"""
Tests for sas_transforms.export_csv — Python equivalent of SAS %export_csv macro.

Each test mirrors SAS export_csv.sas / export_dlm.sas behavior.
"""

import os
import pandas as pd
import pytest
from sas_transforms.export_csv import export_csv


@pytest.fixture
def sample_data():
    """Sample dataset for export tests."""
    return pd.DataFrame({
        "Name": ["Alfred", "Alice", "Barbara"],
        "Age": [14, 13, 13],
        "Height": [69.0, 56.5, 65.3],
    })


@pytest.fixture
def output_dir(tmp_path):
    """Temporary output directory for file export tests."""
    return str(tmp_path)


class TestExportCsvBasic:
    """Basic CSV export functionality."""

    def test_export_to_directory(self, sample_data, output_dir):
        """SAS: %export_csv(data=class, path="C:\\Temp")
        Export to a directory; filename derived from dataset_name.
        """
        result_path = export_csv(
            data=sample_data,
            path=output_dir,
            dataset_name="class",
        )

        assert os.path.exists(result_path)
        assert result_path.endswith("class.csv")

        # Verify content
        loaded = pd.read_csv(result_path)
        assert len(loaded) == 3
        assert list(loaded.columns) == ["Name", "Age", "Height"]

    def test_export_to_filepath(self, sample_data, output_dir):
        """SAS: %export_csv(data=class, path="C:\\Temp\\myfile.csv")
        Export to an explicit file path.
        """
        filepath = os.path.join(output_dir, "myfile.csv")
        result_path = export_csv(data=sample_data, path=filepath)

        assert os.path.exists(filepath)
        loaded = pd.read_csv(filepath)
        assert len(loaded) == 3


class TestExportCsvReplace:
    """REPLACE option — overwrite protection."""

    def test_no_replace_raises_error(self, sample_data, output_dir):
        """SAS: File exists and REPLACE=N → error, no output created."""
        filepath = os.path.join(output_dir, "existing.csv")
        # Create file first
        sample_data.to_csv(filepath, index=False)

        with pytest.raises(FileExistsError, match="already exists"):
            export_csv(data=sample_data, path=filepath, replace=False)

    def test_replace_overwrites(self, sample_data, output_dir):
        """SAS: File exists and REPLACE=Y → overwrite."""
        filepath = os.path.join(output_dir, "existing.csv")
        sample_data.to_csv(filepath, index=False)

        # Should succeed with replace=True
        result_path = export_csv(data=sample_data, path=filepath, replace=True)
        assert os.path.exists(result_path)


class TestExportCsvLabel:
    """LABEL option — use column labels for header."""

    def test_label_header(self, sample_data, output_dir):
        """SAS: %export_csv(..., label=Y)
        Column labels used as header row instead of variable names.
        """
        labels = {"Name": "Student Name", "Age": "Age in Years", "Height": "Height (in)"}
        filepath = os.path.join(output_dir, "labeled.csv")

        export_csv(
            data=sample_data,
            path=filepath,
            label=True,
            labels=labels,
        )

        loaded = pd.read_csv(filepath)
        assert "Student Name" in loaded.columns
        assert "Age in Years" in loaded.columns


class TestExportCsvHeader:
    """HEADER option — suppress header row."""

    def test_no_header(self, sample_data, output_dir):
        """SAS: %export_csv(..., header=N)
        Output file has no header row.
        """
        filepath = os.path.join(output_dir, "noheader.csv")
        export_csv(data=sample_data, path=filepath, header=False)

        # Read without header — first row should be data, not column names
        with open(filepath) as f:
            first_line = f.readline().strip()
        assert first_line.startswith("Alfred")


class TestExportCsvErrors:
    """Error handling — invalid directory, etc."""

    def test_nonexistent_directory(self, sample_data):
        """SAS: path directory does not exist → error."""
        with pytest.raises(FileNotFoundError, match="does not exist"):
            export_csv(
                data=sample_data,
                path="/nonexistent/dir/file.csv",
            )
