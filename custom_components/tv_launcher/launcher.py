"""Start titles and apps on a webOS TV, resolve TMDB titles to deep links."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
import logging
import re
from typing import Any

from homeassistant.const import ATTR_ENTITY_ID, STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.config_entries import ConfigSubentry
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.storage import Store

from .api import MOVIE, Title, TmdbClient, TmdbError, WikidataError, WikidataResolver
from .const import (
    CLOSE_DELAY,
    CONF_SERVICES,
    DEFAULT_SERVICES,
    DOMAIN,
    SOURCE_LIST_TIMEOUT,
    TURN_ON_SETTLE,
    TURN_ON_TIMEOUT,
    WEBOSTV_DOMAIN,
)
from .media_ids import ALL
from .providers import (
    PROVIDERS,
    LaunchRequest,
    Provider,
    ProviderError,
    StreamingService,
    app_id_for,
    deep_link_provider,
)

_LOGGER = logging.getLogger(__name__)

SAVE_DELAY = 30


def tv_device_info(subentry: ConfigSubentry) -> DeviceInfo:
    """One device per TV subentry."""
    return DeviceInfo(
        identifiers={(DOMAIN, subentry.subentry_id)},
        name=f"TV Launcher {subentry.title}",
        manufacturer="TV Launcher",
        model="Catalog browser",
    )


def selected_services(options: Mapping[str, Any]) -> list[StreamingService]:
    """Services from the entry options, in the order the user picked them."""
    raw = options.get(CONF_SERVICES) or DEFAULT_SERVICES
    return [StreamingService(int(s["id"]), str(s["name"])) for s in raw]


@dataclass
class TvLauncherData:
    """Runtime data of the main config entry."""

    tmdb: TmdbClient
    wikidata: WikidataResolver
    store: Store
    services: list[StreamingService]
    # provider key -> cache key (TMDB id, "tv/<id>" for series) -> provider title id
    ids: dict[str, dict[str, str]] = field(default_factory=dict)

    async def async_load(self) -> None:
        self.ids = await self.store.async_load() or {}

    # Services -----------------------------------------------------------------

    @property
    def service_ids(self) -> list[int]:
        return [s.tmdb_id for s in self.services]

    def selected(self, key: str) -> StreamingService | None:
        """A selected service by its media id key."""
        return next((s for s in self.services if s.key == key), None)

    def pick(self, provider_ids: Iterable[int] | None) -> StreamingService | None:
        """First selected service (in the user's order) among the given provider ids."""
        found = set(provider_ids or ())
        return next((s for s in self.services if s.tmdb_id in found), None)

    async def service_for_title(
        self, scope: str, media_type: str, tmdb_id: int
    ) -> StreamingService:
        """The service to start a title on."""
        if scope == ALL:
            try:
                streaming = await self.tmdb.streaming_provider_ids(media_type, tmdb_id)
            except TmdbError as err:
                raise ProviderError(f"TMDB: {err}") from err
            if service := self.pick(streaming):
                return service
            raise ProviderError("The title is not on any of the selected streaming services")
        if service := self.selected(scope):
            return service
        if scope.isdigit():
            # Ids saved before the service was deselected still play.
            return StreamingService(int(scope), scope)
        if provider := PROVIDERS.get(scope):
            # v0.4 media ids use the provider key, e.g. "netflix/movie/27205".
            for tmdb_provider_id in provider.tmdb_provider_ids:
                if service := self.selected(str(tmdb_provider_id)):
                    return service
            return StreamingService(provider.tmdb_provider_ids[0], provider.name)
        raise ProviderError(f"Unknown streaming service: {scope}")

    # Deep links -------------------------------------------------------------------

    async def resolve(self, provider: Provider, media_type: str, tmdb_id: int) -> str | None:
        """Provider title id for a TMDB title, or None if Wikidata does not know it."""
        cache = self.ids.setdefault(provider.key, {})
        cache_key = str(tmdb_id) if media_type == MOVIE else f"{media_type}/{tmdb_id}"
        if (cached := cache.get(cache_key)) is not None:
            return cached
        try:
            found = await self.wikidata.provider_ids(
                provider.wikidata_property, [tmdb_id], media_type
            )
        except WikidataError as err:
            _LOGGER.warning("Wikidata lookup for TMDB %s %s failed: %s", media_type, tmdb_id, err)
            return None
        if (pid := found.get(tmdb_id)) is None:
            return None
        cache[cache_key] = pid
        self.store.async_delay_save(lambda: self.ids, SAVE_DELAY)
        return pid

    async def request_for_title(
        self, provider: Provider, media_type: str, tmdb_id: int
    ) -> LaunchRequest:
        """Best launch request: deep link, else in-app search, else just open the app."""
        if (pid := await self.resolve(provider, media_type, tmdb_id)) is not None:
            return provider.build(pid)
        title: Title | None = None
        try:
            title = await self.tmdb.title(media_type, tmdb_id)
        except Exception as err:  # noqa: BLE001 - fall through to opening the app
            _LOGGER.warning("TMDB lookup for %s %s failed: %s", media_type, tmdb_id, err)
        if title and (search := provider.build_search(title.title)):
            _LOGGER.info(
                "No %s id for TMDB %s %s in Wikidata, opening search for %r",
                provider.name,
                media_type,
                tmdb_id,
                title.title,
            )
            return search
        _LOGGER.info("No %s id for TMDB %s %s, opening the app", provider.name, media_type, tmdb_id)
        return provider.build_open()


async def async_play_title(
    hass: HomeAssistant,
    tv: str,
    data: TvLauncherData,
    service: StreamingService,
    media_type: str,
    tmdb_id: int,
) -> None:
    """Start a title: deep link where supported, else open the service's app."""
    if provider := deep_link_provider(service.tmdb_id):
        await async_launch(hass, tv, await data.request_for_title(provider, media_type, tmdb_id))
    elif app_id := app_id_for(service.tmdb_id):
        _LOGGER.info("No deep links for %s yet, opening the app", service.name)
        await async_launch(hass, tv, LaunchRequest(app_id))
    else:
        _LOGGER.info("No app id known for %s, looking for it in the TV's sources", service.name)
        await async_open_by_name(hass, tv, service.name)


async def async_launch(hass: HomeAssistant, tv: str, request: LaunchRequest) -> None:
    """Turn the TV on if needed, close the app, then launch the request."""
    await _ensure_on(hass, tv)

    if request.params:
        # A running app often ignores a new deep link, so close it first.
        try:
            await _webos(hass, tv, "system.launcher/close", {"id": request.app_id})
            await asyncio.sleep(CLOSE_DELAY)
        except HomeAssistantError as err:
            _LOGGER.debug("Closing %s failed (probably not running): %s", request.app_id, err)

    _LOGGER.debug("Launching on %s: %s", tv, request.payload())
    await _webos(hass, tv, "system.launcher/launch", request.payload())


async def async_open_by_name(hass: HomeAssistant, tv: str, name: str) -> None:
    """Open an app whose webOS id is unknown via the TV's source list."""
    await _ensure_on(hass, tv)
    sources: list[str] = []
    try:
        async with asyncio.timeout(SOURCE_LIST_TIMEOUT):
            while not (sources := _source_list(hass, tv)):
                await asyncio.sleep(1)
    except TimeoutError:
        pass
    if (source := match_source(sources, name)) is None:
        raise HomeAssistantError(f"No app for {name} found on {tv}. Is it installed?")
    await hass.services.async_call(
        "media_player",
        "select_source",
        {ATTR_ENTITY_ID: tv, "source": source},
        blocking=True,
    )


def _source_list(hass: HomeAssistant, tv: str) -> list[str]:
    state = hass.states.get(tv)
    return list(state.attributes.get("source_list") or []) if state else []


def _normalize(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("+", "plus"))


def match_source(sources: Iterable[str], name: str) -> str | None:
    """Source whose name matches a service, e.g. "Disney Plus" -> "Disney+"."""
    want = _normalize(name)
    normalized = [(s, _normalize(s)) for s in sources]
    for source, norm in normalized:
        if norm == want:
            return source
    if len(want) < 3:
        return None
    for source, norm in normalized:
        # "Amazon Prime Video" -> "Prime Video", "Paramount Plus" -> "Paramount+"
        if len(norm) >= 3 and (norm in want or want in norm):
            return source
    return None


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
