"""Provider base class (no Home Assistant imports, so it is unit-testable)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class ProviderError(ValueError):
    """Raised when content cannot be turned into a launch request."""


@dataclass(frozen=True)
class LaunchRequest:
    app_id: str
    params: dict[str, Any] = field(default_factory=dict)

    def payload(self) -> dict[str, Any]:
        return {"id": self.app_id, **self.params}


class Provider:
    key: str
    name: str
    app_id: str
    # TMDB watch provider id (catalog browsing).
    tmdb_provider_id: int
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
