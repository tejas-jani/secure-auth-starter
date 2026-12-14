"""Structured logging with structlog.

Our code logs events with key-value fields: `log.warning("refresh_token_reused", user_id=...)`.
Logs from libraries (uvicorn, SQLAlchemy, PgQueuer) use the standard `logging` module; they go
through the same processors, so every line has one format: readable in development, one JSON
object per line in production (LOG_JSON=true). Fields bound with `bind_contextvars` (the request
ID, the client IP, the user ID) are added to every line logged while handling that request.

Never log passwords, tokens or cookies.
"""

import logging
import sys

import structlog

# Uvicorn installs its own handlers before our app is imported; route them to ours instead.
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


def _drop_color_message(_, __, event_dict: structlog.types.EventDict) -> structlog.types.EventDict:
    # Uvicorn adds a pre-coloured copy of each message as an extra field.
    event_dict.pop("color_message", None)
    return event_dict


def configure_logging(*, level: str = "INFO", json: bool = False) -> None:
    shared_processors: list[structlog.types.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_log_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.ExtraAdder(),
        _drop_color_message,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    renderer: structlog.types.Processor = (
        structlog.processors.JSONRenderer() if json else structlog.dev.ConsoleRenderer()
    )

    structlog.configure(
        processors=[
            *shared_processors,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.StackInfoRenderer(),
            structlog.stdlib.ProcessorFormatter.wrap_for_formatter,
        ],
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
    )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared_processors,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                *([structlog.processors.format_exc_info] if json else []),
                renderer,
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())

    for name in _UVICORN_LOGGERS:
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    # Our request middleware logs every request with its request ID, status and duration.
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
