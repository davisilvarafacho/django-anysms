# django-anysms v0.1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first releasable `django-anysms` package with provider-neutral SMS and WhatsApp messages, a Twilio provider, normalized send results, and validated delivery callbacks.

**Architecture:** The core package owns message types, provider contracts, registry/configuration, normalized values, and public exceptions. `TwilioProvider` implements separate SMS, WhatsApp, and webhook modules under `django_anysms/providers/twilio/`; synchronous sends resolve an explicit provider, an alias, or the configured default.

**Tech Stack:** Python 3.10–3.13, Django 5.2/6.0, Twilio Python SDK 9.x, pytest, pytest-django, Ruff, mypy, Hatchling, GitHub Actions.

## Global Constraints

- Support Python 3.10, 3.11, 3.12, and 3.13 only in v0.1.
- Support Django 5.2 LTS and Django 6.0 on their compatible Python versions; do not support Django 4.2.
- Keep Twilio optional and pin the extra to `twilio>=9.11,<10`.
- Keep all core modules directly under `django_anysms/` and provider code under `django_anysms/providers/<provider>/`.
- Keep `SMSMessage` and `WhatsAppMessage` as separate types with the same `send()` interface.
- Require one E.164 recipient and do not normalize national phone formats.
- Do not add models, views, URLs, signals, async APIs, queues, retries, fallback, inbound messages, media, batches, or scheduling.
- Validate webhook signatures before normalizing payloads, preserve repeated raw values, and never infer callback ordering.
- Use TDD, make each task pass its focused tests, then commit before starting the next task.

## File Map

- `pyproject.toml`: build metadata, runtime/optional dependencies, and tool configuration.
- `django_anysms/messages.py`: public message dataclasses, validation, provider selection, and synchronous `send()`.
- `django_anysms/base.py`: abstract provider contract and multivalue-form protocol.
- `django_anysms/conf.py`: validated lazy access to the `ANYSMS` Django setting.
- `django_anysms/registry.py`: alias resolution, lazy provider construction, and instance cache.
- `django_anysms/results.py`: immutable `SendResult`.
- `django_anysms/events.py`: channel/status enums, normalization, immutable `DeliveryEvent`.
- `django_anysms/exceptions.py`: small public exception hierarchy.
- `django_anysms/providers/twilio/provider.py`: provider configuration, SDK boundary, result/error translation, and delegation.
- `django_anysms/providers/twilio/sms.py`: SMS request construction.
- `django_anysms/providers/twilio/whatsapp.py`: WhatsApp free-text/template construction.
- `django_anysms/providers/twilio/webhooks.py`: Twilio signature validation and callback parsing.
- `tests/`: unit and provider-contract tests without network calls.
- `README.md`: installation, configuration, sending, callback parsing, and operational caveats.
- `.github/workflows/ci.yml`: supported test matrix, static checks, and package build.

---

### Task 1: Package and Test Harness

**Files:**
- Create: `pyproject.toml`
- Create: `.gitignore`
- Create: `README.md`
- Create: `django_anysms/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/settings.py`
- Create: `tests/test_package.py`

**Interfaces:**
- Consumes: none.
- Produces: importable `django_anysms`, `django_anysms.__version__ == "0.1.0"`, pytest Django settings, and project-wide tool commands.

- [ ] **Step 1: Add packaging and test configuration**

Create `pyproject.toml`:

```toml
[build-system]
requires = ["hatchling>=1.27"]
build-backend = "hatchling.build"

[project]
name = "django-anysms"
version = "0.1.0"
description = "Provider-independent SMS and WhatsApp messaging for Django"
readme = "README.md"
requires-python = ">=3.10,<3.14"
dependencies = ["Django>=5.2,<6.1"]

[project.optional-dependencies]
twilio = ["twilio>=9.11,<10"]
test = [
  "build>=1.2",
  "mypy>=1.17",
  "pytest>=8.4",
  "pytest-django>=4.11",
  "ruff>=0.12",
]

[tool.hatch.build.targets.wheel]
packages = ["django_anysms"]

[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "tests.settings"
addopts = "-ra --strict-config --strict-markers"
testpaths = ["tests"]

[tool.ruff]
target-version = "py310"
line-length = 88

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.mypy]
python_version = "3.10"
strict = true
packages = ["django_anysms"]
ignore_missing_imports = true
```

