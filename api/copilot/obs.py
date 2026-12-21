"""Structured logs: one JSON object per line with a request id, so journald or
any log shipper can filter one request without parsing text.

    log("reindex_finished", chunks=192)

The request id comes from the X-Request-ID header (nginx sets one) or is made
up here, and goes back in the response header so an agent can quote it.
COPILOT_LOG_STREAM=stderr keeps stdout free when it carries MCP messages."""
from __future__ import annotations

import json
import logging
import os
import sys
import time
import uuid
from contextvars import ContextVar
from datetime import datetime, timezone

REQUEST_ID: ContextVar[str | None] = ContextVar("request_id", default=None)
LOGGER = logging.getLogger("copilot")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname.lower(),
            "event": getattr(record, "event", record.getMessage()),
            "request_id": REQUEST_ID.get(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            line["error"] = self.formatException(record.exc_info).splitlines()[-1]
        return json.dumps(line, default=str)


def setup_logging() -> None:
    """Our logs and uvicorn's error log go through the JSON formatter. Safe to call twice."""
    stream = sys.stderr if os.getenv("COPILOT_LOG_STREAM") == "stderr" else sys.stdout
    handler = logging.StreamHandler(stream)
    handler.setFormatter(JsonFormatter())
    for name in ("copilot", "uvicorn.error"):
        lg = logging.getLogger(name)
        lg.handlers = [handler]
        lg.setLevel(logging.INFO)
        lg.propagate = False


def log(event: str, level: int = logging.INFO, exc_info: bool = False, **fields) -> None:
    LOGGER.log(level, event, extra={"event": event, "fields": fields}, exc_info=exc_info)


def new_request_id(header: str | None) -> str:
    # Accept a caller's id only if it looks sane, so a header cannot inject junk into the logs.
    if header and len(header) <= 64 and header.replace("-", "").replace("_", "").isalnum():
        return header
    return uuid.uuid4().hex[:16]


class Timer:
    def __init__(self) -> None:
        self.start = time.perf_counter()

    @property
    def ms(self) -> float:
        return round((time.perf_counter() - self.start) * 1000, 2)
