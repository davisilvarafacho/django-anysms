def test_documented_types_are_available_from_package_root():
    from django_anysms import (
        AnySMSError,
        Channel,
        DeliveryEvent,
        MessageStatus,
        SendResult,
        SMSMessage,
        WhatsAppMessage,
    )

    assert SMSMessage
    assert WhatsAppMessage
    assert SendResult
    assert DeliveryEvent
    assert AnySMSError
    assert Channel
    assert MessageStatus
