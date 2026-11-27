"""Zahlenfelder: Zeit und Temperatur, die der Start-Button verwendet."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberMode,
    RestoreNumber,
)
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CHAMBERS
from .coordinator import CosoriConfigEntry, CosoriCoordinator
from .entity import CosoriEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CosoriConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[RestoreNumber] = []
    for coordinator in entry.runtime_data.coordinators.values():
        for ch in CHAMBERS:
            entities.append(PlanTimeNumber(coordinator, ch))
            entities.append(PlanTempNumber(coordinator, ch))
    async_add_entities(entities)


class PlanTimeNumber(CosoriEntity, RestoreNumber):
    """Garzeit in Minuten, abhängig vom gewählten Programm begrenzt."""

    _local_only = True
    _attr_device_class = NumberDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: CosoriCoordinator, chamber: int) -> None:
        super().__init__(coordinator, "plan_time", chamber)

    def _limits(self):
        return self.coordinator.limits(self.coordinator.plan[self._chamber].mode)

    @property
    def native_min_value(self) -> float:
        return self._limits().time_min / 60

    @property
    def native_max_value(self) -> float:
        return self._limits().time_max / 60

    @property
    def native_step(self) -> float:
        return self._limits().time_step / 60

    @property
    def native_value(self) -> float:
        return self.coordinator.plan[self._chamber].time_s / 60

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) and last.native_value:
            self.coordinator.plan[self._chamber].time_s = int(last.native_value * 60)

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.set_plan_time(self._chamber, value * 60)


class PlanTempNumber(CosoriEntity, RestoreNumber):
    """Temperatur in der Geräteeinheit, abhängig vom Programm begrenzt."""

    _local_only = True
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator: CosoriCoordinator, chamber: int) -> None:
        super().__init__(coordinator, "plan_temp", chamber)

    def _limits(self):
        return self.coordinator.limits(self.coordinator.plan[self._chamber].mode)

    @property
    def native_unit_of_measurement(self) -> str:
        if self.coordinator.temp_unit == "f":
            return UnitOfTemperature.FAHRENHEIT
        return UnitOfTemperature.CELSIUS

    @property
    def native_min_value(self) -> float:
        return self._limits().temp_min

    @property
    def native_max_value(self) -> float:
        return self._limits().temp_max

    @property
    def native_step(self) -> float:
        return self._limits().temp_step

    @property
    def native_value(self) -> float:
        return self.coordinator.plan[self._chamber].temp

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) and last.native_value:
            self.coordinator.plan[self._chamber].temp = int(last.native_value)

    async def async_set_native_value(self, value: float) -> None:
        self.coordinator.set_plan_temp(self._chamber, value)
