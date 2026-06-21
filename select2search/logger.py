"""Centralized logging configuration for select2search."""

import logging
import sys

APP_LOGGER_NAME = "select2search"


def setup_logging(verbose: bool = False, quiet: bool = False) -> logging.Logger:
    """Configure and return the application logger.

    Args:
        verbose: If True, log at DEBUG level.
        quiet: If True, log only WARNING and above.
    """
    logger = logging.getLogger(APP_LOGGER_NAME)

    if verbose:
        level = logging.DEBUG
    elif quiet:
        level = logging.WARNING
    else:
        level = logging.INFO

    logger.setLevel(level)

    # Avoid adding duplicate handlers on repeated calls
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stderr)
        handler.setLevel(level)
        fmt = logging.Formatter(
            "%(name)s: %(message)s" if not verbose
            else "%(asctime)s %(name)s [%(levelname)s] %(message)s",
            datefmt="%H:%M:%S",
        )
        handler.setFormatter(fmt)
        logger.addHandler(handler)

    return logger


def get_logger(module_name: str = "") -> logging.Logger:
    """Get a child logger for a specific module."""
    name = f"{APP_LOGGER_NAME}.{module_name}" if module_name else APP_LOGGER_NAME
    return logging.getLogger(name)
