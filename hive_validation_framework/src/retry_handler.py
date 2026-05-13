"""
Retry Handler Module
=====================
Provides configurable retry logic with exponential backoff for handling
transient failures in Beeline query execution and other operations.
Supports pattern-based error matching to determine retryable conditions.
"""

import time
import logging
from typing import Any, Callable, List, Optional

logger = logging.getLogger(__name__)


class RetryHandler:
    """Handles retry logic with exponential backoff for transient failures."""

    def __init__(
        self,
        max_retries: int = 3,
        retry_delay: float = 10.0,
        backoff_factor: float = 2.0,
        retryable_errors: Optional[List[str]] = None,
    ):
        """
        Initialize RetryHandler with retry parameters.

        Args:
            max_retries: Maximum number of retry attempts
            retry_delay: Initial delay between retries in seconds
            backoff_factor: Multiplier applied to delay after each retry
            retryable_errors: List of error message patterns that trigger retries
        """
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.backoff_factor = backoff_factor
        self.retryable_errors = retryable_errors or []

    def execute_with_retry(self, func: Callable, **kwargs: Any) -> Any:
        """
        Execute a function with automatic retry on transient failures.
        Applies exponential backoff between retry attempts.

        Args:
            func: Callable to execute
            **kwargs: Keyword arguments passed to the callable

        Returns:
            Return value of the function on successful execution

        Raises:
            Exception: The last exception encountered if all retries are exhausted
        """
        last_exception = None
        current_delay = self.retry_delay

        for attempt in range(self.max_retries + 1):
            try:
                if attempt > 0:
                    logger.info(
                        "Retry attempt %d/%d after %.1f seconds delay",
                        attempt,
                        self.max_retries,
                        current_delay,
                    )
                return func(**kwargs)

            except Exception as exc:
                last_exception = exc
                error_message = str(exc)

                # Check if the error is retryable based on configured patterns
                if not self._is_retryable(error_message):
                    logger.error(
                        "Non-retryable error encountered: %s", error_message
                    )
                    raise

                # If we've exhausted all retries, raise the last exception
                if attempt >= self.max_retries:
                    logger.error(
                        "All %d retry attempts exhausted. Last error: %s",
                        self.max_retries,
                        error_message,
                    )
                    raise

                logger.warning(
                    "Retryable error on attempt %d/%d: %s. Waiting %.1f seconds...",
                    attempt + 1,
                    self.max_retries + 1,
                    error_message,
                    current_delay,
                )

                # Wait with exponential backoff before next retry
                time.sleep(current_delay)
                current_delay *= self.backoff_factor

        # This should not be reached, but included for safety
        raise last_exception

    def _is_retryable(self, error_message: str) -> bool:
        """
        Determine if an error is transient and should be retried.
        Matches error message against configured retryable error patterns.

        Args:
            error_message: The error message string to check

        Returns:
            True if the error matches a retryable pattern
        """
        if not self.retryable_errors:
            # If no patterns configured, retry all errors
            return True

        for pattern in self.retryable_errors:
            if pattern.lower() in error_message.lower():
                logger.debug("Error matched retryable pattern: '%s'", pattern)
                return True

        return False