Create `tests/settings.py`:

```python
SECRET_KEY = "tests"
INSTALLED_APPS: list[str] = []
ANYSMS: dict[str, object] = {}
```

Create a bootstrap `README.md` containing `# django-anysms` and create an empty `django_anysms/__init__.py`. The README satisfies package metadata; the empty module makes the first test fail on the missing public version rather than during editable installation.

Create `.gitignore`:

```gitignore
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/
.venv/
build/
dist/
*.egg-info/
```

- [ ] **Step 2: Write the failing package test**

```python
def test_package_exposes_version():
    import django_anysms

    assert django_anysms.__version__ == "0.1.0"
```

Also create empty `tests/__init__.py` and `tests/conftest.py`.

- [ ] **Step 3: Run the test to verify failure**

Run: `python -m pip install -e '.[test,twilio]' && python -m pytest tests/test_package.py -v`

Expected: FAIL with `AttributeError: module 'django_anysms' has no attribute '__version__'`.

- [ ] **Step 4: Add the minimal package**

Create `django_anysms/__init__.py`:

```python
__version__ = "0.1.0"
```

- [ ] **Step 5: Verify the bootstrap**

Run: `python -m pytest tests/test_package.py -v && python -m ruff check .`

Expected: 1 test passes and Ruff exits 0.

- [ ] **Step 6: Commit**

```bash
git add .gitignore pyproject.toml README.md django_anysms tests
git commit -m "build: bootstrap django-anysms package"
```

---

### Task 2: Normalized Values and Public Exceptions

**Files:**
- Create: `django_anysms/exceptions.py`
- Create: `django_anysms/events.py`
- Create: `django_anysms/results.py`
- Create: `tests/test_types.py`

**Interfaces:**
- Consumes: package from Task 1.
- Produces: `Channel`, `MessageStatus`, `normalize_status()`, `DeliveryEvent`, `SendResult`, `SendResult.failure()`, and the complete public exception hierarchy.

- [ ] **Step 1: Write failing value-object tests**

Create `tests/test_types.py`:

```python
import pytest

from django_anysms.events import Channel, DeliveryEvent, MessageStatus, normalize_status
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
        event.raw["new"] = ("value",)  # type: ignore[index]


def test_failure_result_keeps_normalized_error():
    error = AnySMSError("boom")
    result = SendResult.failure(
        provider="fake", channel=Channel.WHATSAPP, to="+5511888888888", error=error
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
```

- [ ] **Step 2: Run the tests to verify failure**

Run: `python -m pytest tests/test_types.py -v`

Expected: collection fails because `django_anysms.events` does not exist.

- [ ] **Step 3: Implement enums, immutable values, and errors**

Create `django_anysms/exceptions.py` with these classes and fields:

```python
from collections.abc import Mapping
from types import MappingProxyType
from typing import Any


class AnySMSError(Exception):
    pass


class ConfigurationError(AnySMSError):
    pass


class MessageValidationError(AnySMSError):
    pass


class ProviderNotInstalledError(AnySMSError):
    pass


class ProviderError(AnySMSError):
    def __init__(
        self,
        message: str,
        *,
        provider: str,
        status_code: int | None = None,
        provider_code: str | None = None,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code
        self.provider_code = provider_code
        self.details = MappingProxyType(dict(details or {}))


class WebhookError(AnySMSError):
    pass


class InvalidWebhookSignature(WebhookError):
    pass


class InvalidWebhookPayload(WebhookError):
    pass
```

Create `django_anysms/events.py` with string enums for `Channel` (`sms`, `whatsapp`, `unknown`) and every status from the design. Add a lookup-based `normalize_status(value: str | None) -> MessageStatus`. Implement the exact `DeliveryEvent` fields from the design and, in `__post_init__`, replace `raw` with `MappingProxyType({key: tuple(values) ...})` using `object.__setattr__`.

Create `django_anysms/results.py` with the exact `SendResult` fields from the design. Freeze `raw` as a copied `MappingProxyType`, and add:

