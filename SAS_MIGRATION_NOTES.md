# SAS → Python / Snowflake Migration Notes

This document records all translation decisions made when converting SAS macros
from `ts-sas-legacy-codebase/Macro/` to Python/pandas, and when designing
Snowflake DDL for the sample datasets.

---

## 1. Macro-by-Macro Translation Decisions

### 1.1 `transpose.sas` → `transpose()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| `PROC TRANSPOSE` | `DataFrame.melt()` + groupby rebuild | pandas has no single "transpose" that matches SAS semantics exactly. We melt VAR columns into long format then reconstruct the wide output per BY group. |
| `PROC SORT` before transpose | `DataFrame.sort_values()` | SAS sorts the input by BY variables unless NOTSORTED is specified. Python mirrors this with `sort=True` (default). |
| `_NAME_` / `_LABEL_` automatic vars | Explicit `_NAME_` column in melt output | SAS automatically creates these. In Python we add `_NAME_` during melt; `_LABEL_` is not natively available (pandas lacks variable labels). |
| `COL1..COLn` renaming | Dict-based `DataFrame.rename()` | SAS uses positional naming; Python builds `{COL1: newname, ...}` from the `col` list. |
| `ID` variable | `pivot_table()` with ID column as columns | When SAS `ID=` is specified, formatted values of the ID variable name the output columns. Python uses `pivot_table`. |
| `LET` option (keep last dup) | `drop_duplicates(keep='last')` | SAS `LET` keeps the last occurrence of duplicate ID values. |
| `COPY` variables | Carried through `id_vars` in melt | SAS copies these variables directly without transposing. |
| Dataset options `WHERE=`, `FORMAT=` | `DataFrame.query()`, no direct format equivalent | SAS dataset WHERE= becomes a pandas query. FORMAT= has no direct equivalent; Python types handle display differently. |
| `%loop` / `%seplist` helper macros | Python loops / list comprehensions | These SAS utility macros for iterating over lists map naturally to Python iteration. |

### 1.2 `subset_data.sas` → `subset_data()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| Observation ranges (`OBS=1-5 or 11-15`) | Index slicing with regex parsing | SAS uses `prxparse` / `prxchange` to convert range strings to subsetting IF conditions. Python parses the same range syntax and uses positional indexing. |
| `FIRSTOBS=` / `LASTOBS=` dataset options | `DataFrame.iloc[start:end]` | SAS uses 1-based indexing; Python converts to 0-based. |
| Subsetting `IF` statement | `DataFrame.query()` | SAS IF evaluates per-row during DATA step processing; pandas `query()` provides equivalent filtering. |
| `WHERE` statement | `DataFrame.query()` | In SAS, WHERE is applied at read time (more efficient). In pandas both WHERE and IF become query expressions. |
| `RENAME=` dataset option | `DataFrame.rename(columns=...)` | SAS applies rename on the SET statement *before* other processing. Python does the same. |
| `KEEP=` / `DROP=` | Column selection / drop | Direct mapping to pandas column operations. |
| `call missing(of _all_)` | Not directly replicated | SAS `call missing` sets all variables to missing. For "delete blank rows" use case, Python can use `dropna(how='all')`. |

### 1.3 `compare.sas` → `compare()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| `PROC COMPARE` | Custom comparison logic | No single pandas function replicates PROC COMPARE. We build a structured report dict with column diffs, value diffs, and obs counts. |
| Library comparison (LIB mode) | Not implemented | SAS can compare entire libraries (collections of datasets). Python function only handles dataset-level comparison. Library comparison would require comparing multiple DataFrames. |
| `BY` variables for row alignment | `sort_values()` then positional comparison | SAS sorts both datasets by BY vars, then aligns rows. Python does the same. |
| `METHOD=EXACT` vs `ABSOLUTE` | Exact equality vs tolerance check | SAS EXACT compares bit-for-bit. ABSOLUTE uses `abs(base - comp) > criterion`. Python mirrors both. |
| `CRITERION=` (fuzz factor) | `criterion` parameter (default 1e-6) | Same numeric tolerance concept. |
| `MAXPRINT=` | Returns all diffs in DataFrame | SAS limits printed diffs. Python returns them all in the report for downstream processing. |
| `SPDE` work library | Not needed | SAS uses SPDE for performance on large datasets. pandas operates in-memory. |
| `%varexist` / `%kill` helper macros | Not needed | SAS utility macros for variable existence checks and dataset deletion have no pandas equivalent needed. |

