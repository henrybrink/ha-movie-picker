"""Diagnostics with the API key removed."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import TvLauncherConfigEntry
from .const import CONF_API_KEY

TO_REDACT = {CONF_API_KEY}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TvLauncherConfigEntry
) -> dict[str, Any]:
    return {
        "data": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "subentries": [s.as_dict() for s in entry.subentries.values()],
        "cached_ids": {k: len(v) for k, v in entry.runtime_data.ids.items()},
    }