```python
@classmethod
def failure(
    cls,
    *,
    provider: str,
    channel: Channel,
    to: str,
    error: AnySMSError,
) -> "SendResult":
    return cls(
        provider=provider,
        channel=channel,
        accepted=False,
        message_id=None,
        status=MessageStatus.UNKNOWN,
        provider_status=None,
        from_=None,
        to=to,
        error=error,
        raw={},
    )
```

- [ ] **Step 4: Run focused tests and static checks**

Run: `python -m pytest tests/test_types.py -v && python -m ruff check django_anysms tests && python -m mypy django_anysms`

Expected: 4 tests pass; Ruff and mypy exit 0.

- [ ] **Step 5: Commit**

```bash
git add django_anysms tests/test_types.py
git commit -m "feat: add normalized messaging value objects"
```

---

### Task 3: Provider Contract and Message Types

**Files:**
- Create: `django_anysms/base.py`
- Create: `django_anysms/messages.py`
- Create: `tests/fakes.py`
- Create: `tests/test_messages.py`
- Create: `tests/test_provider_contract.py`

**Interfaces:**
- Consumes: `Channel`, `DeliveryEvent`, `SendResult`, and public exceptions from Task 2.
- Produces: `BaseProvider`, `MultiValueForm`, `BaseMessage.send(*, using=None, provider=None, fail_silently=False)`, `SMSMessage`, and `WhatsAppMessage`.

- [ ] **Step 1: Write failing message tests**

Create a `DummyProvider(BaseProvider)` in `tests/fakes.py` that records the last message, returns an accepted `SendResult`, and raises a configurable `AnySMSError`. Then create `tests/test_messages.py` covering:

```python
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


def test_fail_silently_returns_failure_result():
    provider = DummyProvider(error=ProviderError("nope", provider="fake"))
    result = SMSMessage(to="+5511888888888", body="hello").send(
        provider=provider, fail_silently=True
    )
    assert result.accepted is False
    assert isinstance(result.error, ProviderError)


def test_provider_and_using_are_mutually_exclusive():
    with pytest.raises(TypeError):
        SMSMessage(to="+5511888888888", body="hello").send(
            provider=DummyProvider(), using="fake"
        )
```

- [ ] **Step 2: Run the tests to verify failure**

Run: `python -m pytest tests/test_messages.py -v`

Expected: collection fails because `django_anysms.messages` does not exist.

- [ ] **Step 3: Implement the provider contract**

Create `django_anysms/base.py` with an abstract `BaseProvider` exposing `name`, `send_sms`, `send_whatsapp`, and keyword-only `parse_webhook(public_url, form, signature)`. Define `MultiValueForm` as an iterable `Protocol` with `getlist(key)` and `get(key, default=None)`: Twilio's `RequestValidator` iterates parameter names and then uses `getlist` to preserve repeated values.

- [ ] **Step 4: Implement immutable messages and send dispatch**

Create keyword-only frozen dataclasses in `django_anysms/messages.py`. Use `re.compile(r"^\+[1-9]\d{1,14}$")` for `to`, reject `whatsapp:` in public addresses, copy nested `provider_options` into read-only mappings, and validate absolute `http`/`https` callback URLs.

Implement `BaseMessage.send()` exactly as:

```python
def send(
    self,
    *,
    using: str | None = None,
    provider: BaseProvider | None = None,
    fail_silently: bool = False,
) -> SendResult:
    if provider is not None and using is not None:
        raise TypeError("provider and using are mutually exclusive")
    resolved_provider = provider
    try:
        if resolved_provider is None:
            from .registry import get_provider

            resolved_provider = get_provider(using)
        return self._send(resolved_provider)
    except AnySMSError as error:
        if not fail_silently:
            raise
        return SendResult.failure(
            provider=(
                resolved_provider.name
                if resolved_provider is not None
                else using or "default"
            ),
            channel=self.channel,
            to=self.to,
            error=error,
        )
```

`SMSMessage._send()` must call `provider.send_sms(self)`. `WhatsAppMessage._send()` must call `provider.send_whatsapp(self)`. Reject blank SMS/WhatsApp bodies, reject variables without a template, and accept template variables only as a mapping.

Create a reusable `ProviderContract` test base whose inherited tests require `send_sms` and `send_whatsapp` to return `SendResult` with the provider name and `parse_webhook` to return `DeliveryEvent`. Add `TestDummyProviderContract` as the first concrete implementation; future providers can subclass the same contract.

