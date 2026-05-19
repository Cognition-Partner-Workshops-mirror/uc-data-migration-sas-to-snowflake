# SAS-to-Python/Snowflake Migration Notes

## Overview

This document records all translation decisions made when migrating SAS macros from `ts-sas-legacy-codebase/Macro/` to Python/pandas, and when designing Snowflake DDL for the sample datasets.

---

## 1. SAS Macro → Python Function Mapping

| SAS Macro | Python Module | Key SAS Constructs | Python Equivalent |
|-----------|--------------|--------------------|--------------------|
| `%transpose` | `python_macros/transpose.py` | PROC TRANSPOSE, BY/VAR/ID/COPY | `pd.melt()` / `pd.pivot_table()` |
| `%subset_data` | `python_macros/subset_data.py` | DATA step SET, WHERE, IF, FIRSTOBS/OBS | `df.query()`, `df.iloc[]`, `df.eval()` |
| `%compare` | `python_macros/compare.py` | PROC COMPARE, BY, METHOD, CRITERION | `pd.merge()` with value comparison |
| `%dedup_string` | `python_macros/dedup_string.py` | DATA step SCAN/INDEXW/CATX | `str.split()` + `set()` for seen tracking |
| `%dedup_mstring` | `python_macros/dedup_mstring.py` | %SCAN/%INDEXW macro functions | `str.split()` / `re.split()` + set dedup |
| `%export_csv` | `python_macros/export_csv.py` | PROC EXPORT DBMS=CSV | `pd.DataFrame.to_csv()` |
| `%export_xlsx` | `python_macros/export_xlsx.py` | PROC EXPORT DBMS=XLSX | `pd.DataFrame.to_excel()` |
| `%export_dbms` | `python_macros/export_dbms.py` | PROC EXPORT (multi-format) | `to_excel()`, `to_stata()`, `pyreadstat` |

---

## 2. SAS-Specific Construct Translations

### 2.1 Macro Variables (`&var`, `%let`)

**SAS**: Macro variables are text substitution tokens resolved at compile time. They have no type system — everything is a string.

**Python**: Replaced by function parameters with explicit types. Python's type system provides compile-time safety that SAS macro variables lack.

```
SAS:  %let myvar = value;  &myvar
Python:  myvar = "value"   # or function parameter
```

### 2.2 Macro Functions (`%SCAN`, `%SYSFUNC`, `%EVAL`)

**SAS**: `%SCAN()` tokenizes strings, `%SYSFUNC()` calls DATA step functions from macro context, `%EVAL()` evaluates arithmetic expressions.

**Python**: Direct string methods and Python expressions:
- `%SCAN(string, n, dlm)` → `string.split(dlm)[n-1]` (note: SAS is 1-based)
- `%SYSFUNC(INDEXW(s,w))` → `w in s.split()` or set lookup
- `%EVAL(&a + &b)` → `a + b` (Python evaluates natively)

### 2.3 Macro Quoting (`%STR`, `%QUOTE`, `%BQUOTE`, `%SUPERQ`, `%NRBQUOTE`)

**SAS**: Required to protect special characters (commas, parentheses, semicolons) from the macro tokenizer. Five levels of quoting with different behaviors.

**Python**: Not needed. Python strings handle all characters natively. This is one of the biggest simplifications in the migration — SAS's macro quoting is a frequent source of bugs.

### 2.4 DATA Step vs. Macro Scope

**SAS**: `%dedup_string` generates DATA step code (runs at execution time within a DATA step). `%dedup_mstring` runs entirely at macro compile time. This distinction affects when variables are resolved and what data is accessible.

**Python**: Both translate to regular functions. The DATA step vs. macro distinction doesn't exist — Python functions always operate on their arguments at call time.

### 2.5 SAS Formats and Informats

**SAS**: Formats control how values are displayed (e.g., `DATE9.` → `01JAN2025`). Informats control how raw text is parsed into internal values. The internal representation and display are separate concepts.

**Python/Snowflake**: No format/informat distinction. Python uses `strftime`/`strptime` for dates; Snowflake uses `TO_DATE()` with format strings. Display formatting is handled at the application layer.

