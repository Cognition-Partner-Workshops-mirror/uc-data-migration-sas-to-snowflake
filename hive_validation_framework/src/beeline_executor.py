"""
Beeline Executor Module
========================
Executes Hive SQL queries through the Beeline CLI interface.
Handles connection management, query execution, output parsing,
and integration with the retry handler for transient failures.
"""

import os
import csv
import logging
import subprocess
import tempfile
from io import StringIO
from typing import Any, Dict, List, Optional, Tuple
from pathlib import Path

from src.retry_handler import RetryHandler

logger = logging.getLogger(__name__)


class BeelineExecutor:
    """Executes Hive queries via the Beeline command-line interface."""

    def __init__(self, beeline_config: Dict[str, Any], retry_config: Dict[str, Any]):
        """
        Initialize BeelineExecutor with connection and retry configuration.

        Args:
            beeline_config: Dict containing JDBC URL, auth method, paths, timeouts
            retry_config: Dict containing retry parameters (max_retries, delay, etc.)
        """
        self.jdbc_url = beeline_config.get("jdbc_url", "")
        self.auth_method = beeline_config.get("auth_method", "kerberos")
        self.keytab_path = beeline_config.get("keytab_path", "")
        self.principal = beeline_config.get("principal", "")
        self.beeline_path = beeline_config.get("beeline_path", "/usr/bin/beeline")
        self.connection_timeout = beeline_config.get("connection_timeout", 60)
        self.query_timeout = beeline_config.get("query_timeout", 3600)

        # Initialize retry handler with configuration
        self.retry_handler = RetryHandler(
            max_retries=retry_config.get("max_retries", 3),
            retry_delay=retry_config.get("retry_delay", 10),
            backoff_factor=retry_config.get("backoff_factor", 2),
            retryable_errors=retry_config.get("retryable_errors", []),
        )

    def execute_query(self, sql: str) -> List[Dict[str, str]]:
        """
        Execute a Hive SQL query via Beeline and return parsed results.
        Retries on transient failures according to retry configuration.

        Args:
            sql: SQL query string to execute

        Returns:
            List of dictionaries representing result rows (column_name -> value)

        Raises:
            BeelineExecutionError: If query execution fails after all retries
        """
        logger.info("Executing Hive query via Beeline")
        logger.debug("SQL: %s", sql[:500])

        # Use retry handler to wrap the execution with automatic retries
        return self.retry_handler.execute_with_retry(
            func=self._run_beeline_query,
            sql=sql,
        )

    def execute_sql_file(self, sql_file_path: str) -> List[Dict[str, str]]:
        """
        Execute a SQL file through Beeline.

        Args:
            sql_file_path: Path to the .sql file to execute

        Returns:
            List of dictionaries representing result rows

        Raises:
            FileNotFoundError: If SQL file does not exist
            BeelineExecutionError: If execution fails
        """
        sql_path = Path(sql_file_path)
        if not sql_path.exists():
            raise FileNotFoundError(f"SQL file not found: {sql_file_path}")

        logger.info("Executing SQL file: %s", sql_file_path)
        with open(sql_path, "r", encoding="utf-8") as f:
            sql_content = f.read()

        return self.execute_query(sql_content)

    def _run_beeline_query(self, sql: str) -> List[Dict[str, str]]:
        """
        Internal method to run a single Beeline query execution attempt.
        Writes SQL to a temp file and invokes Beeline subprocess.

        Args:
            sql: SQL query string

        Returns:
            Parsed query results as list of dicts

        Raises:
            BeelineExecutionError: On command failure or parse error
        """
        # Write SQL to a temporary file for Beeline -f option
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".sql", delete=False, encoding="utf-8"
        ) as tmp_file:
            tmp_file.write(sql)
            tmp_sql_path = tmp_file.name

        try:
            # Build the Beeline command
            cmd = self._build_beeline_command(tmp_sql_path)
            logger.debug("Beeline command: %s", " ".join(cmd))

            # Execute Beeline as a subprocess
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.query_timeout,
                env=self._get_execution_env(),
            )

            # Check for execution errors
            if result.returncode != 0:
                error_msg = result.stderr.strip() if result.stderr else "Unknown error"
                logger.error("Beeline execution failed: %s", error_msg)
                raise BeelineExecutionError(
                    f"Beeline returned non-zero exit code {result.returncode}: {error_msg}"
                )

            # Parse the output into structured data
            return self._parse_beeline_output(result.stdout)

        except subprocess.TimeoutExpired:
            raise BeelineExecutionError(
                f"Query timed out after {self.query_timeout} seconds"
            )
        finally:
            # Clean up temporary SQL file
            os.unlink(tmp_sql_path)

    def _build_beeline_command(self, sql_file_path: str) -> List[str]:
        """
        Construct the Beeline CLI command with appropriate connection parameters.

        Args:
            sql_file_path: Path to temporary SQL file

        Returns:
            List of command arguments for subprocess
        """
        cmd = [
            self.beeline_path,
            "-u", self.jdbc_url,
            "-f", sql_file_path,
            # Output in CSV format for reliable parsing
            "--outputformat=csv2",
            # Suppress verbose Beeline metadata output
            "--silent=true",
            "--showHeader=true",
        ]

        # Add authentication options based on configured method
        if self.auth_method == "kerberos":
            # Kerberos authentication uses keytab - no password needed
            logger.debug("Using Kerberos authentication")
        elif self.auth_method == "ldap":
            # LDAP credentials pulled from environment variables (never hardcoded)
            ldap_user = os.environ.get("HIVE_LDAP_USER", "")
            ldap_pass = os.environ.get("HIVE_LDAP_PASSWORD", "")
            if ldap_user and ldap_pass:
                cmd.extend(["-n", ldap_user, "-p", ldap_pass])
            else:
                logger.warning(
                    "LDAP auth configured but HIVE_LDAP_USER/HIVE_LDAP_PASSWORD not set"
                )

        return cmd

    def _get_execution_env(self) -> Dict[str, str]:
        """
        Prepare environment variables for the Beeline subprocess.
        Inherits from current environment and adds Hive-specific variables.

        Returns:
            Dictionary of environment variables
        """
        env = os.environ.copy()
        # Set Hadoop/Hive specific environment if not already present
        if "HADOOP_HOME" not in env:
            env["HADOOP_HOME"] = os.environ.get("HADOOP_HOME", "/usr/lib/hadoop")
        if "HIVE_HOME" not in env:
            env["HIVE_HOME"] = os.environ.get("HIVE_HOME", "/usr/lib/hive")
        return env

    def _parse_beeline_output(self, raw_output: str) -> List[Dict[str, str]]:
        """
        Parse Beeline CSV2 format output into a list of dictionaries.
        Handles header row extraction and data row parsing.

        Args:
            raw_output: Raw stdout from Beeline execution

        Returns:
            List of dicts with column names as keys and row values as strings
        """
        if not raw_output or not raw_output.strip():
            logger.warning("Beeline returned empty output")
            return []

        # Filter out Beeline info/warning messages (lines starting with special patterns)
        lines = []
        for line in raw_output.strip().split("\n"):
            stripped = line.strip()
            # Skip Beeline metadata lines
            if stripped and not self._is_metadata_line(stripped):
                lines.append(stripped)

        if not lines:
            logger.warning("No data rows found in Beeline output")
            return []

        # Parse CSV output using csv module for proper handling of quoted fields
        reader = csv.DictReader(StringIO("\n".join(lines)))
        results = []
        for row in reader:
            # Strip whitespace from keys and values
            cleaned_row = {
                key.strip(): value.strip() if value else ""
                for key, value in row.items()
            }
            results.append(cleaned_row)

        logger.info("Parsed %d result rows from Beeline output", len(results))
        return results

    @staticmethod
    def _is_metadata_line(line: str) -> bool:
        """
        Determine if a line is Beeline metadata (not actual query output).

        Args:
            line: A single line from Beeline output

        Returns:
            True if line is metadata and should be skipped
        """
        # Common Beeline metadata prefixes to filter out
        metadata_prefixes = (
            "Connecting to",
            "Connected to:",
            "Driver:",
            "Transaction isolation:",
            "Beeline version",
            "INFO",
            "WARNING",
            "WARN",
            "SLF4J",
            "log4j",
            "Hive-on-MR is deprecated",
        )
        return line.startswith(metadata_prefixes)


class BeelineExecutionError(Exception):
    """Custom exception for Beeline execution failures."""

    pass
