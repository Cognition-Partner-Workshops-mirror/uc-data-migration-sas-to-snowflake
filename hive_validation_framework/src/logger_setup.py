"""
Logger Setup Module
====================
Configures application-wide logging with both console and rotating file
handlers. Supports configurable log levels, file rotation, and structured
log formatting for production use.
"""

import os
import logging
from datetime import datetime
from logging.handlers import RotatingFileHandler
from typing import Any, Dict, Optional
from pathlib import Path


def setup_logging(logging_config: Dict[str, Any], base_dir: Optional[str] = None) -> logging.Logger:
    """
    Configure and return the root logger for the validation framework.
    Sets up both console output and rotating file handler.

    Args:
        logging_config: Dictionary with logging parameters from config.yaml
        base_dir: Base directory for relative log paths (defaults to current dir)

    Returns:
        Configured root logger instance
    """
    # Extract configuration values with sensible defaults
    log_level = getattr(
        logging, logging_config.get("level", "INFO").upper(), logging.INFO
    )
    log_dir = logging_config.get("log_dir", "logs")
    log_file_pattern = logging_config.get("log_file_pattern", "validation_{date}.log")
    max_file_size_mb = logging_config.get("max_file_size_mb", 50)
    backup_count = logging_config.get("backup_count", 10)

    # Resolve log directory path relative to base_dir if provided
    if base_dir:
        log_dir_path = Path(base_dir) / log_dir
    else:
        log_dir_path = Path(log_dir)

    # Create log directory if it doesn't exist
    log_dir_path.mkdir(parents=True, exist_ok=True)

    # Generate log file name with current date
    current_date = datetime.now().strftime("%Y%m%d")
    log_file_name = log_file_pattern.format(date=current_date)
    log_file_path = log_dir_path / log_file_name

    # Define log format with timestamp, level, module, and message
    log_format = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)-30s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)

    # Clear any existing handlers to avoid duplicate log entries
    root_logger.handlers.clear()

    # Console handler - outputs to stdout for real-time monitoring
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(log_format)
    root_logger.addHandler(console_handler)

    # File handler - rotating file with size-based rotation
    file_handler = RotatingFileHandler(
        filename=str(log_file_path),
        maxBytes=max_file_size_mb * 1024 * 1024,
        backupCount=backup_count,
        encoding="utf-8",
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(log_format)
    root_logger.addHandler(file_handler)

    root_logger.info(
        "Logging initialized - Level: %s, File: %s",
        logging.getLevelName(log_level),
        log_file_path,
    )

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a named logger instance for a specific module.

    Args:
        name: Logger name (typically __name__ of the calling module)

    Returns:
        Named logger instance
    """
    return logging.getLogger(name)