- [ ] **Step 5: Run focused tests and static checks**

Run: `python -m pytest tests/test_messages.py tests/test_types.py -v && python -m ruff check django_anysms tests && python -m mypy django_anysms`

Expected: all focused tests pass; Ruff and mypy exit 0.

- [ ] **Step 6: Commit**

```bash
git add django_anysms tests
git commit -m "feat: add SMS and WhatsApp message contracts"
```

---

### Task 4: Django Settings and Provider Registry

**Files:**
- Create: `django_anysms/conf.py`
- Create: `django_anysms/registry.py`
- Modify: `tests/fakes.py`
- Create: `tests/test_registry.py`

**Interfaces:**
- Consumes: `BaseProvider` and `BaseMessage.send()` from Task 3.
- Produces: `get_anysms_settings()`, `get_provider(alias: str | None = None)`, and `clear_provider_cache()`.

- [ ] **Step 1: Write failing registry tests**

Use `override_settings` and the import path `tests.fakes.DummyProvider` to cover:

```python
@override_settings(
    ANYSMS={
        "DEFAULT": "primary",
        "PROVIDERS": {
            "primary": {
                "CLASS": "tests.fakes.DummyProvider",
                "OPTIONS": {"label": "one"},
            },
            "backup": {
                "CLASS": "tests.fakes.DummyProvider",
                "OPTIONS": {"label": "two"},
            },
        },
    }
)
def test_default_and_named_alias_are_resolved_lazily():
    clear_provider_cache()
    assert get_provider().label == "one"
    assert get_provider("backup").label == "two"


def test_explicit_provider_still_overrides_settings(settings):
    settings.ANYSMS = {}
    explicit = DummyProvider(label="explicit")
    result = SMSMessage(to="+5511888888888", body="hello").send(provider=explicit)
    assert result.provider == "fake"


@pytest.mark.parametrize("value", [None, {}, {"DEFAULT": "missing", "PROVIDERS": {}}])
def test_invalid_configuration_raises_configuration_error(settings, value):
    settings.ANYSMS = value
    clear_provider_cache()
    with pytest.raises(ConfigurationError):
        get_provider()
```

Add a cache assertion that two calls return the same provider, then replace `settings.ANYSMS` with a new dict and assert a new provider is created without using Django signals.

- [ ] **Step 2: Run the tests to verify failure**

Run: `python -m pytest tests/test_registry.py -v`

Expected: collection fails because `django_anysms.registry` does not exist.

- [ ] **Step 3: Implement lazy configuration and identity-aware caching**

In `conf.py`, read `django.conf.settings.ANYSMS` only inside `get_anysms_settings()`. Require a mapping with non-empty string `DEFAULT`, mapping `PROVIDERS`, and per-alias mappings containing string `CLASS` plus mapping `OPTIONS` (default `{}`). Raise `ConfigurationError` with the failing key in the message.

In `registry.py`, use `django.utils.module_loading.import_string`. Cache `{alias: (provider_config_object, instance)}` and reuse an instance only when the current per-alias config is the same object. This makes `override_settings` invalidate naturally without subscribing to `setting_changed`. Verify the imported class is a `BaseProvider` subclass before construction and wrap import/constructor failures in `ConfigurationError` without including option values.

- [ ] **Step 4: Run registry and message tests**

Run: `python -m pytest tests/test_registry.py tests/test_messages.py -v && python -m ruff check django_anysms tests && python -m mypy django_anysms`

Expected: all focused tests pass; Ruff and mypy exit 0.

- [ ] **Step 5: Commit**

```bash
git add django_anysms tests
git commit -m "feat: resolve providers from Django settings"
```

---

### Task 5: Twilio Provider Boundary

**Files:**
- Create: `django_anysms/providers/__init__.py`
- Create: `django_anysms/providers/twilio/__init__.py`
- Create: `django_anysms/providers/twilio/provider.py`
- Create: `tests/providers/__init__.py`
- Create: `tests/providers/twilio/__init__.py`
- Create: `tests/providers/twilio/fakes.py`
- Create: `tests/providers/twilio/test_provider.py`

