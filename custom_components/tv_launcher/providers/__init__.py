"""Streaming providers: turn a user-facing link or ID into a webOS launch payload."""

from __future__ import annotations

from .base import LaunchRequest, Provider, ProviderError
from .netflix import NetflixProvider

PROVIDERS: dict[str, Provider] = {p.key: p for p in (NetflixProvider(),)}


def get_provider(key: str) -> Provider:
    try:
        return PROVIDERS[key]
    except KeyError as err:
        raise ProviderError(f"Unknown provider: {key}") from err


__all__ = ["LaunchRequest", "Provider", "ProviderError", "PROVIDERS", "get_provider"]
