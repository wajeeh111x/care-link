"""Redaction helpers for database-related diagnostics."""

import re

_CREDENTIAL_URL = re.compile(
    r"\b[a-z][a-z0-9+.-]*://[^\s/'\"<>:@]+(?::[^\s/'\"<>@]*)?@[^\s'\"<>]+",
    re.IGNORECASE,
)
_QUOTED_SECRET_FIELD = re.compile(
    r"(?i)(\b(?:password|passwd|pwd|secret|api[_-]?key)\b\s*[:=]\s*)(['\"])(.*?)(\2)"
)
_BARE_SECRET_FIELD = re.compile(
    r"(?i)(\b(?:password|passwd|pwd|secret|api[_-]?key)\b\s*[:=]\s*)(?!['\"])([^,\s}\]]+)"
)


def redact_database_diagnostic(value: object) -> str:
    """Return safe diagnostic text without URL userinfo or secret field values."""
    text = str(value)
    text = _CREDENTIAL_URL.sub("[REDACTED DATABASE URL]", text)
    text = _QUOTED_SECRET_FIELD.sub(r"\1\2[REDACTED]\4", text)
    return _BARE_SECRET_FIELD.sub(r"\1[REDACTED]", text)
