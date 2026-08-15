import pytest

from django_anysms.exceptions import MessageValidationError, ProviderError
from django_anysms.messages import SMSMessage, WhatsAppMessage
from tests.fakes import DummyProvider


def test_sms_sends_through_explicit_provider():
    provider = DummyProvider()
    message = SMSMessage(to="+5511888888888", body="hello")

    result = message.send(provider=provider)

    assert result.accepted is True
    assert provider.last_message is message


@pytest.mark.parametrize("to", ["5511888888888", "+05511888888888", "+55 abc"])
def test_recipient_must_be_e164(to):
    with pytest.raises(MessageValidationError):
        SMSMessage(to=to, body="hello")


def test_whatsapp_requires_exactly_one_content_mode():
    with pytest.raises(MessageValidationError):
        WhatsAppMessage(to="+5511888888888")
    with pytest.raises(MessageValidationError):
        WhatsAppMessage(to="+5511888888888", body="hello", content_sid="HX123")


def test_whatsapp_template_accepts_mapping_variables():
    message = WhatsAppMessage(
        to="+5511888888888",
        content_sid="HX123",
        variables={"1": "Rafael"},
    )

    assert message.variables == {"1": "Rafael"}


def test_fail_silently_returns_failure_result():
    provider = DummyProvider(error=ProviderError("nope", provider="fake"))
    result = SMSMessage(to="+5511888888888", body="hello").send(
        provider=provider,
        fail_silently=True,
    )

    assert result.accepted is False
    assert isinstance(result.error, ProviderError)


def test_provider_and_using_are_mutually_exclusive():
    with pytest.raises(TypeError):
        SMSMessage(to="+5511888888888", body="hello").send(
            provider=DummyProvider(),
            using="fake",
        )


def test_status_callback_must_be_absolute_http_url():
    with pytest.raises(MessageValidationError):
        SMSMessage(
            to="+5511888888888",
            body="hello",
            status_callback="/callbacks/status/",
        )
