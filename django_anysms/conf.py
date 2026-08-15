from collections.abc import Mapping
from typing import Any, cast

from django.conf import settings

from .exceptions import ConfigurationError


def get_anysms_settings() -> Mapping[str, Any]:
    configured = getattr(settings, "ANYSMS", None)
    if not isinstance(configured, Mapping):
        raise ConfigurationError("ANYSMS must be a mapping")

    default = configured.get("DEFAULT")
    if not isinstance(default, str) or not default:
        raise ConfigurationError("ANYSMS['DEFAULT'] must be a non-empty string")

    providers = configured.get("PROVIDERS")
    if not isinstance(providers, Mapping):
        raise ConfigurationError("ANYSMS['PROVIDERS'] must be a mapping")

    for alias, provider_config in providers.items():
        if not isinstance(alias, str) or not isinstance(provider_config, Mapping):
            raise ConfigurationError("each ANYSMS provider must be a named mapping")
        provider_class = provider_config.get("CLASS")
        if not isinstance(provider_class, str) or not provider_class:
            raise ConfigurationError(
                f"ANYSMS['PROVIDERS'][{alias!r}]['CLASS'] must be a string"
            )
        options = provider_config.get("OPTIONS", {})
        if not isinstance(options, Mapping):
            raise ConfigurationError(
                f"ANYSMS['PROVIDERS'][{alias!r}]['OPTIONS'] must be a mapping"
            )

    return cast(Mapping[str, Any], configured)

