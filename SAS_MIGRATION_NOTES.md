# SAS-to-Python/Snowflake Migration Notes

This document captures all translation decisions made when converting SAS macros from `ts-sas-legacy-codebase/Macro/` to Python/pandas functions, and when designing Snowflake DDL for the sample datasets.

---

## 1. SAS Macro → Python Function Mapping

| SAS Macro | Python Function | Key Differences |
|-----------|----------------|-----------------|
| `%transpose` | `transpose()` | Uses `pd.melt()` for wide-to-long, `pd.pivot_table()` for long-to-wide |
| `%subset_data` | `subset_data()` | OBS ranges parsed via regex instead of SAS PRX functions |
| `%compare` | `compare()` | Returns structured `CompareResult` object instead of printing to log |
| `%dedup_string` | `dedup_string()` | Operates on DataFrame column; uses Python set for O(1) lookup |
| `%dedup_mstring` | `dedup_mstring()` | Pure function (no DataFrame); mirrors SAS compile-time macro |
| `%export_csv` | `export_csv()` | Uses `pd.to_csv()` instead of DATA step PUT with DSD |
| `%export_xlsx` | `export_xlsx()` | Uses openpyxl engine instead of PROC EXPORT |
| `%export_dbms` | `export_dbms()` | Unified export with format parameter |

---

## 2. SAS-Specific Construct Translations

### 2.1 Macro Variables (`%let`, `&variable`)

| SAS Pattern | Python Equivalent |
|-------------|-------------------|
| `%let var = value;` | Function parameter with default value |
| `&var` resolution | Direct variable reference in function body |
| `%superq(var)` (quote-protected) | Raw string handling, no special quoting needed |
| `%eval(&var eq 1)` | Python boolean evaluation |
| `%sysfunc(...)` | Direct Python library calls |

**Decision**: SAS macro variables serve as compile-time parameters. In Python, these become function arguments with type hints and defaults. The `parmv` validation macro is replaced by Python's type system and explicit validation.

### 2.2 Missing Values

| SAS Concept | Python/pandas Equivalent | Snowflake Equivalent |
|-------------|--------------------------|---------------------|
| Numeric missing (`.`) | `np.nan` or `pd.NA` | `NULL` |
| Character missing (`""`) | `""` or `pd.NA` | `NULL` or `''` |
| Special missing (`.A`–`.Z`, `._`) | Not applicable (no equivalent) | `NULL` |
| `CALL MISSING(of _all_)` | `df.loc[mask] = np.nan` | N/A |
| `missing(var)` function | `pd.isna(var)` | `IS NULL` |

**Decision**: SAS distinguishes between regular missing (`.`) and special missing values (`.A`–`.Z`). Python has no equivalent; all missing values map to `np.nan`/`None`. In Snowflake, all missing values become `NULL`. The `NULL_IF` clause in `COPY INTO` handles the SAS `.` representation in CSV exports.

### 2.3 Formats and Informats

| SAS Format | Python Handling | Snowflake Type |
|------------|----------------|----------------|
| `DATE9.` (e.g., `01JAN2020`) | `pd.to_datetime()` with format | `DATE` |
| `DATETIME20.` | `pd.to_datetime()` | `TIMESTAMP_NTZ` |
| `BEST12.` (numeric) | Native float/int | `NUMBER` |
| `$8.` (character) | Native string | `VARCHAR(8)` |
| `COMMA12.2` | `float` with formatting on output | `NUMBER(15,2)` |
| `E8601DA.` (ISO date) | `pd.to_datetime()` ISO format | `DATE` |

**Decision**: SAS formats control display only (not storage). In Python, we store native types and format on output. In Snowflake, the column type handles precision. The `DATE_FORMAT = 'YYYY-MM-DD'` in COPY INTO handles SAS dates exported as ISO strings.

### 2.4 BY-Group Processing

| SAS Pattern | Python Equivalent |
|-------------|-------------------|
| `PROC SORT; BY vars; RUN;` | `df.sort_values(by=vars)` |
| `BY vars;` in DATA step | `df.groupby(vars)` |
| `BY vars NOTSORTED;` | `df.groupby(vars, sort=False)` |
| `FIRST.var / LAST.var` | `.groupby().transform('first'/'last')` or `.duplicated()` |

**Decision**: SAS requires explicit sorting before BY-group processing. In pandas, `groupby()` handles this internally. The `notsorted` parameter preserves original order without pre-sorting.

