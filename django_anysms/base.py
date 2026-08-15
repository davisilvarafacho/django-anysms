from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from .events import DeliveryEvent
    from .messages import SMSMessage, WhatsAppMessage
    from .results import SendResult


class MultiValueForm(Protocol):
    def __iter__(self) -> Iterator[str]: ...

    def getlist(self, key: str) -> list[str]: ...

    def get(self, key: str, default: str | None = None) -> str | None: ...


class BaseProvider(ABC):
    name: str

    @abstractmethod
    def send_sms(self, message: "SMSMessage") -> "SendResult": ...

    @abstractmethod
    def send_whatsapp(self, message: "WhatsAppMessage") -> "SendResult": ...

    @abstractmethod
    def parse_webhook(
        self,
        *,
        public_url: str,
        form: MultiValueForm,
        signature: str | None,
    ) -> "DeliveryEvent": ...
