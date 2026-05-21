# Knowledge Base — SAS-to-Snowflake Migration Validation Framework

## 1. Architecture Overview

### System Purpose
An **Agentic RAG (Retrieval-Augmented Generation)** validation framework for verifying data integrity during migrations from SAS to Snowflake. It uses LLM-based agents and data lineage graphs to identify reconciliation failures, trace them to upstream root causes, and generate executive-ready PDF reports.

### High-Level Architecture

```
┌───────────────────────────────────────────────────────────────────────────┐
│                         Streamlit Web Application                         │
│                              (app4.py)                                    │
├───────────────┬──────────────┬───────────────────┬───────────────────────┤
│  Data Loader  │  Validation  │  Lineage Engine   │   LLM Report Agent    │
│  (SAS / CSV)  │    Engine    │  (NetworkX/Pyvis) │   (Google Gemini)     │
├───────────────┼──────────────┼───────────────────┼───────────────────────┤
│ sample_data/  │ config/      │ lineage/          │ llm_agents/           │
│ *.sas7bdat    │ validations  │ *.pkl, *.json     │ agent_llm_reco.py     │
│ *.csv         │ _list.csv    │ lineage_funcs.py  │ llm_reports.py        │
└───────────────┴──────────────┴───────────────────┴───────────────────────┘
```

### Component Responsibilities

| Component | File(s) | Responsibility |
|-----------|---------|----------------|
| **Main App** | `app4.py` | Streamlit UI orchestrator; session state management; user interactions |
| **Helper Functions** | `helper_functions.py` | SAS byte decoding, validation execution engine, CSV persistence of rules |
| **LLM Recommendations** | `llm_agents/agent_llm_recommendations.py` | Uses Gemini to recommend which columns suit each validation rule |
| **LLM Reports** | `llm_agents/llm_reports.py` | Generates HTML root-cause analysis reports via Gemini |
| **Lineage Functions** | `lineage/lineage_functions.py` | Graph loading, traversal, upstream collection, Pyvis rendering |
| **Lineage Builder** | `lineage/lineage_pickel_frm_json.py` | Parses Collibra-style JSON → NetworkX DAG → pickle files |
| **SAS Lineage Extractor** | `lineage/SAS_DIS_Lineage_Generator.sas` | SAS macro to extract lineage from SAS Metadata Server |
| **Config** | `config/validation_rule_config.json`, `config/validations_list.csv` | Persisted validation rules and LLM column recommendations |
| **Sample Data** | `sample_data/` | Mock SAS (.sas7bdat) and Snowflake (.csv) datasets with scenarios |
| **Test Utilities** | `test_code/` | Data generators, API integration tests, SAS-to-CSV conversion scripts |

### Application Versions (Evolution)

| Version | File | Description |
|---------|------|-------------|
| v1 | `app.py` | Hardcoded mappings, simulated LLM, basic row/sum checks |
| v2 | `app2.py` | Intermediate iteration (not fully explored) |
| v3 | `app3.py` | Intermediate iteration (not fully explored) |
| **v4 (Current)** | `app4.py` | Full agentic RAG with lineage, upstream validation, LLM reports |

---

## 2. Data Models

### Core Domain Tables

| Table | Columns | Description |
|-------|---------|-------------|
| **CUST_ACCOUNTS** | `customer_id`, `account_id`, `account_type`, `is_active`, `start_date`, `end_date` | Customer banking accounts (savings, checking, credit) |
| **DAILY_BALANCE** | `customer_id`, `account_id`, `date`, `end_of_day_balance`, `month` | Daily end-of-day balances per account |
| **MONTHLY_AMB** | `customer_id`, `account_id`, `reporting_month_yyyymm`, `average_monthly_balance`, `date_computed` | Computed average monthly balance (target of validation) |

### Lineage Graph Structure (NetworkX DiGraph)

```
Node Types:
  - "table" : Data assets (e.g., CUST_ACCOUNTS, MONTHLY_AMB)
  - "job"   : Transformation logic (e.g., JOB03_CALC_AMB)

Edge Pattern:
  table → job → table  (source consumed by job, job produces target)

Job Node Attributes:
  - code: str       → path to source code file
  - highlights: list → code snippet metadata for root cause display
```

### Validation Rule Schema

```json
{
  "rule_id": 1,
  "table": "MONTHLY_AMB",
  "rule": "Row Count | Sum Amount | Distinct Count | Uniqueness | Not Null | Row Hash",
  "column": "column_name | NA",
  "hash_df": "path_to_hash_csv | NA",
  "code": ""
}
```

### LLM Column Recommendation Cache

```json
{
  "table": "MONTHLY_AMB",
  "validation": "sum_amount",
  "recommended_columns": ["average_monthly_balance"]
}
```

