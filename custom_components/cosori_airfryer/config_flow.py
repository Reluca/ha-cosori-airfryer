"""Konfiguration: Anmeldung, erneute Anmeldung und Abfrageintervalle."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

from aiohttp import ClientError
from pyvesync import VeSync
from pyvesync.utils.errors import VeSyncError, VeSyncLoginError
import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import (
    CONF_COUNTRY,
    CONF_SCAN_ACTIVE,
    CONF_SCAN_IDLE,
    DEFAULT_COUNTRY,
    DEFAULT_SCAN_ACTIVE,
    DEFAULT_SCAN_IDLE,
    DOMAIN,
)
from .coordinator import CosoriConfigEntry, fryers_of

_LOGGER = logging.getLogger(__name__)

PASSWORD_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


class CosoriConfigFlow(ConfigFlow, domain=DOMAIN):
    """Config Flow."""

    VERSION = 1

    async def _validate(self, data: Mapping[str, Any]) -> str | None:
        """Prüft die Anmeldung. Gibt einen Fehlerschlüssel oder None zurück."""
        manager = VeSync(
            data[CONF_USERNAME],
            data[CONF_PASSWORD],
            country_code=data[CONF_COUNTRY],
            session=async_get_clientsession(self.hass),
            time_zone=self.hass.config.time_zone,
        )
        try:
            if not await manager.login():
                return "invalid_auth"
            await manager.get_devices()
        except VeSyncLoginError:
            return "invalid_auth"
        except (VeSyncError, ClientError, TimeoutError):
            return "cannot_connect"
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unerwarteter Fehler bei der Anmeldung")
            return "unknown"
        if not fryers_of(manager):
            return "no_devices"
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_USERNAME].strip().lower())
            self._abort_if_unique_id_configured()
            if error := await self._validate(user_input):
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title=user_input[CONF_USERNAME], data=user_input
                )

        default_country = (self.hass.config.country or DEFAULT_COUNTRY).upper()
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_USERNAME, default=(user_input or {}).get(CONF_USERNAME, "")
                ): str,
                vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR,
                vol.Required(
                    CONF_COUNTRY,
                    default=(user_input or {}).get(CONF_COUNTRY, default_country),
                ): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            data = {**entry.data, CONF_PASSWORD: user_input[CONF_PASSWORD]}
            if error := await self._validate(data):
                errors["base"] = error
            else:
                return self.async_update_reload_and_abort(entry, data=data)
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR}),
            description_placeholders={"username": entry.data[CONF_USERNAME]},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: CosoriConfigEntry) -> OptionsFlow:
        return CosoriOptionsFlow()


class CosoriOptionsFlow(OptionsFlow):
    """Abfrageintervalle einstellen."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_ACTIVE,
                    default=opts.get(CONF_SCAN_ACTIVE, DEFAULT_SCAN_ACTIVE),
                ): vol.All(vol.Coerce(int), vol.Range(min=5, max=120)),
                vol.Required(
                    CONF_SCAN_IDLE,
                    default=opts.get(CONF_SCAN_IDLE, DEFAULT_SCAN_IDLE),
                ): vol.All(vol.Coerce(int), vol.Range(min=10, max=600)),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
