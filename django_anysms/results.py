from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from .events import Channel, MessageStatus
from .exceptions import AnySMSError


@dataclass(frozen=True)
class SendResult:
    provider: str
    channel: Channel
    accepted: bool
    message_id: str | None
    status: MessageStatus
    provider_status: str | None
    from_: str | None
    to: str
    error: AnySMSError | None
    raw: Mapping[str, Any]

    def __post_init__(self) -> None:
        object.__setattr__(self, "raw", MappingProxyType(dict(self.raw)))

    @classmethod
    def failure(
        cls,
        *,
        provider: str,
        channel: Channel,
        to: str,
        error: AnySMSError,
    ) -> "SendResult":
        return cls(
            provider=provider,
            channel=channel,
            accepted=False,
            message_id=getattr(error, "message_id", None),
            status=MessageStatus.UNKNOWN,
            provider_status=None,
            from_=None,
            to=to,
            error=error,
            raw={},
        )
