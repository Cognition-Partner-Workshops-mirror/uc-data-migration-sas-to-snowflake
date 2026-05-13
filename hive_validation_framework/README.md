# Hive Validation Framework

Enterprise-grade automation framework for validating Hive table migrations. Compares source and target tables across record counts, key-level matching, and column-level data accuracy, with Excel mismatch reports and production-ready logging.

## Architecture

```
run_validation.sh → main.py → Config Reader → Beeline Executor → Validators → Report Generator
                                                     ↓
                                              Retry Handler
```

## Folder Structure

```
hive_validation_framework/
├── config/
│   └── config.yaml              # All validation parameters and connection settings
├── sql/
│   ├── record_count.sql         # Template: source vs target row counts
│   ├── key_level_mismatch.sql   # Template: orphan records by primary key
│   └── column_level_mismatch.sql # Template: column value differences
├── src/
│   ├── __init__.py
│   ├── config_reader.py         # YAML config loader with env var resolution
│   ├── beeline_executor.py      # Beeline CLI wrapper with subprocess execution
│   ├── retry_handler.py         # Exponential backoff retry logic
│   ├── logger_setup.py          # Rotating file + console logging
│   ├── report_generator.py      # Excel report generation (openpyxl/pandas)
│   └── validators/
│       ├── __init__.py
│       ├── record_count_validator.py   # Step 1: Count comparison
│       ├── key_level_validator.py      # Step 2: Key existence check
│       └── column_level_validator.py   # Step 3: Value-level comparison
├── logs/                        # Generated log files (gitignored content)
├── reports/                     # Generated Excel reports (gitignored content)
├── run_validation.sh            # Shell entry point (Autosys/cron compatible)
├── main.py                      # Python orchestrator
├── requirements.txt             # Python dependencies
└── README.md
```

## Prerequisites

- **Linux server** with Beeline CLI installed and configured
- **Python 3.8+** with pip
- **Hive access** through HiveServer2 (Kerberos or LDAP authentication)
- **Network connectivity** to Hive cluster

## Installation

```bash
# Clone or copy framework to target server
cd /path/to/hive_validation_framework

# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt

# Make shell script executable
chmod +x run_validation.sh
```

## Configuration

Edit `config/config.yaml` to define:

1. **Beeline connection** - JDBC URL, auth method, timeouts
2. **Validation pairs** - Source/target tables with key and comparison columns
3. **Retry settings** - Max retries, backoff, retryable error patterns
4. **Logging** - Level, rotation, file naming
5. **Reporting** - Output directory, row limits, formatting

### Environment Variables

The framework resolves `${VAR}` and `${VAR:-default}` placeholders in config.yaml at runtime. Required variables:

| Variable | Description | Example |
|----------|-------------|---------|
| `HIVE_HOST` | HiveServer2 hostname | `hive-server.corp.com` |
| `HIVE_PORT` | HiveServer2 port | `10000` |
| `HIVE_DATABASE` | Default database | `production_db` |
| `HIVE_PRINCIPAL` | Hive service principal | `hive/_HOST@REALM` |
| `KERBEROS_PRINCIPAL` | User Kerberos principal | `svc_validation@REALM` |
| `RUN_DATE` | Date for incremental filters | `2024-01-15` |

## Usage

### Run All Validations

```bash
# Set required environment variables
export HIVE_HOST=hive-server.corp.com
export HIVE_PORT=10000
export HIVE_DATABASE=default
export RUN_DATE=$(date +%Y-%m-%d)

# Execute via shell script (recommended for Autosys)
./run_validation.sh

# Or directly via Python
python main.py --config config/config.yaml
```

### Run Specific Validation

```bash
./run_validation.sh customer_table_validation

# Or via Python
python main.py --config config/config.yaml --validation customer_table_validation
```

### Override Log Level

```bash
python main.py --config config/config.yaml --log-level DEBUG
```

## Validation Types

### 1. Record Count Validation
Compares total row counts between source and target tables. Reports absolute difference and percentage.

### 2. Key-Level Validation
Identifies orphan records using primary key columns:
- **Source-only**: Records in source missing from target
- **Target-only**: Records in target missing from source

### 3. Column-Level Validation
For records matched by key, compares individual column values:
- Supports case-insensitive comparison
- NULL-safe comparisons using COALESCE
- Reports per-column mismatch counts

## Output

### Excel Reports
Generated in `reports/` directory with sheets:
- **Summary** - Overall pass/fail with counts
- **Record_Counts** - Source vs target row counts
- **Source_Only** - Orphan source records (key values)
- **Target_Only** - Orphan target records (key values)
- **Column_Mismatches** - Detailed value differences
- **Column_Summary** - Per-column mismatch counts

### Logs
Generated in `logs/` directory:
- Rotating file handler with configurable size limits
- Timestamped entries with module name and level
- Console output mirrors file output for real-time monitoring

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | All validations PASSED |
| 1 | One or more validations FAILED (data mismatches found) |
| 2 | Execution ERROR (config issues, connection failures) |

## Autosys Integration

Example Autosys JIL:

```
insert_job: HIVE_VALIDATION_DAILY
job_type: CMD
command: /opt/validation/hive_validation_framework/run_validation.sh
machine: linux-server-01
owner: svc_validation
std_out_file: /opt/validation/logs/autosys_stdout.log
std_err_file: /opt/validation/logs/autosys_stderr.log
date_conditions: 1
days_of_week: mo,tu,we,th,fr
start_times: "06:00"
alarm_if_fail: 1
```

## Security

- **No hardcoded credentials** - All secrets resolved from environment variables
- **Kerberos support** - Uses keytab-based authentication
- **LDAP support** - Credentials from `HIVE_LDAP_USER` / `HIVE_LDAP_PASSWORD` env vars
- **No secrets in logs** - Connection strings are sanitized in log output

## Extending the Framework

### Adding New Validators
1. Create a new class in `src/validators/`
2. Implement a `validate(validation_config)` method
3. Add corresponding SQL template in `sql/`
4. Register in `main.py` orchestration flow

### Adding New SQL Templates
1. Add `.sql` file in `sql/` directory
2. Use `{placeholder}` syntax for runtime substitution
3. Reference from the appropriate validator module