**Interfaces:**
- Consumes: `BaseProvider`, messages, normalized results/statuses, and public errors.
- Produces: `TwilioProvider(account_sid, auth_token, from_=None, messaging_service_sid=None, client=None)`, `_sender_kwargs()`, `_provider_options()`, and `_create_message()` for channel modules.

- [ ] **Step 1: Write failing provider-boundary tests**

Create a fake client whose `messages.create(**kwargs)` records kwargs and returns an object with `sid`, `status`, `from_`, `to`, `messaging_service_sid`, `num_segments`, `error_code`, and `error_message`. Test:

```python
def test_provider_does_not_expose_credentials_in_repr():
    provider = TwilioProvider(
        account_sid="AC123", auth_token="super-secret", client=FakeClient()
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
        account_sid="AC123", auth_token="token", client=FakeClient()
    )
    message = SMSMessage(
        to="+5511888888888", body="hello", provider_options={"twilio": {"typo": True}}
    )
    with pytest.raises(MessageValidationError, match="typo"):
        provider._provider_options(message, allowed={"messaging_service_sid"})
```

Also test missing credentials, no sender strategy, both `from_` and `messaging_service_sid`, and import of `django_anysms` without importing the `twilio` module.

- [ ] **Step 2: Run the tests to verify failure**

Run: `python -m pytest tests/providers/twilio/test_provider.py -v`

Expected: collection fails because `django_anysms.providers.twilio` does not exist.

- [ ] **Step 3: Implement the SDK boundary and helpers**

`django_anysms/providers/twilio/__init__.py` should export only `TwilioProvider`. Keep all Twilio SDK imports inside `TwilioProvider.__init__`; translate import failure to `ProviderNotInstalledError("Install django-anysms[twilio]")`.

Store `account_sid`, `auth_token`, default sender, optional Messaging Service SID, injected/constructed client, the common `TwilioException` type, and `requests.RequestException`. Implement `__repr__` with only provider name and account SID suffix. `_provider_options(message, allowed)` must copy only `message.provider_options["twilio"]` and reject unknown keys. `_sender_kwargs(message, options)` must prefer message `from_`, then provider `from_`, add a configured/per-message non-blank `messaging_service_sid`, and require at least one strategy.

Implement `_create_message(*, params, channel, to)` to call `client.messages.create(**params)` once, translate `TwilioException` and `requests.RequestException` into `ProviderError`, and return `SendResult` with `accepted=True`, the original provider status, normalized status, message SID, normalized public `to`, and every public attribute from the decoded SDK resource in `raw`.

Keep `send_sms`, `send_whatsapp`, and `parse_webhook` as lazy imports delegating respectively to `.sms.send_sms`, `.whatsapp.send_whatsapp`, and `.webhooks.parse_webhook`.

- [ ] **Step 4: Run provider-boundary tests**

Run: `python -m pytest tests/providers/twilio/test_provider.py -v && python -m ruff check django_anysms tests && python -m mypy django_anysms`

Expected: all provider-boundary tests pass; static checks exit 0.

- [ ] **Step 5: Commit**

```bash
git add django_anysms/providers tests/providers
git commit -m "feat: add Twilio provider boundary"
```

---

### Task 6: Twilio SMS Sending

**Files:**
- Create: `django_anysms/providers/twilio/sms.py`
- Create: `tests/providers/twilio/test_sms.py`

**Interfaces:**
- Consumes: `TwilioProvider._provider_options()`, `_sender_kwargs()`, `_create_message()`, and `SMSMessage`.
- Produces: `send_sms(provider: TwilioProvider, message: SMSMessage) -> SendResult`.

- [ ] **Step 1: Write failing SMS request tests**

```python
def test_sms_serializes_common_fields_and_returns_result():
    client = FakeClient(status="queued", sid="SM123")
    provider = TwilioProvider(
        account_sid="AC123", auth_token="token", from_="+5511999999999", client=client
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


def test_sms_can_use_messaging_service_option():
    provider, client = make_provider()
    message = SMSMessage(
        to="+5511888888888",
        body="hello",
        provider_options={"twilio": {"messaging_service_sid": "MG123"}},
    )
    provider.send_sms(message)
    assert client.messages.kwargs["messaging_service_sid"] == "MG123"
```

