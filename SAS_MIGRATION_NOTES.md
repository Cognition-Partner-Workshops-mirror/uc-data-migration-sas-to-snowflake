# SAS-to-Python/Snowflake Migration Notes

This document records all translation decisions made when converting legacy SAS macros to Python functions and SAS datasets to Snowflake tables.

---

## 1. SAS Macro → Python Function Mapping

| SAS Macro | Python Function | Module | Notes |
|---|---|---|---|
| `%transpose` | `transpose()` | `sas_macros.data_transforms` | PROC TRANSPOSE wrapper with BY/VAR/ID/COPY support |
| `%subset_data` | `subset_data()` | `sas_macros.data_transforms` | DATA step with WHERE/IF/OBS/KEEP/DROP/RENAME |
| `%compare` | `compare()` | `sas_macros.data_transforms` | PROC COMPARE for dataset-level comparison |
| `%dedup_string` | `dedup_string()` | `sas_macros.data_transforms` | DATA step hash dedup (case-insensitive) |
| `%dedup_mstring` | `dedup_mstring()` | `sas_macros.data_transforms` | Pure macro compile-time string dedup |
| `%export_csv` | `export_csv()` | `sas_macros.export_functions` | Wrapper for `%export_dlm` with `DBMS=CSV` |
| `%export_xlsx` | `export_xlsx()` | `sas_macros.export_functions` | Wrapper for `%export_dbms` with `DBMS=XLSX` |
| `%export_dbms` | `export_dbms()` | `sas_macros.export_functions` | PROC EXPORT general wrapper (XLSX/XLS/CSV/SPSS/STATA) |

---

## 2. SAS-Specific Construct Translations

### 2.1 Macro Variables (`%let`, `&var`)

SAS macro variables are compile-time string substitutions. In Python, these map to:
- **Function parameters** — macro parameters (`DATA=`, `BY=`, etc.) become keyword arguments.
- **Local variables** — `%local` macro vars become local Python variables.
- **`&syslast`** — SAS's implicit "last dataset" has no Python equivalent. We require explicit `data` parameter instead.

### 2.2 SAS Formats and Informats

| SAS Concept | Python/Snowflake Equivalent |
|---|---|
| `$CHAR.` format | `str` type / `VARCHAR` |
| Numeric format (`8.`, `COMMA21.`) | `float`/`int` type / `DECIMAL` or `NUMBER` |
| Date format (`DATE9.`, `E8601DA.`) | `datetime.date` / `DATE` |
| `MISSING` option | `np.nan` / `NULL` |
| `PUT(var, fmt.)` | `str.format()` or `f-string` |

### 2.3 Missing Value Handling

SAS missing values (`.`) have special semantics:
- **Numeric missing**: Treated as less than all non-missing values in comparisons. Python uses `np.nan` which propagates differently (any comparison with NaN returns False). Our `compare()` function handles this by explicitly checking `pd.isna()` on both sides.
- **Character missing**: Empty string `""` in SAS. Mapped to `""` or `None` depending on context.
- **Snowflake mapping**: SAS `.` → Snowflake `NULL`. The `COPY INTO` file format uses `NULL_IF = ('', 'NA', '.')` to handle this.

### 2.4 BY-Group Processing

SAS BY statements create implicit `FIRST.var` and `LAST.var` flags. In pandas:
- `PROC SORT` + BY → `DataFrame.sort_values()` + `DataFrame.groupby()`
- `FIRST.var` → `groupby().first()` or boolean mask with `shift()`
- The `transpose()` function uses `groupby(sort=False)` when `notsorted=True` to preserve original group encounter order (SAS `NOTSORTED` option).

### 2.5 PROC TRANSPOSE Specifics