---

## 3. API Surface Map

This application has **no REST API** — it is a Streamlit single-page application with interactive UI controls. The "API surface" is the set of user interactions:

### User Interface Interactions

| Action | UI Element | Effect |
|--------|-----------|--------|
| Upload SAS Dataset | Sidebar file uploader | Loads `.sas7bdat` file, auto-loads matching Snowflake CSV |
| Select Environment | Sidebar radio buttons | Switches between Production/Integration/Dev scenarios |
| Select Validation Type | Dropdown | Choose from Row Count, Sum Amount, Distinct Count, Uniqueness, Not Null, Row Hash |
| Select Column (AI) | Dropdown | Shows LLM-recommended columns for the selected rule |
| Select Column (Manual) | Dropdown | Shows all dataset columns for manual override |
| Add Validation | Button | Appends rule to session validation list |
| Delete Validations | Multi-select + button | Removes selected rules |
| Run All Validations | Button | Executes all configured rules against SAS/SF datasets |
| Check Upstream Dependencies | Button | Recursively validates upstream lineage tables |
| Generate Summary Report | Button | Calls LLM for root-cause analysis, generates PDF |
| Download PDF | Floating button | Client-side download of generated report |
| Reset App | Sidebar button | Clears all session state |

### Internal Function Interfaces

| Function | Module | Signature | Purpose |
|----------|--------|-----------|---------|
| `load_datasets` | `app4.py` | `(file_name, platform, qualified=True) → DataFrame` | Load SAS/CSV data |
| `decode_value` | `helper_functions.py` | `(x) → str` | Decode SAS byte values |
| `validate_datasets` | `helper_functions.py` | `(validations_list, sas_df, sas_name, sf_df, sf_name) → (bool, DataFrame)` | Execute validation rules |
| `suggest_columns_for_rule` | `helper_functions.py` | `(table_name, rule, df, config) → (bool, config, list)` | LLM column recommendations |
| `load_validations_from_csv` | `helper_functions.py` | `(sas_table_name) → list[dict]` | Load persisted rules |
| `update_validations_in_csv` | `helper_functions.py` | `(sas_table_name, validations_list) → None` | Save rules to CSV |
| `agent_get_col_reco` | `llm_agents/agent_llm_recommendations.py` | `(rule, df) → list[str]` | Gemini column recommendation |
| `generate_llm_summary` | `llm_agents/llm_reports.py` | `(upstream_tables, error_tables, results, sas_pkl, sf_pkl) → str` | Generate HTML report |
| `generate_lineage_graph` | `lineage/lineage_functions.py` | `(pickle, table, error_tables) → str` | Render Pyvis HTML |
| `collect_upstream_tables` | `lineage/lineage_functions.py` | `(pickle, start_table) → list[dict]` | DFS upstream traversal |
| `collect_direct_target_jobs` | `lineage/lineage_functions.py` | `(pickle, target_table) → list[dict]` | Get jobs feeding a table |
| `build_DAG` | `lineage/lineage_pickel_frm_json.py` | `(lineage_data) → nx.DiGraph` | Build graph from JSON |

---

## 4. Business Logic Inventory

### Validation Rules Engine

The core business logic validates data integrity across SAS and Snowflake by running parallel checks:

| Rule | Logic | Pass Criteria |
|------|-------|---------------|
| **Row Count** | `len(sas_df) == len(sf_df)` | Exact match |
| **Sum Amount** | `sas_df[col].sum() == sf_df[col].sum()` | Difference < 0.01 |
| **Distinct Count** | `sas_df[col].nunique() == sf_df[col].nunique()` | Exact match |
| **Uniqueness** | `sas_df[col].is_unique and sf_df[col].is_unique` | Both unique |
| **Not Null** | `sas_df[col].isna().sum() == sf_df[col].isna().sum() == 0` | Zero nulls in both |
| **Row Hash** | `hash_df.equals(sf_df)` | DataFrame equality |

### Upstream Dependency Validation Flow

1. If primary table fails validation → collect upstream tables from lineage graph
2. Sort upstream tables by rank (distance from target)
3. For each upstream table: load SAS + SF data, run same validations
4. Accumulate error tables (tables with failures)
5. Re-render lineage graph highlighting error nodes in red

### LLM-Powered Features

1. **Column Recommendations**: Given a validation rule and sample data, Gemini recommends suitable columns
2. **Root Cause Analysis**: Given error tables + transformation job metadata + validation results → generates executive HTML report with Scope, Findings, Root Cause, and Recommendations sections

### Data Scenarios (Testing Environments)

