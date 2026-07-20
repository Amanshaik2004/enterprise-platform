import json
import logging
import sys
from datetime import datetime, timezone

from app.config.settings import get_settings


class JSONFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
            "message": record.getMessage(),
            "service": get_settings().otel_service_name,
            "environment": get_settings().app_env,
        }
        if record.exc_info and record.exc_info[0]:
            log_entry["exception"] = {
                "type": record.exc_info[0].__name__,
                "message": str(record.exc_info[1]),
            }
        if hasattr(record, "request_id"):
            log_entry["request_id"] = record.request_id
        if hasattr(record, "user_id"):
            log_entry["user_id"] = record.user_id
        if hasattr(record, "trace_id"):
            log_entry["trace_id"] = record.trace_id
        return json.dumps(log_entry)


class LoggingConfig:
    @staticmethod
    def setup() -> None:
        settings = get_settings()
        root_logger = logging.getLogger()
        root_logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))

        handler: logging.Handler
        if settings.log_output == "stdout":
            handler = logging.StreamHandler(sys.stdout)
        else:
            handler = logging.FileHandler(settings.log_file)

        if settings.log_format == "json":
            handler.setFormatter(JSONFormatter())
        else:
            handler.setFormatter(
                logging.Formatter(settings.log_text_format)
            )

        root_logger.handlers.clear()
        root_logger.addHandler(handler)

        for lib_logger in settings.log_silenced_loggers:
            logging.getLogger(lib_logger).setLevel(logging.WARNING)
