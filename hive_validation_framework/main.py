"""
Hive Validation Framework - Main Orchestrator
===============================================
Entry point for the validation framework. Reads configuration,
initializes all components, and orchestrates the validation pipeline
for each configured source/target table pair.

Usage:
    python main.py --config config/config.yaml
    python main.py --config config/config.yaml --validation customer_table_validation
"""

import sys
import argparse
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.config_reader import ConfigReader
from src.beeline_executor import BeelineExecutor
from src.logger_setup import setup_logging
from src.report_generator import ReportGenerator
from src.validators.record_count_validator import RecordCountValidator
from src.validators.key_level_validator import KeyLevelValidator
from src.validators.column_level_validator import ColumnLevelValidator

logger = logging.getLogger(__name__)


def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line arguments for the validation framework.

    Returns:
        Parsed argument namespace
    """
    parser = argparse.ArgumentParser(
        description="Hive Validation Framework - Enterprise table comparison tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run all validations defined in config
  python main.py --config config/config.yaml

  # Run a specific validation by name
  python main.py --config config/config.yaml --validation customer_table_validation

  # Run with debug logging
  python main.py --config config/config.yaml --log-level DEBUG
        """,
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/config.yaml",
        help="Path to configuration YAML file (default: config/config.yaml)",
    )
    parser.add_argument(
        "--validation",
        type=str,
        default=None,
        help="Run a specific validation by name (default: run all)",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default=None,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Override log level from config",
    )
    return parser.parse_args()


def run_validation(
    validation_config: dict,
    executor: BeelineExecutor,
    report_generator: ReportGenerator,
    sql_dir: str,
) -> dict:
    """
    Execute all three validation checks for a single table pair.

    Args:
        validation_config: Single validation definition from config
        executor: BeelineExecutor instance
        report_generator: ReportGenerator instance
        sql_dir: Path to SQL template directory

    Returns:
        Dict with combined results and report path
    """
    validation_name = validation_config.get("name", "unknown")
    logger.info("=" * 70)
    logger.info("STARTING VALIDATION: %s", validation_name)
    logger.info("=" * 70)

    start_time = datetime.now()

    # Step 1: Record Count Validation
    logger.info("--- Step 1/3: Record Count Validation ---")
    record_count_validator = RecordCountValidator(executor, sql_dir)
    record_count_result = record_count_validator.validate(validation_config)

    # Step 2: Key-Level Validation
    logger.info("--- Step 2/3: Key-Level Validation ---")
    key_level_validator = KeyLevelValidator(executor, sql_dir)
    key_level_result = key_level_validator.validate(validation_config)

    # Step 3: Column-Level Validation
    logger.info("--- Step 3/3: Column-Level Validation ---")
    column_level_validator = ColumnLevelValidator(executor, sql_dir)
    column_level_result = column_level_validator.validate(validation_config)

    # Generate Excel report with all results
    logger.info("--- Generating Report ---")
    report_path = report_generator.generate_report(
        validation_name=validation_name,
        record_count_result=record_count_result,
        key_level_result=key_level_result,
        column_level_result=column_level_result,
    )

    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    # Compile overall result summary
    overall_status = (
        "PASS"
        if all(
            r.get("status") == "PASS"
            for r in [record_count_result, key_level_result, column_level_result]
        )
        else "FAIL"
    )

    result_summary = {
        "validation_name": validation_name,
        "overall_status": overall_status,
        "duration_seconds": duration,
        "report_path": report_path,
        "record_count": record_count_result,
        "key_level": key_level_result,
        "column_level": column_level_result,
    }

    logger.info("COMPLETED VALIDATION: %s | Status: %s | Duration: %.1fs",
                validation_name, overall_status, duration)
    logger.info("Report saved to: %s", report_path)
    logger.info("=" * 70)

    return result_summary


def main() -> int:
    """
    Main entry point. Orchestrates the full validation pipeline.

    Returns:
        Exit code (0 = all passed, 1 = one or more failed, 2 = error)
    """
    args = parse_arguments()

    # Determine base directory (framework root)
    base_dir = str(Path(__file__).parent.resolve())
    config_path = str(Path(base_dir) / args.config)
    sql_dir = str(Path(base_dir) / "sql")

    # Load configuration
    try:
        config_reader = ConfigReader(config_path)
        config = config_reader.load()
    except (FileNotFoundError, Exception) as exc:
        print(f"ERROR: Failed to load configuration: {exc}", file=sys.stderr)
        return 2

    # Override log level if specified via CLI
    logging_config = config_reader.get_logging_config()
    if args.log_level:
        logging_config["level"] = args.log_level

    # Initialize logging
    setup_logging(logging_config, base_dir=base_dir)
    logger.info("Hive Validation Framework started")
    logger.info("Configuration: %s", config_path)

    # Initialize Beeline executor with connection and retry settings
    beeline_config = config_reader.get_beeline_config()
    retry_config = config_reader.get_retry_config()
    executor = BeelineExecutor(beeline_config, retry_config)

    # Initialize report generator
    reporting_config = config_reader.get_reporting_config()
    report_generator = ReportGenerator(reporting_config, base_dir=base_dir)

    # Determine which validations to run
    validations = config_reader.get_validations()
    if args.validation:
        # Filter to a single named validation
        validations = [v for v in validations if v.get("name") == args.validation]
        if not validations:
            logger.error("Validation '%s' not found in configuration", args.validation)
            return 2

    # Execute validations and collect results
    all_results = []
    overall_start = datetime.now()

    for validation_config in validations:
        try:
            result = run_validation(
                validation_config, executor, report_generator, sql_dir
            )
            all_results.append(result)
        except Exception as exc:
            logger.error(
                "Validation '%s' failed with error: %s",
                validation_config.get("name", "unknown"),
                str(exc),
                exc_info=True,
            )
            all_results.append({
                "validation_name": validation_config.get("name", "unknown"),
                "overall_status": "ERROR",
                "error": str(exc),
            })

    # Print final summary
    overall_duration = (datetime.now() - overall_start).total_seconds()
    logger.info("")
    logger.info("=" * 70)
    logger.info("VALIDATION RUN COMPLETE")
    logger.info("=" * 70)
    logger.info("Total validations: %d", len(all_results))
    logger.info("Total duration: %.1f seconds", overall_duration)

    # Count pass/fail/error
    passed = sum(1 for r in all_results if r.get("overall_status") == "PASS")
    failed = sum(1 for r in all_results if r.get("overall_status") == "FAIL")
    errors = sum(1 for r in all_results if r.get("overall_status") == "ERROR")

    logger.info("Results: %d PASSED, %d FAILED, %d ERRORS", passed, failed, errors)

    for result in all_results:
        status_icon = {"PASS": "[OK]", "FAIL": "[FAIL]", "ERROR": "[ERR]"}.get(
            result.get("overall_status", ""), "[??]"
        )
        logger.info(
            "  %s %s (Report: %s)",
            status_icon,
            result.get("validation_name", "unknown"),
            result.get("report_path", "N/A"),
        )

    logger.info("=" * 70)

    # Return appropriate exit code
    if errors > 0:
        return 2
    elif failed > 0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
