"""Diagnosedaten (Zugangsdaten und Geräte-Kennungen werden geschwärzt)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .coordinator import CosoriConfigEntry

TO_REDACT = {CONF_PASSWORD, CONF_USERNAME, "cid", "uuid", "mac_id", "title"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: CosoriConfigEntry
) -> dict[str, Any]:
    devices: dict[str, Any] = {}
    for index, coordinator in enumerate(entry.runtime_data.coordinators.values(), 1):
        data = coordinator.data
        devices[f"fryer_{index}"] = {
            "model": coordinator.device.device_type,
            "features": [str(f) for f in coordinator.device.features],
            "modes": coordinator.mode_keys,
            "update_interval": str(coordinator.update_interval),
            "remote_start_allowed": coordinator.remote_start_allowed,
            "plan": {ch: asdict(p) for ch, p in coordinator.plan.items()},
            "data": {
                "online": data.online,
                "work_chamber": data.work_chamber,
                "sync_type": data.sync_type,
                "temp_unit": data.temp_unit,
                "chambers": {
                    ch: {k: str(v) for k, v in asdict(c).items()}
                    for ch, c in data.chambers.items()
                },
            },
        }
    return async_redact_data(
        {"entry": {"data": dict(entry.data), "options": dict(entry.options)}, "devices": devices},
        TO_REDACT,
    )
