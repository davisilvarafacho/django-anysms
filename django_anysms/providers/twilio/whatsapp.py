import json
from typing import TYPE_CHECKING

from django_anysms.exceptions import MessageValidationError
from django_anysms.messages import WhatsAppMessage, _validate_e164
from django_anysms.results import SendResult

if TYPE_CHECKING:
    from .provider import TwilioProvider


def _channel_address(value: str, *, field_name: str) -> str:
    _validate_e164(value, field_name=field_name)
    return f"whatsapp:{value}"


def send_whatsapp(
    provider: "TwilioProvider",
    message: WhatsAppMessage,
) -> SendResult:
    options = provider._provider_options(
        message,
        allowed={"messaging_service_sid"},
    )
    sender = provider._sender_kwargs(message, options)
    if "from_" in sender:
        sender["from_"] = _channel_address(sender["from_"], field_name="from_")

    params: dict[str, object] = {
        "to": _channel_address(message.to, field_name="to"),
        **sender,
    }
    if message.body is not None:
        params["body"] = message.body
    else:
        if message.content_sid is None or not message.content_sid.startswith("HX"):
            raise MessageValidationError("content_sid must be an HX SID")
        params["content_sid"] = message.content_sid
        if message.variables is not None:
            params["content_variables"] = json.dumps(
                dict(message.variables),
                ensure_ascii=False,
                separators=(",", ":"),
            )
    if message.status_callback is not None:
        params["status_callback"] = message.status_callback

    return provider._create_message(
        params=params,
        channel=message.channel,
        to=message.to,
    )
