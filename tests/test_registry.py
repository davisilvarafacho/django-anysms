import pytest
from django.test import override_settings

from django_anysms.exceptions import ConfigurationError
from django_anysms.messages import SMSMessage
from django_anysms.registry import clear_provider_cache, get_provider
from tests.fakes import DummyProvider

PROVIDER_SETTINGS = {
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


@override_settings(ANYSMS=PROVIDER_SETTINGS)
def test_default_and_named_alias_are_resolved_lazily():
    clear_provider_cache()

    assert get_provider().label == "one"
    assert get_provider("backup").label == "two"


@override_settings(ANYSMS=PROVIDER_SETTINGS)
def test_message_can_send_using_alias():
    clear_provider_cache()

    result = SMSMessage(to="+5511888888888", body="hello").send(using="backup")

    assert result.provider == "fake"
    assert get_provider("backup").last_message is not None


def test_explicit_provider_still_overrides_settings(settings):
    settings.ANYSMS = {}
    explicit = DummyProvider(label="explicit")

    result = SMSMessage(to="+5511888888888", body="hello").send(
        provider=explicit
    )

    assert result.provider == "fake"
    assert explicit.last_message is not None


@pytest.mark.parametrize(
    "value",
    [None, {}, {"DEFAULT": "missing", "PROVIDERS": {}}],
)
def test_invalid_configuration_raises_configuration_error(settings, value):
    settings.ANYSMS = value
    clear_provider_cache()

    with pytest.raises(ConfigurationError):
        get_provider()


@override_settings(ANYSMS=PROVIDER_SETTINGS)
def test_provider_is_cached_until_its_configuration_object_changes(settings):
    clear_provider_cache()
    first = get_provider("primary")

    assert get_provider("primary") is first

    settings.ANYSMS = {
        "DEFAULT": "primary",
        "PROVIDERS": {
            "primary": {
                "CLASS": "tests.fakes.DummyProvider",
                "OPTIONS": {"label": "replacement"},
            }
        },
    }

    replacement = get_provider("primary")
    assert replacement is not first
    assert replacement.label == "replacement"
