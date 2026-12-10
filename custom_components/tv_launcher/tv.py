"""Find LG webOS TVs known to Home Assistant."""

from __future__ import annotations

from homeassistant.components.media_player import DOMAIN as MP_DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import WEBOSTV_DOMAIN


def find_webos_tvs(hass: HomeAssistant) -> list[str]:
    """Return entity_ids of all enabled media_players from the webostv integration."""
    reg = er.async_get(hass)
    return sorted(
        e.entity_id
        for e in reg.entities.values()
        if e.platform == WEBOSTV_DOMAIN and e.domain == MP_DOMAIN and not e.disabled
    )


def resolve_tv(hass: HomeAssistant, requested: str | None, configured: str | None) -> str:
    """Pick the TV: explicit request > configured default > the only webOS TV found."""
    tvs = find_webos_tvs(hass)
    if requested:
        if requested not in tvs:
            raise ValueError(f"{requested} is not an LG webOS TV")
        return requested
    if configured and configured in tvs:
        return configured
    if len(tvs) == 1:
        return tvs[0]
    if not tvs:
        raise ValueError("No LG webOS TV found. Set up the LG webOS TV integration first.")
    raise ValueError(f"Several LG webOS TVs found ({', '.join(tvs)}); pass entity_id.")
