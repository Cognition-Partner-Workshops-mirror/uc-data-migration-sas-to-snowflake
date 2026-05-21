# Remediation Roadmap — SAS-to-Snowflake Migration Validation Framework

## Phasing Strategy

- **Phase 1 (Quick Wins)**: High severity + Small effort — immediate improvements with minimal risk
- **Phase 2 (Important)**: High severity + Medium effort — structural improvements for production readiness
- **Phase 3 (Polish)**: Medium/Low severity — code quality and operational excellence

---

## Phase 1 — Quick Wins (1–2 days each)

### 1.1 Remove Credentials from README

**Gap**: 4.1 — SAS OnDemand username/password in plain text  
**Severity**: Critical | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, remove the SAS OnDemand
credentials (username, password) from README.md. Replace them with placeholder
text instructing users to set up their own accounts at
https://welcome.oda.sas.com/. Commit the change with message
'security: remove hardcoded credentials from README'."
```

---

### 1.2 Add requirements.txt

**Gap**: 1.1 — No dependency manifest  
**Severity**: Critical | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, create a requirements.txt
file at the project root with pinned versions for all dependencies used in the
codebase: streamlit, pandas, networkx, pyvis, sas7bdat,
google-generativeai, numpy, beautifulsoup4, weasyprint, huggingface_hub,
openpyxl. Determine appropriate version pins by checking currently installed
versions. Also create a dev-requirements.txt with pytest, pytest-mock, and
ruff for development."
```

---

### 1.3 Fix Hard Crash on Missing API Key

**Gap**: 2.6 — App cannot start without GEMINI_API_KEY  
**Severity**: Critical | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, refactor
llm_agents/agent_llm_recommendations.py and llm_agents/llm_reports.py to
use lazy initialization of the Gemini client. Instead of raising ValueError
at import time when GEMINI_API_KEY is missing, defer the check to when an
LLM function is actually called. Show a Streamlit warning if the key is
missing when a user tries to use LLM features. The app should still start
and allow non-LLM validations (Row Count, Sum Amount, etc.) to work
without the API key."
```

---

### 1.4 Fix Copy-Paste Bug in Validation Error Labels

**Gap**: 2.5 — Wrong test name in error results  
**Severity**: High | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, fix the copy-paste bug in
helper_functions.py where the 'NOT EXECUTED-COL DO NOT EXIST' results always
use 'Sum' as the Test name regardless of the actual rule. Fix lines where
Distinct Count, Uniqueness, and Not Null rules incorrectly report 'Sum' in
the results dictionary. Each rule's fallback result should use its own rule
name as the 'Test' value."
```

---

### 1.5 Add Structured Logging

**Gap**: 6.1 — Only print() statements  
**Severity**: High | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, replace all print()
statements with Python's logging module. Create a logging configuration at
the top of app4.py that sets up a StreamHandler with format:
'%(asctime)s %(levelname)s %(name)s %(message)s'. Use appropriate log levels:
DEBUG for 'Debug>>' prints, INFO for success messages, WARNING for skipped
operations, ERROR for failures. Remove all commented-out debug prints."
```

---

### 1.6 Add Retry Logic for LLM Calls

**Gap**: 7.1, 7.2 — No retry, no timeout  
**Severity**: High | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, add retry logic with
exponential backoff to both LLM call sites:
llm_agents/agent_llm_recommendations.py (agent_get_col_reco function) and
llm_agents/llm_reports.py (generate_llm_summary function). Use tenacity
library with max 3 retries, wait_exponential(multiplier=1, min=2, max=10),
and a 30-second timeout per call. Add tenacity to requirements.txt. If all
retries fail, return a user-friendly error message instead of crashing."
```

---

### 1.7 Remove Dead Code

**Gap**: 1.2, 1.6, 1.8 — Obsolete files, deprecated functions, commented code  
**Severity**: Low | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake:
1. Delete app.py, app2.py, app3.py (obsolete app versions)
2. Remove the DEPRECIATED_suggest_columns_for_rule and
   DEPRECIATED_update_validations_in_csv functions from helper_functions.py
3. Remove large blocks of commented-out code in app4.py and
   lineage/lineage_functions.py (keep only TODO comments that indicate
   future work)
