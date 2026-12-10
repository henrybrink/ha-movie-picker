"""Config flow: detects LG webOS TVs automatically; asks only if there are several."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig

from .const import CONF_TV, DOMAIN
from .tv import find_webos_tvs


class TvLauncherConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        tvs = find_webos_tvs(self.hass)
        if not tvs:
            return self.async_abort(reason="no_tv")
        if len(tvs) == 1:
            return self.async_create_entry(title="TV Launcher", data={CONF_TV: tvs[0]})
        if user_input is not None:
            return self.async_create_entry(title="TV Launcher", data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_TV, default=tvs[0]): SelectSelector(SelectSelectorConfig(options=tvs))}
            ),
        )