Add tests with real `TwilioRestException`, `TwilioServiceException`, and `requests.Timeout` instances raised by the fake. Assert the translated `ProviderError` retains HTTP status, Twilio code, validation details, and transport message as available.

- [ ] **Step 2: Run the tests to verify failure**

Run: `python -m pytest tests/providers/twilio/test_sms.py -v`

Expected: FAIL because `django_anysms.providers.twilio.sms` does not exist.

- [ ] **Step 3: Implement minimal SMS serialization**

Create `sms.py`:

```python
from typing import TYPE_CHECKING

from django_anysms.messages import SMSMessage
from django_anysms.results import SendResult

if TYPE_CHECKING:
    from .provider import TwilioProvider


def send_sms(provider: "TwilioProvider", message: SMSMessage) -> SendResult:
    options = provider._provider_options(message, allowed={"messaging_service_sid"})
    params: dict[str, object] = {
        "to": message.to,
        "body": message.body,
        **provider._sender_kwargs(message, options),
    }
    if message.status_callback is not None:
        params["status_callback"] = message.status_callback
    return provider._create_message(
        params=params, channel=message.channel, to=message.to
    )
```

- [ ] **Step 4: Run SMS and provider tests**

Run: `python -m pytest tests/providers/twilio/test_sms.py tests/providers/twilio/test_provider.py -v && python -m ruff check django_anysms tests && python -m mypy django_anysms`

Expected: all focused tests pass; static checks exit 0.

- [ ] **Step 5: Commit**

```bash
git add django_anysms/providers/twilio/sms.py tests/providers/twilio/test_sms.py
git commit -m "feat: send SMS messages through Twilio"
```

---

### Task 7: Twilio WhatsApp Sending

**Files:**
- Create: `django_anysms/providers/twilio/whatsapp.py`
- Create: `tests/providers/twilio/test_whatsapp.py`

**Interfaces:**
- Consumes: Twilio helpers from Task 5 and `WhatsAppMessage` from Task 3.
- Produces: `send_whatsapp(provider, message) -> SendResult` with free-text and Content Template request forms.

- [ ] **Step 1: Write failing WhatsApp tests**

```python
def test_free_text_adds_channel_prefix_only_at_provider_boundary():
    provider, client = make_provider(from_="+5511999999999")
    message = WhatsAppMessage(to="+5511888888888", body="Olá")

    provider.send_whatsapp(message)

    assert message.to == "+5511888888888"
    assert client.messages.kwargs == {
        "to": "whatsapp:+5511888888888",
        "from_": "whatsapp:+5511999999999",
        "body": "Olá",
    }


def test_template_serializes_variables_and_omits_body():
    provider, client = make_provider(from_="+5511999999999")
    message = WhatsAppMessage(
        to="+5511888888888",
        content_sid="HX123",
        variables={"1": "Rafael", "2": "15/08/2026"},
    )

    provider.send_whatsapp(message)

    assert client.messages.kwargs["content_sid"] == "HX123"
    assert (
        client.messages.kwargs["content_variables"] == '{"1":"Rafael","2":"15/08/2026"}'
    )
    assert "body" not in client.messages.kwargs
```

Also test template without variables, status callback, Messaging Service without `from_`, and that prefixed public addresses are rejected before reaching this module.

- [ ] **Step 2: Run the tests to verify failure**

Run: `python -m pytest tests/providers/twilio/test_whatsapp.py -v`

Expected: FAIL because `django_anysms.providers.twilio.whatsapp` does not exist.

- [ ] **Step 3: Implement separate free-text/template serialization**

Create `_channel_address(value: str) -> str` that returns `f"whatsapp:{value}"`. In `send_whatsapp`, get only the allowed `messaging_service_sid` option, build sender kwargs, prefix `from_` when present, and leave `messaging_service_sid` untouched. Add either `body`, or `content_sid` plus `json.dumps(dict(message.variables), ensure_ascii=False, separators=(",", ":"))`. Omit `content_variables` when `variables is None`; never send `body` with `content_sid`.

- [ ] **Step 4: Run all sending tests**

Run: `python -m pytest tests/providers/twilio/test_sms.py tests/providers/twilio/test_whatsapp.py -v && python -m ruff check django_anysms tests && python -m mypy django_anysms`

