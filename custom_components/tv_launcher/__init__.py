"""TV Launcher: start streaming titles directly on an LG webOS TV."""

from __future__ import annotations

import asyncio
import logging

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    ATTR_CONTENT,
    ATTR_ENTITY_ID,
    ATTR_PROVIDER,
    CLOSE_DELAY,
    CONF_TV,
    DOMAIN,
    SERVICE_PLAY,
    TURN_ON_SETTLE,
    TURN_ON_TIMEOUT,
    WEBOSTV_DOMAIN,
)
from .providers import PROVIDERS, ProviderError, get_provider
from .tv import resolve_tv

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLAY_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_PROVIDER, default="netflix"): vol.In(list(PROVIDERS)),
        vol.Required(ATTR_CONTENT): cv.string,
        vol.Optional(ATTR_ENTITY_ID): cv.entity_id,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register the tv_launcher.play action."""

    async def _play(call: ServiceCall) -> None:
        entries = hass.config_entries.async_entries(DOMAIN)
        configured = entries[0].data.get(CONF_TV) if entries else None
        try:
            tv = resolve_tv(hass, call.data.get(ATTR_ENTITY_ID), configured)
            request = get_provider(call.data[ATTR_PROVIDER]).build(call.data[ATTR_CONTENT])
        except (ValueError, ProviderError) as err:
            raise ServiceValidationError(str(err)) from err

        await _ensure_on(hass, tv)

        # A running app often ignores a new deep link, so close it first.
        try:
            await _webos(hass, tv, "system.launcher/close", {"id": request.app_id})
            await asyncio.sleep(CLOSE_DELAY)
        except HomeAssistantError as err:
            _LOGGER.debug("Closing %s failed (probably not running): %s", request.app_id, err)

        _LOGGER.debug("Launching on %s: %s", tv, request.payload())
        await _webos(hass, tv, "system.launcher/launch", request.payload())

    hass.services.async_register(DOMAIN, SERVICE_PLAY, _play, schema=PLAY_SCHEMA)
    return True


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


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return True
