"""Search field per TV: its text drives the "Suche" folder in the media browser."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.config_entries import ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import TvLauncherConfigEntry
from .const import SUBENTRY_TV
from .launcher import TvLauncherData, tv_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: TvLauncherConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    for subentry in entry.subentries.values():
        if subentry.subentry_type != SUBENTRY_TV:
            continue
        async_add_entities(
            [TvSearchText(entry.runtime_data, subentry)],
            config_subentry_id=subentry.subentry_id,
        )


class TvSearchText(TextEntity, RestoreEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "search"
    _attr_icon = "mdi:movie-search"
    _attr_native_max = 100
    _attr_should_poll = False

    def __init__(self, data: TvLauncherData, subentry: ConfigSubentry) -> None:
        self._data = data
        self._tv_id = subentry.subentry_id
        self._attr_unique_id = f"{subentry.subentry_id}_search"
        self._attr_device_info = tv_device_info(subentry)
        self._attr_native_value = ""

    async def async_added_to_hass(self) -> None:
        if (last := await self.async_get_last_state()) and last.state not in (
            "unknown",
            "unavailable",
        ):
            self._attr_native_value = last.state
        self._data.set_query(self._tv_id, self._attr_native_value or "")

    async def async_set_value(self, value: str) -> None:
        self._attr_native_value = value
        self._data.set_query(self._tv_id, value)
        self.async_write_ha_state()
