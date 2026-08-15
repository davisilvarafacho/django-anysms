from collections.abc import Mapping, Set
from typing import Any, cast

from django_anysms.base import BaseProvider, MultiValueForm
from django_anysms.events import Channel, DeliveryEvent, normalize_status
from django_anysms.exceptions import (
    ConfigurationError,
    MessageValidationError,
    ProviderError,
    ProviderNotInstalledError,
)
from django_anysms.messages import BaseMessage, SMSMessage, WhatsAppMessage
from django_anysms.results import SendResult

RESPONSE_FIELDS = (
    "sid",
    "status",
    "from_",
    "to",
    "messaging_service_sid",
    "num_segments",
    "error_code",
    "error_message",
    "date_created",
    "date_sent",
    "price",
    "price_unit",
    "uri",
)


def _plain_status(value: object) -> str | None:
    if value is None:
        return None
    enum_value = getattr(value, "value", value)
    return str(enum_value)


def _strip_channel_prefix(value: str | None) -> str | None:
    if value is None:
        return None
    return value.removeprefix("whatsapp:")


class TwilioProvider(BaseProvider):
    name = "twilio"

    def __init__(
        self,
        *,
        account_sid: str,
        auth_token: str,
        from_: str | None = None,
        messaging_service_sid: str | None = None,
        client: Any | None = None,
    ) -> None:
        if not account_sid:
            raise ConfigurationError("account_sid must not be blank")
        if not auth_token:
            raise ConfigurationError("auth_token must not be blank")
        try:
            from twilio.base.exceptions import TwilioRestException
            from twilio.rest import Client
        except ImportError as error:
            raise ProviderNotInstalledError(
                "Install django-anysms[twilio] to use TwilioProvider"
            ) from error

        self.account_sid = account_sid
        self.auth_token = auth_token
        self.from_ = from_
        self.messaging_service_sid = messaging_service_sid
        self.client = client or Client(account_sid, auth_token)
        self._rest_exception_type: type[Exception] = TwilioRestException

    def __repr__(self) -> str:
        return f"TwilioProvider(account_sid='...{self.account_sid[-4:]}')"

    def _provider_options(
        self,
        message: BaseMessage,
        *,
        allowed: Set[str],
    ) -> dict[str, Any]:
        options = dict(message.provider_options.get(self.name, {}))
        unknown = set(options) - set(allowed)
        if unknown:
            names = ", ".join(sorted(unknown))
            raise MessageValidationError(f"unknown Twilio options: {names}")
        return options

    def _sender_kwargs(
        self,
        message: BaseMessage,
        options: Mapping[str, Any],
    ) -> dict[str, str]:
        sender = message.from_ or self.from_
        service_sid = options.get(
            "messaging_service_sid",
            self.messaging_service_sid,
        )
        if sender is None and service_sid is None:
            raise MessageValidationError("Twilio sender is not configured")

        result: dict[str, str] = {}
        if sender is not None:
            result["from_"] = sender
        if service_sid is not None:
            result["messaging_service_sid"] = str(service_sid)
        return result

    def _create_message(
        self,
        *,
        params: Mapping[str, Any],
        channel: Channel,
        to: str,
    ) -> SendResult:
        try:
            response = self.client.messages.create(**dict(params))
        except self._rest_exception_type as error:
            details = getattr(error, "details", None)
            provider_code = getattr(error, "code", None)
            raise ProviderError(
                str(error),
                provider=self.name,
                status_code=getattr(error, "status", None),
                provider_code=(
                    str(provider_code) if provider_code is not None else None
                ),
                details=details if isinstance(details, Mapping) else {},
            ) from error

        provider_status = _plain_status(getattr(response, "status", None))
        raw = {field: getattr(response, field, None) for field in RESPONSE_FIELDS}
        return SendResult(
            provider=self.name,
            channel=channel,
            accepted=True,
            message_id=getattr(response, "sid", None),
            status=normalize_status(provider_status),
            provider_status=provider_status,
            from_=_strip_channel_prefix(getattr(response, "from_", None)),
            to=to,
            error=None,
            raw=raw,
        )

    def send_sms(self, message: SMSMessage) -> SendResult:
        from .sms import send_sms

        return cast(SendResult, send_sms(self, message))

    def send_whatsapp(self, message: WhatsAppMessage) -> SendResult:
        from .whatsapp import send_whatsapp

        return cast(SendResult, send_whatsapp(self, message))

    def parse_webhook(
        self,
        *,
        public_url: str,
        form: MultiValueForm,
        signature: str | None,
    ) -> DeliveryEvent:
        from .webhooks import parse_webhook

        return cast(
            DeliveryEvent,
            parse_webhook(
                self,
                public_url=public_url,
                form=form,
                signature=signature,
            ),
        )