### 2.5 Dataset Options

| SAS Dataset Option | Python Equivalent |
|-------------------|-------------------|
| `(where=(condition))` | `df.query(condition)` |
| `(keep=var1 var2)` | `df[['var1', 'var2']]` |
| `(drop=var1)` | `df.drop(columns=['var1'])` |
| `(rename=(old=new))` | `df.rename(columns={'old': 'new'})` |
| `(firstobs=N)` | `df.iloc[N-1:]` |
| `(obs=N)` | `df.iloc[:N]` |

### 2.6 PROC Operations

| SAS PROC | Python Equivalent |
|----------|-------------------|
| `PROC SORT` | `df.sort_values()` |
| `PROC TRANSPOSE` | `pd.melt()` / `pd.pivot_table()` |
| `PROC COMPARE` | Custom `compare()` with tolerance logic |
| `PROC EXPORT` | `df.to_csv()` / `df.to_excel()` |
| `PROC SQL` | `pd.merge()` / `df.query()` |

---

## 3. Macro-Specific Translation Notes

### 3.1 `%transpose` → `transpose()`

- **PROC SORT before TRANSPOSE**: In SAS, the macro explicitly sorts data before PROC TRANSPOSE. In Python, `melt()` and `pivot_table()` don't require pre-sorting, but we include sorting for consistent output ordering.
- **_NAME_ / _LABEL_ columns**: SAS PROC TRANSPOSE always creates these. In pandas `melt()`, we create `_NAME_` via `var_name` parameter. `_LABEL_` has no pandas equivalent (no column-level label metadata), so we either drop it or copy from `_NAME_`.
- **COL1..COLn naming**: SAS names transposed value columns `COL1`, `COL2`, etc. We replicate this in melt (single `COL1`) and allow renaming via the `col` parameter.
- **ID= for pivot**: When SAS uses `ID varname`, it creates columns named by the variable's values. We use `pivot_table()` for this case.

### 3.2 `%subset_data` → `subset_data()`

- **OBS= range parsing**: SAS uses PRX (Perl regex) functions to parse "1-5 or 11-15" into subsetting IF logic. Python uses `re` module to parse the same syntax into iloc indices.
- **Execution order**: SAS processes RENAME at SET time (before WHERE/IF). Our function mirrors this: rename → slice → where → if → keep/drop.
- **_N_ automatic variable**: SAS `_N_` is the observation counter. In pandas, this is the DataFrame index position.

### 3.3 `%compare` → `compare()`

- **PROC COMPARE output**: SAS prints comparison results to the log/output window. Python returns a structured `CompareResult` dataclass for programmatic inspection.
- **Library comparison**: SAS uses librefs; Python uses dict-of-DataFrames as the equivalent of a "library" of datasets.
- **Numeric tolerance**: SAS `CRITERION=` and `METHOD=` are directly translated. The EXACT method compares bit-for-bit; ABSOLUTE uses `abs(diff) <= criterion`.
- **SPDE work library**: SAS uses the SPDE engine for temporary high-performance datasets. Python uses in-memory DataFrames (no equivalent needed).

### 3.4 `%dedup_string` → `dedup_string()`

- **DATA step context**: The SAS macro generates inline DATA step code (hash objects, DO loops). The Python function operates on a DataFrame column directly.
- **Case-insensitive comparison**: SAS uses `UPCASE()` + `INDEXW()`. Python uses `.upper()` + set membership.
- **Output delimiter**: SAS `CATX(' ',...)` always joins with space regardless of input delimiter. Python mirrors this behavior.
- **Hash object vs. set**: SAS uses hash objects for O(1) lookup. Python uses native sets which have the same performance characteristic.

### 3.5 `%dedup_mstring` → `dedup_mstring()`

- **Pure macro function**: SAS `%dedup_mstring` runs at compile time and returns an r-value. Python equivalent is a standalone function returning a string.
- **Case sensitivity**: Unlike `%dedup_string` (which uses UPCASE), `%dedup_mstring` uses `%INDEXW` which is case-sensitive. The Python function preserves this distinction.
- **Multiple delimiters**: SAS `%SCAN` with multiple delimiter characters splits on any of them. Python uses `re.split()` with a character class for the same behavior.
- **Macro quoting**: SAS `%STR`, `%QUOTE`, `%SUPERQ` handle special characters. Python strings need no equivalent quoting.

