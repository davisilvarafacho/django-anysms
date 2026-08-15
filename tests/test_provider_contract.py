from collections.abc import Iterator

import pytest

from django_anysms.base import BaseProvider
from django_anysms.events import DeliveryEvent
from django_anysms.messages import SMSMessage, WhatsAppMessage
from django_anysms.results import SendResult
from tests.fakes import DummyProvider


class EmptyForm:
    def __iter__(self) -> Iterator[str]:
        return iter(())

    def getlist(self, key: str) -> list[str]:
        return []

    def get(self, key: str, default: str | None = None) -> str | None:
        return default


class ProviderContract:
    @pytest.fixture
    def provider(self) -> BaseProvider:
        raise NotImplementedError

    def test_sends_sms_with_normalized_result(self, provider: BaseProvider):
        result = provider.send_sms(
            SMSMessage(to="+5511888888888", body="contract test")
        )

        assert isinstance(result, SendResult)
        assert result.provider == provider.name

    def test_sends_whatsapp_with_same_result_interface(
        self,
        provider: BaseProvider,
    ):
        result = provider.send_whatsapp(
            WhatsAppMessage(to="+5511888888888", body="contract test")
        )

        assert isinstance(result, SendResult)
        assert result.provider == provider.name

    def test_parses_webhook_into_delivery_event(self, provider: BaseProvider):
        event = provider.parse_webhook(
            public_url="https://example.com/status/",
            form=EmptyForm(),
            signature=None,
        )

        assert isinstance(event, DeliveryEvent)
        assert event.provider == provider.name


class TestDummyProviderContract(ProviderContract):
    @pytest.fixture
    def provider(self) -> BaseProvider:
        return DummyProvider()
