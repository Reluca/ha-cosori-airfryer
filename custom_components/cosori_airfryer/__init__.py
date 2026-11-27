"""COSORI Air Fryer (VeSync): eigene Integration für Doppelkorb-Fritteusen."""

from __future__ import annotations

import logging

from aiohttp import ClientError
from pyvesync import VeSync
from pyvesync.utils.errors import VeSyncError, VeSyncLoginError
import voluptuous as vol

from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryNotReady,
    HomeAssistantError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .const import (
    CHAMBER_BOTH,
    CONF_COUNTRY,
    CONF_SCAN_ACTIVE,
    CONF_SCAN_IDLE,
    DEFAULT_COUNTRY,
    DEFAULT_SCAN_ACTIVE,
    DEFAULT_SCAN_IDLE,
    DOMAIN,
    PLATFORMS,
    SYNC_OPTIONS,
)
from .coordinator import (
    CosoriConfigEntry,
    CosoriCoordinator,
    CosoriRuntimeData,
    fryers_of,
)

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ATTR_DEVICE_ID = "device_id"
ATTR_CHAMBER = "chamber"
ATTR_MODE = "mode"
ATTR_DURATION = "duration"
ATTR_TEMPERATURE = "temperature"
ATTR_SYNC = "sync"
ATTR_MODE_2 = "mode_2"
ATTR_DURATION_2 = "duration_2"
ATTR_TEMPERATURE_2 = "temperature_2"

CHAMBER_CHOICES = ["1", "2", "both"]

SERVICE_START_COOK = "start_cook"
SERVICE_START_DUAL = "start_dual"
SERVICE_PAUSE = "pause"
SERVICE_RESUME = "resume"
SERVICE_END = "end"

_COOK_FIELDS = {
    vol.Optional(ATTR_MODE): cv.string,
    vol.Optional(ATTR_DURATION): vol.All(vol.Coerce(float), vol.Range(min=1, max=1440)),
    vol.Optional(ATTR_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=30, max=500)),
}

START_COOK_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_CHAMBER): vol.In(CHAMBER_CHOICES),
        **_COOK_FIELDS,
    }
)
START_DUAL_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.string,
        vol.Optional(ATTR_SYNC, default="sync"): vol.In(SYNC_OPTIONS),
        vol.Optional(ATTR_MODE): cv.string,
        vol.Optional(ATTR_DURATION): vol.All(vol.Coerce(float), vol.Range(min=1, max=1440)),
        vol.Optional(ATTR_TEMPERATURE): vol.All(vol.Coerce(float), vol.Range(min=30, max=500)),
        vol.Optional(ATTR_MODE_2): cv.string,
        vol.Optional(ATTR_DURATION_2): vol.All(vol.Coerce(float), vol.Range(min=1, max=1440)),
        vol.Optional(ATTR_TEMPERATURE_2): vol.All(vol.Coerce(float), vol.Range(min=30, max=500)),
    }
)
CONTROL_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_DEVICE_ID): cv.string,
        vol.Required(ATTR_CHAMBER): vol.In(CHAMBER_CHOICES),
    }
)


def _chamber_number(value: str) -> int:
    return CHAMBER_BOTH if value == "both" else int(value)


def _coordinator_for_device(hass: HomeAssistant, device_id: str) -> CosoriCoordinator:
    device = dr.async_get(hass).async_get(device_id)
    if device is not None:
        cids = {ident[1] for ident in device.identifiers if ident[0] == DOMAIN}
        for entry in hass.config_entries.async_loaded_entries(DOMAIN):
            for cid, coordinator in entry.runtime_data.coordinators.items():
                if cid in cids:
                    return coordinator
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="device_not_found",
        translation_placeholders={"device_id": device_id},
    )


