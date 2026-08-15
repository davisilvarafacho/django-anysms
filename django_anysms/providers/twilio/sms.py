from typing import TYPE_CHECKING

from django_anysms.messages import SMSMessage
from django_anysms.results import SendResult

if TYPE_CHECKING:
    from .provider import TwilioProvider


def send_sms(provider: "TwilioProvider", message: SMSMessage) -> SendResult:
    options = provider._provider_options(
        message,
        allowed={"messaging_service_sid"},
    )
    params: dict[str, object] = {
        "to": message.to,
        "body": message.body,
        **provider._sender_kwargs(message, options),
    }
    if message.status_callback is not None:
        params["status_callback"] = message.status_callback
    return provider._create_message(
        params=params,
        channel=message.channel,
        to=message.to,
    )
