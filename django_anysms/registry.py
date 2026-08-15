from collections.abc import Mapping
from typing import Any, cast

from django.utils.module_loading import import_string

from .base import BaseProvider
from .conf import get_anysms_settings
from .exceptions import AnySMSError, ConfigurationError

_provider_cache: dict[str, tuple[object, BaseProvider]] = {}


def clear_provider_cache() -> None:
    _provider_cache.clear()


def get_provider(alias: str | None = None) -> BaseProvider:
    configured = get_anysms_settings()
    resolved_alias = alias or cast(str, configured["DEFAULT"])
    providers = cast(Mapping[str, Mapping[str, Any]], configured["PROVIDERS"])
    provider_config = providers.get(resolved_alias)
    if provider_config is None:
        raise ConfigurationError(f"unknown ANYSMS provider alias: {resolved_alias!r}")

    cached = _provider_cache.get(resolved_alias)
    if cached is not None and cached[0] is provider_config:
        return cached[1]

    class_path = cast(str, provider_config["CLASS"])
    try:
        provider_class = import_string(class_path)
    except ImportError as error:
        raise ConfigurationError(
            f"could not import ANYSMS provider {class_path!r}"
        ) from error
    if not isinstance(provider_class, type) or not issubclass(
        provider_class, BaseProvider
    ):
        raise ConfigurationError(
            f"ANYSMS provider {class_path!r} must inherit BaseProvider"
        )

    options = cast(Mapping[str, Any], provider_config.get("OPTIONS", {}))
    try:
        provider = provider_class(**dict(options))
    except AnySMSError:
        raise
    except Exception as error:
        raise ConfigurationError(
            f"could not initialize ANYSMS provider {resolved_alias!r}"
        ) from error

    _provider_cache[resolved_alias] = (provider_config, provider)
    return provider
