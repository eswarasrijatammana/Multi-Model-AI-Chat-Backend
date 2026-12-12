"""Exceptions and HTTP-status classification (exercise 8)."""
from dataclasses import dataclass


class ConfigError(Exception):
    """Local configuration problem (missing key/model/package). Raised BEFORE any network call."""


class UnknownProviderError(ValueError):
    """The requested provider name is not in the registry."""


class PromptRejected(ValueError):
    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


class ProviderError(Exception):
    def __init__(self, message, status_code=None, retry_after=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after


class StreamInterrupted(Exception):
    pass


class ToolError(Exception):
    pass


@dataclass(frozen=True)
class ErrorPolicy:
    kind: str
    retry: bool
    action: str
    user_message: str


def classify_status(code):
    """Decide what to do for an HTTP status: retry, correct configuration, or show a failure."""
    if code == 401:
        return ErrorPolicy("auth", False, "correct configuration",
                           "Authentication failed (401). Check that the API key is set correctly. Not retrying.")
    if code == 429:
        return ErrorPolicy("rate_limit", True, "retry with backoff",
                           "Rate limit reached (429). Retried with backoff; slow down if this continues.")
    if code == 503:
        return ErrorPolicy("unavailable", True, "retry, then show temporary failure",
                           "Provider temporarily unavailable (503). Please try again later.")
    if isinstance(code, int) and 500 <= code < 600:
        return ErrorPolicy("server_error", True, "retry, then show temporary failure",
                           f"Provider server error ({code}). Please try again later.")
    if isinstance(code, int) and 400 <= code < 500:
        return ErrorPolicy("bad_request", False, "fix the request",
                           f"The provider rejected the request ({code}). Not retrying.")
    return ErrorPolicy("unknown", False, "show failure", "The provider call failed for an unknown reason.")
