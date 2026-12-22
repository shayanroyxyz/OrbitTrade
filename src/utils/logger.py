"""Consistent console and rotating-file logging."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from src import config


def get_logger(name: str = "orbittrade") -> logging.Logger:
    logger = logging.getLogger(name)
    if getattr(logger, "_orbittrade_configured", False):
        return logger

    level = getattr(logging, str(config.LOG_LEVEL).upper(), logging.INFO)
    logger.setLevel(level)
    logger.propagate = False

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    if config.LOG_TO_CONSOLE and not any(
        isinstance(handler, logging.StreamHandler)
        and not isinstance(handler, RotatingFileHandler)
        for handler in logger.handlers
    ):
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        logger.addHandler(console)

    if config.LOG_TO_FILE:
        try:
            config.DATA_DIR.mkdir(parents=True, exist_ok=True)
            if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
                file_handler = RotatingFileHandler(
                    config.LOG_FILE,
                    maxBytes=int(config.LOG_MAX_SIZE_MB * 1024 * 1024),
                    backupCount=int(config.LOG_BACKUP_COUNT),
                    encoding="utf-8",
                )
                file_handler.setFormatter(formatter)
                logger.addHandler(file_handler)
        except OSError as exc:
            if config.LOG_TO_CONSOLE:
                logger.warning("File logging unavailable: %s", exc)

    logger._orbittrade_configured = True
    return logger


logger = get_logger()