| SAS Format | Python/Snowflake Equivalent |
|------------|---------------------------|
| `DATE9.` (01JAN2025) | `strftime('%d%b%Y')` / `TO_CHAR(date, 'DDMONYYYY')` |
| `DATETIME20.` | `strftime('%d%b%Y:%H:%M:%S')` |
| `DOLLAR12.2` | `f'${val:,.2f}'` / `TO_CHAR(num, '$999,999.99')` |
| `COMMA12.2` | `f'{val:,.2f}'` / `TO_CHAR(num, '999,999.99')` |
| `E8601DA.` (ISO date) | `strftime('%Y-%m-%d')` / `TO_CHAR(date, 'YYYY-MM-DD')` |

### 2.6 Missing Value Handling

**SAS**: Numeric missing = `.` (a single period). Character missing = `''` (blank string). Missing values sort before all non-missing values. Special missing values `.A` through `.Z` provide 27 flavors of missing.

**Python**: `NaN` (float) or `None`. pandas `isna()`/`notna()` test for missing. NaN sorts to the end by default (opposite of SAS).

**Snowflake**: `NULL`. `IS NULL`/`IS NOT NULL` for testing. NULL sorts last by default (matches pandas, not SAS). Use `NULLS FIRST` to match SAS sort order.

**Migration decision**: We use `pd.isna()` consistently for missing value checks. The `compare()` function treats both-NaN as equal (matching SAS behavior where both-missing is not a difference).

### 2.7 BY-Group Processing

**SAS**: `BY` statement in DATA step creates `FIRST.var` and `LAST.var` automatic variables for detecting group boundaries. Requires data to be sorted (or `NOTSORTED` option). PROC TRANSPOSE uses BY for within-group transposition.

**Python**: `groupby()` for aggregation and transformation. No need to pre-sort for groupby (pandas handles this internally). For transpose, we use `melt()` with `id_vars` or `pivot_table()` with `index`.

### 2.8 PROC TRANSPOSE Details

**SAS**: PROC TRANSPOSE creates `_NAME_` (source variable name) and `_LABEL_` (source variable label) automatic variables. Output value columns are named `COL1`, `COL2`, etc. (or `PREFIX1`, `PREFIX2` with `PREFIX=`). The `ID` statement uses a variable's values as output column names.

**Python**: `pd.melt()` for unpivot (creates `variable` and `value` columns, renamed to match SAS names). `pd.pivot_table()` for ID-based transposition. The `_LABEL_` concept has no direct pandas equivalent since DataFrames don't carry column labels separate from names.

### 2.9 PROC COMPARE Methods

| SAS METHOD= | Comparison Logic | Python Implementation |
|-------------|-----------------|----------------------|
| `EXACT` | `base == comp` (bitwise) | `base_val == comp_val` |
| `ABSOLUTE` | `|base - comp| ≤ criterion` | `abs(base - comp) <= criterion` |
| `RELATIVE` | `|base - comp| / max(|base|,|comp|) ≤ criterion` | Same formula with `max()` |
| `PERCENT` | `|base - comp| / base × 100 ≤ criterion` | Same formula |

### 2.10 Parameter Validation (`%parmv` macro)

**SAS**: The `%parmv` utility macro validates required parameters, word counts, case conversion, and value lists. Used by virtually every macro in the library (64 out of 92 macros).

**Python**: Replaced by Python's native type hints, default values, and explicit validation (`ValueError` raises). Python's type system and IDE tooling provide equivalent or better parameter checking.

---

## 3. Snowflake DDL Decisions

### 3.1 Type Mapping from SAS to Snowflake

| SAS Variable | SAS Type | Snowflake Type | Rationale |
|-------------|----------|---------------|-----------|
| `customer_id` | Numeric 8 | `NUMBER(10,0)` | Integer identifier, no decimals needed |
| `account_id` | Char 8 | `VARCHAR(8)` | Fixed-length hex hash |
| `account_type` | Char 10 | `VARCHAR(10)` | Enumerated values with CHECK constraint |
| `is_active` | Char 10 | `VARCHAR(10)` | ACTIVE/INACTIVE with CHECK constraint |
| `start_date` | Numeric (SAS date) | `DATE` | SAS stores dates as days since 1960-01-01 |
| `end_date` | Numeric (SAS date) | `DATE` | Nullable for active accounts |
| `end_of_day_balance` | Numeric 8 | `NUMBER(12,2)` | Currency with 2 decimal places |
| `average_monthly_balance` | Numeric 8 | `NUMBER(12,2)` | Currency with 2 decimal places |
| `reporting_month_yyyymm` | Numeric 8 | `NUMBER(6,0)` | Period stored as integer (202507) |
| `date_computed` | Numeric (SAS date) | `DATE` | Computation timestamp as date |
| `month` | Char 7 | `VARCHAR(7)` | YYYY-MM format string |

