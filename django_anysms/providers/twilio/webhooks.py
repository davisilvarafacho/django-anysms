from collections.abc import Mapping
from typing import TYPE_CHECKING

from twilio.request_validator import RequestValidator

from django_anysms.base import MultiValueForm
from django_anysms.events import Channel, DeliveryEvent, normalize_status
from django_anysms.exceptions import InvalidWebhookPayload, InvalidWebhookSignature

if TYPE_CHECKING:
    from .provider import TwilioProvider


def _copy_raw(form: MultiValueForm) -> Mapping[str, tuple[str, ...]]:
    return {
        str(key): tuple(str(value) for value in form.getlist(key))
        for key in form
    }


def _last(raw: Mapping[str, tuple[str, ...]], key: str) -> str | None:
    values = raw.get(key, ())
    return values[-1] if values else None


def _channel_and_addresses(
    from_: str | None,
    to: str | None,
) -> tuple[Channel, str | None, str | None]:
    is_whatsapp = any(
        value is not None and value.startswith("whatsapp:")
        for value in (from_, to)
    )
    if is_whatsapp:
        normalized_from = from_.removeprefix("whatsapp:") if from_ else None
        normalized_to = to.removeprefix("whatsapp:") if to else None
        return Channel.WHATSAPP, normalized_from, normalized_to
    if from_ is not None or to is not None:
        return Channel.SMS, from_, to
    return Channel.UNKNOWN, None, None


def _required(raw: Mapping[str, tuple[str, ...]], key: str) -> str:
    value = _last(raw, key)
    if not value:
        raise InvalidWebhookPayload(f"Twilio callback requires {key}")
    return value


def parse_webhook(
    provider: "TwilioProvider",
    *,
    public_url: str,
    form: MultiValueForm,
    signature: str | None,
) -> DeliveryEvent:
    validator = RequestValidator(provider.auth_token)
    if not validator.validate(public_url, form, signature or ""):
        raise InvalidWebhookSignature("invalid Twilio webhook signature")

    raw = _copy_raw(form)
    message_id = _required(raw, "MessageSid")
    provider_status = _required(raw, "MessageStatus")
    channel, from_, to = _channel_and_addresses(
        _last(raw, "From"),
        _last(raw, "To"),
    )
    return DeliveryEvent(
        provider=provider.name,
        channel=channel,
        message_id=message_id,
        status=normalize_status(provider_status),
        provider_status=provider_status,
        from_=from_,
        to=to,
        error_code=_last(raw, "ErrorCode"),
        error_message=_last(raw, "ChannelStatusMessage"),
        raw=raw,
    )
