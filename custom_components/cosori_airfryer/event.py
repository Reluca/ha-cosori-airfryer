"""Ereignis-Entitäten: gestartet, pausiert, fortgesetzt, Korb gezogen, fertig."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CHAMBERS, EVENT_TYPES
from .coordinator import CosoriConfigEntry, CosoriCoordinator
from .entity import CosoriEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CosoriConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        CosoriChamberEvent(coordinator, ch)
        for coordinator in entry.runtime_data.coordinators.values()
        for ch in CHAMBERS
    )


class CosoriChamberEvent(CosoriEntity, EventEntity):
    """Meldet Statuswechsel eines Korbs (für Automationen, z. B. "fertig")."""

    _attr_event_types = EVENT_TYPES

    def __init__(self, coordinator: CosoriCoordinator, chamber: int) -> None:
        super().__init__(coordinator, "chamber_event", chamber)
        self._seen_seq = coordinator.event_seq

    @callback
    def _handle_coordinator_update(self) -> None:
        # Ereignisse nur einmal je Abfrage ausliefern, auch wenn andere
        # Listener (z. B. Änderung einer Vorgabe) den Koordinator anstoßen.
        if self.coordinator.event_seq != self._seen_seq:
            self._seen_seq = self.coordinator.event_seq
            for event_type in self.coordinator.last_events.get(self._chamber, []):
                self._trigger_event(event_type)
        self.async_write_ha_state()
