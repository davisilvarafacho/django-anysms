import pytest

from django_anysms.events import (
    Channel,
    DeliveryEvent,
    MessageStatus,
    normalize_status,
)
from django_anysms.exceptions import AnySMSError, ProviderError
from django_anysms.results import SendResult


def test_unknown_provider_status_is_preserved():
    assert normalize_status("brand_new") is MessageStatus.UNKNOWN


def test_delivery_event_deep_freezes_raw_values():
    values = ["first", "second"]
    event = DeliveryEvent(
        provider="twilio",
        channel=Channel.SMS,
        message_id="SM123",
        status=MessageStatus.DELIVERED,
        provider_status="delivered",
        from_=None,
        to="+5511888888888",
        error_code=None,
        error_message=None,
        raw={"Repeated": values},
    )
    values.append("third")

    assert event.raw["Repeated"] == ("first", "second")
    with pytest.raises(TypeError):
        event.raw["new"] = ("value",)


def test_failure_result_keeps_normalized_error():
    error = AnySMSError("boom")
    result = SendResult.failure(
        provider="fake",
        channel=Channel.WHATSAPP,
        to="+5511888888888",
        error=error,
    )

    assert result.accepted is False
    assert result.status is MessageStatus.UNKNOWN
    assert result.error is error


def test_provider_error_preserves_diagnostics_without_changing_message():
    error = ProviderError(
        "provider rejected request",
        provider="twilio",
        status_code=400,
        provider_code="21614",
        details={"field": "To"},
    )

    assert str(error) == "provider rejected request"
    assert error.provider == "twilio"
    assert error.details == {"field": "To"}