| SAS Feature | Python Implementation |
|---|---|
| `BY` statement | `groupby()` then per-group pivot |
| `VAR` statement | Select specific columns to melt |
| `ID` statement | `pivot_table()` with column-naming |
| `_NAME_` variable | Explicit column with original variable names |
| `_LABEL_` variable | Empty column (pandas lacks native column labels) |
| `COL1..COLn` naming | `{prefix}{n}` naming with optional rename map |
| `COPY` statement | Merge copied columns back after transpose |
| `LET` option | `drop_duplicates(keep='last')` before pivot |
| `PREFIX=` option | Custom prefix for value columns |

### 2.6 PROC COMPARE Specifics

| SAS Feature | Python Implementation |
|---|---|
| Dataset comparison | Column set comparison + cell-level value diff |
| Library comparison | Not implemented (no pandas equivalent of SAS libraries) |
| `BY` / `ID` statement | Merge on key columns, then compare shared rows |
| `METHOD=EXACT` | Direct `==` comparison |
| `METHOD=ABSOLUTE` | `abs(base - comp) <= criterion` |
| `CRITERION=` | Numeric tolerance parameter |
| `MAXPRINT=` | Not applicable (all diffs returned in DataFrame) |
| SPDE work library | Not applicable (pandas operates in-memory) |
| `LISTBASEVAR` / `LISTCOMPVAR` | `base_only_columns` / `comp_only_columns` in result dict |

### 2.7 DATA Step String Functions (dedup_string)

| SAS Function | Python Equivalent |
|---|---|
| `SCAN(string, n, dlm)` | `str.split(dlm)[n-1]` |
| `INDEXW(string, word)` | `word.upper() in seen_set` |
| `UPCASE(x)` | `x.upper()` |
| `CATX(dlm, str1, str2)` | `dlm.join([str1, str2])` |
| Hash object for dedup | `set()` for O(1) lookup |
| `CALL MISSING(var)` | `var = ""` |

### 2.8 Pure Macro Functions (dedup_mstring)

| SAS Macro Feature | Python Equivalent |
|---|---|
| `%SCAN(string, n, dlm)` | `re.split(pattern, string)[n-1]` |
| `%SYSFUNC(INDEXW(...))` | `word in seen_set` |
| `%SUPERQ(var)` | Direct string value (no macro quoting in Python) |
| Multi-char delimiter scan | `re.split()` on any char in delimiter string |
| Macro quoting (`%STR`, `%QUOTE`) | Not needed — Python has no macro tokenizer |

### 2.9 PROC EXPORT / Export Macros

| SAS Feature | Python Implementation |
|---|---|
| `PROC EXPORT DATA= OUTFILE= DBMS=` | `df.to_csv()`, `df.to_excel()`, etc. |
| `REPLACE` option | `os.path.exists()` check + overwrite flag |
| `LABEL` option | Rename columns from `DataFrame.attrs["labels"]` |
| `HEADER=N` | `to_csv(header=False)` |
| Fileref vs physical path | Python always uses file paths |
| `.bak` file cleanup | `os.remove()` if `.bak` exists |
| `LRECL=` | Informational only — pandas has no record-length limit |
| `FMTLIB=` | Not applicable — pandas uses built-in serialization |

---

## 3. Snowflake DDL Decisions

### 3.1 Type Mapping

| SAS Type | CSV Representation | Snowflake Type | Rationale |
|---|---|---|---|
| Numeric (customer_id) | Integer string | `NUMBER(10,0)` | Exact integer; no decimal needed |
| Character (account_id) | Hex string | `VARCHAR(36)` | Accommodates SAS $8. char var + future UUID expansion |
| Character (account_type) | Enum string | `VARCHAR(20)` | Fixed domain: CHECKING/SAVINGS/CREDIT |
| Character (is_active) | Enum string | `VARCHAR(10)` | ACTIVE/INACTIVE (preserves SAS character encoding) |
| SAS date value | ISO date string | `DATE` | SAS dates (days since 1960-01-01) pre-converted to ISO by pandas |
| Numeric (balance) | Decimal string | `DECIMAL(15,2)` | Banking precision: 2 decimal places, up to trillions |
| Numeric (yyyymm) | Integer string | `NUMBER(6,0)` | Period identifier stored as integer (e.g. 202507) |
| Character (month) | YYYY-MM string | `VARCHAR(7)` | Derived display field |