### 1.4 `dedup_string.sas` → `dedup_string()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| `scan()` function | `str.split()` | SAS tokenises with `scan(string, i, dlm)`. Python splits once and iterates. |
| `indexw()` + `upcase()` for dup check | `set` with uppercased keys | SAS checks each token against the output string case-insensitively. Python uses a `set` for O(1) lookup. |
| Hash object (`declare hash`) | Python `set` | The SAS macro header mentions hash objects; the actual code uses `indexw`. Either way, Python `set` is the equivalent. |
| `catx(' ', outvar, word)` | `" ".join(result)` | SAS concatenates with a space separator. Python joins the result list. |
| In-place update (`outvar=invar`) | Function returns the result | SAS can modify the variable in place or create a new one. Python always returns a new string. |

### 1.5 `dedup_mstring.sas` → `dedup_mstring()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| `%scan()` macro function | `re.split()` | SAS `%scan` tokenises by delimiter. Python `re.split` handles multiple delimiter characters. |
| `%countc()` for token count | Implicit in `re.split()` output | SAS counts delimiter occurrences to determine loop bounds. Python splits and iterates the list. |
| `%indexw()` for dup detection | Python `set` | Same as dedup_string. |
| `%superq()` / `%unquote()` | Not needed | SAS macro quoting is a language-specific mechanism with no Python equivalent. |
| Multiple input delimiters (`indlm=^#\|*`) | `re.escape()` in character class | Each character in SAS `indlm` is an independent delimiter. Python builds `[\\^\\#\\|\\*]+` regex. |
| Default output delimiter logic | Replicated in Python | If `dlm` is None: when `len(indlm)==1`, use indlm; when `len(indlm)>1`, use space. |

### 1.6 `export_csv.sas` → `export_csv()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| `%export_dlm` macro call | `DataFrame.to_csv()` | SAS delegates to `%export_dlm` with `dbms=csv`. Python calls pandas directly. |
| `LRECL=32767` | Not needed | SAS file record length limit has no pandas equivalent. |
| `REPLACE=` option | `replace` parameter + `FileExistsError` | SAS issues a WARNING and skips; Python raises an exception. |
| `LABEL=` (use labels as headers) | `rename(columns=labels)` before write | SAS uses variable labels as column names in the output. Python renames columns using a provided labels dict. |
| `HEADER=` | `header` parameter in `to_csv()` | Direct mapping. |
| `%parmv` parameter validation | Python type hints + runtime checks | SAS uses the `%parmv` utility macro for validation. Python relies on type annotations and explicit checks. |

### 1.7 `export_xlsx.sas` → `export_xlsx()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| `%export_dbms` with `dbms=xlsx` | `DataFrame.to_excel(engine='openpyxl')` | SAS delegates to `%export_dbms`. Python calls pandas with openpyxl engine. |
| Same REPLACE/LABEL semantics as export_csv | Same Python implementation pattern | |

### 1.8 `export_dbms.sas` → `export_dbms()`

