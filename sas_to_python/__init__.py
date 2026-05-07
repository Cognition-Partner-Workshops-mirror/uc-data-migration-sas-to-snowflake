"""
SAS-to-Python Macro Translations
=================================
Python/pandas equivalents of SAS data transformation macros from
the ts-sas-legacy-codebase/Macro/ library.

Each function preserves the same logical interface:
  input dataset (DataFrame), parameters, output dataset (DataFrame).
"""

from sas_to_python.transpose import transpose
from sas_to_python.subset_data import subset_data
from sas_to_python.compare import compare
from sas_to_python.dedup_string import dedup_string
from sas_to_python.dedup_mstring import dedup_mstring
from sas_to_python.export_csv import export_csv
from sas_to_python.export_xlsx import export_xlsx
from sas_to_python.export_dbms import export_dbms

__all__ = [
    "transpose",
    "subset_data",
    "compare",
    "dedup_string",
    "dedup_mstring",
    "export_csv",
    "export_xlsx",
    "export_dbms",
]
