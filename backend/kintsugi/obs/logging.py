"""Structured logging configuration with basic secret scrubbing."""
import json
import logging


class JsonFormatter(logging.Formatter):
    """Format log records as JSON and redact obvious credentials."""
    def format(self, record: logging.LogRecord) -> str:
        message = record.getMessage()
        for marker in ("sk-ant-", "Bearer "):
            if marker in message:
                message = message.replace(message.split(marker, 1)[1].split()[0], "[REDACTED]")
        return json.dumps({"level": record.levelname, "logger": record.name, "message": message})

def configure_logging() -> None:
    """Install JSON logging once."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    if not root.handlers:
        root.addHandler(handler)
    root.setLevel(logging.INFO)
