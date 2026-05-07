# SAS Migration Notes: Translation Decisions

This document captures all translation decisions made when migrating SAS macros to Python/pandas
and SAS datasets to Snowflake, with focus on how SAS-specific constructs map to their equivalents.

---

## 1. SAS Macro → Python Function Mapping

| SAS Macro | Python Function | Module |
|-----------|----------------|--------|
| `%transpose` | `transpose()` | `sas_to_python.data_transforms` |
| `%subset_data` | `subset_data()` | `sas_to_python.data_transforms` |
| `%compare` | `compare()` | `sas_to_python.data_transforms` |
| `%dedup_string` | `dedup_string()` | `sas_to_python.data_transforms` |
| `%dedup_mstring` | `dedup_mstring()` | `sas_to_python.data_transforms` |
| `%export_csv` | `export_csv()` | `sas_to_python.data_transforms` |
| `%export_xlsx` | `export_xlsx()` | `sas_to_python.data_transforms` |
| `%export_dbms` | `export_dbms()` | `sas_to_python.data_transforms` |

---

## 2. SAS-Specific Construct Translations

### 2.1 Macro Variables (`%let`, `&variable`)

| SAS Construct | Python Equivalent | Notes |
|---------------|-------------------|-------|
| `%let var = value;` | Function parameter with default | Macro variables become function arguments |
| `&syslast` | Return value / no equivalent | Python functions return DataFrames directly |
| `%superq(var)` | Direct string access | No macro quoting needed in Python |
| `%eval(&x eq 1)` | `bool(x)` | Boolean evaluation |
| `%sysfunc(...)` | Standard library calls | SAS functions → Python stdlib/pandas |

**Decision**: SAS macro variables that control execution flow become function parameters.
The `&syslast` pattern (implicit last-dataset reference) is replaced by explicit DataFrame
arguments and return values.

### 2.2 Formats and Informats

| SAS Construct | Python/Snowflake Equivalent | Notes |
|---------------|----------------------------|-------|
| `format date e8601da.` | `pd.to_datetime()` / `DATE` type | ISO 8601 date format |
| `format var comma21.` | `'{:,.0f}'.format(val)` | Display formatting only |
| `informat date yymmdd10.` | `pd.to_datetime(col, format='%Y-%m-%d')` | Parse format |
| Numeric formats | `NUMBER(p,s)` in Snowflake | Precision preserved via DDL |
| Character formats | `VARCHAR(n)` in Snowflake | Length maps to VARCHAR size |

**Decision**: SAS formats are presentation-layer concerns. In Python, formatting is applied
only at display/export time. In Snowflake, data types handle storage precision while
formatting is applied in queries or BI tools.

### 2.3 Missing Value Handling

| SAS Construct | Python Equivalent | Snowflake Equivalent |
|---------------|-------------------|---------------------|
| `.` (numeric missing) | `np.nan` / `pd.NA` | `NULL` |
| `' '` (character missing) | `''` or `None` | `NULL` or `''` |
| `.A` - `.Z` (special missing) | No direct equivalent | `NULL` (with metadata column if needed) |
| `call missing(of _all_)` | `df.loc[idx] = np.nan` | N/A |
| `missing(var)` | `pd.isna(var)` | `IS NULL` |
| `cmiss()` / `nmiss()` | `row.isna().sum()` | `COUNT` with `NULL` handling |

**Decision**: SAS special missing values (`.A`–`.Z`, `._`) have no direct Python/Snowflake
equivalent. If the source data uses these, they should be mapped to `NULL` with an auxiliary
column or code value to preserve the semantic distinction. For this migration, standard
missing (`.`) maps to `NaN`/`NULL`.

### 2.4 BY-Group Processing

| SAS Construct | Python Equivalent | Notes |
|---------------|-------------------|-------|
| `by var1 var2;` | `df.groupby(['var1', 'var2'])` | Group-by operations |
| `first.var` | `group.first()` / boolean mask | First obs in BY group |
| `last.var` | `group.last()` / boolean mask | Last obs in BY group |
| `by var notsorted;` | `df.groupby(sort=False)` | Preserve input order |
| `proc sort; by var;` | `df.sort_values('var')` | Explicit sort |

**Decision**: SAS BY-group processing with `first.`/`last.` automatic variables maps to
pandas GroupBy operations. The `notsorted` option maps to `sort=False` in groupby.

### 2.5 DATA Step vs. Macro Level Operations

| SAS Concept | Python Equivalent | Example |
|-------------|-------------------|---------|
| DATA step (row-wise) | `df.apply()` or vectorized ops | `dedup_string` operates per-row |
| Macro level (compile-time) | Plain function call | `dedup_mstring` operates on strings |
| PDV (Program Data Vector) | DataFrame row | Implicit in pandas |
| `retain` statement | No equivalent needed | pandas preserves values |
| `output` statement | `append` to result list | Explicit in Python |

