"""
Beeline Runner Module
======================
Provides a reusable function to read SQL files and execute them
through Beeline using subprocess. Captures stdout/stderr, validates
execution status, and logs failures with full diagnostic details.

Usage:
    from src.beeline_runner import run_beeline_query, run_beeline_sql_file

    # Execute a SQL file
    result = run_beeline_sql_file("sql/source_count.sql")

    # Execute inline SQL
    result = run_beeline_query("SELECT COUNT(*) FROM finance_db.source_customer")
"""

import os
import subprocess
import logging
from typing import Optional
from pathlib import Path
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class BeelineResult:
    """
    Holds the result of a Beeline execution.

    Attributes:
        success: Whether the query executed without errors
        stdout: Standard output captured from Beeline
        stderr: Standard error captured from Beeline
        return_code: Process exit code (0 = success)
        sql_file: Path to the SQL file that was executed (if applicable)
        error_message: Parsed error message if execution failed
    """
    success: bool
    stdout: str
    stderr: str
    return_code: int
    sql_file: Optional[str] = None
    error_message: Optional[str] = None


def read_sql_file(sql_file_path: str) -> str:
    """
    Read and return the contents of a SQL file.

    Args:
        sql_file_path: Absolute or relative path to the .sql file

    Returns:
        SQL content as a string

    Raises:
        FileNotFoundError: If the SQL file does not exist
        IOError: If the file cannot be read
    """
    path = Path(sql_file_path)
    if not path.exists():
        logger.error("SQL file not found: %s", sql_file_path)
        raise FileNotFoundError(f"SQL file not found: {sql_file_path}")

    logger.info("Reading SQL file: %s", sql_file_path)
    with open(path, "r", encoding="utf-8") as f:
        sql_content = f.read()

    logger.debug("SQL content loaded (%d characters)", len(sql_content))
    return sql_content


def run_beeline_query(
    sql: str,
    jdbc_url: Optional[str] = None,
    beeline_path: str = "/usr/bin/beeline",
    timeout: int = 3600,
) -> BeelineResult:
    """
    Execute an inline SQL query through Beeline using subprocess.
    Captures stdout/stderr, validates execution status, and logs failures.

    This is the core reusable execution function. All other functions
    delegate to this one.

    Args:
        sql: SQL query string to execute
        jdbc_url: JDBC connection string (defaults to env var BEELINE_JDBC_URL)
        beeline_path: Path to the Beeline binary
        timeout: Maximum execution time in seconds before timeout

    Returns:
        BeelineResult with execution outcome and captured output
    """
    # Resolve JDBC URL from parameter or environment variable
    connection_url = jdbc_url or os.environ.get("BEELINE_JDBC_URL", "")
    if not connection_url:
        logger.error("No JDBC URL provided and BEELINE_JDBC_URL env var is not set")
        return BeelineResult(
            success=False,
            stdout="",
            stderr="JDBC URL not configured",
            return_code=-1,
            error_message="No JDBC URL provided. Set BEELINE_JDBC_URL or pass jdbc_url parameter.",
        )

    # Build Beeline command with inline query using -e flag
    cmd = [
        beeline_path,
        "-u", connection_url,
        "-e", sql,
        "--outputformat=csv2",
        "--silent=true",
        "--showHeader=true",
    ]

    logger.info("Executing Beeline query (length: %d chars)", len(sql))
    logger.debug("Command: %s", " ".join(cmd[:4]) + " ...")

    return _execute_subprocess(cmd, timeout=timeout)


def run_beeline_sql_file(
    sql_file_path: str,
    jdbc_url: Optional[str] = None,
    beeline_path: str = "/usr/bin/beeline",
    timeout: int = 3600,
) -> BeelineResult:
    """
    Read a SQL file and execute it through Beeline using subprocess.
    Combines file reading with Beeline execution in one call.

    Args:
        sql_file_path: Path to the .sql file to execute
        jdbc_url: JDBC connection string (defaults to env var BEELINE_JDBC_URL)
        beeline_path: Path to the Beeline binary
        timeout: Maximum execution time in seconds before timeout

    Returns:
        BeelineResult with execution outcome and captured output
    """
    # Resolve JDBC URL from parameter or environment variable
    connection_url = jdbc_url or os.environ.get("BEELINE_JDBC_URL", "")
    if not connection_url:
        logger.error("No JDBC URL provided and BEELINE_JDBC_URL env var is not set")
        return BeelineResult(
            success=False,
            stdout="",
            stderr="JDBC URL not configured",
            return_code=-1,
            sql_file=sql_file_path,
            error_message="No JDBC URL provided. Set BEELINE_JDBC_URL or pass jdbc_url parameter.",
        )

    # Validate SQL file exists before attempting execution
    path = Path(sql_file_path)
    if not path.exists():
        logger.error("SQL file not found: %s", sql_file_path)
        return BeelineResult(
            success=False,
            stdout="",
            stderr=f"File not found: {sql_file_path}",
            return_code=-1,
            sql_file=sql_file_path,
            error_message=f"SQL file does not exist: {sql_file_path}",
        )

    # Build Beeline command with file execution using -f flag
    cmd = [
        beeline_path,
        "-u", connection_url,
        "-f", str(path.resolve()),
        "--outputformat=csv2",
        "--silent=true",
        "--showHeader=true",
    ]

    logger.info("Executing SQL file via Beeline: %s", sql_file_path)
    logger.debug("Command: %s", " ".join(cmd))

    result = _execute_subprocess(cmd, timeout=timeout)
    result.sql_file = sql_file_path
    return result