Commit with message 'chore: remove dead code and obsolete app versions'."
```

---

### 1.8 Add LLM Fallback for Column Recommendations

**Gap**: 7.4 — No fallback when Gemini fails  
**Severity**: Medium | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, in
helper_functions.py, when suggest_columns_for_rule receives an empty list
from the LLM agent (indicating failure), fall back to the rule-based
heuristic logic from the existing DEPRECIATED_suggest_columns_for_rule
function. Extract that heuristic into a private function
_fallback_column_suggestions(rule, df) and call it when the LLM returns
empty. Log a warning when falling back."
```

---

## Phase 2 — Important (3–5 days each)

### 2.1 Create Unit Test Suite

**Gap**: 3.1, 3.2 — No automated tests  
**Severity**: Critical | **Effort**: Large

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, create a comprehensive
pytest test suite:

1. Create tests/ directory with conftest.py containing fixtures for:
   - Sample SAS DataFrame (using sample_data/MONTHLY_AMB.sas7bdat)
   - Sample SF DataFrame (using sample_data/MONTHLY_AMB.csv)
   - Mock validation rules list

2. Create tests/test_helper_functions.py with tests for:
   - decode_value: bytes, bytearray, list of ints, plain strings
   - validate_datasets: each rule type (Row Count, Sum Amount, Distinct
     Count, Uniqueness, Not Null, Row Hash) with pass and fail cases
   - load_validations_from_csv and update_validations_in_csv

3. Create tests/test_lineage_functions.py with tests for:
   - load_lineage_graph: valid pickle, missing file, empty graph
   - collect_upstream_tables: known table, unknown table
   - collect_direct_target_jobs: table with jobs, table without

4. Create tests/test_llm_agents.py with mocked Gemini calls:
   - agent_get_col_reco: mock successful response, mock failure
   - generate_llm_summary: mock response, verify HTML output

Add a pytest.ini or pyproject.toml [tool.pytest] section. Ensure all tests
pass with: pytest tests/ -v"
```

---

### 2.2 Refactor app4.py into Modular Architecture

**Gap**: 1.3, 1.4, 5.2 — Monolithic file, no separation  
**Severity**: High | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, refactor app4.py into a
clean module structure:

1. Create src/ package with:
   - src/data_loader.py: load_datasets function, SAS/CSV loading
   - src/validation_engine.py: validate_datasets, all rule implementations
   - src/config_manager.py: load/save validation configs (JSON + CSV)
   - src/report_generator.py: PDF generation, HTML styling
   - src/session_manager.py: Streamlit session state initialization

2. Keep app4.py as a thin Streamlit UI orchestrator that imports from src/

3. Move all constants (file paths, rule names) to src/constants.py

4. Update all imports accordingly.

5. Ensure the app still runs correctly: streamlit run app4.py

Do not change any business logic — this is a pure structural refactor."
```

---

### 2.3 Add Input Validation and Schema Checks

**Gap**: 2.3, 4.3 — No validation on uploads  
**Severity**: High | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, add input validation for
file uploads in app4.py:

1. Add file size limits (max 100MB for SAS, max 50MB for CSV)
2. After loading a DataFrame, validate it has at least 1 row and 1 column
3. For SAS files, verify the file actually has sas7bdat magic bytes
4. For validation rule configuration: validate JSON schema using jsonschema
5. Add a schema definition file: config/schemas/validation_rule_schema.json
6. When loading lineage pickles, catch UnpicklingError and show user-friendly
   error message instead of crashing

Show Streamlit error messages for each validation failure. Do not crash the
application."
```

---

### 2.4 Add Audit Trail and Validation History

**Gap**: 6.4, 5.4 — No audit, no versioning  
**Severity**: High | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, add an audit trail system:

1. Create src/audit.py with functions to log validation events to a
   SQLite database (audit.db):
   - log_validation_run(table_name, rules, results, timestamp, user)
   - log_rule_change(table_name, action, rule_details, timestamp)
   - log_report_generation(table_name, report_type, timestamp)

2. Add a 'Validation History' tab in the Streamlit sidebar that shows
   recent validation runs with their results

3. Store validation config changes with timestamps so rule evolution
   can be tracked

4. Add sqlite3 to requirements.txt (it's stdlib, but document it)"
```

---

### 2.5 Add Concurrency-Safe Config Persistence

