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
    app_id: str

    def build(self, content: str) -> LaunchRequest:  # pragma: no cover
        raise NotImplementedError