### 3.2 Constraint Decisions

- **Primary keys**: Composite keys matching the natural granularity of each dataset.
- **Foreign keys**: `DAILY_BALANCE` and `MONTHLY_AMB` reference `CUST_ACCOUNTS` on `(CUSTOMER_ID, ACCOUNT_ID)`.
- **NOT NULL**: Applied to all columns except `END_DATE` in `CUST_ACCOUNTS` (active accounts have no end date — SAS missing maps to NULL).

### 3.3 Clustering Key Rationale

| Table | Clustering Key | Rationale |
|---|---|---|
| `CUST_ACCOUNTS` | `CUSTOMER_ID` | Most queries look up accounts by customer |
| `DAILY_BALANCE` | `(BALANCE_DATE, ACCOUNT_ID)` | Time-series queries scan by date range, then filter by account |
| `MONTHLY_AMB` | `REPORTING_MONTH_YYYYMM` | Monthly reporting queries filter by period |

### 3.4 Column Renaming

- `DAILY_BALANCE.date` → `BALANCE_DATE`: Avoids conflict with Snowflake reserved word `DATE`.
- All other column names preserved from the CSV source (uppercased per Snowflake convention).

---

## 4. Data Loading Strategy

### 4.1 File Format

The `SAS_CSV_FORMAT` file format handles:
- Header row skip (`SKIP_HEADER = 1`)
- SAS missing values: `.`, empty string, and `NA` all map to `NULL` via `NULL_IF`
- ISO date parsing (`YYYY-MM-DD`)
- Quoted fields (`FIELD_OPTIONALLY_ENCLOSED_BY = '"'`)

### 4.2 Loading Order

Foreign key constraints require loading in dependency order:
1. `CUST_ACCOUNTS` (parent)
2. `DAILY_BALANCE` (child)
3. `MONTHLY_AMB` (child)

### 4.3 Error Handling

`ON_ERROR = 'ABORT_STATEMENT'` ensures the entire COPY INTO fails atomically on any data error, preventing partial loads that would be difficult to reconcile.

---

## 5. Validation Approach

Post-load validation covers:
1. **Row counts** — exact match against source CSV line counts.
2. **Primary key uniqueness** — no duplicate composite keys.
3. **Numeric checksums** — `SUM()` of numeric columns compared to pandas `df.sum()`.
4. **Referential integrity** — zero orphan rows in child tables.
5. **Domain validation** — enumerated columns contain only expected values.
6. **NULL distribution** — SAS missing values correctly mapped to NULL.

---

## 6. Limitations and Known Gaps

| Area | Limitation | Mitigation |
|---|---|---|
| SAS runtime | No SAS installation available for direct output comparison | Tests use pandas equivalents of SAS operations |
| Library compare | SAS `%compare` supports library-level comparison | Python `compare()` only supports dataset-level (sufficient for migration) |
| SAS formats | Custom SAS formats (`PROC FORMAT`) not translated | Values pre-formatted before export; Snowflake uses native formatting |
| SPSS/Stata export | `export_dbms()` SPSS/Stata modes require `pyreadstat` | Tested for CSV and XLSX; SPSS/Stata are edge cases |
| `_LABEL_` column | pandas has no native column labels | `_LABEL_` is always empty; use `DataFrame.attrs["labels"]` as workaround |
| `%parmv` macro | Parameter validation macro not translated | Python uses type hints + explicit ValueError raises |
| `%loop` / `%seplist` | SAS utility macros for iteration | Replaced by Python list comprehensions and `str.join()` |
| Macro quoting | `%STR`, `%QUOTE`, `%SUPERQ` have no Python analogue | Not needed — Python strings don't require macro quoting |
