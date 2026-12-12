"""Config flow: TMDB key + region, then streaming services; one subentry per TV.

The streaming services live in the entry options and can be changed via "Configure".
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryData,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import TmdbAuthError, TmdbClient, TmdbError, WatchProvider, tmdb_language
from .const import (
    CONF_API_KEY,
    CONF_REGION,
    CONF_SERVICES,
    CONF_TV,
    DEFAULT_REGION,
    DEFAULT_SERVICES,
    DOMAIN,
    SUBENTRY_TV,
)
from .tv import find_webos_tvs

PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


def _client(hass: HomeAssistant, api_key: str, region: str = DEFAULT_REGION) -> TmdbClient:
    return TmdbClient(
        async_get_clientsession(hass),
        api_key,
        tmdb_language(hass.config.language, region),
        region,
    )


async def _validate_key(hass: HomeAssistant, api_key: str) -> str | None:
    """Return an error key, or None if the key works."""
    try:
        await _client(hass, api_key).validate()
    except TmdbAuthError:
        return "invalid_auth"
    except TmdbError:
        return "cannot_connect"
    return None


async def _fetch_providers(
    hass: HomeAssistant, api_key: str, region: str
) -> list[WatchProvider] | None:
    try:
        return await _client(hass, api_key, region).watch_providers()
    except TmdbError:
        return None


def _services_schema(providers: Sequence[WatchProvider], selected: Sequence[str]) -> vol.Schema:
    available = {str(p.tmdb_id) for p in providers}
    return vol.Schema(
        {
            vol.Required(
                CONF_SERVICES, default=[k for k in selected if k in available]
            ): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        SelectOptionDict(value=str(p.tmdb_id), label=p.name) for p in providers
                    ],
                    multiple=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )
        }
    )


def _services_option(
    providers: Sequence[WatchProvider], keys: Sequence[str]
) -> list[dict[str, Any]]:
    """Selected services in the order the user picked them."""
    names = {str(p.tmdb_id): p.name for p in providers}
    return [{"id": int(k), "name": names[k]} for k in keys if k in names]


def _selected_keys(options: Mapping[str, Any]) -> list[str]:
    return [str(s["id"]) for s in options.get(CONF_SERVICES) or DEFAULT_SERVICES]


def _tv_title(hass: HomeAssistant, entity_id: str) -> str:
    state = hass.states.get(entity_id)
    return state.name if state else entity_id


class TvLauncherConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 2

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._providers: list[WatchProvider] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return TvLauncherOptionsFlow()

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
                self._data = user_input
                return await self.async_step_services()
            errors["base"] = error

        return self.async_show_form(
            step_id="user", data_schema=self._schema(user_input or {}), errors=errors
        )

    async def async_step_services(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the streaming services the catalog shows."""
        if self._providers is None:
            self._providers = await _fetch_providers(
                self.hass, self._data[CONF_API_KEY], self._data[CONF_REGION]
            )
            if self._providers is None:
                # Submitting the empty form tries again.
                return self.async_show_form(
                    step_id="services",
                    data_schema=vol.Schema({}),
                    errors={"base": "cannot_connect"},
                )

        errors: dict[str, str] = {}
        if user_input is not None:
            if services := _services_option(self._providers, user_input[CONF_SERVICES]):
                return self.async_create_entry(
                    title="TV Launcher",
                    data=self._data,
                    options={CONF_SERVICES: services},
                    subentries=self._single_tv(),
                )
            errors[CONF_SERVICES] = "no_services"

        return self.async_show_form(
            step_id="services",
            data_schema=_services_schema(self._providers, _selected_keys({})),
            errors=errors,
        )

    def _single_tv(self) -> list[ConfigSubentryData]:
        """With exactly one webOS TV, add it right away."""
        tvs = find_webos_tvs(self.hass)
        if len(tvs) != 1:
            return []
        return [
            ConfigSubentryData(
                data={CONF_TV: tvs[0]},
                subentry_type=SUBENTRY_TV,
                title=_tv_title(self.hass, tvs[0]),
                unique_id=tvs[0],
            )
        ]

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


class TvLauncherOptionsFlow(OptionsFlow):
    """Change the streaming services."""

    def __init__(self) -> None:
        self._providers: list[WatchProvider] | None = None

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self.config_entry
        if self._providers is None:
            self._providers = await _fetch_providers(
                self.hass,
                entry.data[CONF_API_KEY],
                entry.data.get(CONF_REGION, DEFAULT_REGION),
            )
            if self._providers is None:
                return self.async_show_form(
                    step_id="init",
                    data_schema=vol.Schema({}),
                    errors={"base": "cannot_connect"},
                )

        errors: dict[str, str] = {}
        if user_input is not None:
            if services := _services_option(self._providers, user_input[CONF_SERVICES]):
                return self.async_create_entry(data={**entry.options, CONF_SERVICES: services})
            errors[CONF_SERVICES] = "no_services"

        return self.async_show_form(
            step_id="init",
            data_schema=_services_schema(self._providers, _selected_keys(entry.options)),
            errors=errors,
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
