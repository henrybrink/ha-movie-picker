"""Provider base classes (no Home Assistant imports, so they are unit-testable)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class ProviderError(ValueError):
    """Raised when content cannot be turned into a launch request."""


@dataclass(frozen=True)
class StreamingService:
    """A streaming service the user selected, identified by its TMDB watch provider id."""

    tmdb_id: int
    name: str

    @property
    def key(self) -> str:
        """Key used in media content ids."""
        return str(self.tmdb_id)


@dataclass(frozen=True)
class LaunchRequest:
    app_id: str
    params: dict[str, Any] = field(default_factory=dict)

    def payload(self) -> dict[str, Any]:
        return {"id": self.app_id, **self.params}


class Provider:
    """A service whose app can be deep linked to a title."""

    key: str
    name: str
    app_id: str
    # TMDB watch provider ids of this service (several for plans with ads etc.).
    tmdb_provider_ids: tuple[int, ...]
    # Wikidata property holding the provider's own title id (deep links).
    wikidata_property: str

    def build(self, content: str) -> LaunchRequest:  # pragma: no cover
        """Launch request from a share URL or a provider title id."""
        raise NotImplementedError

    def build_search(self, query: str) -> LaunchRequest | None:
        """Launch request that opens the app's search, or None if unsupported."""
        return None

    def build_open(self) -> LaunchRequest:
        """Just open the app."""
        return LaunchRequest(app_id=self.app_id)
