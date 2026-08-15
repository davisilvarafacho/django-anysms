from types import SimpleNamespace
from typing import Any


class FakeMessages:
    def __init__(
        self,
        *,
        status: str = "queued",
        sid: str = "SM123",
        error: Exception | None = None,
    ) -> None:
        self.status = status
        self.sid = sid
        self.error = error
        self.kwargs: dict[str, Any] | None = None

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self.kwargs = kwargs
        if self.error is not None:
            raise self.error
        return SimpleNamespace(
            account_sid="AC123",
            api_version="2010-04-01",
            body=kwargs.get("body"),
            direction="outbound-api",
            sid=self.sid,
            status=self.status,
            from_=kwargs.get("from_"),
            to=kwargs["to"],
            messaging_service_sid=kwargs.get("messaging_service_sid"),
            num_segments="1",
            error_code=None,
            error_message=None,
            date_created=None,
            date_sent=None,
            date_updated=None,
            num_media="0",
            price=None,
            price_unit=None,
            subresource_uris={},
            uri=f"/Messages/{self.sid}.json",
            future_attribute="preserved",
        )


class FakeClient:
    def __init__(
        self,
        *,
        status: str = "queued",
        sid: str = "SM123",
        error: Exception | None = None,
    ) -> None:
        self.messages = FakeMessages(status=status, sid=sid, error=error)
