# SAS-to-Python/Snowflake Migration Notes

This document records all translation decisions made during the migration of SAS macros from `ts-sas-legacy-codebase/Macro/` to Python (pandas) and the migration of sample SAS datasets to Snowflake DDL.

---

## Table of Contents

1. [Macro Translation Summary](#macro-translation-summary)
2. [SAS-to-Python Construct Mapping](#sas-to-python-construct-mapping)
3. [Individual Macro Decisions](#individual-macro-decisions)
4. [Snowflake DDL Decisions](#snowflake-ddl-decisions)
5. [Data Type Mapping](#data-type-mapping)
6. [Missing Value Handling](#missing-value-handling)
7. [Known Limitations](#known-limitations)

---

## Macro Translation Summary

| SAS Macro | Python Module | Core Approach |
|---|---|---|
| `transpose.sas` | `sas_transforms/transpose.py` | `DataFrame.melt()` / `DataFrame.pivot_table()` |
| `subset_data.sas` | `sas_transforms/subset_data.py` | `DataFrame.query()` + index slicing |
| `compare.sas` | `sas_transforms/compare.py` | `DataFrame.merge()` + cell-by-cell comparison |
| `dedup_string.sas` | `sas_transforms/dedup_string.py` | `str.split()` + `set()` tracking |
| `dedup_mstring.sas` | `sas_transforms/dedup_mstring.py` | `str.split()` / `re.split()` + `set()` tracking |
| `export_csv.sas` | `sas_transforms/export_csv.py` | `DataFrame.to_csv()` |
| `export_xlsx.sas` | `sas_transforms/export_xlsx.py` | `DataFrame.to_excel(engine='openpyxl')` |
| `export_dbms.sas` | `sas_transforms/export_dbms.py` | `DataFrame.to_excel()` / `.to_stata()` / `pyreadstat` |

---

## SAS-to-Python Construct Mapping

### Macro Variables (`%let`, `&variable`)

SAS macro variables are compile-time string substitutions. In Python, these map to:
- **Function parameters** for macro arguments (e.g., `DATA=`, `OUT=`, `BY=`)
- **Python variables** for intermediate values (e.g., `%let obs = ...` → `obs_str = ...`)
- **No equivalent needed** for system macro variables like `&syslast` (Python tracks state explicitly)

### SAS Formats and Informats

SAS formats control how values are displayed; informats control how raw data is read:
- **Display formats** (e.g., `COMMA21.`, `E8601DA.`) → Not directly applicable in Python; pandas uses `strftime()` for date formatting and Python string formatting for numbers
- **Informats** (e.g., `MMDDYY10.`) → Handled by `pd.to_datetime()` with explicit format strings
- **Custom formats** (e.g., `$MYCHRFMT.`) → Python dicts or `Series.map()` for value mappings

### DATA Step Processing

SAS DATA steps process one observation at a time with an implicit loop:
- **`_N_`** (observation counter) → `DataFrame.index + 1` (1-based to match SAS)
- **`SET` statement** → `data = pd.read_*()` or function parameter
- **Subsetting `IF`** → `DataFrame.query()` or boolean indexing
- **`WHERE` statement** → `DataFrame.query()`
- **`KEEP`/`DROP`** → Column selection via `df[cols]` / `df.drop(columns=cols)`
- **`RENAME`** → `DataFrame.rename(columns={...})`
- **`OUTPUT`** → Implicit in pandas (all rows in DataFrame are "output")
- **`RETAIN`** → Not needed; pandas preserves all column values across rows

### PROC Operations

| SAS PROC | Python Equivalent | Notes |
|---|---|---|
| `PROC SORT` | `DataFrame.sort_values()` | SAS sorts in-place; pandas returns new DataFrame |
| `PROC TRANSPOSE` | `DataFrame.melt()` / `.pivot_table()` | Melt for wide→long; pivot for long→wide |
| `PROC COMPARE` | Custom merge + comparison | No single pandas equivalent |
| `PROC EXPORT` | `DataFrame.to_csv()` / `.to_excel()` | Direct equivalents |
| `PROC SQL` | `DataFrame.merge()` / `.query()` | pandas operations or SQLAlchemy |
| `PROC FREQ` | `DataFrame.value_counts()` | Frequency tables |
| `PROC MEANS` | `DataFrame.describe()` / `.agg()` | Summary statistics |
| `PROC PRINT` | `DataFrame.to_string()` / display | Console output |
| `PROC REPORT` | No direct equivalent | Custom formatting needed |
| `PROC CONTENTS` | `DataFrame.dtypes` / `.info()` | Metadata inspection |

### BY-Group Processing

SAS BY-group processing (in DATA steps and PROCs) applies operations within groups defined by one or more variables:
- **PROC TRANSPOSE BY** → `DataFrame.melt()` with `id_vars` (preserves group keys)
- **PROC COMPARE BY** → `DataFrame.merge(on=by_vars)` to align rows
- **DATA step BY with FIRST./LAST.** → `DataFrame.groupby().transform()` or `.shift()`
- **NOTSORTED option** → Skip `sort_values()` call; process groups in encounter order
- The SAS requirement to sort before BY processing has no equivalent in pandas (groupby handles unsorted data)

### Macro Utility Functions

The SAS codebase relies on utility macros not translated here:
- **`%parmv`** — Parameter validation (required/optional, valid values, case conversion). In Python, this is handled by type hints, default values, and explicit `ValueError` raises.
- **`%loop`** — Iterates over a space-delimited list calling a sub-macro. In Python, this is a simple `for` loop.
- **`%seplist`** — Creates a separated list from space-delimited tokens. In Python: `", ".join(items)`.
- **`%kill`** — Deletes a SAS dataset. No equivalent needed (Python garbage collects DataFrames).

---

## Individual Macro Decisions

### transpose.sas → transpose.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| `PROC TRANSPOSE` without `ID` | `DataFrame.melt()` | Standard wide-to-long operation |
| `PROC TRANSPOSE` with `ID` | `DataFrame.pivot_table()` | `pivot_table` handles duplicate IDs with aggregation |
| `SORT=Y` (default sort before transpose) | `DataFrame.sort_values()` on BY vars | Matches SAS behavior of sorting before PROC TRANSPOSE |
| `NOTSORTED=Y` | Skip `sort_values()` | Preserves input order per SAS notsorted option |
| `LET` option (keep last duplicate ID) | `drop_duplicates(keep='last')` before pivot | SAS LET keeps last occurrence within BY group |
| `_NAME_` column | Created by `melt(var_name='_NAME_')` | Standard PROC TRANSPOSE output column |
| `_LABEL_` column | Not created by default | pandas DataFrames lack column labels; only added if explicitly needed |
| `COL1..COLn` rename | Sequential rename via `rename(columns={...})` | Matches SAS COL= parameter behavior |
| `PREFIX=` option | Applied to `melt(value_name=prefix+'1')` | Sets prefix for auto-generated value columns |
| `COPY=` variables | Included in `id_vars` during melt | Copied through without transposing |
| `WHERE=` dataset option | `DataFrame.query()` before transpose | Applied on input data before transposition |
| `FORMAT=` / `LBL=` | Not implemented | Temporary format/label application; no pandas equivalent for PROC TRANSPOSE context |

### subset_data.sas → subset_data.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| `OBS=` range string | Custom parser → boolean mask | Parses "1-5 or 11-15" into index ranges; 1-based to match SAS `_N_` |
| `FIRSTOBS=` / `LASTOBS=` | `DataFrame.iloc[start:end]` | 1-based inclusive boundaries converted to 0-based slice |
| `WHERE=` clause | `DataFrame.query()` | Direct mapping; SAS WHERE → pandas query string |
| `IF=` subsetting | `DataFrame.query()` | SAS subsetting IF operates row-by-row; pandas query is equivalent |
| `KEEP=` / `DROP=` | Column selection / `.drop()` | Direct mapping |
| `RENAME=` | `DataFrame.rename(columns={...})` | Applied before WHERE/IF (SAS applies rename at input dataset option) |
| PRX regex in OBS parser | Python `re` module | SAS `prxparse`/`prxchange` → Python `re.sub`/`re.split` |
| Order of operations | RENAME → FIRSTOBS/LASTOBS → OBS → WHERE → IF → KEEP/DROP | Matches SAS DATA step processing order |

### compare.sas → compare.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| Dataset comparison | `DataFrame.merge()` + cell comparison | No single pandas equivalent to PROC COMPARE |
| Library comparison | `dict` of DataFrames with per-dataset comparison | SAS libraries → Python dicts |
| `BY=` variables | `merge(on=by, how='outer', indicator=True)` | Identifies matched/unmatched rows |
| `CRITERION=` / `METHOD=` | Custom `_values_differ()` with tolerance | EXACT, ABSOLUTE, RELATIVE, PERCENT methods implemented |
| `MAXPRINT=` | Limit on collected differences | Prevents memory issues with large diff sets |
| Both-missing = equal | `both_missing = a.isna() & b.isna()` → not a diff | Matches SAS convention |
| SPDE work library | Not needed | SAS uses SPDE for performance; pandas operates in-memory |
| Keys dataset | Not implemented | Complex SAS feature for library-level BY keys; users pass BY list directly |
| `FILTER=` regex | Not implemented for library comparison | Users can filter dict keys in Python |
| Return type | `CompareResult` dataclass | Structured result vs. SAS printed output |

### dedup_string.sas → dedup_string.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| `scan()` + `indexw()` loop | `str.split()` + `set()` | SAS scans token-by-token; Python split is equivalent |
| `UPCASE()` comparison | `.upper()` on each token | Case-insensitive dedup |
| `catx(' ',...)` output join | `' '.join(result)` | Output always space-delimited |
| Hash object approach | Python `set()` | O(1) lookup; functionally equivalent |
| DATA step variable context | `pd.Series.apply()` for column operations | Element-wise application |
| SAS missing → NaN passthrough | `pd.notna()` check before processing | Preserves missing values |

### dedup_mstring.sas → dedup_mstring.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| `%scan()` loop | `str.split()` / `re.split()` | Python string splitting |
| Multi-char `INDLM` | `re.split('[' + re.escape(indlm) + ']', ...)` | Each char is a separate delimiter (SAS behavior) |
| Output `DLM` default logic | `indlm if len==1 else ' '` | Matches SAS: single-char indlm → same for output; multi-char → space |
| `%superq`/`%quote` macro quoting | Not needed | Python doesn't need macro quoting |
| R-value return | Function return value | SAS macro r-value → Python return |

### export_csv.sas → export_csv.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| `%export_dlm` wrapper | `DataFrame.to_csv()` | Direct pandas equivalent |
| `REPLACE=` option | `os.path.exists()` check | Raises `FileExistsError` if file exists and replace=False |
| `LABEL=` option | `labels` dict → header rename | pandas lacks built-in column labels; uses dict mapping |
| `HEADER=` option | `header=False` in `to_csv()` | Suppresses header row |
| `LRECL=` option | Not enforced | No fixed record length in Python; documented but not implemented |
| Path resolution (dir vs file) | `os.path.isdir()` check | Auto-generates filename if path is a directory |

### export_xlsx.sas → export_xlsx.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| `%export_dbms` wrapper (dbms=xlsx) | `DataFrame.to_excel(engine='openpyxl')` | openpyxl is the standard .xlsx engine |
| `REPLACE=` / `LABEL=` | Same as export_csv | Consistent behavior across export functions |
| `.bak` file cleanup | Not needed | pandas doesn't create backup files |

### export_dbms.sas → export_dbms.py

| SAS Feature | Python Implementation | Decision Rationale |
|---|---|---|
| `DBMS=XLSX\|XLS\|SPSS\|STATA` | Dispatched to appropriate pandas writer | `to_excel()`, `to_stata()`, `pyreadstat.write_sav()` |
| Fileref support | Not implemented | SAS filerefs don't exist in Python; all paths are filesystem paths |
| `%sysfunc(exist(...))` dataset check | `os.path.exists()` for files | SAS dataset existence → file existence |
| `.bak` file cleanup | Not needed | pandas doesn't create backup files |
| `fmtlib=work.formats` | Not implemented | SAS format catalogs have no pandas equivalent |
| Backslash path handling | `os.path.join()` | Platform-independent path construction |

---

## Snowflake DDL Decisions

### Table: CUST_ACCOUNTS

| Column | SAS Type | Snowflake Type | Decision |
|---|---|---|---|
| `CUSTOMER_ID` | Numeric | `INTEGER NOT NULL` | Whole numbers; no decimals needed |
| `ACCOUNT_ID` | Character | `VARCHAR(36) NOT NULL` | Hex string (8 chars), sized for UUID compatibility |
| `ACCOUNT_TYPE` | Character | `VARCHAR(20) NOT NULL` | Enum-like values: CHECKING, SAVINGS, CREDIT |
| `IS_ACTIVE` | Character | `VARCHAR(10) NOT NULL` | Kept as string (ACTIVE/INACTIVE) to preserve SAS source fidelity; could be BOOLEAN if business rules allow |
| `START_DATE` | SAS Date | `DATE NOT NULL` | SAS date numeric → standard ISO date |
| `END_DATE` | SAS Date | `DATE NULL` | Nullable for active accounts (SAS missing → NULL) |

**Clustering Key:** `(CUSTOMER_ID, ACCOUNT_TYPE)` — optimizes customer lookups with optional account type filtering.

### Table: DAILY_BALANCE

| Column | SAS Type | Snowflake Type | Decision |
|---|---|---|---|
| `CUSTOMER_ID` | Numeric | `INTEGER NOT NULL` | Foreign key to CUST_ACCOUNTS |
| `ACCOUNT_ID` | Character | `VARCHAR(36) NOT NULL` | Foreign key to CUST_ACCOUNTS |
| `DATE` | SAS Date | `DATE NOT NULL` | Daily balance date |
| `END_OF_DAY_BALANCE` | Numeric | `NUMBER(18,2) NOT NULL` | Currency precision; 2 decimal places |
| `MONTH` | Character | `VARCHAR(7) NOT NULL` | YYYY-MM format for partition-like filtering |

**Clustering Key:** `(DATE, CUSTOMER_ID)` — optimizes time-range queries (most common pattern for balance history).

### Table: MONTHLY_AMB

| Column | SAS Type | Snowflake Type | Decision |
|---|---|---|---|
| `CUSTOMER_ID` | Numeric | `INTEGER NOT NULL` | Foreign key to CUST_ACCOUNTS |
| `ACCOUNT_ID` | Character | `VARCHAR(36) NOT NULL` | Foreign key to CUST_ACCOUNTS |
| `REPORTING_MONTH_YYYYMM` | Numeric | `INTEGER NOT NULL` | Kept as integer (202507) to match SAS numeric format; alternative: VARCHAR(6) |
| `AVERAGE_MONTHLY_BALANCE` | Numeric | `NUMBER(18,2) NOT NULL` | Currency precision matching DAILY_BALANCE |
| `DATE_COMPUTED` | SAS Date | `DATE NOT NULL` | Computation timestamp |

**Clustering Key:** `(REPORTING_MONTH_YYYYMM, CUSTOMER_ID)` — optimizes period-based reporting queries.

---

## Data Type Mapping

### SAS → Python (pandas)

| SAS Type | Python/pandas Type | Notes |
|---|---|---|
| Numeric (integer) | `int64` | Via `pd.to_numeric()` or CSV reader inference |
| Numeric (float) | `float64` | Default for decimal values |
| Numeric (currency) | `float64` | Consider `Decimal` for exact precision |
| Character | `object` (str) | pandas default for string data |
| Date (SAS numeric) | `datetime64[ns]` | SAS dates are days since 1960-01-01; convert via `pd.to_datetime()` |
| Datetime | `datetime64[ns]` | SAS datetimes are seconds since 1960-01-01 |
| Missing numeric (`.`) | `NaN` (`float('nan')`) | Standard pandas missing indicator |
| Missing character (`' '`) | `NaN` or `None` | pandas uses NaN/None for missing strings |

### SAS → Snowflake

| SAS Type | Snowflake Type | Notes |
|---|---|---|
| Numeric (integer) | `INTEGER` / `NUMBER(p,0)` | Use INTEGER for simple whole numbers |
| Numeric (float) | `FLOAT` / `NUMBER(p,s)` | NUMBER for fixed precision (currency) |
| Numeric (currency) | `NUMBER(18,2)` | 2 decimal places for dollars/cents |
| Character | `VARCHAR(n)` | Size based on SAS $LENGTH informat |
| Date | `DATE` | ISO 8601 format |
| Datetime | `TIMESTAMP_NTZ` | No timezone (matches SAS datetime) |
| Missing (`.`) | `NULL` | Snowflake native NULL |
| Missing character | `NULL` | `EMPTY_FIELD_AS_NULL = TRUE` in file format |

---

## Missing Value Handling

### SAS Missing Values

SAS has specific missing value semantics:
- **Numeric missing** (`.`) sorts before all non-missing values
- **Special missing** (`.A` through `.Z`, `._`) provide categorized missingness
- **Character missing** (`' '`) is a blank string
- **PROC COMPARE** treats both-missing as equal (not a difference)
- **Functions** like `SUM()` ignore missing values; `MEAN()` excludes them from count

### Python/pandas Equivalents

- `NaN` (`float('nan')`) is the standard missing indicator
- `None` is used for object-type columns
- `pd.isna()` / `pd.notna()` for missing value detection
- `sum()` and `mean()` skip NaN by default (`skipna=True`)
- Sorting: NaN sorts to the end by default (opposite of SAS); use `na_position='first'` to match SAS behavior

### Snowflake Equivalents

- `NULL` is the only missing value type
- `IS NULL` / `IS NOT NULL` for testing
- `COALESCE()` for default values
- `NULL_IF('', ...)` in file format for CSV import
- Aggregate functions (`SUM`, `AVG`) automatically exclude NULLs

### COPY INTO NULL Handling

The `sas_csv_format` file format handles SAS missing values:
```sql
NULL_IF = ('', 'NA', '.')  -- Maps empty string, NA, and SAS missing (.) to NULL
EMPTY_FIELD_AS_NULL = TRUE -- Blank fields become NULL
```

---

## Known Limitations

1. **No SAS runtime validation**: Python functions are tested against expected behavior documented in SAS macro headers, not against actual SAS output (no SAS license available on this VM).

2. **PROC TRANSPOSE ID handling**: The `pivot_table()` approach may differ from SAS PROC TRANSPOSE when there are multiple VAR variables with the same ID values (SAS creates COL1..COLn columns in a specific order).

3. **Format application**: SAS `FORMAT=` and `LABEL=` parameters in the transpose macro apply temporary formats/labels during PROC TRANSPOSE execution. pandas has no equivalent concept; format application would need to be done via `Series.map()` before or after transposition.

4. **Library comparison**: The `compare()` function accepts dicts of DataFrames but does not implement the full SAS library comparison report (PROC REPORT output). The Python version returns structured data instead.

5. **SPSS export**: Requires `pyreadstat` package which may not be available in all environments. Falls back to ImportError with installation instructions.

6. **SAS macro quoting**: SAS macro quoting functions (`%str`, `%quote`, `%superq`, `%nrbquote`) have no Python equivalent and are not needed. The Python functions accept plain strings.

7. **SAS observation range**: The OBS= parser handles "N-M or N-M" syntax but does not support SAS-style variable lists (e.g., `_numeric_`, `var1-var10`).

8. **Snowflake constraints**: Primary key and foreign key constraints in Snowflake are informational (not enforced). Referential integrity must be validated via queries.

9. **Currency precision**: SAS stores all numerics as 8-byte floats; Snowflake `NUMBER(18,2)` provides exact decimal arithmetic. Small rounding differences may occur during migration.

10. **Date epoch difference**: SAS dates are days since 1960-01-01; Python dates use the Gregorian calendar. CSV exports normalize to ISO format (YYYY-MM-DD), avoiding epoch conversion issues.
