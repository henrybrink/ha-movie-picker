"""Streaming providers: how to start a title or an app on webOS.

Three levels of support, per TMDB watch provider id:
  1. Deep link to the title (PROVIDERS, currently Netflix)
  2. Open the app by its known webOS app id (APP_IDS)
  3. Open the app by finding the service's name in the TV's source list (launcher.py)
"""

from __future__ import annotations

from .base import LaunchRequest, Provider, ProviderError, StreamingService
from .netflix import NetflixProvider

PROVIDERS: dict[str, Provider] = {p.key: p for p in (NetflixProvider(),)}

_BY_TMDB_ID: dict[int, Provider] = {
    tmdb_id: p for p in PROVIDERS.values() for tmdb_id in p.tmdb_provider_ids
}

# webOS app ids of services without deep link support yet, by TMDB watch provider id.
APP_IDS: dict[int, str] = {
    9: "amazon",  # Amazon Prime Video
    119: "amazon",  # Amazon Prime Video (other regions)
    2100: "amazon",  # Amazon Prime Video with Ads
    337: "com.disney.disneyplus-prod",  # Disney Plus
    350: "com.apple.appletv",  # Apple TV+
}


def get_provider(key: str) -> Provider:
    try:
        return PROVIDERS[key]
    except KeyError as err:
        raise ProviderError(f"Unknown provider: {key}") from err


def deep_link_provider(tmdb_id: int) -> Provider | None:
    return _BY_TMDB_ID.get(tmdb_id)


def app_id_for(tmdb_id: int) -> str | None:
    if provider := _BY_TMDB_ID.get(tmdb_id):
        return provider.app_id
    return APP_IDS.get(tmdb_id)


__all__ = [
    "APP_IDS",
    "LaunchRequest",
    "PROVIDERS",
    "Provider",
    "ProviderError",
    "StreamingService",
    "app_id_for",
    "deep_link_provider",
    "get_provider",
]