Expected: all sending tests pass; static checks exit 0.

- [ ] **Step 5: Commit**

```bash
git add django_anysms/providers/twilio/whatsapp.py tests/providers/twilio/test_whatsapp.py
git commit -m "feat: send WhatsApp messages through Twilio"
```

---

### Task 8: Validated Twilio Delivery Callbacks

**Files:**
- Create: `django_anysms/providers/twilio/webhooks.py`
- Create: `tests/providers/twilio/test_webhooks.py`

**Interfaces:**
- Consumes: `TwilioProvider.auth_token`, `DeliveryEvent`, status/channel normalization, and webhook exceptions.
- Produces: `parse_webhook(provider, *, public_url, form, signature) -> DeliveryEvent`.

- [ ] **Step 1: Write failing signed-callback tests**

Use `django.http.QueryDict` and the real `RequestValidator`:

```python
def signed_form(token, url, values):
    form = QueryDict("", mutable=True)
    for key, items in values.items():
        form.setlist(key, items)
    form._mutable = False
    signature = RequestValidator(token).compute_signature(url, form)
    return form, signature


def test_valid_callback_returns_normalized_immutable_event():
    provider = make_provider(auth_token="token")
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

    event = provider.parse_webhook(public_url=url, form=form, signature=signature)

    assert event.channel is Channel.SMS
    assert event.status is MessageStatus.DELIVERED
    assert event.raw["FutureField"] == ("one", "two")


def test_whatsapp_addresses_are_normalized_back_to_e164():
    provider = make_provider(auth_token="token")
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

    event = provider.parse_webhook(public_url=url, form=form, signature=signature)

    assert event.channel is Channel.WHATSAPP
    assert event.from_ == "+5511999999999"
    assert event.to == "+5511888888888"
```

Add explicit tests for missing/invalid signature, missing `MessageSid`, missing `MessageStatus`, unknown status preserving `provider_status`, `ErrorCode`/`ChannelStatusMessage`, and the same statuses arriving in reverse order without rejection.

- [ ] **Step 2: Run the tests to verify failure**

Run: `python -m pytest tests/providers/twilio/test_webhooks.py -v`

Expected: FAIL because `django_anysms.providers.twilio.webhooks` does not exist.

- [ ] **Step 3: Implement validation-first parsing**

Create helpers with these exact responsibilities:

```python
def _copy_raw(form: MultiValueForm) -> Mapping[str, tuple[str, ...]]:
    return {
        str(key): tuple(str(value) for value in form.getlist(key))
        for key in form.keys()
    }


def _last(raw: Mapping[str, tuple[str, ...]], key: str) -> str | None:
    values = raw.get(key, ())
    return values[-1] if values else None


def _channel_and_address(
    from_: str | None, to: str | None
) -> tuple[Channel, str | None, str | None]:
    is_whatsapp = any(value and value.startswith("whatsapp:") for value in (from_, to))
    if is_whatsapp:
        strip = lambda value: value.removeprefix("whatsapp:") if value else None
        return Channel.WHATSAPP, strip(from_), strip(to)
    if from_ is not None or to is not None:
        return Channel.SMS, from_, to
    return Channel.UNKNOWN, None, None
```

`parse_webhook` must first call `RequestValidator(provider.auth_token).validate(public_url, form, signature or "")`. On failure raise `InvalidWebhookSignature` without copying/projecting fields. After validation, copy raw, require non-empty `MessageSid` and `MessageStatus`, derive channel/addresses, and return `DeliveryEvent`. Use `ChannelStatusMessage` as `error_message`, retain `ErrorCode` as text, and do not compare the event with prior states.

- [ ] **Step 4: Run webhook and full unit tests**

Run: `python -m pytest tests/providers/twilio/test_webhooks.py -v && python -m pytest -q && python -m ruff check django_anysms tests && python -m mypy django_anysms`

Expected: callback tests and full suite pass; static checks exit 0.

- [ ] **Step 5: Commit**

```bash
git add django_anysms/providers/twilio/webhooks.py tests/providers/twilio/test_webhooks.py
git commit -m "feat: validate and parse Twilio delivery callbacks"
```

---

### Task 9: Public Documentation, CI, and Distribution Verification

