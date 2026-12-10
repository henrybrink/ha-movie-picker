"""Send launch requests to a webOS TV and resolve TMDB titles to deep links."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging

from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store

from .api import Movie, TmdbClient, WikidataError, WikidataResolver
from .const import (
    CLOSE_DELAY,
    DOMAIN,
    TURN_ON_SETTLE,
    TURN_ON_TIMEOUT,
    WEBOSTV_DOMAIN,
)
from .providers import LaunchRequest, Provider

_LOGGER = logging.getLogger(__name__)

SAVE_DELAY = 30


def tv_device_info(subentry: ConfigSubentry) -> DeviceInfo:
    """One device per TV subentry, shared by its media player and search field."""
    return DeviceInfo(
        identifiers={(DOMAIN, subentry.subentry_id)},
        name=f"TV Launcher {subentry.title}",
        manufacturer="TV Launcher",
        model="Catalog browser",
    )


@dataclass
class TvLauncherData:
    """Runtime data of the main config entry."""

    tmdb: TmdbClient
    wikidata: WikidataResolver
    store: Store
    # provider key -> TMDB id (as str) -> provider title id
    ids: dict[str, dict[str, str]] = field(default_factory=dict)
    # subentry id (TV) -> current text of that TV's search field
    queries: dict[str, str] = field(default_factory=dict)

    def set_query(self, tv_id: str, query: str) -> None:
        self.queries[tv_id] = query.strip()

    async def async_load(self) -> None:
        self.ids = await self.store.async_load() or {}

    async def resolve(self, provider: Provider, tmdb_id: int) -> str | None:
        """Provider title id for a TMDB movie, or None if Wikidata does not know it."""
        cache = self.ids.setdefault(provider.key, {})
        if (cached := cache.get(str(tmdb_id))) is not None:
            return cached
        try:
            found = await self.wikidata.provider_ids(provider.wikidata_property, [tmdb_id])
        except WikidataError as err:
            _LOGGER.warning("Wikidata lookup for TMDB %s failed: %s", tmdb_id, err)
            return None
        if (pid := found.get(tmdb_id)) is None:
            return None
        cache[str(tmdb_id)] = pid
        self.store.async_delay_save(lambda: self.ids, SAVE_DELAY)
        return pid

    async def request_for_movie(self, provider: Provider, tmdb_id: int) -> LaunchRequest:
        """Best launch request: deep link, else in-app search, else just open the app."""
        if (pid := await self.resolve(provider, tmdb_id)) is not None:
            return provider.build(pid)
        movie: Movie | None = None
        try:
            movie = await self.tmdb.movie(tmdb_id)
        except Exception as err:  # noqa: BLE001 - fall through to opening the app
            _LOGGER.warning("TMDB lookup for %s failed: %s", tmdb_id, err)
        if movie and (search := provider.build_search(movie.title)):
            _LOGGER.info(
                "No %s id for TMDB %s in Wikidata, opening search for %r",
                provider.name,
                tmdb_id,
                movie.title,
            )
            return search
        _LOGGER.info("No %s id for TMDB %s, opening the app", provider.name, tmdb_id)
        return provider.build_open()


async def async_launch(hass: HomeAssistant, tv: str, request: LaunchRequest) -> None:
    """Turn the TV on if needed, close the app, then launch the request."""
    await _ensure_on(hass, tv)

    # A running app often ignores a new deep link, so close it first.
    try:
        await _webos(hass, tv, "system.launcher/close", {"id": request.app_id})
        await asyncio.sleep(CLOSE_DELAY)
    except HomeAssistantError as err:
        _LOGGER.debug("Closing %s failed (probably not running): %s", request.app_id, err)

    _LOGGER.debug("Launching on %s: %s", tv, request.payload())
    await _webos(hass, tv, "system.launcher/launch", request.payload())


async def _webos(hass: HomeAssistant, tv: str, command: str, payload: dict) -> None:
    await hass.services.async_call(
        WEBOSTV_DOMAIN,
        "command",
        {"entity_id": tv, "command": command, "payload": payload},
        blocking=True,
    )


async def _ensure_on(hass: HomeAssistant, tv: str) -> None:
    state = hass.states.get(tv)
    if state is None or state.state != STATE_OFF:
        return
    await hass.services.async_call("media_player", "turn_on", {"entity_id": tv}, blocking=True)
    try:
        async with asyncio.timeout(TURN_ON_TIMEOUT):
            while (s := hass.states.get(tv)) is None or s.state == STATE_OFF:
                await asyncio.sleep(1)
    except TimeoutError as err:
        raise HomeAssistantError(
            f"{tv} did not turn on. Is a turn-on (Wake-on-LAN) automation set up?"
        ) from err
    await asyncio.sleep(TURN_ON_SETTLE)
