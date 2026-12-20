import contextvars
import json
import logging
import re
import sys
import time
from datetime import datetime, timezone
from typing import Any, Optional

import boto3
from botocore.exceptions import BotoCoreError, ClientError

request_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "request_id", default=None
)
recipe_id_ctx: contextvars.ContextVar[Optional[str]] = contextvars.ContextVar(
    "recipe_id", default=None
)

# Keys whose values must never appear in logs
_SENSITIVE_KEYS = {
    "api_key",
    "authorization",
    "aws_access_key_id",
    "aws_secret_access_key",
    "aws_session_token",
    "gemini_api_key",
    "secret",
    "token",
    "password",
    "upload_url",
    "download_url",
    "presigned_url",
    "part_urls",
    "transcript",
    "transcript_text",
    "recording_bytes",
    "file_bytes",
    "audio_bytes",
    "video_bytes",
}

_PRESIGNED_URL_PATTERN = re.compile(
    r"https?://[^\s\"']*(?:X-Amz-Signature|AWSAccessKeyId|Signature)=[^\s\"']*",
    re.IGNORECASE,
)


def _redact_value(key: str, value: Any) -> Any:
    if key.lower() in _SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, str):
        return _PRESIGNED_URL_PATTERN.sub("[REDACTED_PRESIGNED_URL]", value)
    if isinstance(value, dict):
        return {k: _redact_value(str(k), v) for k, v in value.items()}
    if isinstance(value, list):
        return [_redact_value(key, item) for item in value]
    return value


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON with sensitive data redacted."""

    _RESERVED = {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "message",
    }

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _PRESIGNED_URL_PATTERN.sub(
                "[REDACTED_PRESIGNED_URL]", record.getMessage()
            ),
        }

        ctx_request_id = request_id_ctx.get()
        if ctx_request_id:
            payload["request_id"] = ctx_request_id

        ctx_recipe_id = recipe_id_ctx.get()
        if ctx_recipe_id:
            payload["recipe_id"] = ctx_recipe_id

        for key, value in record.__dict__.items():
            if key not in self._RESERVED and not key.startswith("_"):
                payload[key] = _redact_value(key, value)

        if record.exc_info:
            exc_text = self.formatException(record.exc_info)
            payload["exception"] = _PRESIGNED_URL_PATTERN.sub(
                "[REDACTED_PRESIGNED_URL]", exc_text
            )

        return json.dumps(payload, default=str)


class CloudWatchLogsHandler(logging.Handler):
    """Sends structured JSON log events to Amazon CloudWatch Logs."""

    def __init__(
        self,
        log_group: str,
        log_stream: str,
        region_name: str,
        logs_client: Optional[Any] = None,
    ) -> None:
        super().__init__()
        self._log_group = log_group
        self._log_stream = log_stream
        self._client = logs_client or boto3.client("logs", region_name=region_name)
        self._sequence_token: Optional[str] = None
        self._initialized = False

    def _ensure_stream(self) -> None:
        if self._initialized:
            return
        try:
            self._client.create_log_group(logGroupName=self._log_group)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "ResourceAlreadyExistsException":
                raise
        try:
            self._client.create_log_stream(
                logGroupName=self._log_group,
                logStreamName=self._log_stream,
            )
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") != "ResourceAlreadyExistsException":
                raise
        self._initialized = True

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._ensure_stream()
            message = self.format(record)
            kwargs: dict[str, Any] = {
                "logGroupName": self._log_group,
                "logStreamName": self._log_stream,
                "logEvents": [
                    {
                        "timestamp": int(time.time() * 1000),
                        "message": message,
                    }
                ],
            }
            if self._sequence_token:
                kwargs["sequenceToken"] = self._sequence_token

            response = self._client.put_log_events(**kwargs)
            self._sequence_token = response.get("nextSequenceToken")
        except (ClientError, BotoCoreError):
            # Never crash application requests if CloudWatch is unreachable
            self.handleError(record)


def configure_logging(
    level: str = "INFO",
    *,
    enable_cloudwatch: bool = False,
    cloudwatch_log_group: str = "/andaaz-se/backend",
    cloudwatch_log_stream: str = "api",
    aws_region: str = "ap-south-1",
    logs_client: Optional[Any] = None,
) -> None:
    """Configure root structured logging and optional CloudWatch Logs shipping."""
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, level.upper(), logging.INFO))

    formatter = JsonFormatter()
    stdout_handler = logging.StreamHandler(sys.stdout)
    stdout_handler.setFormatter(formatter)

    root_logger.handlers.clear()
    root_logger.addHandler(stdout_handler)

    if enable_cloudwatch:
        cw_handler = CloudWatchLogsHandler(
            log_group=cloudwatch_log_group,
            log_stream=cloudwatch_log_stream,
            region_name=aws_region,
            logs_client=logs_client,
        )
        cw_handler.setFormatter(formatter)
        root_logger.addHandler(cw_handler)


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger."""
    return logging.getLogger(name)
