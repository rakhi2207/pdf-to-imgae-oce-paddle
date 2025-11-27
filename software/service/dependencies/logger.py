import json
import os
import sys
import traceback
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import  datetime,timezone
UTC = timezone.utc

from enum import Enum
from typing import Any

from fastapi import Request

from config.settings import settings


class LogLevel(Enum):
    """Log level with priority values."""

    DEBUG = 1
    INFO = 2
    WARN = 3
    ERROR = 4
    CRIT = 5

    def __str__(self):
        return self.name

    @staticmethod
    def from_string(level_str: str) -> 'LogLevel':
        """Create a LogLevel from a string representation."""
        level_str = level_str.upper()
        for level in LogLevel:
            if level.name == level_str:
                return level

        raise ValueError(f'Unknown log level: {level_str}')


@dataclass
class LogEntry:
    """Represents a single log entry with all associated metadata."""

    level: LogLevel
    message: str
    app_name: str
    timestamp: datetime
    stack_trace: str | None = None
    extra_data: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        record_dict = self.__dict__.copy()
        record_dict['timestamp'] = self.timestamp.isoformat()
        record_dict['level'] = self.level.name

        return record_dict

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False)


class Logger(ABC):
    """Abstract base class defining the logger interface."""

    def __init__(self, app_name: str, min_level: LogLevel = LogLevel.INFO):
        self.app_name = app_name
        self.min_level = min_level
        self._auto_stack_trace_levels = {LogLevel.ERROR, LogLevel.CRIT}

    def _should_log(self, level: LogLevel) -> bool:
        return level.value >= self.min_level.value

    def _get_stack_trace(self) -> str:
        return ''.join(traceback.format_stack()[:-4])  # Exclude logger frames

    def _create_log_entry(
        self,
        level: LogLevel,
        message: str,
        extra_data: dict[str, Any] | None = None,
        include_stack_trace: bool = False,
        request: Request | None = None,
    ):
        stack_trace = None
        if include_stack_trace or level in self._auto_stack_trace_levels:
            stack_trace = self._get_stack_trace()

        if request:
            extra_data = extra_data or {}
            full_path = request.url.path
            if request.url.query:
                full_path += '?' + request.url.query
            extra_data['request_uri'] = f'{request.method} {full_path}'

        return LogEntry(
            level=level,
            message=message,
            app_name=self.app_name,
            timestamp=datetime.now(UTC),
            extra_data=extra_data,
            stack_trace=stack_trace,
        )

    @abstractmethod
    def _write_log(self, entry: LogEntry) -> None:
        """
        Write log entry to the destination file descriptor.
        May be stdout/stderr, file, network, etc. based on implementation.
        """
        pass

    def log(
        self,
        level: LogLevel,
        message: str,
        extra_data: dict[str, Any] | None = None,
        include_stack_trace: bool = False,
        request: Request | None = None,
    ):
        if not self._should_log(level):
            return
        record = self._create_log_entry(
            level, message, extra_data, include_stack_trace, request
        )
        self._write_log(record)

    def debug(
        self,
        message: str,
        extra_data: dict[str, Any] | None = None,
        include_stack_trace: bool = False,
        request: Request | None = None,
    ):
        self.log(LogLevel.DEBUG, message, extra_data, include_stack_trace, request)

    def info(
        self,
        message: str,
        extra_data: dict[str, Any] | None = None,
        include_stack_trace: bool = False,
        request: Request | None = None,
    ):
        self.log(LogLevel.INFO, message, extra_data, include_stack_trace, request)

    def warn(
        self,
        message: str,
        extra_data: dict[str, Any] | None = None,
        include_stack_trace: bool = False,
        request: Request | None = None,
    ):
        self.log(LogLevel.WARN, message, extra_data, include_stack_trace, request)

    def error(
        self,
        message: str,
        extra_data: dict[str, Any] | None = None,
        request: Request | None = None,
    ):
        self.log(LogLevel.ERROR, message, extra_data, request=request)

    def crit(
        self,
        message: str,
        extra_data: dict[str, Any] | None = None,
        request: Request | None = None,
    ):
        self.log(LogLevel.CRIT, message, extra_data, request=request)

    def exception(
        self,
        message: str,
        extra_data: dict[str, Any] | None = None,
        request: Request | None = None,
    ):
        exc_info = sys.exc_info()
        stack_trace = (
            ''.join(traceback.format_exception(*exc_info)) if exc_info[0] else None
        )

        entry = self._create_log_entry(
            LogLevel.ERROR, message, extra_data, True, request
        )
        if stack_trace:
            entry.stack_trace = stack_trace

        self._write_log(entry)


class ConsoleLogger(Logger):
    """Logger implementation that writes logs to the console (stderr)"""

    def _write_log(self, entry: LogEntry) -> None:
        stderr = sys.stderr.fileno()
        if settings.app_env == 'development':
            log_entry = self._format_to_string(entry)
        else:
            log_entry = entry.to_json()
        os.write(stderr, (log_entry + '\n').encode())

    def _format_to_string(self, entry: LogEntry) -> str:
        color_codes = {
            LogLevel.DEBUG: '\033[36m',  # Cyan
            LogLevel.INFO: '\033[32m',  # Green
            LogLevel.WARN: '\033[33m',  # Yellow
            LogLevel.ERROR: '\033[31m',  # Red
            LogLevel.CRIT: '\033[35m',  # Magenta
        }
        reset_code = '\033[0m'
        color = color_codes.get(entry.level, reset_code)
        parts = [
            f'{color}{entry.level.name}{reset_code}:',
            f'[{entry.timestamp.isoformat()}]',
            f'{entry.app_name}',
            f'"{entry.message}"',
        ]
        if entry.extra_data:
            parts.append(f'| Extra Data: {json.dumps(entry.extra_data)}')
        if entry.stack_trace:
            parts.append(f'| Stack Trace: {entry.stack_trace}')

        return ' '.join(parts)


# Default Logger
logger = ConsoleLogger(settings.app_name, LogLevel.from_string(settings.log_level))