**Decision**: `dedup_string` is a DATA step macro (called within a data step to process
individual observations). In Python, it becomes a string-processing function that can
be applied to individual values or vectorized via `df[col].apply(dedup_string)`.
`dedup_mstring` is a pure macro (compile-time text processing) and translates to a
simple string function.

### 2.6 PROC Operations Mapping

| SAS PROC | Python Equivalent | Notes |
|----------|-------------------|-------|
| `PROC TRANSPOSE` | `pd.melt()` / `pd.pivot_table()` | Core of `transpose()` |
| `PROC COMPARE` | Custom merge + diff logic | Core of `compare()` |
| `PROC EXPORT` | `df.to_csv()` / `df.to_excel()` | Core of `export_*()` |
| `PROC SORT` | `df.sort_values()` | Integrated into functions |
| `PROC SQL` | `pd.merge()` / query methods | Used in compare logic |

---

## 3. Detailed Macro Translation Notes

### 3.1 `%transpose` → `transpose()`

**SAS Behavior**:
- Sorts input by BY variables (unless `NOTSORTED=Y`)
- Uses PROC TRANSPOSE to pivot variables into rows
- Supports renaming `_NAME_`, `_LABEL_`, and `COL#` columns
- Supports ID statement for value-based column naming
- `LET` option handles duplicate IDs by keeping last occurrence

**Python Translation Decisions**:
- Sort: Handled by `df.sort_values()` before processing
- Transpose: Uses `pd.melt()` for standard case, `pd.pivot_table()` for ID-based
- `_NAME_` column: Created explicitly to match SAS behavior
- `_LABEL_` column: Set equal to `_NAME_` since pandas lacks native labels
- `COL#` naming: Sequential column naming with optional rename via `col` parameter
- `COPY` variables: Carried forward without transposing

### 3.2 `%subset_data` → `subset_data()`

**SAS Behavior**:
- Parses OBS parameter using PRX (Perl regex) to create subsetting IF
- Applies RENAME on input (via dataset options)
- Supports WHERE, IF, KEEP, DROP operations
- OBS syntax: `1-5 or 11-15 or 20-30`

**Python Translation Decisions**:
- OBS parsing: Regex-based parser converts ranges to 0-based indices
- RENAME applied first (matching SAS dataset option behavior)
- WHERE/IF: Both use `df.query()` (SAS distinction is compilation vs. execution)
- FIRSTOBS/LASTOBS: Direct iloc slicing (converted from 1-based to 0-based)
- KEEP/DROP: Column selection/removal

### 3.3 `%compare` → `compare()`

**SAS Behavior**:
- Compares datasets or libraries
- BY variables used as merge keys
- Reports: column differences, row differences, value differences
- Supports fuzz factor (`CRITERION`) and comparison `METHOD`
- Creates `check` dataset with non-shared records

**Python Translation Decisions**:
- Library comparison not implemented (no equivalent concept)
- Dataset comparison uses `pd.merge(how='outer', indicator=True)`
- Fuzz factor: Implemented for 'exact', 'absolute', 'relative', 'percent'
- Returns `CompareResult` dataclass with all comparison artifacts
- `maxprint` limits output similar to SAS

### 3.4 `%dedup_string` → `dedup_string()`

**SAS Behavior**:
- DATA step macro (generates inline code)
- Uses `indexw()` for case-insensitive word search
- Processes token-by-token using `scan()`
- Operates on DATA step variables (modifies PDV)

**Python Translation Decisions**:
- Pure function operating on a string value
- Case-insensitive comparison (matching `upcase()` in SAS)
- Preserves original case of first occurrence
- Delimiter parameter maps to SAS DLM

### 3.5 `%dedup_mstring` → `dedup_mstring()`

**SAS Behavior**:
- Pure macro (returns r-value during compilation)
- Supports multiple input delimiters (each char is a delimiter)
- Output delimiter logic: single input dlm → use it; multiple → use space
- Uses `%scan()`, `countc()`, `indexw()` for processing

**Python Translation Decisions**:
- Multiple input delimiters: `re.split()` with character class
- Output delimiter logic preserved exactly
- Case-insensitive matching via `.upper()`
- Returns deduplicated string (r-value equivalent)

### 3.6 `%export_csv` → `export_csv()`

**SAS Behavior**:
- Wrapper around `%export_dlm`
- Exports using `dbms=csv` with DLM delimiter
- Supports HEADER, LABEL, REPLACE, LRECL options

**Python Translation**:
- `df.to_csv()` with appropriate parameters
- LABEL option: renames columns to labels before export
- REPLACE: checks `os.path.exists()` before writing
- LRECL: not applicable in pandas (no fixed-width records)

### 3.7 `%export_xlsx` → `export_xlsx()`

**SAS Behavior**:
- Wrapper around `%export_dbms` with `dbms=xlsx`

**Python Translation**:
- Delegates to `export_dbms()` with `dbms='xlsx'`
- Uses `openpyxl` engine