**Gap**: 7.6 — File-based config corruption with concurrent users  
**Severity**: High | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, replace the direct
CSV/JSON file writes in helper_functions.py with a thread-safe approach:

1. Use filelock library to add file locking around all reads/writes to
   config/validations_list.csv and config/validation_rule_config.json
2. Add atomic write pattern: write to temp file, then os.replace() to
   target path
3. Add filelock to requirements.txt
4. Add tests verifying concurrent access doesn't corrupt files"
```

---

### 2.6 Replace Pickle with Safer Serialization

**Gap**: 4.4 — Unsafe pickle deserialization  
**Severity**: High | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, replace pickle-based
lineage graph persistence with a safer format:

1. Create lineage/graph_serializer.py with functions:
   - save_graph(G: nx.DiGraph, path: str) — serialize to JSON (node-link format)
   - load_graph(path: str) -> nx.DiGraph — deserialize from JSON

2. Use networkx.readwrite.json_graph.node_link_data/node_link_graph

3. Convert existing .pkl files to .json using a migration script:
   lineage/migrate_pkl_to_json.py

4. Update lineage/lineage_functions.py to use the new JSON format

5. Keep .pkl support for backward compatibility with a deprecation warning

6. Update lineage/lineage_pickel_frm_json.py to output JSON instead of pkl"
```

---

### 2.7 Add Integration Tests with Scenarios

**Gap**: 3.3, 3.6 — No integration or regression tests  
**Severity**: High | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, create integration tests
that verify the complete validation workflow using existing sample data:

1. Create tests/test_integration.py with tests for each scenario:
   - test_scenario1_production_no_failures: Load MONTHLY_AMB from
     sample_data/, verify Row Count passes
   - test_scenario2_with_failures: Load from Scenario1/, verify expected
     failures are detected
   - test_upstream_traversal: Verify collect_upstream_tables returns
     correct ranked list for MONTHLY_AMB

2. Create tests/test_lineage_integration.py:
   - test_sas_lineage_graph_structure: Verify node/edge counts
   - test_sf_lineage_graph_structure: Verify node/edge counts
   - test_job_collection_for_monthly_amb: Verify JOB03_CALC_AMB found

3. Use pytest fixtures to avoid hardcoded paths. Mark slow tests with
   @pytest.mark.slow"
```

---

## Phase 3 — Polish (1–2 weeks)

### 3.1 Add CLI Interface

**Gap**: 5.1 — No programmatic API  
**Severity**: High | **Effort**: Large

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, add a CLI interface using
Click or Typer:

1. Create src/cli.py with commands:
   - validate: Run validations headlessly (input: SAS file, SF CSV, rules)
   - report: Generate PDF report from validation results
   - lineage: Display or export lineage graph for a table

2. Example usage:
   python -m src.cli validate --sas sample_data/MONTHLY_AMB.sas7bdat \
     --sf sample_data/MONTHLY_AMB.csv --rules config/validations_list.csv

3. Output results as JSON to stdout for automation pipelines

4. Add typer to requirements.txt"
```

---

### 3.2 Add Docker Support

**Gap**: No containerization  
**Severity**: Medium | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, add Docker support:

1. Create a Dockerfile:
   - Base: python:3.11-slim
   - Install system deps for weasyprint (libpango, libcairo, etc.)
   - Copy requirements.txt and install
   - Copy application code
   - Expose port 8501
   - CMD: streamlit run app4.py --server.port 8501 --server.headless true

2. Create docker-compose.yml with the app service and environment
   variable for GEMINI_API_KEY

3. Create .dockerignore excluding .git, __pycache__, *.pkl, test_code/

4. Add a 'Docker' section to README.md with build and run instructions"
```

---

### 3.3 Add Metrics and LLM Observability

**Gap**: 6.3, 6.6 — No metrics, no LLM tracking  
**Severity**: Medium | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, add observability:

1. Create src/metrics.py with a simple metrics collector:
   - Track: validation_runs_total, validation_failures_total,
     llm_calls_total, llm_latency_seconds, llm_errors_total
   - Store in a local JSON metrics file (metrics/app_metrics.json)

2. Wrap LLM calls to record:
   - Request timestamp, model used, prompt token estimate, response time
   - Store in metrics/llm_calls.jsonl (append-only log)

3. Add a 'Metrics' page in Streamlit sidebar showing:
   - Total validations run today
   - LLM average response time
   - Error rate

4. Log all metrics with structured logging (JSON format)"
```

