"""
Logging Configuration
Structured JSON logging with request correlation
"""

import logging
import sys
from typing import Optional
from pythonjsonlogger import jsonlogger
from app.core.config import settings


class RequestIdFilter(logging.Filter):
    """
    Add request_id to log records if available in context.
    """
    def filter(self, record):
        # Will be set by middleware in request context
        record.request_id = getattr(record, 'request_id', 'N/A')
        return True


def setup_logging():
    """
    Configure structured JSON logging for the application.
    
    Log format:
    {
        "timestamp": "2026-01-15T10:30:00.123Z",
        "level": "INFO",
        "name": "app.services.routing",
        "request_id": "uuid-here",
        "message": "Route calculated",
        "extra_field": "value"
    }
    """
    # Create formatter
    log_format = '%(asctime)s %(levelname)s %(name)s %(request_id)s %(message)s'
    formatter = jsonlogger.JsonFormatter(
        log_format,
        timestamp=True,
        rename_fields={
            'asctime': 'timestamp',
            'levelname': 'level',
            'name': 'logger'
        }
    )
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(settings.LOG_LEVEL)
    
    # Remove existing handlers
    root_logger.handlers.clear()
    
    # Console handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setFormatter(formatter)
    console_handler.addFilter(RequestIdFilter())
    root_logger.addHandler(console_handler)
    
    # File handler (if LOG_FILE is configured)
    if settings.LOG_FILE:
        try:
            from pathlib import Path
            log_path = Path(settings.LOG_FILE)
            log_path.parent.mkdir(parents=True, exist_ok=True)
            
            file_handler = logging.FileHandler(log_path)
            file_handler.setFormatter(formatter)
            file_handler.addFilter(RequestIdFilter())
            root_logger.addHandler(file_handler)
        except Exception as e:
            # If file logging fails, just log to console
            root_logger.warning(f"Could not create file handler: {e}")
    
    # Set levels for noisy libraries
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)
    
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a logger instance for a module.
    
    Usage:
        from app.core.logging import get_logger
        logger = get_logger(__name__)
        logger.info("Message", extra={'key': 'value'})
    """
    return logging.getLogger(name)