| SAS Construct | Python Equivalent | Notes |
|---|---|---|
| `PROC EXPORT` | pandas `to_excel` / `to_stata` / pyreadstat `write_sav` | SAS uses PROC EXPORT with DBMS= option. Python dispatches to the appropriate writer. |
| `DBMS=XLSX\|XLS\|SPSS\|STATA` | `_DBMS_MAP` dispatch dict | Maps format names to (extension, writer_method) tuples. |
| `.bak` file cleanup | `os.remove()` if `.bak` exists | SAS PROC EXPORT creates backup files; the macro deletes them. Python does the same. |
| Fileref vs physical path detection | Simplified to file paths only | SAS distinguishes between filerefs (logical names) and quoted physical paths. Python only uses file paths. |
| Directory auto-filename derivation | `os.path.join(path, f"output{ext}")` | SAS derives the filename from the dataset name. Python uses a default name when only a directory is provided. |
| `%sysfunc(exist())` dataset existence check | Not needed | SAS validates dataset existence before export. Python DataFrames are always in-memory. |

---

## 2. SAS-Specific Constructs — General Mapping

### 2.1 Macro Variables (`&var`, `%let`)
- **SAS**: Macro variables are text substitution at compile time.
- **Python**: Function parameters / local variables. No compile-time substitution needed.
- **Decision**: All macro parameters become Python function arguments with type hints.

### 2.2 Missing Values
- **SAS**: Numeric missing = `.` (sorts lowest). Character missing = `' '` (blank).
  Special missing values: `.A` through `.Z`, `._`.
- **Python/pandas**: `NaN` for numeric, `None` or `NaN` for object columns.
- **Snowflake**: `NULL`.
- **Decision**: SAS `.` in CSV files is handled via `NULL_IF = ('', 'NA', 'null', '.')`
  in the Snowflake file format. In Python, pandas `NaN` is the universal sentinel.

### 2.3 Formats and Informats
- **SAS**: Formats control display (`format date date9.`); informats control input parsing (`input x 8.2`).
- **Python**: No direct equivalent. Display formatting uses `strftime()`, `f-strings`, or pandas `style`. Parsing uses `pd.to_datetime()`, `pd.to_numeric()`.
- **Snowflake**: Column types enforce storage format. Display uses `TO_CHAR()`.
- **Decision**: Formats are not carried over. Python relies on native types; Snowflake uses `DATE`, `NUMBER(12,2)`, etc.

### 2.4 BY-Group Processing
- **SAS**: `BY var1 var2;` in DATA steps / PROCs triggers sorted group processing with `FIRST.var` / `LAST.var` flags.
- **Python**: `DataFrame.groupby()` provides equivalent semantics. `FIRST.var` / `LAST.var` map to `group.head(1)` / `group.tail(1)`.
- **Decision**: All BY-group logic uses pandas `groupby`.

### 2.5 DATA Step PDV (Program Data Vector)
- **SAS**: Variables are built row-by-row in the PDV with implicit retain/reset.
- **Python**: DataFrames are columnar. Row-by-row logic is expressed via vectorised operations or `apply()`.
- **Decision**: Avoid iterative row processing where possible; prefer vectorised pandas operations.

### 2.6 `%parmv` Parameter Validation
- **SAS**: Custom macro for required/optional parameter checking, case normalisation, and value validation.
- **Python**: Type hints, `Optional[]` annotations, and explicit `if` checks / `ValueError` raises.
- **Decision**: `%parmv` logic is replaced by Pythonic validation. Required parameters have no default; optional ones default to `None`.

### 2.7 PROC SQL → pandas
- **SAS**: `PROC SQL` for joins, aggregations, table creation.
- **Python**: `DataFrame.merge()`, `.groupby().agg()`, direct construction.
- **Decision**: SQL operations in the compare macro (library comparison) are replaced with pandas merge/join logic.

---

## 3. Snowflake DDL Design Decisions

### 3.1 Data Types

