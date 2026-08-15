import pytest

from django_anysms.exceptions import MessageValidationError
from django_anysms.messages import WhatsAppMessage
from django_anysms.providers.twilio import TwilioProvider
from tests.providers.twilio.fakes import FakeClient


def make_provider(
    *,
    from_: str | None = "+5511999999999",
    messaging_service_sid: str | None = None,
) -> tuple[TwilioProvider, FakeClient]:
    client = FakeClient()
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        from_=from_,
        messaging_service_sid=messaging_service_sid,
        client=client,
    )
    return provider, client


def test_free_text_adds_channel_prefix_only_at_provider_boundary():
    provider, client = make_provider()
    message = WhatsAppMessage(to="+5511888888888", body="Olá")

    result = provider.send_whatsapp(message)

    assert message.to == "+5511888888888"
    assert client.messages.kwargs == {
        "to": "whatsapp:+5511888888888",
        "from_": "whatsapp:+5511999999999",
        "body": "Olá",
    }
    assert result.to == "+5511888888888"
    assert result.from_ == "+5511999999999"


def test_template_serializes_variables_and_omits_body():
    provider, client = make_provider()
    message = WhatsAppMessage(
        to="+5511888888888",
        content_sid="HX123",
        variables={"1": "Rafael", "2": "15/08/2026"},
    )

    provider.send_whatsapp(message)

    assert client.messages.kwargs["content_sid"] == "HX123"
    assert client.messages.kwargs["content_variables"] == (
        '{"1":"Rafael","2":"15/08/2026"}'
    )
    assert "body" not in client.messages.kwargs


def test_template_without_variables_omits_content_variables():
    provider, client = make_provider()

    provider.send_whatsapp(WhatsAppMessage(to="+5511888888888", content_sid="HX123"))

    assert "content_variables" not in client.messages.kwargs


def test_messaging_service_is_not_prefixed_and_callback_is_forwarded():
    provider, client = make_provider(from_=None, messaging_service_sid="MG123")

    provider.send_whatsapp(
        WhatsAppMessage(
            to="+5511888888888",
            body="Olá",
            status_callback="https://example.com/status/",
        )
    )

    assert client.messages.kwargs == {
        "to": "whatsapp:+5511888888888",
        "messaging_service_sid": "MG123",
        "body": "Olá",
        "status_callback": "https://example.com/status/",
    }


def test_configured_whatsapp_sender_must_be_e164():
    provider, _ = make_provider(from_="ACME")

    with pytest.raises(MessageValidationError, match="from_"):
        provider.send_whatsapp(WhatsAppMessage(to="+5511888888888", body="hello"))


@pytest.mark.parametrize("sid", ["SM123", "MG123", "XE123"])
def test_content_sid_requires_hx_prefix_before_external_call(sid):
    provider, client = make_provider()

    with pytest.raises(MessageValidationError, match="HX"):
        provider.send_whatsapp(WhatsAppMessage(to="+5511888888888", content_sid=sid))

    assert client.messages.kwargs is None
