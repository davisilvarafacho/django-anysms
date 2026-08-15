from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType


class Channel(str, Enum):
    SMS = "sms"
    WHATSAPP = "whatsapp"
    UNKNOWN = "unknown"


class MessageStatus(str, Enum):
    ACCEPTED = "accepted"
    SCHEDULED = "scheduled"
    QUEUED = "queued"
    SENDING = "sending"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"
    UNDELIVERED = "undelivered"
    CANCELED = "canceled"
    UNKNOWN = "unknown"


def normalize_status(value: str | None) -> MessageStatus:
    try:
        return MessageStatus(value)
    except (TypeError, ValueError):
        return MessageStatus.UNKNOWN


@dataclass(frozen=True)
class DeliveryEvent:
    provider: str
    channel: Channel
    message_id: str
    status: MessageStatus
    provider_status: str
    from_: str | None
    to: str | None
    error_code: str | None
    error_message: str | None
    raw: Mapping[str, tuple[str, ...]]

    def __post_init__(self) -> None:
        frozen_raw = MappingProxyType(
            {key: tuple(values) for key, values in self.raw.items()}
        )
        object.__setattr__(self, "raw", frozen_raw)

