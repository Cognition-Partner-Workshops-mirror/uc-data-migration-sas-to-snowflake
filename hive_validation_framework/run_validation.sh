#!/bin/bash
# ============================================================================
# Hive Validation Framework - Shell Runner Script
# ============================================================================
# This script serves as the entry point for executing the validation framework.
# Designed to be scheduled via Autosys or cron for automated execution.
#
# Usage:
#   ./run_validation.sh                          # Run all validations
#   ./run_validation.sh customer_table_validation # Run specific validation
#   ./run_validation.sh --config /path/to/config.yaml
#
# Environment Variables (must be set before execution):
#   HIVE_HOST            - HiveServer2 hostname
#   HIVE_PORT            - HiveServer2 port (default: 10000)
#   HIVE_DATABASE        - Default Hive database
#   HIVE_PRINCIPAL       - Hive Kerberos principal
#   KERBEROS_PRINCIPAL   - User's Kerberos principal
#   RUN_DATE             - Date parameter for incremental validations
#   START_DATE           - Start date for range-based filters (optional)
#   END_DATE             - End date for range-based filters (optional)
# ============================================================================

set -euo pipefail

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------

# Determine script directory (framework root)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Default configuration file path
CONFIG_FILE="${SCRIPT_DIR}/config/config.yaml"

# Python interpreter path (use virtual environment if available)
if [ -f "${SCRIPT_DIR}/venv/bin/python" ]; then
    PYTHON_BIN="${SCRIPT_DIR}/venv/bin/python"
else
    PYTHON_BIN="$(which python3 2>/dev/null || which python)"
fi

# Log file for shell-level output
SHELL_LOG_DIR="${SCRIPT_DIR}/logs"
SHELL_LOG_FILE="${SHELL_LOG_DIR}/run_validation_$(date +%Y%m%d_%H%M%S).log"

# --------------------------------------------------------------------------
# Functions
# --------------------------------------------------------------------------

log_message() {
    # Logs a timestamped message to both stdout and shell log file
    local level="$1"
    shift
    local message="$*"
    local timestamp
    timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[${timestamp}] [${level}] ${message}" | tee -a "${SHELL_LOG_FILE}"
}

check_prerequisites() {
    # Validates that required tools and environment variables are available
    log_message "INFO" "Checking prerequisites..."

    # Check Python is available
    if [ ! -x "${PYTHON_BIN}" ]; then
        log_message "ERROR" "Python interpreter not found at: ${PYTHON_BIN}"
        exit 1
    fi
    log_message "INFO" "Python: ${PYTHON_BIN} ($(${PYTHON_BIN} --version 2>&1))"

    # Check config file exists
    if [ ! -f "${CONFIG_FILE}" ]; then
        log_message "ERROR" "Configuration file not found: ${CONFIG_FILE}"
        exit 1
    fi
    log_message "INFO" "Config: ${CONFIG_FILE}"

    # Validate required environment variables are set
    local required_vars=("HIVE_HOST" "HIVE_PORT" "HIVE_DATABASE")
    for var in "${required_vars[@]}"; do
        if [ -z "${!var:-}" ]; then
            log_message "WARNING" "Environment variable ${var} is not set"
        fi
    done

    # Check Kerberos ticket if using Kerberos authentication
    if command -v klist &>/dev/null; then
        if klist -s 2>/dev/null; then
            log_message "INFO" "Kerberos ticket is valid"
        else
            log_message "WARNING" "No valid Kerberos ticket found. Attempting kinit..."
            if [ -n "${KERBEROS_PRINCIPAL:-}" ] && [ -f "${KEYTAB_PATH:-/dev/null}" ]; then
                kinit -kt "${KEYTAB_PATH}" "${KERBEROS_PRINCIPAL}" 2>&1 | tee -a "${SHELL_LOG_FILE}"
                if [ $? -eq 0 ]; then
                    log_message "INFO" "Kerberos authentication successful"
                else
                    log_message "ERROR" "Kerberos authentication failed"
                    exit 1
                fi
            else
                log_message "WARNING" "Cannot perform kinit - KERBEROS_PRINCIPAL or KEYTAB_PATH not set"
            fi
        fi
    fi

    log_message "INFO" "Prerequisites check completed"
}

run_validation() {
    # Executes the Python validation framework
    local validation_name="${1:-}"
    local extra_args=""

    if [ -n "${validation_name}" ] && [[ "${validation_name}" != --* ]]; then
        extra_args="--validation ${validation_name}"
    fi

    log_message "INFO" "Starting Hive Validation Framework"
    log_message "INFO" "Working directory: ${SCRIPT_DIR}"
    log_message "INFO" "Validation: ${validation_name:-ALL}"

    # Change to framework directory for relative path resolution
    cd "${SCRIPT_DIR}"

    # Execute the Python main module
    ${PYTHON_BIN} -m main \
        --config "${CONFIG_FILE}" \
        ${extra_args} \
        2>&1 | tee -a "${SHELL_LOG_FILE}"

    local exit_code=${PIPESTATUS[0]}

    return ${exit_code}
}

# --------------------------------------------------------------------------
# Main Execution
# --------------------------------------------------------------------------

main() {
    # Parse command-line arguments
    local config_override=""
    local validation_name=""

    while [[ $# -gt 0 ]]; do
        case $1 in
            --config)
                CONFIG_FILE="$2"
                shift 2
                ;;
            --help|-h)
                echo "Usage: $0 [OPTIONS] [VALIDATION_NAME]"
                echo ""
                echo "Options:"
                echo "  --config PATH    Path to config.yaml (default: config/config.yaml)"
                echo "  --help, -h       Show this help message"
                echo ""
                echo "Arguments:"
                echo "  VALIDATION_NAME  Name of specific validation to run (optional)"
                echo ""
                echo "Environment Variables:"
                echo "  HIVE_HOST, HIVE_PORT, HIVE_DATABASE, HIVE_PRINCIPAL,"
                echo "  KERBEROS_PRINCIPAL, RUN_DATE, START_DATE, END_DATE"
                exit 0
                ;;
            *)
                validation_name="$1"
                shift
                ;;
        esac
    done

    # Create log directory
    mkdir -p "${SHELL_LOG_DIR}"

    log_message "INFO" "=============================================="
    log_message "INFO" "Hive Validation Framework - Shell Runner"
    log_message "INFO" "=============================================="
    log_message "INFO" "Run started at: $(date '+%Y-%m-%d %H:%M:%S')"
    log_message "INFO" "Hostname: $(hostname)"
    log_message "INFO" "User: $(whoami)"

    # Check prerequisites before running
    check_prerequisites

    # Execute validation
    run_validation "${validation_name}"
    local exit_code=$?

    # Log completion status
    if [ ${exit_code} -eq 0 ]; then
        log_message "INFO" "Validation completed successfully (all PASSED)"
    elif [ ${exit_code} -eq 1 ]; then
        log_message "WARNING" "Validation completed with FAILURES"
    else
        log_message "ERROR" "Validation encountered ERRORS (exit code: ${exit_code})"
    fi

    log_message "INFO" "Run finished at: $(date '+%Y-%m-%d %H:%M:%S')"
    log_message "INFO" "Shell log: ${SHELL_LOG_FILE}"
    log_message "INFO" "=============================================="

    exit ${exit_code}
}

# Entry point
main "$@"
