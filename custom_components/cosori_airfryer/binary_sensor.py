"""Binäre Sensoren: Läuft, pausiert, Korb gezogen, fertig, Verbindung."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CHAMBER_BOTH, CHAMBERS, COUNTING_STATUSES
from .coordinator import ChamberData, CosoriConfigEntry, CosoriCoordinator, DeviceData
from .entity import CosoriEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class ChamberBinaryDescription(BinarySensorEntityDescription):
    is_on_fn: Callable[[ChamberData], bool]


@dataclass(frozen=True, kw_only=True)
class DeviceBinaryDescription(BinarySensorEntityDescription):
    is_on_fn: Callable[[DeviceData], bool]
    always_available: bool = False


CHAMBER_BINARY: tuple[ChamberBinaryDescription, ...] = (
    ChamberBinaryDescription(
        key="running",
        translation_key="running",
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=lambda c: c.status in ("cooking", "heating"),
    ),
    ChamberBinaryDescription(
        key="paused",
        translation_key="paused",
        is_on_fn=lambda c: c.status == "paused",
    ),
    ChamberBinaryDescription(
        key="basket_out",
        translation_key="basket_out",
        device_class=BinarySensorDeviceClass.OPENING,
        is_on_fn=lambda c: c.status == "basket_out",
    ),
    ChamberBinaryDescription(
        key="finished",
        translation_key="finished",
        is_on_fn=lambda c: c.status == "finished",
    ),
    ChamberBinaryDescription(
        key="waiting",
        translation_key="waiting",
        is_on_fn=lambda c: c.status == "hold",
    ),
)

DEVICE_BINARY: tuple[DeviceBinaryDescription, ...] = (
    DeviceBinaryDescription(
        key="online",
        translation_key="online",
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        is_on_fn=lambda d: d.online,
        always_available=True,
    ),
    DeviceBinaryDescription(
        key="any_running",
        translation_key="any_running",
        device_class=BinarySensorDeviceClass.RUNNING,
        is_on_fn=lambda d: any(c.status in COUNTING_STATUSES for c in d.chambers.values()),
    ),
    DeviceBinaryDescription(
        key="sync_active",
        translation_key="sync_active",
        is_on_fn=lambda d: d.sync_type == 2,
    ),
    DeviceBinaryDescription(
        key="both_active",
        translation_key="both_active",
        is_on_fn=lambda d: d.work_chamber == CHAMBER_BOTH,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CosoriConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[BinarySensorEntity] = []
    for coordinator in entry.runtime_data.coordinators.values():
        entities += [
            CosoriChamberBinary(coordinator, desc, ch)
            for desc in CHAMBER_BINARY
            for ch in CHAMBERS
        ]
        entities += [CosoriDeviceBinary(coordinator, desc) for desc in DEVICE_BINARY]
    async_add_entities(entities)


class CosoriChamberBinary(CosoriEntity, BinarySensorEntity):
    entity_description: ChamberBinaryDescription

    def __init__(
        self,
        coordinator: CosoriCoordinator,
        description: ChamberBinaryDescription,
        chamber: int,
    ) -> None:
        super().__init__(coordinator, description.key, chamber)
        self.entity_description = description

    @property
    def is_on(self) -> bool:
        return self.entity_description.is_on_fn(self.chamber_data)


class CosoriDeviceBinary(CosoriEntity, BinarySensorEntity):
    entity_description: DeviceBinaryDescription

    def __init__(
        self, coordinator: CosoriCoordinator, description: DeviceBinaryDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def available(self) -> bool:
        if self.entity_description.always_available:
            return self.coordinator.last_update_success
        return super().available

    @property
    def is_on(self) -> bool:
        return self.entity_description.is_on_fn(self.device_data)
