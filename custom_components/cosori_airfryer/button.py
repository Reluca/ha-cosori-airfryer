"""Buttons: Start, Pause, Fortsetzen, Beenden."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CHAMBER_BOTH, CHAMBERS
from .coordinator import CosoriConfigEntry, CosoriCoordinator
from .entity import CosoriEntity

PARALLEL_UPDATES = 1


@dataclass(frozen=True, kw_only=True)
class CosoriButtonDescription(ButtonEntityDescription):
    press_fn: Callable[[CosoriCoordinator, int], Awaitable[None]]


async def _start(coordinator: CosoriCoordinator, chamber: int) -> None:
    await coordinator.async_start_chamber(chamber)


async def _start_both(coordinator: CosoriCoordinator, _chamber: int) -> None:
    await coordinator.async_start_from_plan()


async def _pause(coordinator: CosoriCoordinator, chamber: int) -> None:
    await coordinator.async_pause(chamber)


async def _resume(coordinator: CosoriCoordinator, chamber: int) -> None:
    await coordinator.async_resume(chamber)


async def _end(coordinator: CosoriCoordinator, chamber: int) -> None:
    await coordinator.async_end(chamber)


CHAMBER_BUTTONS: tuple[CosoriButtonDescription, ...] = (
    CosoriButtonDescription(key="start", translation_key="start", press_fn=_start),
    CosoriButtonDescription(key="pause", translation_key="pause", press_fn=_pause),
    CosoriButtonDescription(key="resume", translation_key="resume", press_fn=_resume),
    CosoriButtonDescription(key="end", translation_key="end", press_fn=_end),
)

DEVICE_BUTTONS: tuple[CosoriButtonDescription, ...] = (
    CosoriButtonDescription(key="start_both", translation_key="start_both", press_fn=_start_both),
    CosoriButtonDescription(key="pause_all", translation_key="pause_all", press_fn=_pause),
    CosoriButtonDescription(key="resume_all", translation_key="resume_all", press_fn=_resume),
    CosoriButtonDescription(key="end_all", translation_key="end_all", press_fn=_end),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: CosoriConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[ButtonEntity] = []
    for coordinator in entry.runtime_data.coordinators.values():
        entities += [
            CosoriButton(coordinator, desc, ch)
            for desc in CHAMBER_BUTTONS
            for ch in CHAMBERS
        ]
        entities += [CosoriButton(coordinator, desc, None) for desc in DEVICE_BUTTONS]
    async_add_entities(entities)


class CosoriButton(CosoriEntity, ButtonEntity):
    entity_description: CosoriButtonDescription

    def __init__(
        self,
        coordinator: CosoriCoordinator,
        description: CosoriButtonDescription,
        chamber: int | None,
    ) -> None:
        super().__init__(coordinator, description.key, chamber)
        self.entity_description = description

    async def async_press(self) -> None:
        # Geräte-Buttons wirken auf beide Körbe (workChamber 4)
        chamber = self._chamber if self._chamber is not None else CHAMBER_BOTH
        await self.entity_description.press_fn(self.coordinator, chamber)