| CSV Column | SAS Storage | Snowflake Type | Rationale |
|---|---|---|---|
| `customer_id` | Numeric 8 | `INTEGER` | Whole numbers 1001–2000; no decimals. |
| `account_id` | Char 8 | `VARCHAR(8)` | Fixed-length hex strings. |
| `account_type` | Char 10 | `VARCHAR(10)` + CHECK | Bounded enum: CHECKING, SAVINGS, CREDIT. |
| `is_active` | Char 8 | `VARCHAR(8)` + CHECK | Bounded enum: ACTIVE, INACTIVE. |
| `start_date` / `end_date` | Char/Num | `DATE` | SAS often stores dates as numeric (days since 1960-01-01) or character. Snowflake uses native DATE. |
| `end_of_day_balance` | Numeric 8 | `NUMBER(12,2)` | Financial amounts with 2 decimal places. `NUMBER` avoids floating-point precision issues. |
| `reporting_month_yyyymm` | Numeric 8 | `INTEGER` | Stored as YYYYMM integer (e.g. 202507). |
| `average_monthly_balance` | Numeric 8 | `NUMBER(12,2)` | Same reasoning as daily balance. |
| `date_computed` | Char/Num | `DATE` | Date of computation. |
| `month` | Char 7 | `VARCHAR(7)` | YYYY-MM string for partitioning / display. |

### 3.2 Constraints

- **Primary Keys**: Chosen based on natural uniqueness in the data:
  - `CUST_ACCOUNTS`: `ACCOUNT_ID` (unique per row).
  - `DAILY_BALANCE`: `(ACCOUNT_ID, DATE)` composite key.
  - `MONTHLY_AMB`: `(ACCOUNT_ID, REPORTING_MONTH_YYYYMM)` composite key.
- **Foreign Keys**: `DAILY_BALANCE` and `MONTHLY_AMB` reference `CUST_ACCOUNTS(ACCOUNT_ID)`.
- **CHECK Constraints**: Enforce domain values for `ACCOUNT_TYPE` and `IS_ACTIVE`.

### 3.3 Clustering Keys

- `CUST_ACCOUNTS`: Clustered by `CUSTOMER_ID` — supports customer lookup patterns.
- `DAILY_BALANCE`: Clustered by `(DATE, ACCOUNT_ID)` — optimises time-range balance queries.
- `MONTHLY_AMB`: Clustered by `REPORTING_MONTH_YYYYMM` — supports period-based analytics.

### 3.4 COPY INTO Design

- A shared file format (`sas_csv_format`) ensures consistent parsing across all three loads.
- `NULL_IF` includes `'.'` to handle SAS missing-value notation in source files.
- `ERROR_ON_COLUMN_COUNT_MISMATCH = TRUE` provides fail-fast behaviour on schema drift.
- `ON_ERROR = 'ABORT_STATEMENT'` ensures partial loads don't leave tables in an inconsistent state.

---

## 4. Validation Strategy

### Row Count Comparison
Pre-computed from source CSVs:
- `CUST_ACCOUNTS`: 1,980 rows
- `DAILY_BALANCE`: 122,760 rows
- `MONTHLY_AMB`: 1,980 rows

### Checksum Comparison
`SUM(END_OF_DAY_BALANCE)` and `SUM(AVERAGE_MONTHLY_BALANCE)` can be computed in
both Python and Snowflake for cross-platform verification.

### Referential Integrity
Post-load queries verify that every `ACCOUNT_ID` in child tables exists in `CUST_ACCOUNTS`.

### Row-Level Hash
MD5 hashes of concatenated column values enable row-by-row comparison between
SAS source and Snowflake target.

---

## 5. Known Limitations

1. **No SAS runtime available** — translations are verified against documentation
   and sample data, not by running actual SAS code.
2. **Library-level comparison** — the SAS `%compare` macro supports comparing
   entire SAS libraries; the Python equivalent only handles dataset-level comparison.
3. **SAS formats** — Python does not have a native equivalent of SAS display formats.
   Format-dependent logic (e.g., formatted ID values in PROC TRANSPOSE) requires
   manual conversion.
4. **Fileref support** — SAS filerefs (logical file references) are not replicated
   in Python; only physical file paths are supported.
5. **SPSS export** — requires `pyreadstat` which may not be installed in all
   environments. Gracefully imports only when needed.
