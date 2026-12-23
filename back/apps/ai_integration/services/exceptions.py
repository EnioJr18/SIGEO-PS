"""Exceptions responsibilities for the Gemini integration."""


class AIConfigurationError(RuntimeError):
    """Raised when the AI provider is not configured locally."""

class AIEmptyResponseError(RuntimeError):
    """Raised when Gemini returns no usable text."""

class AIExternalServiceError(RuntimeError):
    """Raised when Gemini fails during an external call."""

class AIProviderUnavailableError(RuntimeError):
    """Raised when Gemini is temporarily unavailable or out of quota."""
