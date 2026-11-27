"""Basisklasse für alle Entitäten."""

from __future__ import annotations

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import ChamberData, CosoriCoordinator, DeviceData


class CosoriEntity(CoordinatorEntity[CosoriCoordinator]):
    """Gemeinsame Basis: Gerät, eindeutige ID, Übersetzung, Verfügbarkeit."""

    _attr_has_entity_name = True
    # Reine Software-Einstellungen (Auswahl, Zahl, Fernstart-Schalter) bleiben
    # auch bei offline gemeldetem Gerät bedienbar.
    _local_only = False

    def __init__(
        self,
        coordinator: CosoriCoordinator,
        key: str,
        chamber: int | None = None,
    ) -> None:
        super().__init__(coordinator)
        self._chamber = chamber
        self._attr_translation_key = key
        suffix = f"_{chamber}" if chamber else ""
        self._attr_unique_id = f"{coordinator.cid}_{key}{suffix}"
        self._attr_device_info = coordinator.device_info
        if chamber:
            self._attr_translation_placeholders = {"chamber": str(chamber)}

    @property
    def device_data(self) -> DeviceData:
        return self.coordinator.data

    @property
    def chamber_data(self) -> ChamberData:
        assert self._chamber is not None
        return self.coordinator.data.chambers[self._chamber]

    @property
    def available(self) -> bool:
        if self._local_only:
            return True
        return super().available and self.coordinator.data.online
