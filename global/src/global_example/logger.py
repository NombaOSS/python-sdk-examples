"""Minimal NestJS-style console logger: `[ExampleServer] <pid>  - <timestamp>     LOG [Context]
message`, colored per level. Built on stdlib `logging`, not a bespoke writer."""

import logging
import os

_LEVEL_COLOR = {
    "INFO": "\x1b[32m",  # green
    "ERROR": "\x1b[31m",  # red
    "WARNING": "\x1b[33m",  # yellow
    "DEBUG": "\x1b[35m",  # magenta
}
_RESET = "\x1b[39m"
_BOLD = "\x1b[1m\x1b[39m"
_CONTEXT_COLOR = "\x1b[33m"  # yellow


class _NestStyleFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        color = _LEVEL_COLOR.get(record.levelname, "")
        label = f"{color}{record.levelname.rjust(7)}{_RESET}"
        context = f"{_CONTEXT_COLOR}[{record.name}]{_RESET} "
        timestamp = self.formatTime(record, "%m/%d/%Y, %I:%M:%S %p")
        message = super().format(record)
        return f"{_BOLD}[ExampleServer]{_RESET} {os.getpid()}  - {timestamp}     {label} {context}{message}"


def get_logger(context: str) -> logging.Logger:
    """A `logging.Logger` named `context`, formatted to look like Nest's default logger."""
    logger = logging.getLogger(context)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_NestStyleFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
        logger.propagate = False
    return logger