def _cook_values(
    coordinator: CosoriCoordinator,
    mode: str | None,
    duration_min: float | None,
    temperature: float | None,
) -> tuple[str, int, int]:
    """Ergänzt fehlende Werte mit den Standardwerten des Programms und rastet ein."""
    mode = mode or (coordinator.mode_keys[0] if coordinator.mode_keys else "airfry")
    lim = coordinator.limits(mode)
    seconds = lim.time_default if duration_min is None else duration_min * 60
    temp = lim.temp_default if temperature is None else temperature
    return (
        mode,
        coordinator.snap(seconds, lim.time_min, lim.time_max, lim.time_step),
        coordinator.snap(temp, lim.temp_min, lim.temp_max, lim.temp_step),
    )


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Registriert die Dienste einmalig."""

    async def start_cook(call: ServiceCall) -> None:
        coordinator = _coordinator_for_device(hass, call.data[ATTR_DEVICE_ID])
        chamber = _chamber_number(call.data[ATTR_CHAMBER])
        mode, seconds, temp = _cook_values(
            coordinator,
            call.data.get(ATTR_MODE),
            call.data.get(ATTR_DURATION),
            call.data.get(ATTR_TEMPERATURE),
        )
        if chamber == CHAMBER_BOTH:
            await coordinator.async_start_both_same(mode, seconds, temp)
        else:
            await coordinator.async_start_chamber(chamber, mode, seconds, temp)

    async def start_dual(call: ServiceCall) -> None:
        coordinator = _coordinator_for_device(hass, call.data[ATTR_DEVICE_ID])
        first = _cook_values(
            coordinator,
            call.data.get(ATTR_MODE),
            call.data.get(ATTR_DURATION),
            call.data.get(ATTR_TEMPERATURE),
        )
        second = _cook_values(
            coordinator,
            call.data.get(ATTR_MODE_2, call.data.get(ATTR_MODE)),
            call.data.get(ATTR_DURATION_2, call.data.get(ATTR_DURATION)),
            call.data.get(ATTR_TEMPERATURE_2, call.data.get(ATTR_TEMPERATURE)),
        )
        await coordinator.async_start_dual(first, second, call.data[ATTR_SYNC])

    async def pause(call: ServiceCall) -> None:
        coordinator = _coordinator_for_device(hass, call.data[ATTR_DEVICE_ID])
        await coordinator.async_pause(_chamber_number(call.data[ATTR_CHAMBER]))

    async def resume(call: ServiceCall) -> None:
        coordinator = _coordinator_for_device(hass, call.data[ATTR_DEVICE_ID])
        await coordinator.async_resume(_chamber_number(call.data[ATTR_CHAMBER]))

    async def end(call: ServiceCall) -> None:
        coordinator = _coordinator_for_device(hass, call.data[ATTR_DEVICE_ID])
        await coordinator.async_end(_chamber_number(call.data[ATTR_CHAMBER]))

    hass.services.async_register(DOMAIN, SERVICE_START_COOK, start_cook, START_COOK_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_START_DUAL, start_dual, START_DUAL_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_PAUSE, pause, CONTROL_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_RESUME, resume, CONTROL_SCHEMA)
    hass.services.async_register(DOMAIN, SERVICE_END, end, CONTROL_SCHEMA)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CosoriConfigEntry) -> bool:
    """Meldet sich an, legt je Fritteuse einen Koordinator an und lädt die Plattformen."""
    manager = VeSync(
        entry.data[CONF_USERNAME],
        entry.data[CONF_PASSWORD],
        country_code=entry.data.get(CONF_COUNTRY, DEFAULT_COUNTRY),
        session=async_get_clientsession(hass),
        time_zone=hass.config.time_zone,
    )
    try:
        if not await manager.login():
            raise ConfigEntryAuthFailed("Anmeldung bei VeSync abgelehnt")
        await manager.get_devices()
    except VeSyncLoginError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except (VeSyncError, ClientError, TimeoutError) as err:
        raise ConfigEntryNotReady(f"VeSync nicht erreichbar: {err}") from err

    fryers = fryers_of(manager)
    if not fryers:
        raise ConfigEntryNotReady("Keine unterstützte Doppelkorb-Fritteuse im Konto gefunden")

    scan_active = entry.options.get(CONF_SCAN_ACTIVE, DEFAULT_SCAN_ACTIVE)
    scan_idle = entry.options.get(CONF_SCAN_IDLE, DEFAULT_SCAN_IDLE)
    runtime = CosoriRuntimeData(manager=manager)
    for device in fryers:
        coordinator = CosoriCoordinator(hass, entry, device, scan_active, scan_idle)
        await coordinator.async_config_entry_first_refresh()
        runtime.coordinators[device.cid] = coordinator
    entry.runtime_data = runtime

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def _async_options_updated(hass: HomeAssistant, entry: CosoriConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: CosoriConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
