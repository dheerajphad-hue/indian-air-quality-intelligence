"""Structured JSON logging configuration."""
from __future__ import annotations
import json
import logging
from datetime import UTC,datetime

class JsonFormatter(logging.Formatter):
    """Format log records as one JSON object per line."""
    def format(self,record:logging.LogRecord)->str:
        payload={
            "timestamp_utc":datetime.fromtimestamp(record.created,UTC).isoformat(),
            "level":record.levelname,
            "logger":record.name,
            "message":record.getMessage(),
        }
        if record.exc_info:
            payload["exception"]=self.formatException(record.exc_info)
        return json.dumps(payload,ensure_ascii=False)

def configure_logging(level:str="INFO")->None:
    """Configure a root JSON stream handler without duplicating handlers."""
    root=logging.getLogger()
    root.setLevel(getattr(logging,level.upper(),logging.INFO))
    if not any(getattr(handler,"_air_quality_json",False) for handler in root.handlers):
        handler=logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        handler._air_quality_json=True
        root.addHandler(handler)
