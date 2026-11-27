"""Sensoren: Zustand, Zeiten, Temperaturen und Gerätestatus."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import StateType

from .const import (
    CHAMBERS,
    STATUS_OPTIONS,
    SYNC_MAP,
    SYNC_OPTIONS,
    WORK_CHAMBER_MAP,
    WORK_CHAMBER_OPTIONS,
)
from .coordinator import ChamberData, CosoriConfigEntry, CosoriCoordinator, DeviceData
from .entity import CosoriEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class ChamberSensorDescription(SensorEntityDescription):
    """Sensor pro Korb."""

    value_fn: Callable[[ChamberData], StateType | datetime]
    temperature: bool = False


@dataclass(frozen=True, kw_only=True)
class DeviceSensorDescription(SensorEntityDescription):
    """Sensor pro Gerät."""

    value_fn: Callable[[DeviceData], StateType | datetime]


def _seconds(key: str, fn: Callable[[ChamberData], int | None], **kw) -> ChamberSensorDescription:
    return ChamberSensorDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        suggested_display_precision=0,
        value_fn=fn,
        **kw,
    )


CHAMBER_SENSORS: tuple[ChamberSensorDescription, ...] = (
    ChamberSensorDescription(
        key="status",
        translation_key="status",
        device_class=SensorDeviceClass.ENUM,
        options=STATUS_OPTIONS,
        value_fn=lambda c: c.status,
    ),
    _seconds("remaining", lambda c: c.remaining),
    _seconds("total_remaining", lambda c: c.total_remaining),
    _seconds("set_time", lambda c: c.set_time or None),
    _seconds("hold_time", lambda c: c.hold_time or None, entity_registry_enabled_default=False),
    ChamberSensorDescription(
        key="set_temp",
        translation_key="set_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        temperature=True,
        value_fn=lambda c: c.set_temp or None,
    ),
    ChamberSensorDescription(
        key="mode",
        translation_key="mode",
        value_fn=lambda c: c.mode,
    ),
    ChamberSensorDescription(
        key="progress",
        translation_key="progress",
        native_unit_of_measurement=PERCENTAGE,
        value_fn=lambda c: c.progress,
    ),
    ChamberSensorDescription(
        key="end_time",
        translation_key="end_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda c: c.end_time,
    ),
    ChamberSensorDescription(
        key="start_time",
        translation_key="start_time",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_registry_enabled_default=False,
        value_fn=lambda c: c.start_time,
    ),
    _seconds("preselect_time", lambda c: c.preselect_time),
    ChamberSensorDescription(
        key="preselect_temp",
        translation_key="preselect_temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        temperature=True,
        value_fn=lambda c: c.preselect_temp,
    ),
)


def _end_times(d: DeviceData) -> list[datetime]:
    return [c.end_time for c in d.chambers.values() if c.end_time is not None]


DEVICE_SENSORS: tuple[DeviceSensorDescription, ...] = (
    DeviceSensorDescription(
        key="work_chamber",
        translation_key="work_chamber",
        device_class=SensorDeviceClass.ENUM,
        options=WORK_CHAMBER_OPTIONS,
        value_fn=lambda d: WORK_CHAMBER_MAP.get(d.work_chamber, "idle"),
    ),
    DeviceSensorDescription(
        key="sync_type",
        translation_key="sync_type",
        device_class=SensorDeviceClass.ENUM,
        options=SYNC_OPTIONS,
        value_fn=lambda d: SYNC_MAP.get(d.sync_type, "off"),
    ),
    DeviceSensorDescription(
        key="active_count",
        translation_key="active_count",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: sum(
            1 for c in d.chambers.values() if c.status in ("cooking", "heating", "hold")
        ),
    ),
    DeviceSensorDescription(
        key="next_done",
        translation_key="next_done",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: min(_end_times(d), default=None),
    ),
    DeviceSensorDescription(
        key="all_done",
        translation_key="all_done",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda d: max(_end_times(d), default=None),
    ),
    DeviceSensorDescription(
        key="last_update",
        translation_key="last_update",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.updated,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CosoriConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[SensorEntity] = []
    for coordinator in entry.runtime_data.coordinators.values():
        entities += [
            CosoriChamberSensor(coordinator, desc, ch)
            for desc in CHAMBER_SENSORS
            for ch in CHAMBERS
        ]
        entities += [CosoriDeviceSensor(coordinator, desc) for desc in DEVICE_SENSORS]
    async_add_entities(entities)


class CosoriChamberSensor(CosoriEntity, SensorEntity):
    entity_description: ChamberSensorDescription

    def __init__(
        self,
        coordinator: CosoriCoordinator,
        description: ChamberSensorDescription,
        chamber: int,
    ) -> None:
        super().__init__(coordinator, description.key, chamber)
        self.entity_description = description

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.temperature:
            if self.coordinator.temp_unit == "f":
                return UnitOfTemperature.FAHRENHEIT
            return UnitOfTemperature.CELSIUS
        return self.entity_description.native_unit_of_measurement

    @property
    def native_value(self) -> StateType | datetime:
        return self.entity_description.value_fn(self.chamber_data)


class CosoriDeviceSensor(CosoriEntity, SensorEntity):
    entity_description: DeviceSensorDescription

    def __init__(
        self, coordinator: CosoriCoordinator, description: DeviceSensorDescription
    ) -> None:
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> StateType | datetime:
        return self.entity_description.value_fn(self.device_data)
