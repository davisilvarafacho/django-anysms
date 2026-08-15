import re
from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, ClassVar
from urllib.parse import urlparse

from .base import BaseProvider
from .events import Channel
from .exceptions import AnySMSError, MessageValidationError
from .results import SendResult

E164_PATTERN = re.compile(r"^\+[1-9]\d{1,14}$")


def _validate_e164(value: str, *, field_name: str) -> None:
    if E164_PATTERN.fullmatch(value) is None:
        raise MessageValidationError(f"{field_name} must be in E.164 format")


@dataclass(frozen=True, kw_only=True)
class BaseMessage(ABC):
    to: str
    from_: str | None = None
    status_callback: str | None = None
    provider_options: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)

    channel: ClassVar[Channel]

    def __post_init__(self) -> None:
        _validate_e164(self.to, field_name="to")
        if self.from_ is not None:
            if not self.from_.strip():
                raise MessageValidationError("from_ must not be blank")
            if self.from_.startswith("whatsapp:"):
                raise MessageValidationError("from_ must not include a channel prefix")
            if self.from_.startswith("+"):
                _validate_e164(self.from_, field_name="from_")
        if self.status_callback is not None:
            parsed = urlparse(self.status_callback)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise MessageValidationError(
                    "status_callback must be an absolute HTTP URL"
                )

        try:
            frozen_options = {
                name: MappingProxyType(dict(options))
                for name, options in self.provider_options.items()
            }
        except (AttributeError, TypeError, ValueError) as error:
            raise MessageValidationError(
                "provider_options must be a nested mapping"
            ) from error
        object.__setattr__(
            self,
            "provider_options",
            MappingProxyType(frozen_options),
        )

    def send(
        self,
        *,
        using: str | None = None,
        provider: BaseProvider | None = None,
        fail_silently: bool = False,
    ) -> SendResult:
        if provider is not None and using is not None:
            raise TypeError("provider and using are mutually exclusive")
        resolved_provider = provider
        try:
            if resolved_provider is None:
                from .registry import get_provider

                resolved_provider = get_provider(using)
            return self._send(resolved_provider)
        except AnySMSError as error:
            if not fail_silently:
                raise
            return SendResult.failure(
                provider=(
                    resolved_provider.name
                    if resolved_provider is not None
                    else using or "default"
                ),
                channel=self.channel,
                to=self.to,
                error=error,
            )

    @abstractmethod
    def _send(self, provider: BaseProvider) -> SendResult: ...


@dataclass(frozen=True, kw_only=True)
class SMSMessage(BaseMessage):
    body: str

    channel: ClassVar[Channel] = Channel.SMS

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.body.strip():
            raise MessageValidationError("SMS body must not be blank")

    def _send(self, provider: BaseProvider) -> SendResult:
        return provider.send_sms(self)


@dataclass(frozen=True, kw_only=True)
class WhatsAppMessage(BaseMessage):
    body: str | None = None
    content_sid: str | None = None
    variables: Mapping[str, str] | None = None

    channel: ClassVar[Channel] = Channel.WHATSAPP

    def __post_init__(self) -> None:
        super().__post_init__()
        if self.from_ is not None:
            _validate_e164(self.from_, field_name="from_")
        has_body = self.body is not None
        has_template = self.content_sid is not None
        if has_body == has_template:
            raise MessageValidationError(
                "WhatsApp message requires either body or content_sid"
            )
        if self.body is not None and not self.body.strip():
            raise MessageValidationError("WhatsApp body must not be blank")
        if self.content_sid is not None and not self.content_sid.strip():
            raise MessageValidationError("content_sid must not be blank")
        if self.variables is not None:
            if self.content_sid is None:
                raise MessageValidationError("variables require content_sid")
            try:
                variables = MappingProxyType(dict(self.variables))
            except (TypeError, ValueError) as error:
                raise MessageValidationError("variables must be a mapping") from error
            object.__setattr__(self, "variables", variables)

    def _send(self, provider: BaseProvider) -> SendResult:
        return provider.send_whatsapp(self)
