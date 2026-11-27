"""Auswahlfelder: Garprogramm je Korb und Startart für "Beide starten"."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import CHAMBERS, SYNC_OPTIONS
from .coordinator import CosoriConfigEntry, CosoriCoordinator
from .entity import CosoriEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CosoriConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[SelectEntity] = []
    for coordinator in entry.runtime_data.coordinators.values():
        entities += [PlanModeSelect(coordinator, ch) for ch in CHAMBERS]
        entities.append(SyncChoiceSelect(coordinator))
    async_add_entities(entities)


class PlanModeSelect(CosoriEntity, SelectEntity, RestoreEntity):
    """Garprogramm, das der Start-Button des Korbs verwendet."""

    _local_only = True

    def __init__(self, coordinator: CosoriCoordinator, chamber: int) -> None:
        super().__init__(coordinator, "plan_mode", chamber)
        self._attr_options = coordinator.mode_keys

    @property
    def current_option(self) -> str | None:
        return self.coordinator.plan[self._chamber].mode

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) and last.state in self.options:
            # Nur die Auswahl wiederherstellen; Zeit/Temperatur stellen die
            # Number-Entitäten selbst wieder her.
            self.coordinator.plan[self._chamber].mode = last.state

    async def async_select_option(self, option: str) -> None:
        self.coordinator.set_plan_mode(self._chamber, option)


class SyncChoiceSelect(CosoriEntity, SelectEntity, RestoreEntity):
    """Startart für "Beide Körbe starten": unabhängig, Match oder Sync."""

    _local_only = True
    _attr_options = SYNC_OPTIONS

    def __init__(self, coordinator: CosoriCoordinator) -> None:
        super().__init__(coordinator, "sync_choice")

    @property
    def current_option(self) -> str:
        return self.coordinator.sync_choice

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_state()) and last.state in SYNC_OPTIONS:
            self.coordinator.sync_choice = last.state

    async def async_select_option(self, option: str) -> None:
        self.coordinator.sync_choice = option
        self.coordinator.async_update_listeners()
