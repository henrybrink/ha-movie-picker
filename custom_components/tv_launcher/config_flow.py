"""Config flow: TMDB key + region in the main entry, one subentry per TV."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import TmdbAuthError, TmdbClient, TmdbError
from .const import CONF_API_KEY, CONF_REGION, CONF_TV, DEFAULT_REGION, DOMAIN, SUBENTRY_TV
from .tv import find_webos_tvs

PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


async def _validate_key(hass: HomeAssistant, api_key: str) -> str | None:
    """Return an error key, or None if the key works."""
    try:
        await TmdbClient(async_get_clientsession(hass), api_key).validate()
    except TmdbAuthError:
        return "invalid_auth"
    except TmdbError:
        return "cannot_connect"
    return None


def _tv_title(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


class TvLauncherConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 2

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {SUBENTRY_TV: TvSubentryFlow}

    def _schema(self, defaults: Mapping[str, Any]) -> vol.Schema:
        region = defaults.get(CONF_REGION) or self.hass.config.country or DEFAULT_REGION
        return vol.Schema(
            {
                vol.Required(CONF_API_KEY): PASSWORD,
                vol.Required(CONF_REGION, default=region): str,
            }
        )

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_REGION] = user_input[CONF_REGION].strip().upper()
            if not (error := await _validate_key(self.hass, user_input[CONF_API_KEY])):
                # With exactly one webOS TV, add it right away.
                tvs = find_webos_tvs(self.hass)
                subentries: list[ConfigSubentryData] = (
                    [
                        ConfigSubentryData(
                            data={CONF_TV: tvs[0]},
                            subentry_type=SUBENTRY_TV,
                            title=_tv_title(self.hass, tvs[0]),
                            unique_id=tvs[0],
                        )
                    ]
                    if len(tvs) == 1
                    else []
                )
                return self.async_create_entry(
                    title="TV Launcher", data=user_input, subentries=subentries
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="user", data_schema=self._schema(user_input or {}), errors=errors
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_REGION] = user_input[CONF_REGION].strip().upper()
            if not (error := await _validate_key(self.hass, user_input[CONF_API_KEY])):
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self._schema(entry.data),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            user_input[CONF_REGION] = user_input[CONF_REGION].strip().upper()
            if not (error := await _validate_key(self.hass, user_input[CONF_API_KEY])):
                return self.async_update_reload_and_abort(entry, data_updates=user_input)
            errors["base"] = error
        return self.async_show_form(
            step_id="reconfigure", data_schema=self._schema(entry.data), errors=errors
        )


class TvSubentryFlow(ConfigSubentryFlow):
    """Add a TV: each TV gets its own device and media player entity."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        entry = self._get_entry()
        used = {s.data.get(CONF_TV) for s in entry.subentries.values()}
        free = [tv for tv in find_webos_tvs(self.hass) if tv not in used]
        if not free:
            return self.async_abort(reason="no_tv")

        if user_input is not None:
            tv = user_input[CONF_TV]
            return self.async_create_entry(
                title=_tv_title(self.hass, tv), data={CONF_TV: tv}, unique_id=tv
            )

        options = [SelectOptionDict(value=tv, label=_tv_title(self.hass, tv)) for tv in free]
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_TV, default=free[0]): SelectSelector(
                        SelectSelectorConfig(options=options)
                    )
                }
            ),
        )