---

### 3.4 Add Proper Configuration Management

**Gap**: 1.7, 7.5 — Relative paths, session fragility  
**Severity**: Medium | **Effort**: Medium

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, add proper configuration:

1. Create config/app_config.yaml with all configurable values:
   - data_paths: sas_base, sf_base, lineage_dir
   - llm: model_name, max_tokens, temperature, timeout, max_retries
   - ui: page_title, theme
   - validation: tolerance (for Sum Amount), max_file_size_mb

2. Create src/config.py that loads config with pydantic-settings:
   - Environment variables override YAML values
   - Validate all paths exist at startup

3. Replace all hardcoded paths and magic numbers in app4.py with
   config references

4. Add pydantic and pyyaml to requirements.txt"
```

---

### 3.5 Add Code Quality Tooling

**Gap**: No linting/formatting standards  
**Severity**: Medium | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, set up code quality tools:

1. Create pyproject.toml with:
   - [tool.ruff] configuration (line-length=120, select common rules)
   - [tool.pytest.ini_options] testpaths = ['tests']
   - [tool.mypy] basic type checking configuration

2. Create .pre-commit-config.yaml with:
   - ruff (lint + format)
   - mypy (type check)
   - check-yaml, check-json, trailing-whitespace

3. Run ruff format on all .py files and fix any auto-fixable lint issues

4. Add pre-commit to dev-requirements.txt

5. Document in README: 'Run pre-commit install after cloning'"
```

---

### 3.6 Improve README Documentation

**Gap**: README is minimal and contains credentials  
**Severity**: Medium | **Effort**: Small

```
Devin Prompt:
"In the repo uc-data-migration-sas-to-snowflake, rewrite README.md to be
a comprehensive project guide:

1. Project title and one-paragraph description
2. Architecture diagram (ASCII or Mermaid)
3. Prerequisites: Python 3.11+, GEMINI_API_KEY
4. Quick Start: pip install -r requirements.txt && streamlit run app4.py
5. Usage Guide: How to upload data, configure validations, interpret results
6. Development: How to run tests, lint, contribute
7. Configuration: Environment variables and config files
8. Project Structure: Directory tree with descriptions
9. License section (if applicable)

Remove all SAS OnDemand credentials and personal information."
```

---

## Priority Matrix

```
                    Small Effort          Medium Effort         Large Effort
                ┌─────────────────┬──────────────────────┬─────────────────────┐
Critical        │ 1.1 requirements│                      │ 2.1 Test suite      │
                │ 1.3 Fix API key │                      │                     │
                │ 1.1 Credentials │                      │                     │
                ├─────────────────┼──────────────────────┼─────────────────────┤
High            │ 1.4 Bug fix     │ 2.2 Refactor app4    │ 3.1 CLI interface   │
                │ 1.5 Logging     │ 2.3 Input validation │                     │
                │ 1.6 LLM retry   │ 2.4 Audit trail      │                     │
                │                 │ 2.5 Concurrency      │                     │
                │                 │ 2.6 Replace pickle   │                     │
                │                 │ 2.7 Integration tests│                     │
                ├─────────────────┼──────────────────────┼─────────────────────┤
Medium/Low      │ 1.7 Dead code   │ 3.2 Docker           │                     │
                │ 1.8 Fallback    │ 3.3 Metrics          │                     │
                │ 3.5 Code quality│ 3.4 Config mgmt      │                     │
                │ 3.6 README      │                      │                     │
                └─────────────────┴──────────────────────┴─────────────────────┘
```

---

## Execution Timeline

| Week | Items | Outcome |
|------|-------|---------|
| Week 1 | Phase 1 (all 8 items) | Security fixed, app stability improved, basic tooling |
| Week 2–3 | Phase 2.1, 2.2, 2.3 | Test coverage, clean architecture, input safety |
| Week 3–4 | Phase 2.4, 2.5, 2.6, 2.7 | Audit trail, concurrency, security, integration tests |
| Week 5–6 | Phase 3 (all items) | Production-ready with CLI, Docker, metrics, docs |