| Scenario | Path | Purpose |
|----------|------|---------|
| Production (Scenario 1) | `./sample_data/` | Baseline — SAS and SF data match |
| Integration Test (Scenario 2) | `./sample_data/Scenario1/` | Controlled discrepancies |
| Development (Scenario 3) | `./sample_data/Scenario2/` | Additional failure scenarios |

---

## 5. Integration Points

### External Services

| Service | Usage | Configuration |
|---------|-------|---------------|
| **Google Gemini API** | LLM for column recommendations + report generation | `GEMINI_API_KEY` environment variable |
| **Hugging Face Inference** | Alternative LLM backend (commented out, previously used) | `HUGGINGFACE_TOKEN` environment variable |
| **SAS OnDemand for Academics** | Source platform for SAS datasets (manual) | Credentials in README |

### Data Sources

| Source | Format | Loader |
|--------|--------|--------|
| SAS Legacy Files | `.sas7bdat` | `pandas.read_sas()` with byte decoding |
| Snowflake Export | `.csv` | `pandas.read_csv()` |
| Lineage Metadata | `.json` (Collibra-style) | `json.load()` → NetworkX DAG |
| Lineage Graphs | `.pkl` (pickled NetworkX) | `pickle.load()` |

### Libraries & Dependencies

| Library | Version | Purpose |
|---------|---------|---------|
| `streamlit` | Latest | Web UI framework |
| `pandas` | Latest | Data manipulation and validation |
| `networkx` | Latest | Directed graph for lineage |
| `pyvis` | Latest | Interactive graph visualization |
| `sas7bdat` | Latest | SAS file format support |
| `google-generativeai` | Latest | Gemini LLM API client |
| `weasyprint` | Latest | HTML-to-PDF conversion |
| `beautifulsoup4` | Latest | HTML parsing/cleaning for Pyvis output |
| `numpy` | Latest | Numeric operations |
| `huggingface_hub` | Latest | Alternative LLM provider (inactive) |

---

## 6. Build & Deployment Summary

### Project Structure

```
uc-data-migration-sas-to-snowflake/
├── app4.py                          # Main Streamlit app (current version)
├── app.py, app2.py, app3.py         # Historical versions
├── helper_functions.py              # Core validation logic
├── __init__.py                      # Package marker
├── .streamlit/config.toml           # Theme configuration (dark mode)
├── .gitignore                       # Standard Python gitignore
├── README.md                        # Basic project notes
├── Prompt-Collibra Style Lineage JSON.txt  # LLM prompt template for lineage
├── config/
│   ├── validation_rule_config.json  # LLM recommendation cache
│   └── validations_list.csv         # Persisted validation rules
├── lineage/
│   ├── lineage_functions.py         # Graph operations
│   ├── lineage_pickel_frm_json.py   # JSON → pickle builder
│   ├── SAS_lineage.json             # SAS lineage metadata
│   ├── SF_lineage.json              # Snowflake lineage metadata
│   ├── SAS_lineage_graph.pkl        # Pre-built SAS DAG
│   ├── SF_lineage_graph.pkl         # Pre-built Snowflake DAG
│   ├── SAS_DIS_Lineage_Generator.sas # SAS metadata extraction macro
│   └── __init__.py
├── llm_agents/
│   ├── agent_llm_recommendations.py # Gemini column recommender
│   ├── llm_reports.py               # Gemini report generator
│   └── __init__.py
├── sample_data/
│   ├── *.sas7bdat, *.csv            # Baseline datasets
│   ├── Scenario1/                   # Integration test data
│   └── Scenario2/                   # Development test data
├── source_codes/                    # Simulated SAS ETL scripts (referenced by lineage)
└── test_code/
    ├── create_sample_data.py        # Data generator from CSV
    ├── synthetic_data.py            # Full synthetic data generator
    ├── SAS_to_CSV.py                # SAS format converter
    ├── test_graph_retrival.py       # Lineage graph test utility
    ├── test_llama1_api.py           # Hugging Face API test
    └── test_llama2_api.py           # Hugging Face API test (v2)
```

### Running the Application

```bash
# Set required environment variable
export GEMINI_API_KEY=<your-key>

# Launch Streamlit
streamlit run app4.py --server.port 8501 --server.headless true
```

### No CI/CD Pipeline

- No `requirements.txt`, `pyproject.toml`, or `setup.py`
- No Docker configuration
- No CI/CD workflow files (GitHub Actions, etc.)
- Dependencies inferred from imports:
  ```
  streamlit pandas networkx pyvis sas7bdat google-generativeai
  numpy beautifulsoup4 weasyprint huggingface_hub
  ```

### Configuration

- **Streamlit Theme**: `.streamlit/config.toml` — dark theme with blue accent (`#1ea3d7`)
- **Lineage Data**: Pre-built pickle graphs from Collibra-style JSON
- **Validation Config**: JSON + CSV files in `config/` directory
