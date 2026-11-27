"""Schalter: Pause je Korb und Freigabe für den Fernstart."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import CHAMBERS
from .coordinator import CosoriConfigEntry, CosoriCoordinator
from .entity import CosoriEntity

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CosoriConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[SwitchEntity] = []
    for coordinator in entry.runtime_data.coordinators.values():
        entities += [PauseSwitch(coordinator, ch) for ch in CHAMBERS]
        entities.append(RemoteStartSwitch(coordinator))
    async_add_entities(entities)


class PauseSwitch(CosoriEntity, SwitchEntity):
    """An = Korb pausiert. Einschalten pausiert, Ausschalten setzt fort."""

    def __init__(self, coordinator: CosoriCoordinator, chamber: int) -> None:
        super().__init__(coordinator, "pause_switch", chamber)

    @property
    def is_on(self) -> bool:
        return self.chamber_data.status == "paused"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_pause(self._chamber)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_resume(self._chamber)


class RemoteStartSwitch(CosoriEntity, SwitchEntity, RestoreEntity):
    """Sicherheitsschalter: nur wenn an, lassen sich Garvorgänge aus HA starten.

    Standardmäßig aus. Der Zustand bleibt über Neustarts erhalten.
    """

    _local_only = True

    def __init__(self, coordinator: CosoriCoordinator) -> None:
        super().__init__(coordinator, "remote_start")

    @property
    def is_on(self) -> bool:
        return self.coordinator.remote_start_allowed

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if last := await self.async_get_last_state():
            self.coordinator.remote_start_allowed = last.state == STATE_ON

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.coordinator.remote_start_allowed = True
        self.coordinator.async_update_listeners()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.coordinator.remote_start_allowed = False
        self.coordinator.async_update_listeners()