### 3.6 Export Family (`%export_csv`, `%export_xlsx`, `%export_dbms`)

- **File path handling**: SAS distinguishes quoted paths (physical files) from unquoted paths (filerefs). Python always uses string paths.
- **REPLACE option**: SAS creates `.bak` files when overwriting. Python raises `FileExistsError` if replace=False (no backup files).
- **LABEL option**: SAS uses dataset variable labels as headers. Python accepts an explicit labels dict parameter since DataFrames don't have built-in column labels.
- **LRECL**: SAS logical record length limits line width. Not applicable in Python (pandas handles internally).
- **DSD option**: SAS DSD (delimiter-sensitive data) handles quoted fields with embedded delimiters. Python's csv module handles this natively.

---

## 4. Snowflake DDL Design Decisions

### 4.1 Data Type Mapping

| SAS Type | CSV Representation | Snowflake Type | Rationale |
|----------|-------------------|----------------|-----------|
| Numeric (customer_id) | `1001` | `NUMBER(10,0)` | Integer IDs, no decimals |
| Character $8. (account_id) | `d1d560b3` | `VARCHAR(8)` | Fixed-length hex string |
| Character (account_type) | `CHECKING` | `VARCHAR(10)` | Short enumerated values |
| Numeric 8.2 (balance) | `1403.03` | `NUMBER(15,2)` | Exact decimal for currency |
| SAS Date (start_date) | `2020-12-06` | `DATE` | ISO format in CSV |
| Numeric 6. (yyyymm) | `202507` | `NUMBER(6,0)` | Integer period identifier |

### 4.2 Clustering Key Choices

| Table | Clustering Key | Justification |
|-------|---------------|---------------|
| `CUST_ACCOUNTS` | `(CUSTOMER_ID, ACCOUNT_TYPE)` | Most queries filter by customer and type |
| `DAILY_BALANCE` | `(DATE, CUSTOMER_ID)` | Time-series queries on date ranges per customer |
| `MONTHLY_AMB` | `(REPORTING_MONTH_YYYYMM, CUSTOMER_ID)` | Reporting queries by period |

### 4.3 Constraint Design

- **Primary keys**: Composite keys matching the natural grain of each table.
- **Foreign keys**: `DAILY_BALANCE` and `MONTHLY_AMB` reference `CUST_ACCOUNTS`. Note: Snowflake FK constraints are informational (not enforced) but aid query optimization.
- **CHECK constraints**: Validate enumerated values (ACCOUNT_TYPE, IS_ACTIVE) and date logic (END_DATE >= START_DATE).

### 4.4 NULL Handling in COPY INTO

The `NULL_IF = ('', 'NA', '.')` clause maps common SAS missing value representations to Snowflake NULL:
- Empty string `''`: SAS character missing exported as empty field
- `NA`: Common R/Python missing marker
- `.`: SAS numeric missing value literal

---

## 5. Known Limitations

1. **SAS Special Missing Values** (`.A`–`.Z`): Cannot be distinguished in Python/Snowflake. All map to NULL/NaN.
2. **SAS Formats as Display**: SAS formats affect display but not storage. If downstream code relies on formatted output (e.g., `PUT(date, DATE9.)` producing `01JAN2020`), explicit formatting calls are needed in Python.
3. **PROC COMPARE EXACT method**: SAS compares 8-byte floating point representation. Python uses IEEE 754 doubles (same precision). Snowflake `NUMBER` types are exact decimal — no floating-point comparison issues.
4. **SAS Librefs**: The concept of a "library" (libref → physical directory) has no direct Python equivalent. We use dict-of-DataFrames for library comparisons.
5. **SAS Hash Objects**: Used in `%dedup_string` for performance. Python sets provide equivalent O(1) lookup.
6. **Macro Quoting**: SAS macro quoting (`%STR`, `%NRSTR`, `%BQUOTE`) resolves compile-time tokenization issues. Python has no equivalent need — strings are strings.

---

## 6. Testing Strategy

Each Python function is tested with sample inputs that mirror the SAS documentation examples:
- `sashelp.class` equivalent dataset (19 observations, 5 variables)
- Clinical trial vitals data (for transpose testing)
- Edge cases: empty datasets, NULL handling, boundary conditions

Tests validate:
- Output structure (correct columns, correct row counts)
- Output values (matching SAS expected output from documentation)
- Error handling (invalid parameters, missing files)
- Behavioral parity (sort order, case sensitivity, delimiter handling)
