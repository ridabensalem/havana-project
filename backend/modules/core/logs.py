"""How a log line looks. The words of an error can hold a name, so only its kind and place stay."""

import logging
from datetime import UTC, datetime
from pathlib import Path
from traceback import extract_tb

from modules.core import tracing

LAST_PLACES = 6


class Plain(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        request = getattr(record, "request", None)
        if request is not None and hasattr(record, "status_code"):
            words = f"{tracing.method(request)} {tracing.route(request)} {record.status_code}"
        elif record.exc_info:
            words = "An error"
        else:
            words = record.getMessage()
        if record.exc_info and record.exc_info[0]:
            places = extract_tb(record.exc_info[2])[-LAST_PLACES:]
            where = " > ".join(f"{Path(p.filename).name}:{p.lineno} {p.name}" for p in places)
            words += f" | {record.exc_info[0].__name__} | {where}"
        number = tracing.trace_number()
        moment = datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds")
        line = f"{moment} {record.levelname} {record.name} {words}"
        # One event is one line, whatever someone typed.
        return "\\n".join((line + (f" trace={number}" if number else "")).splitlines())
