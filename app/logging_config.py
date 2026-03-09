"""Logging configuration for the Auto-SOW application."""
import logging
import sys
from pathlib import Path


def setup_logging(level: str = "INFO") -> None:
    """Configure application logging with structured output."""
    log_level = getattr(logging, level.upper(), logging.INFO)
    
    # Create logs directory
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Configure root logger
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_dir / "app.log"),
        ],
    )
    
    # Configure specific loggers
    loggers = [
        "uvicorn.access",
        "uvicorn.error",
        "app",
        "openai",
    ]
    
    for logger_name in loggers:
        logger = logging.getLogger(logger_name)
        logger.setLevel(log_level)
        if logger_name != "uvicorn.access":
            logger.addHandler(logging.StreamHandler(sys.stdout))
            logger.addHandler(logging.FileHandler(log_dir / f"{logger_name}.log"))


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance with the given name."""
    return logging.getLogger(name)
