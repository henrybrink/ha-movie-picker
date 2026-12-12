"""Websocket commands for the catalog dialog's details page."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

from .api import MOVIE, TV, TmdbError
from .const import DOMAIN
from .launcher import TvLauncherData


@callback
def async_register(hass: HomeAssistant) -> None:
    websocket_api.async_register_command(hass, ws_details)
    websocket_api.async_register_command(hass, ws_season)


def _data(hass: HomeAssistant) -> TvLauncherData | None:
    for entry in hass.config_entries.async_entries(DOMAIN):
        if entry.state is ConfigEntryState.LOADED:
            return entry.runtime_data
    return None


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/details",
        vol.Required("media_type"): vol.In([MOVIE, TV]),
        vol.Required("tmdb_id"): vol.All(vol.Coerce(int), vol.Range(min=1)),
    }
)
@websocket_api.async_response
async def ws_details(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Details of a title and the selected services that stream it.

    "services" lists those services in the user's order. If TMDB's streaming data
    could not be loaded, it lists all selected services and "services_known" is false.
    """
    if (data := _data(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "TV Launcher is not set up")
        return
    media_type, tmdb_id = msg["media_type"], msg["tmdb_id"]
    try:
        details = await data.tmdb.details(media_type, tmdb_id)
    except TmdbError as err:
        connection.send_error(msg["id"], "tmdb_error", str(err))
        return

    services, known = data.services, True
    try:
        streaming = await data.tmdb.streaming_provider_ids(media_type, tmdb_id)
        services = [s for s in data.services if s.tmdb_id in streaming]
    except TmdbError:
        known = False
    details["services"] = [{"key": s.key, "name": s.name} for s in services]
    details["services_known"] = known
    connection.send_result(msg["id"], details)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/season",
        vol.Required("tmdb_id"): vol.All(vol.Coerce(int), vol.Range(min=1)),
        vol.Required("season_number"): vol.All(vol.Coerce(int), vol.Range(min=0)),
    }
)
@websocket_api.async_response
async def ws_season(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Episodes of one season of a series."""
    if (data := _data(hass)) is None:
        connection.send_error(msg["id"], "not_loaded", "TV Launcher is not set up")
        return
    try:
        season = await data.tmdb.season(msg["tmdb_id"], msg["season_number"])
    except TmdbError as err:
        connection.send_error(msg["id"], "tmdb_error", str(err))
        return
    connection.send_result(msg["id"], season)
