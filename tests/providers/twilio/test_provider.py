import pytest

from django_anysms.exceptions import ConfigurationError, MessageValidationError
from django_anysms.messages import SMSMessage
from django_anysms.providers.twilio import TwilioProvider
from tests.providers.twilio.fakes import FakeClient


def test_provider_does_not_expose_credentials_in_repr():
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="super-secret",
        client=FakeClient(),
    )

    assert "super-secret" not in repr(provider)


def test_sender_may_come_from_provider_configuration():
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        from_="+5511999999999",
        client=FakeClient(),
    )
    message = SMSMessage(to="+5511888888888", body="hello")

    assert provider._sender_kwargs(message, {}) == {"from_": "+5511999999999"}


def test_unknown_twilio_option_is_rejected():
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        client=FakeClient(),
    )
    message = SMSMessage(
        to="+5511888888888",
        body="hello",
        provider_options={"twilio": {"typo": True}},
    )

    with pytest.raises(MessageValidationError, match="typo"):
        provider._provider_options(message, allowed={"messaging_service_sid"})


@pytest.mark.parametrize("field", ["account_sid", "auth_token"])
def test_credentials_are_required(field):
    options = {"account_sid": "AC123", "auth_token": "token"}
    options[field] = ""

    with pytest.raises(ConfigurationError, match=field):
        TwilioProvider(**options, client=FakeClient())


def test_sender_strategy_is_required():
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        client=FakeClient(),
    )
    message = SMSMessage(to="+5511888888888", body="hello")

    with pytest.raises(MessageValidationError, match="sender"):
        provider._sender_kwargs(message, {})


def test_explicit_sender_can_select_from_messaging_service_pool():
    provider = TwilioProvider(
        account_sid="AC123",
        auth_token="token",
        from_="+5511999999999",
        messaging_service_sid="MG123",
        client=FakeClient(),
    )
    message = SMSMessage(to="+5511888888888", body="hello")

    assert provider._sender_kwargs(message, {}) == {
        "from_": "+5511999999999",
        "messaging_service_sid": "MG123",
    }
