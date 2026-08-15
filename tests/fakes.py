from django_anysms.base import BaseProvider, MultiValueForm
from django_anysms.events import Channel, DeliveryEvent, MessageStatus
from django_anysms.exceptions import AnySMSError
from django_anysms.messages import SMSMessage, WhatsAppMessage
from django_anysms.results import SendResult


class DummyProvider(BaseProvider):
    name = "fake"

    def __init__(
        self,
        *,
        label: str = "fake",
        error: AnySMSError | None = None,
    ) -> None:
        self.label = label
        self.error = error
        self.last_message: SMSMessage | WhatsAppMessage | None = None

    def _send(self, message: SMSMessage | WhatsAppMessage) -> SendResult:
        self.last_message = message
        if self.error is not None:
            raise self.error
        return SendResult(
            provider=self.name,
            channel=message.channel,
            accepted=True,
            message_id="fake-123",
            status=MessageStatus.QUEUED,
            provider_status="queued",
            from_=message.from_,
            to=message.to,
            error=None,
            raw={},
        )

    def send_sms(self, message: SMSMessage) -> SendResult:
        return self._send(message)

    def send_whatsapp(self, message: WhatsAppMessage) -> SendResult:
        return self._send(message)

    def parse_webhook(
        self,
        *,
        public_url: str,
        form: MultiValueForm,
        signature: str | None,
    ) -> DeliveryEvent:
        return DeliveryEvent(
            provider=self.name,
            channel=Channel.UNKNOWN,
            message_id="fake-123",
            status=MessageStatus.UNKNOWN,
            provider_status="unknown",
            from_=None,
            to=None,
            error_code=None,
            error_message=None,
            raw={},
        )