### 3.8 `%export_dbms` → `export_dbms()`

**SAS Behavior**:
- Wraps PROC EXPORT for XLSX, XLS, SPSS, STATA formats
- Derives filename from dataset name if only directory specified
- Handles quoted paths vs. filerefs
- Deletes `.bak` files created by PROC EXPORT
- Validates dataset existence and directory paths

**Python Translation Decisions**:
- Path handling: `pathlib.Path` with `.is_dir()` checks
- Format dispatch: `to_excel()`, `to_csv()`, `to_stata()`, `pyreadstat.write_sav()`
- Fileref concept: No equivalent; all paths are filesystem paths
- `.bak` cleanup: Included for completeness (checks and removes)
- Dataset options (WHERE): Applied before export via DataFrame filtering

---

## 4. Snowflake DDL Decisions

### 4.1 Data Type Mapping (SAS → Snowflake)

| SAS Type | CSV Observation | Snowflake Type | Rationale |
|----------|----------------|----------------|-----------|
| Numeric (integer) | `1001` | `NUMBER(10,0)` | Customer/account IDs |
| Numeric (decimal) | `1403.03` | `NUMBER(12,2)` | Monetary balances |
| Character (8) | `d1d560b3` | `VARCHAR(8)` | Hex account IDs |
| Character (10) | `CHECKING` | `VARCHAR(10)` | Fixed-domain values |
| Date (SAS date) | `2025-07-01` | `DATE` | ISO date strings |
| YYYYMM | `202507` | `NUMBER(6,0)` | Compact month representation |

### 4.2 Constraint Decisions

- **Primary Keys**: Composite keys matching SAS dataset sort keys / likely BY variables
- **Foreign Keys**: Cross-table references enforcing referential integrity
- **CHECK Constraints**: Domain validation for ACCOUNT_TYPE and IS_ACTIVE
- **NULL handling**: END_DATE nullable (maps to SAS missing for active accounts)

### 4.3 Clustering Key Choices

| Table | Clustering Key | Rationale |
|-------|---------------|-----------|
| CUST_ACCOUNTS | `(CUSTOMER_ID)` | Most queries filter by customer |
| DAILY_BALANCE | `(CUSTOMER_ID, DATE)` | Time-series queries by customer |
| MONTHLY_AMB | `(CUSTOMER_ID, REPORTING_MONTH_YYYYMM)` | Monthly aggregation queries |

### 4.4 SAS Missing → Snowflake NULL

The CSV files use empty strings for missing values (e.g., `END_DATE` for active accounts).
The `COPY INTO` file format uses `NULL_IF = ('', 'NA', 'null', '.')` to handle:
- Empty strings → NULL
- SAS-exported missing (`.`) → NULL
- Common null representations → NULL

---

## 5. Validation Strategy

### 5.1 Row Count Reconciliation
Compare `PROC CONTENTS` nobs with Snowflake `COUNT(*)`.

### 5.2 Numeric Checksum
SAS: `PROC MEANS SUM` for numeric columns
Snowflake: `SUM()` aggregate functions

### 5.3 Hash-Based Integrity
Row-level MD5 hashes computed from concatenated column values, aggregated
for table-level comparison.

### 5.4 Referential Integrity
LEFT JOIN orphan checks ensure all DAILY_BALANCE and MONTHLY_AMB records
have corresponding CUST_ACCOUNTS entries.

---

## 6. Known Limitations & Differences

| Area | SAS Behavior | Python/Snowflake Behavior | Impact |
|------|-------------|---------------------------|--------|
| Floating point | 8-byte IEEE 754 | Same precision | Low |
| String padding | Right-padded to length | No padding | Low (trimmed on load) |
| Date origin | Jan 1, 1960 | Jan 1, 1970 (Unix) / native | None (ISO format used) |
| Sort stability | Stable | pandas: stable; Snowflake: not guaranteed | Low |
| Case sensitivity | Case-insensitive vars | Python: case-sensitive | Must match case |
| Special missing | `.A`–`.Z` ordering | No equivalent ordering | Map to NULL |
| Macro quoting | `%str()`, `%nrstr()` | Not applicable | N/A |
| Hash objects | In-memory hash tables | Python `set`/`dict` | Same performance |
| PROC COMPARE | Detailed obs-level report | CompareResult dataclass | Equivalent info |
| Format catalogs | `work.formats` | No equivalent | Labels stored separately |

---

## 7. Migration Recommendations

1. **Test with production-scale data** before cutover to validate performance
2. **Preserve SAS date values** by converting through ISO 8601 format
3. **Document special missing values** if `.A`–`.Z` are used in source systems
4. **Validate numeric precision** for financial calculations (use `DECIMAL` types)
5. **Monitor COPY INTO** load history via `INFORMATION_SCHEMA.LOAD_HISTORY`
6. **Run validation queries** after every load to catch drift early
