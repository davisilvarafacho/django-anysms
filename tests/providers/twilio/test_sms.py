import pytest
from requests.exceptions import Timeout
from twilio.base.exceptions import TwilioRestException, TwilioServiceException

from django_anysms.events import MessageStatus
from django_anysms.exceptions import ProviderError
from django_anysms.messages import SMSMessage
from django_anysms.providers.twilio import TwilioProvider
from tests.providers.twilio.fakes import FakeClient


def test_sms_serializes_common_fields_and_returns_result():
    client = FakeClient(status="queued", sid="SM123")
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        from_="+5511999999999",
        client=client,
    )
    message = SMSMessage(
        to="+5511888888888",
        body="Seu codigo e 123456",
        status_callback="https://example.com/status/",
    )

    result = provider.send_sms(message)

    assert client.messages.kwargs == {
        "to": "+5511888888888",
        "from_": "+5511999999999",
        "body": "Seu codigo e 123456",
        "status_callback": "https://example.com/status/",
    }
    assert result.message_id == "SM123"
    assert result.status is MessageStatus.QUEUED
    assert result.raw["sid"] == "SM123"
    assert result.raw["body"] == "Seu codigo e 123456"
    assert result.raw["future_attribute"] == "preserved"


def test_sms_can_use_messaging_service_option():
    client = FakeClient()
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        client=client,
    )
    message = SMSMessage(
        to="+5511888888888",
        body="hello",
        provider_options={"twilio": {"messaging_service_sid": "MG123"}},
    )

    provider.send_sms(message)

    assert client.messages.kwargs["messaging_service_sid"] == "MG123"
    assert "from_" not in client.messages.kwargs


def test_twilio_rest_error_is_normalized():
    twilio_error = TwilioRestException(
        400,
        "/Messages.json",
        "not a mobile number",
        code=21614,
        method="POST",
        details={"field": "To"},
    )
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        from_="+5511999999999",
        client=FakeClient(error=twilio_error),
    )

    with pytest.raises(ProviderError) as captured:
        provider.send_sms(SMSMessage(to="+5511888888888", body="hello"))

    assert captured.value.status_code == 400
    assert captured.value.provider_code == "21614"
    assert captured.value.details == {"field": "To"}


def test_twilio_service_error_is_normalized():
    twilio_error = TwilioServiceException(
        "https://example.com/problem",
        "Validation failed",
        400,
        20001,
        detail="Invalid destination",
        errors=[{"pointer": "/to", "detail": "invalid"}],
        method="POST",
        uri="/Messages.json",
    )
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        from_="+5511999999999",
        client=FakeClient(error=twilio_error),
    )

    with pytest.raises(ProviderError) as captured:
        provider.send_sms(SMSMessage(to="+5511888888888", body="hello"))

    assert captured.value.status_code == 400
    assert captured.value.provider_code == "20001"
    assert captured.value.details["errors"] == [{"pointer": "/to", "detail": "invalid"}]


def test_transport_timeout_is_normalized():
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        from_="+5511999999999",
        client=FakeClient(error=Timeout("timed out")),
    )

    with pytest.raises(ProviderError, match="timed out"):
        provider.send_sms(SMSMessage(to="+5511888888888", body="hello"))
