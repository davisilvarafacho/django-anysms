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
            price=None,
            price_unit=None,
            uri=f"/Messages/{self.sid}.json",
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