def _execute_subprocess(cmd: list, timeout: int = 3600) -> BeelineResult:
    """
    Internal function to run a Beeline subprocess command.
    Captures stdout/stderr, validates return code, and handles errors.

    Args:
        cmd: Command list for subprocess.run
        timeout: Maximum seconds to wait for process completion

    Returns:
        BeelineResult with full execution details
    """
    try:
        # Execute Beeline as subprocess, capturing all output
        process = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            env=_get_environment(),
        )

        stdout = process.stdout.strip() if process.stdout else ""
        stderr = process.stderr.strip() if process.stderr else ""
        return_code = process.returncode

        # Validate execution status
        if return_code == 0:
            logger.info("Beeline execution successful (exit code: 0)")
            logger.debug("stdout length: %d chars", len(stdout))
            return BeelineResult(
                success=True,
                stdout=stdout,
                stderr=stderr,
                return_code=return_code,
            )
        else:
            # Non-zero exit code indicates failure
            error_message = _parse_error_message(stderr, stdout)
            logger.error(
                "Beeline execution FAILED (exit code: %d)", return_code
            )
            logger.error("Error details: %s", error_message)
            if stderr:
                logger.error("stderr output:\n%s", stderr[:2000])
            return BeelineResult(
                success=False,
                stdout=stdout,
                stderr=stderr,
                return_code=return_code,
                error_message=error_message,
            )

    except subprocess.TimeoutExpired:
        # Query exceeded maximum allowed execution time
        error_msg = f"Beeline execution timed out after {timeout} seconds"
        logger.error(error_msg)
        return BeelineResult(
            success=False,
            stdout="",
            stderr=error_msg,
            return_code=-1,
            error_message=error_msg,
        )

    except FileNotFoundError:
        # Beeline binary not found at specified path
        error_msg = f"Beeline binary not found at: {cmd[0]}"
        logger.error(error_msg)
        return BeelineResult(
            success=False,
            stdout="",
            stderr=error_msg,
            return_code=-1,
            error_message=error_msg,
        )

    except OSError as exc:
        # OS-level error (permissions, etc.)
        error_msg = f"OS error executing Beeline: {exc}"
        logger.error(error_msg)
        return BeelineResult(
            success=False,
            stdout="",
            stderr=str(exc),
            return_code=-1,
            error_message=error_msg,
        )


def _parse_error_message(stderr: str, stdout: str) -> str:
    """
    Extract a meaningful error message from Beeline stderr/stdout output.
    Looks for common Hive error patterns to provide actionable diagnostics.

    Args:
        stderr: Captured standard error
        stdout: Captured standard output

    Returns:
        Parsed error message string
    """
    # Check stderr first for error messages
    combined = f"{stderr}\n{stdout}"

    # Common Hive/Beeline error patterns to look for
    error_patterns = [
        "Error:",
        "Exception:",
        "FAILED:",
        "ParseException",
        "SemanticException",
        "Table not found",
        "Database does not exist",
        "Permission denied",
        "Connection refused",
        "TTransportException",
        "GSS initiate failed",
    ]

    for line in combined.split("\n"):
        for pattern in error_patterns:
            if pattern.lower() in line.lower():
                return line.strip()

    # If no specific pattern found, return the last non-empty stderr line
    if stderr:
        non_empty_lines = [l for l in stderr.split("\n") if l.strip()]
        if non_empty_lines:
            return non_empty_lines[-1].strip()

    return "Unknown error (check stderr output for details)"


def _get_environment() -> dict:
    """
    Prepare environment variables for the Beeline subprocess.
    Inherits current environment and ensures Hadoop/Hive paths are set.

    Returns:
        Environment dictionary for subprocess execution
    """
    env = os.environ.copy()
    # Ensure standard Hadoop/Hive environment variables are available
    env.setdefault("HADOOP_HOME", "/usr/lib/hadoop")
    env.setdefault("HIVE_HOME", "/usr/lib/hive")
    env.setdefault("HADOOP_CONF_DIR", "/etc/hadoop/conf")
    env.setdefault("HIVE_CONF_DIR", "/etc/hive/conf")
    return env


# ---------------------------------------------------------------------------
# Convenience function for quick validation runs
# ---------------------------------------------------------------------------

def execute_validation_sql(
    sql_file_path: str,
    jdbc_url: Optional[str] = None,
    beeline_path: str = "/usr/bin/beeline",
    timeout: int = 3600,
    raise_on_failure: bool = False,
) -> BeelineResult:
    """
    High-level convenience function to execute a validation SQL file.
    Combines reading, execution, status validation, and logging in one call.

    Args:
        sql_file_path: Path to the validation SQL file
        jdbc_url: JDBC connection URL (or set BEELINE_JDBC_URL env var)
        beeline_path: Path to Beeline binary
        timeout: Execution timeout in seconds
        raise_on_failure: If True, raises RuntimeError on execution failure

    Returns:
        BeelineResult with execution details

    Raises:
        RuntimeError: If raise_on_failure=True and execution fails
    """
    logger.info("=" * 60)
    logger.info("Executing validation: %s", sql_file_path)
    logger.info("=" * 60)

    # Execute the SQL file through Beeline
    result = run_beeline_sql_file(
        sql_file_path=sql_file_path,
        jdbc_url=jdbc_url,
        beeline_path=beeline_path,
        timeout=timeout,
    )

    # Log outcome summary
    if result.success:
        logger.info("RESULT: SUCCESS | File: %s", sql_file_path)
        output_lines = result.stdout.count("\n") + 1 if result.stdout else 0
        logger.info("Output: %d lines returned", output_lines)
    else:
        logger.error("RESULT: FAILED | File: %s", sql_file_path)
        logger.error("Return code: %d", result.return_code)
        logger.error("Error: %s", result.error_message)

        if raise_on_failure:
            raise RuntimeError(
                f"Beeline execution failed for {sql_file_path}: {result.error_message}"
            )

    logger.info("=" * 60)
    return result
