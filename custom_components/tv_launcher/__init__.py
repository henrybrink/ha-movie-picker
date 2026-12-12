"""TV Launcher: browse streaming catalogs and start titles directly on an LG webOS TV."""

from __future__ import annotations

from pathlib import Path
from types import MappingProxyType

import voluptuous as vol

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryAuthFailed, ServiceValidationError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers import entity_registry as er
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType

from .api import TmdbClient, WikidataResolver, tmdb_language
from .const import (
    ATTR_CONTENT,
    ATTR_ENTITY_ID,
    ATTR_PROVIDER,
    CONF_API_KEY,
    CONF_REGION,
    CONF_TV,
    DEFAULT_REGION,
    DOMAIN,
    SERVICE_PLAY,
    STORAGE_KEY,
    STORAGE_VERSION,
    SUBENTRY_TV,
)
from .launcher import TvLauncherData, async_launch, selected_services
from .providers import PROVIDERS, ProviderError, get_provider
from .tv import resolve_tv
from . import websocket

PLATFORMS = [Platform.MEDIA_PLAYER]

FRONTEND_URL = f"/{DOMAIN}/tv-launcher.js"
FRONTEND_FILE = Path(__file__).parent / "www" / "tv-launcher.js"

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLAY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PROVIDER, default="netflix"): vol.In(list(PROVIDERS)),
        vol.Required(ATTR_CONTENT): cv.string,
        vol.Optional(ATTR_ENTITY_ID): cv.entity_id,
    }
)

type TvLauncherConfigEntry = ConfigEntry[TvLauncherData]


def configured_tvs(entry: ConfigEntry) -> list[str]:
    return [
        s.data[CONF_TV] for s in entry.subentries.values() if s.subentry_type == SUBENTRY_TV
    ]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the tv_launcher.play action."""

    async def _play(call: ServiceCall) -> None:
        entries = hass.config_entries.async_entries(DOMAIN)
        tvs = configured_tvs(entries[0]) if entries else []
        try:
            tv = resolve_tv(
                hass, call.data.get(ATTR_ENTITY_ID), tvs[0] if len(tvs) == 1 else None
            )
            request = get_provider(call.data[ATTR_PROVIDER]).build(call.data[ATTR_CONTENT])
        except (ValueError, ProviderError) as err:
            raise ServiceValidationError(str(err)) from err
        await async_launch(hass, tv, request)

    hass.services.async_register(DOMAIN, SERVICE_PLAY, _play, schema=PLAY_SCHEMA)
    websocket.async_register(hass)
    await _async_register_frontend(hass)
    return True


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the catalog dialog script and load it on every dashboard (no manual resource).

    It replaces the more-info dialog of TV Launcher entities, e.g. when a tile card is tapped.
    """
    if hass.http is None:
        return
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(FRONTEND_FILE), cache_headers=False)]
    )
    # Version query busts the browser cache after updates.
    version = int((await hass.async_add_executor_job(FRONTEND_FILE.stat)).st_mtime)
    add_extra_js_url(hass, f"{FRONTEND_URL}?v={version}")


async def async_setup_entry(hass: HomeAssistant, entry: TvLauncherConfigEntry) -> bool:
    if not entry.data.get(CONF_API_KEY):
        # Entries from v0.1 have no key yet: ask for it via the reauth flow.
        raise ConfigEntryAuthFailed("A TMDB API key is required")

    session = async_get_clientsession(hass)
    region = entry.data.get(CONF_REGION, DEFAULT_REGION)
    data = TvLauncherData(
        tmdb=TmdbClient(
            session,
            entry.data[CONF_API_KEY],
            tmdb_language(hass.config.language, region),
            region,
        ),
        wikidata=WikidataResolver(session),
        store=Store(hass, STORAGE_VERSION, STORAGE_KEY),
        services=selected_services(entry.options),
    )
    await data.async_load()
    entry.runtime_data = data

    _remove_search_field_entities(hass, entry)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


def _remove_search_field_entities(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """v0.3 had a text entity per TV for searching; the catalog dialog replaces it."""
    registry = er.async_get(hass)
    for entity in er.async_entries_for_config_entry(registry, entry.entry_id):
        if entity.domain == "text":
            registry.async_remove(entity.entity_id)


async def _async_reload(hass: HomeAssistant, entry: TvLauncherConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: TvLauncherConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """v1 stored one default TV in data; v2 keeps the API key in data and TVs as subentries."""
    if entry.version > 2:
        return False
    if entry.version == 1:
        tv = entry.data.get(CONF_TV)
        hass.config_entries.async_update_entry(entry, data={}, version=2)
        if tv:
            state = hass.states.get(tv)
            hass.config_entries.async_add_subentry(
                entry,
                ConfigSubentry(
                    data=MappingProxyType({CONF_TV: tv}),
                    subentry_type=SUBENTRY_TV,
                    title=state.name if state else tv,
                    unique_id=tv,
                ),
            )
    return True
