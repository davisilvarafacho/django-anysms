from collections.abc import Mapping, Sequence

import pytest
from django.http import QueryDict
from twilio.request_validator import RequestValidator

from django_anysms.events import Channel, MessageStatus
from django_anysms.exceptions import InvalidWebhookPayload, InvalidWebhookSignature
from django_anysms.providers.twilio import TwilioProvider
from tests.providers.twilio.fakes import FakeClient


def make_provider(*, auth_token: str = "token") -> TwilioProvider:
    return TwilioProvider(
        account_sid="AC123",
        auth_token=auth_token,
        client=FakeClient(),
    )


def signed_form(
    token: str,
    url: str,
    values: Mapping[str, Sequence[str]],
) -> tuple[QueryDict, str]:
    form = QueryDict("", mutable=True)
    for key, items in values.items():
        form.setlist(key, items)
    form._mutable = False
    signature = RequestValidator(token).compute_signature(url, form)
    return form, signature


def test_valid_callback_returns_normalized_immutable_event():
    provider = make_provider()
    url = "https://example.com/twilio/status/?tenant=1"
    form, signature = signed_form(
        "token",
        url,
        {
            "MessageSid": ["SM123"],
            "MessageStatus": ["delivered"],
            "From": ["+5511999999999"],
            "To": ["+5511888888888"],
            "FutureField": ["one", "two"],
        },
    )

    event = provider.parse_webhook(
        public_url=url,
        form=form,
        signature=signature,
    )

    assert event.channel is Channel.SMS
    assert event.status is MessageStatus.DELIVERED
    assert event.raw["FutureField"] == ("one", "two")


def test_whatsapp_addresses_are_normalized_back_to_e164():
    provider = make_provider()
    url = "https://example.com/twilio/status/"
    form, signature = signed_form(
        "token",
        url,
        {
            "MessageSid": ["SM456"],
            "MessageStatus": ["read"],
            "From": ["whatsapp:+5511999999999"],
            "To": ["whatsapp:+5511888888888"],
        },
    )

    event = provider.parse_webhook(
        public_url=url,
        form=form,
        signature=signature,
    )

    assert event.channel is Channel.WHATSAPP
    assert event.from_ == "+5511999999999"
    assert event.to == "+5511888888888"


@pytest.mark.parametrize("signature", [None, "invalid"])
def test_missing_or_invalid_signature_is_rejected(signature):
    form = QueryDict("MessageSid=SM123&MessageStatus=delivered")

    with pytest.raises(InvalidWebhookSignature):
        make_provider().parse_webhook(
            public_url="https://example.com/status/",
            form=form,
            signature=signature,
        )


@pytest.mark.parametrize("missing", ["MessageSid", "MessageStatus"])
def test_required_fields_are_checked_after_signature_validation(missing):
    url = "https://example.com/status/"
    values = {
        "MessageSid": ["SM123"],
        "MessageStatus": ["delivered"],
    }
    values.pop(missing)
    form, signature = signed_form("token", url, values)

    with pytest.raises(InvalidWebhookPayload, match=missing):
        make_provider().parse_webhook(
            public_url=url,
            form=form,
            signature=signature,
        )


def test_unknown_status_and_provider_diagnostics_are_preserved():
    url = "https://example.com/status/"
    form, signature = signed_form(
        "token",
        url,
        {
            "MessageSid": ["SM123"],
            "MessageStatus": ["future-status"],
            "ErrorCode": ["63016"],
            "ChannelStatusMessage": ["Template required"],
        },
    )

    event = make_provider().parse_webhook(
        public_url=url,
        form=form,
        signature=signature,
    )

    assert event.status is MessageStatus.UNKNOWN
    assert event.provider_status == "future-status"
    assert event.error_code == "63016"
    assert event.error_message == "Template required"


def test_callbacks_are_not_rejected_when_states_arrive_in_reverse_order():
    provider = make_provider()
    url = "https://example.com/status/"
    statuses = []
    for status in ("delivered", "sent"):
        form, signature = signed_form(
            "token",
            url,
            {"MessageSid": ["SM123"], "MessageStatus": [status]},
        )
        statuses.append(
            provider.parse_webhook(
                public_url=url,
                form=form,
                signature=signature,
            ).status
        )

    assert statuses == [MessageStatus.DELIVERED, MessageStatus.SENT]
