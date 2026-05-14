"""
Tests for sas_transforms.export_xlsx — Python equivalent of SAS %export_xlsx macro.

Each test mirrors SAS export_xlsx.sas / export_dbms.sas behavior for XLSX output.
"""

import os
import pandas as pd
import pytest
from sas_transforms.export_xlsx import export_xlsx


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


class TestExportXlsxBasic:
    """Basic XLSX export functionality."""

    def test_export_to_directory(self, sample_data, output_dir):
        """SAS: %export_xlsx(data=class, path="C:\\Temp")
        Export to a directory; filename derived from dataset_name.
        """
        result_path = export_xlsx(
            data=sample_data,
            path=output_dir,
            dataset_name="class",
        )

        assert os.path.exists(result_path)
        assert result_path.endswith("class.xlsx")

        loaded = pd.read_excel(result_path, engine="openpyxl")
        assert len(loaded) == 3

    def test_export_to_filepath(self, sample_data, output_dir):
        """SAS: %export_xlsx(data=class, path="C:\\Temp\\file.xlsx")
        Export to an explicit file path.
        """
        filepath = os.path.join(output_dir, "file.xlsx")
        export_xlsx(data=sample_data, path=filepath)

        loaded = pd.read_excel(filepath, engine="openpyxl")
        assert list(loaded.columns) == ["Name", "Age", "Height"]


class TestExportXlsxReplace:
    """REPLACE option — overwrite protection."""

    def test_no_replace_raises_error(self, sample_data, output_dir):
        """SAS: File exists and REPLACE=N → error."""
        filepath = os.path.join(output_dir, "existing.xlsx")
        sample_data.to_excel(filepath, index=False)

        with pytest.raises(FileExistsError):
            export_xlsx(data=sample_data, path=filepath, replace=False)

    def test_replace_overwrites(self, sample_data, output_dir):
        """SAS: File exists and REPLACE=Y → overwrite."""
        filepath = os.path.join(output_dir, "existing.xlsx")
        sample_data.to_excel(filepath, index=False)

        result_path = export_xlsx(data=sample_data, path=filepath, replace=True)
        assert os.path.exists(result_path)


class TestExportXlsxLabel:
    """LABEL option — column labels as header."""

    def test_label_header(self, sample_data, output_dir):
        """SAS: %export_xlsx(..., label=Y)
        Column labels used as header row.
        """
        labels = {"Name": "Student Name", "Age": "Age in Years", "Height": "Height (in)"}
        filepath = os.path.join(output_dir, "labeled.xlsx")

        export_xlsx(
            data=sample_data,
            path=filepath,
            label=True,
            labels=labels,
        )

        loaded = pd.read_excel(filepath, engine="openpyxl")
        assert "Student Name" in loaded.columns
        assert "Age in Years" in loaded.columns


class TestExportXlsxErrors:
    """Error handling."""

    def test_nonexistent_directory(self, sample_data):
        """SAS: output directory does not exist → error."""
        with pytest.raises(FileNotFoundError):
            export_xlsx(data=sample_data, path="/nonexistent/dir/file.xlsx")