### 3.2 Clustering Key Choices

- **CUST_ACCOUNTS**: Clustered on `customer_id` — most queries filter by customer
- **DAILY_BALANCE**: Clustered on `(date, customer_id)` — time-series queries are primary, with customer drill-down secondary
- **MONTHLY_AMB**: Clustered on `reporting_month_yyyymm` — period-level aggregation is the primary access pattern

### 3.3 Constraint Decisions

- **Primary keys**: Defined for all tables to enforce uniqueness
- **Foreign keys**: DAILY_BALANCE and MONTHLY_AMB reference CUST_ACCOUNTS(account_id)
- **CHECK constraints**: Enforce domain rules (account types, active status, date ranges, non-negative balances)
- **Note**: Snowflake enforces NOT NULL and UNIQUE but does not enforce CHECK or FK constraints — they serve as documentation and optimizer hints

### 3.4 NULL Handling in COPY INTO

The file format uses `NULL_IF = ('', 'NA', '.')` to handle three common representations of missing values:
- `''` — Empty string (SAS character missing and CSV default)
- `'NA'` — Common in R/pandas exports
- `'.'` — SAS numeric missing value representation

---

## 4. Export Function Translation Notes

### 4.1 SAS PROC EXPORT vs Python

The SAS export macros form a hierarchy:
- `%export_csv` → wraps `%export_dlm` (delimiter-based export)
- `%export_xlsx` → wraps `%export_dbms` (PROC EXPORT wrapper)
- `%export_dbms` → wraps PROC EXPORT (supports XLSX, XLS, SPSS, Stata)

In Python, these map to:
- `export_csv()` → `pd.DataFrame.to_csv()`
- `export_xlsx()` → `pd.DataFrame.to_excel()` (openpyxl engine)
- `export_dbms()` → unified function using `to_excel()`, `to_stata()`, or `pyreadstat`

### 4.2 SAS-Specific Behaviors Not Replicated

1. **`.bak` file creation**: SAS PROC EXPORT creates backup files when overwriting — Python does not
2. **Fileref allocation**: SAS uses `FILENAME` statements for file references — Python uses direct file paths
3. **LRECL (Logical Record Length)**: SAS limits output line length — pandas handles this automatically
4. **SAS format library (`work.formats`)**: Custom formats applied during export — not applicable in Python

---

## 5. Testing Strategy

Each Python function has a corresponding pytest test file:
- `tests/test_transpose.py` — 11 tests covering melt, pivot, BY groups, ID columns, sorting
- `tests/test_subset_data.py` — 12 tests covering OBS ranges, FIRSTOBS/LASTOBS, WHERE, IF, KEEP/DROP, RENAME
- `tests/test_compare.py` — 14 tests covering dataset/library comparison, fuzz factors, NaN handling, all 4 methods
- `tests/test_dedup_string.py` — 10 tests covering space/pipe delimiters, case sensitivity, column operations
- `tests/test_dedup_mstring.py` — 10 tests covering single/multiple delimiters, output delimiter rules, quoting
- `tests/test_export.py` — 16 tests covering CSV/XLSX/DBMS exports, labels, replace behavior, error handling

Total: **73+ test cases** validating functional equivalence with SAS originals.

---

## 6. Known Limitations

1. **No SAS runtime available**: Cannot execute SAS macros directly for automated comparison testing. All tests validate against manually verified expected outputs.

2. **PROC TRANSPOSE `_LABEL_`**: pandas DataFrames don't carry separate column labels. The `_LABEL_` column from PROC TRANSPOSE has no direct equivalent.

3. **SAS sort stability**: SAS PROC SORT is stable by default. pandas `sort_values()` with `kind='mergesort'` provides equivalent stability.

4. **Library-level operations**: SAS librefs provide metadata (member lists, variable attributes) via `DICTIONARY.TABLES`. Python dicts-of-DataFrames are a simpler but less feature-rich equivalent.

5. **Macro autocall**: SAS macro autocall paths allow macros to call each other transparently. In Python, we use explicit imports.

6. **Snowflake constraints**: Snowflake does not enforce CHECK or FOREIGN KEY constraints at runtime — they serve as documentation only. Application-level validation should be added for production use.
