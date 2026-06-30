from __future__ import annotations


class StayqueryError(Exception):
    """Base exception for user-facing Stayquery errors."""


class OpenAIConfigurationError(StayqueryError):
    """Raised when an OpenAI-backed command is missing required configuration."""


class SourceAPIConfigurationError(StayqueryError):
    """Raised when source API sync is missing required configuration."""


class SourceAPIError(StayqueryError):
    """Raised when source API sync fails after configuration is present."""
