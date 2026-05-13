"""
Configuration Reader Module
============================
Reads and parses the config.yaml file, resolving environment variable
placeholders at runtime. Provides validated configuration objects
to downstream modules.
"""

import os
import re
import yaml
import logging
from typing import Any, Dict, List, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class ConfigReader:
    """Reads and resolves configuration from YAML files."""

    # Regex pattern to match environment variable placeholders like ${VAR} or ${VAR:-default}
    ENV_VAR_PATTERN = re.compile(r"\$\{([^}^{]+)\}")

    def __init__(self, config_path: str):
        """
        Initialize ConfigReader with path to the YAML configuration file.

        Args:
            config_path: Absolute or relative path to config.yaml
        """
        self.config_path = Path(config_path)
        self._raw_config: Dict[str, Any] = {}
        self._resolved_config: Dict[str, Any] = {}

    def load(self) -> Dict[str, Any]:
        """
        Load and parse the YAML configuration file, resolving all
        environment variable placeholders.

        Returns:
            Resolved configuration dictionary

        Raises:
            FileNotFoundError: If config file does not exist
            yaml.YAMLError: If config file is not valid YAML
        """
        if not self.config_path.exists():
            raise FileNotFoundError(
                f"Configuration file not found: {self.config_path}"
            )

        logger.info("Loading configuration from: %s", self.config_path)

        with open(self.config_path, "r", encoding="utf-8") as config_file:
            self._raw_config = yaml.safe_load(config_file)

        # Resolve environment variables throughout the config
        self._resolved_config = self._resolve_env_vars(self._raw_config)
        logger.info("Configuration loaded and resolved successfully")
        return self._resolved_config

    def _resolve_env_vars(self, obj: Any) -> Any:
        """
        Recursively resolve environment variable placeholders in config values.
        Supports default values with ${VAR:-default} syntax.

        Args:
            obj: Configuration object (dict, list, or scalar)

        Returns:
            Object with all env var placeholders resolved
        """
        if isinstance(obj, dict):
            return {key: self._resolve_env_vars(value) for key, value in obj.items()}
        elif isinstance(obj, list):
            return [self._resolve_env_vars(item) for item in obj]
        elif isinstance(obj, str):
            return self._substitute_env_vars(obj)
        return obj

    def _substitute_env_vars(self, value: str) -> str:
        """
        Replace ${VAR} and ${VAR:-default} patterns with actual env var values.

        Args:
            value: String potentially containing env var placeholders

        Returns:
            String with all placeholders substituted
        """
        def _replace_match(match):
            """Handle individual regex match for env var substitution."""
            expr = match.group(1)
            # Support default value syntax: ${VAR:-default_value}
            if ":-" in expr:
                var_name, default_value = expr.split(":-", 1)
                return os.environ.get(var_name.strip(), default_value.strip())
            else:
                env_value = os.environ.get(expr.strip(), "")
                if not env_value:
                    logger.warning(
                        "Environment variable '%s' is not set and has no default",
                        expr.strip(),
                    )
                return env_value

        return self.ENV_VAR_PATTERN.sub(_replace_match, value)

    def get_beeline_config(self) -> Dict[str, Any]:
        """
        Get Beeline connection configuration section.

        Returns:
            Dictionary with Beeline connection parameters
        """
        return self._resolved_config.get("beeline", {})

    def get_validations(self) -> List[Dict[str, Any]]:
        """
        Get list of validation definitions (source/target table pairs).

        Returns:
            List of validation configuration dictionaries
        """
        return self._resolved_config.get("validations", [])

    def get_retry_config(self) -> Dict[str, Any]:
        """
        Get retry/error handling configuration.

        Returns:
            Dictionary with retry parameters
        """
        return self._resolved_config.get("retry", {})

    def get_logging_config(self) -> Dict[str, Any]:
        """
        Get logging configuration section.

        Returns:
            Dictionary with logging parameters
        """
        return self._resolved_config.get("logging", {})

    def get_reporting_config(self) -> Dict[str, Any]:
        """
        Get report generation configuration.

        Returns:
            Dictionary with reporting parameters
        """
        return self._resolved_config.get("reporting", {})

    def get_validation_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a specific validation definition by its name.

        Args:
            name: Name of the validation to retrieve

        Returns:
            Validation config dict if found, None otherwise
        """
        for validation in self.get_validations():
            if validation.get("name") == name:
                return validation
        logger.warning("Validation '%s' not found in configuration", name)
        return None