**Files:**
- Modify: `README.md`
- Create: `.github/workflows/ci.yml`
- Modify: `django_anysms/__init__.py`
- Create: `tests/test_public_api.py`

**Interfaces:**
- Consumes: every public type and behavior from Tasks 1–8.
- Produces: stable root imports, install/send/webhook documentation, supported CI matrix, and a buildable wheel/sdist.

- [ ] **Step 1: Write failing public-API test**

```python
def test_documented_types_are_available_from_package_root():
    from django_anysms import (
        AnySMSError,
        Channel,
        DeliveryEvent,
        MessageStatus,
        SMSMessage,
        SendResult,
        WhatsAppMessage,
    )

    assert SMSMessage and WhatsAppMessage and SendResult and DeliveryEvent
    assert AnySMSError and Channel and MessageStatus
```

- [ ] **Step 2: Run the test to verify failure**

Run: `python -m pytest tests/test_public_api.py -v`

Expected: FAIL because package-root exports are absent.

- [ ] **Step 3: Export the stable public API**

Update `django_anysms/__init__.py` to import the seven documented types, preserve `__version__`, and define an explicit `__all__` containing those names plus `__version__`. Do not import Twilio from the package root.

- [ ] **Step 4: Write the README**

Document these exact sections with executable examples matching the final API: installation (`django-anysms` and `[twilio]`), supported versions, `ANYSMS` aliases, SMS send, WhatsApp free text, WhatsApp template, explicit `TwilioProvider`, `fail_silently`, callback view using explicit public URL/form/signature, exception hierarchy, callback ordering warning, `raw` PII warning, Brazilian operational caveat linking the official Twilio Brazil guideline, and the v0.1 exclusions.

The callback example must return HTTP 403 for `InvalidWebhookSignature`, HTTP 400 for `InvalidWebhookPayload`, and HTTP 204 after the application consumes the returned event. It must not imply that django-anysms persists the event.

- [ ] **Step 5: Add the supported CI matrix**

Create `.github/workflows/ci.yml` with checkout/setup-python, pip cache, and this explicit include matrix:

```yaml
matrix:
  include:
    - {python: "3.10", django: "~=5.2.0"}
    - {python: "3.11", django: "~=5.2.0"}
    - {python: "3.12", django: "~=5.2.0"}
    - {python: "3.12", django: "~=6.0.0"}
    - {python: "3.13", django: "~=5.2.0"}
    - {python: "3.13", django: "~=6.0.0"}
```

Install with `python -m pip install -e '.[test,twilio]' "Django${{ matrix.django }}"`, then run pytest, Ruff, and mypy. Add a separate Python 3.13 job that runs `python -m build` and installs the generated wheel into a fresh virtual environment once without `[twilio]`, changes to `/tmp` so the checkout cannot shadow the wheel, verifies `import django_anysms`, then installs the Twilio extra and verifies `from django_anysms.providers.twilio import TwilioProvider`.

- [ ] **Step 6: Run complete local verification**

Run:

```bash
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
python -m mypy django_anysms
python -m build
```

Expected: all tests pass; static checks exit 0; `dist/` contains one wheel and one source archive.

- [ ] **Step 7: Inspect the distribution contents**

Run: `python -m zipfile -l dist/django_anysms-0.1.0-py3-none-any.whl`

Expected: the wheel contains core modules and all Twilio provider modules, and contains neither tests nor local secrets.

- [ ] **Step 8: Commit**

```bash
git add README.md .github/workflows/ci.yml django_anysms/__init__.py tests/test_public_api.py
git commit -m "docs: publish django-anysms v0.1 usage and CI"
```

## Final Verification

- [ ] Run `git status --short` and confirm only ignored build artifacts are present.
- [ ] Run `python -m pytest -q` and record the exact passing test count.
- [ ] Run `python -m ruff check .`, `python -m ruff format --check .`, and `python -m mypy django_anysms`.
- [ ] Run `python -m build` and inspect both distribution artifacts.
- [ ] Compare exported APIs, settings names, supported versions, and exclusions against `docs/superpowers/specs/2026-08-15-django-anysms-v01-design.md`.
- [ ] Perform one manual Twilio sandbox SMS, WhatsApp free-text, template, and signed callback check only when credentials are deliberately supplied outside the repository.
