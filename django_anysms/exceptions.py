from collections.abc import Mapping
from types import MappingProxyType
from typing import Any


class AnySMSError(Exception):
    """Base exception for all expected django-anysms failures."""


class ConfigurationError(AnySMSError):
    """Raised when provider configuration is missing or invalid."""


class MessageValidationError(AnySMSError):
    """Raised when a message cannot be sent as declared."""


class ProviderNotInstalledError(AnySMSError):
    """Raised when an optional provider dependency is unavailable."""


class ProviderError(AnySMSError):
    """A normalized error returned by an external provider."""

    def __init__(
        self,
        message: str,
        *,
        provider: str,
        status_code: int | None = None,
        provider_code: str | None = None,
        message_id: str | None = None,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.provider_code = provider_code
        self.message_id = message_id
        self.details = MappingProxyType(dict(details or {}))


class WebhookError(AnySMSError):
    """Base exception for invalid provider callbacks."""


class InvalidWebhookSignature(WebhookError):
    """Raised when a callback signature is absent or invalid."""


class InvalidWebhookPayload(WebhookError):
    """Raised when an authenticated callback lacks required fields."""
