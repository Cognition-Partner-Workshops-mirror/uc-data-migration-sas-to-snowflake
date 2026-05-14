"""
Tests for sas_transforms.export_dbms — Python equivalent of SAS %export_dbms macro.

Each test mirrors SAS export_dbms.sas behavior for multi-format export.
"""

import os
import pandas as pd
import pytest
from sas_transforms.export_dbms import export_dbms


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


class TestExportDbmsXlsx:
    """XLSX export (default DBMS type)."""

    def test_default_xlsx(self, sample_data, output_dir):
        """SAS: %export_dbms(data=class, path="C:\\Temp")
        Default export creates XLSX file.
        """
        result_path = export_dbms(
            data=sample_data,
            path=output_dir,
            dataset_name="class",
        )

        assert result_path.endswith("class.xlsx")
        assert os.path.exists(result_path)

    def test_explicit_xlsx(self, sample_data, output_dir):
        """SAS: %export_dbms(data=class, path="C:\\Temp", dbms=xlsx)"""
        filepath = os.path.join(output_dir, "explicit.xlsx")
        result_path = export_dbms(
            data=sample_data,
            path=filepath,
            dbms="xlsx",
        )

        loaded = pd.read_excel(result_path, engine="openpyxl")
        assert len(loaded) == 3


class TestExportDbmsStata:
    """STATA (.dta) export."""

    def test_stata_export(self, sample_data, output_dir):
        """SAS: %export_dbms(data=class, path="C:\\Temp", dbms=stata, replace=Y)"""
        result_path = export_dbms(
            data=sample_data,
            path=output_dir,
            dataset_name="class",
            dbms="stata",
        )

        assert result_path.endswith("class.dta")
        assert os.path.exists(result_path)


class TestExportDbmsReplace:
    """REPLACE option across different formats."""

    def test_replace_xlsx(self, sample_data, output_dir):
        """SAS: %export_dbms(..., replace=Y)"""
        filepath = os.path.join(output_dir, "file.xlsx")
        # Create first
        export_dbms(data=sample_data, path=filepath)
        # Replace
        result_path = export_dbms(data=sample_data, path=filepath, replace=True)
        assert os.path.exists(result_path)


class TestExportDbmsLabel:
    """LABEL option for column renaming."""

    def test_label_xlsx(self, sample_data, output_dir):
        """SAS: %export_dbms(data=shoes, path="C:\\Temp", replace=Y, label=Y)
        Use column labels as header row.
        """
        labels = {"Name": "Student Name", "Age": "Age In Years"}
        filepath = os.path.join(output_dir, "labeled.xlsx")

        export_dbms(
            data=sample_data,
            path=filepath,
            label=True,
            labels=labels,
        )

        loaded = pd.read_excel(filepath, engine="openpyxl")
        assert "Student Name" in loaded.columns


class TestExportDbmsErrors:
    """Error handling."""

    def test_invalid_dbms(self, sample_data, output_dir):
        """SAS: invalid DBMS type → error."""
        with pytest.raises(ValueError, match="Unsupported DBMS"):
            export_dbms(data=sample_data, path=output_dir, dbms="invalid")

    def test_no_replace_error(self, sample_data, output_dir):
        """SAS: file exists, REPLACE=N → error."""
        filepath = os.path.join(output_dir, "exists.xlsx")
        export_dbms(data=sample_data, path=filepath)

        with pytest.raises(FileExistsError):
            export_dbms(data=sample_data, path=filepath, replace=False)

    def test_nonexistent_directory(self, sample_data):
        """SAS: output directory does not exist → error."""
        with pytest.raises(FileNotFoundError):
            export_dbms(data=sample_data, path="/nonexistent/dir/file.xlsx")

    def test_where_clause_on_export(self, sample_data, output_dir):
        """SAS: data=cars(where=(make=:'Mercedes'))
        WHERE clause applied before export via DataFrame filtering.
        """
        filtered = sample_data.query('Age == 13')
        filepath = os.path.join(output_dir, "filtered.xlsx")

        export_dbms(data=filtered, path=filepath)

        loaded = pd.read_excel(filepath, engine="openpyxl")
        assert len(loaded) == 2
        assert all(loaded["Age"] == 13)
