"""JSON log lines on stdout (structlog 26.1.0), used by the api and the worker.

Never log secrets, guest names, guest IDs or full personal data (MASTER_PROMPT §14).
Values under the keys below are masked before a line is written, at any depth.
"""

import logging

import structlog

SECRET_KEYS = {
    "password", "password_hash", "pin", "pin_hash", "token", "secret", "api_key",
    "authorization", "cookie", "email", "phone", "guest", "guest_name", "guest_id", "guest_ref",
}  # fmt: skip


def _mask(value):
    if isinstance(value, dict):
        return {k: "***" if str(k).lower() in SECRET_KEYS else _mask(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_mask(v) for v in value]
    return value


def mask_secrets(_logger, _method, event_dict):
    return _mask(event_dict)


def setup() -> None:
    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,  # adds request_id
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),  # UTC
            mask_secrets,
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
