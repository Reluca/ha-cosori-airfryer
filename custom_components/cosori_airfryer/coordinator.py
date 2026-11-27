"""Koordinator: fragt die VeSync-Cloud ab und führt Befehle aus."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta, timezone
import logging
from typing import Any

from aiohttp import ClientError
from pyvesync import VeSync
from pyvesync.const import AirFryerChamber, AirFryerSyncType
from pyvesync.devices.vesynckitchen import VeSyncDualAirFryer
from pyvesync.utils.errors import VeSyncError, VeSyncLoginError

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import (
    CHAMBER_BOTH,
    CHAMBERS,
    COUNTING_STATUSES,
    DEFAULT_SCAN_ACTIVE,
    DEFAULT_SCAN_IDLE,
    DOMAIN,
    END_TIME_JITTER_SECONDS,
    IDLE_STATUSES,
    OFFLINE_SCAN,
    STATUS_MAP,
)

_LOGGER = logging.getLogger(__name__)

SETTLE_SECONDS = 2  # Cloud braucht einen Moment, bis ein Befehl im Status sichtbar ist


@dataclass(frozen=True, slots=True)
class ChamberData:
    """Zustand eines Korbs (aus der Roh-statusList der Cloud)."""

    status: str = "standby"
    mode: str | None = None
    set_time: int = 0
    set_temp: int = 0
    remaining: int = 0
    total_remaining: int = 0
    hold_time: int = 0
    start_time: datetime | None = None
    end_time: datetime | None = None
    preselect_time: int | None = None
    preselect_temp: int | None = None

    @property
    def progress(self) -> int | None:
        """Fortschritt in Prozent oder None ohne laufendes Programm."""
        if self.status == "finished":
            return 100
        if self.set_time <= 0 or self.status in IDLE_STATUSES:
            return None
        done = max(0, self.set_time - self.remaining)
        return min(100, round(done * 100 / self.set_time))


@dataclass(frozen=True, slots=True)
class DeviceData:
    """Zustand des gesamten Geräts."""

    online: bool
    chambers: dict[int, ChamberData]
    work_chamber: int
    sync_type: int
    temp_unit: str
    updated: datetime

    @property
    def busy(self) -> bool:
        """True, wenn irgendein Korb nicht im Ruhezustand ist."""
        return any(c.status not in IDLE_STATUSES for c in self.chambers.values())


@dataclass(slots=True)
class ChamberPlan:
    """Vorgaben, die der Start-Button eines Korbs verwendet."""

    mode: str
    time_s: int
    temp: int


@dataclass(frozen=True, slots=True)
class ModeLimits:
    """Grenzen und Standardwerte eines Garprogramms."""

    time_min: int
    time_max: int
    time_step: int
    time_default: int
    temp_min: int
    temp_max: int
    temp_step: int
    temp_default: int


@dataclass(slots=True)
class CosoriRuntimeData:
    """Laufzeitdaten eines Config Entries."""

    manager: VeSync
    coordinators: dict[str, CosoriCoordinator] = field(default_factory=dict)


type CosoriConfigEntry = ConfigEntry[CosoriRuntimeData]


def _parse_chamber(
    raw: dict[str, Any], prev: ChamberData | None, now: datetime
) -> ChamberData:
    status = STATUS_MAP.get(str(raw.get("cookStatus", "")), "unknown")
    set_time = int(raw.get("cookSetTime") or 0)
    set_temp = int(raw.get("cookTemp") or 0)
    mode = raw.get("mode") or None

    if status == "standby":
        # Im Standby meldet das Gerät die am Display vorgewählten Werte.
        return ChamberData(
            status="standby",
            mode=mode,
            preselect_time=set_time or None,
            preselect_temp=set_temp or None,
        )

    remaining = int(raw.get("currentRemainingTime") or 0)
    total = int(raw.get("totalTimeRemaining") or 0)
    hold = int(raw.get("holdTime") or 0)
    start_ts = int(raw.get("startTime") or 0)
    start_time = (
        datetime.fromtimestamp(start_ts, tz=timezone.utc) if start_ts > 0 else None
    )

    end_time: datetime | None = None
    if status in COUNTING_STATUSES:
        left = total or remaining
        end_time = (now + timedelta(seconds=left)).replace(microsecond=0)
        if (
            prev is not None
            and prev.status == status
            and prev.end_time is not None
            and abs((end_time - prev.end_time).total_seconds())
            <= END_TIME_JITTER_SECONDS
        ):
            end_time = prev.end_time

    return ChamberData(
        status=status,
        mode=mode,
        set_time=set_time,
        set_temp=set_temp,
        remaining=remaining,
        total_remaining=total,
        hold_time=hold,
        start_time=start_time,
        end_time=end_time,
    )


def _extract_result(device: VeSyncDualAirFryer) -> dict[str, Any] | None:
    """Holt das Roh-Ergebnis des letzten getAirfryerMultiStatus-Aufrufs."""
    data = getattr(device.last_response, "response_data", None)
    if not isinstance(data, dict):
        return None
    outer = data.get("result")
    if not isinstance(outer, dict):
        return None
    result = outer.get("result")
    return result if isinstance(result, dict) else None


def parse_device(
    device: VeSyncDualAirFryer, prev: DeviceData | None, now: datetime
) -> DeviceData:
    """Wandelt die Cloud-Antwort in DeviceData um."""
    resp = device.last_response
    unit = device.temp_unit.code
    empty = {ch: ChamberData() for ch in CHAMBERS}

    if getattr(resp, "device_online", True) is False:
        return DeviceData(False, empty, 0, 0, unit, now)

    result = _extract_result(device)
    if result is None:
        message = getattr(resp, "message", "unbekannte Antwort")
        raise UpdateFailed(f"Keine auswertbare Antwort der Cloud: {message}")

    chambers = dict(empty)
    for item in result.get("statusList") or []:
        try:
            number = int(item.get("chamber"))
        except (TypeError, ValueError):
            continue
        if number in chambers:
            prev_chamber = prev.chambers.get(number) if prev else None
            chambers[number] = _parse_chamber(item, prev_chamber, now)

    return DeviceData(
        online=True,
        chambers=chambers,
        work_chamber=int(result.get("workChamber") or 0),
        sync_type=int(result.get("syncType") or 0),
        temp_unit=str(result.get("tempUnit") or unit),
        updated=now,
    )


def _detect_events(prev: DeviceData | None, new: DeviceData) -> dict[int, list[str]]:
    """Leitet aus Statuswechseln Ereignisse ab."""
    out: dict[int, list[str]] = {ch: [] for ch in CHAMBERS}
    if prev is None or not prev.online or not new.online:
        return out
    for ch in CHAMBERS:
        old, cur = prev.chambers[ch].status, new.chambers[ch].status
        if old == cur:
            continue
        event: str | None = None
        if cur == "cooking":
            event = {"paused": "resumed", "basket_out": "basket_in"}.get(old, "started")
        elif cur in ("paused", "basket_out", "finished"):
            event = cur
        elif cur == "hold":
            event = "started"
        elif cur == "standby" and old in (
            "cooking",
            "paused",
            "basket_out",
            "hold",
            "heating",
            "ready",
        ):
            event = "stopped"
        if event:
            out[ch].append(event)
    return out


class CosoriCoordinator(DataUpdateCoordinator[DeviceData]):
    """Koordinator für einen Air Fryer."""

    config_entry: CosoriConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: CosoriConfigEntry,
        device: VeSyncDualAirFryer,
        scan_active: int = DEFAULT_SCAN_ACTIVE,
        scan_idle: int = DEFAULT_SCAN_IDLE,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN}_{device.cid}",
            update_interval=timedelta(seconds=scan_idle),
        )
        self.device = device
        self.scan_active = scan_active
        self.scan_idle = scan_idle
        self.last_events: dict[int, list[str]] = {ch: [] for ch in CHAMBERS}
        self.event_seq = 0

        # Lokale Vorgaben für die Start-Buttons
        self.remote_start_allowed = False
        self.sync_choice = "off"
        mode = self.mode_keys[0] if self.mode_keys else "airfry"
        self.plan: dict[int, ChamberPlan] = {}
        for ch in CHAMBERS:
            limits = self.limits(mode)
            self.plan[ch] = ChamberPlan(mode, limits.time_default, limits.temp_default)
        # pyvesync kennt die echte Geräteeinheit erst nach der ersten Antwort
        # (vorher °F). Danach werden die Temperatur-Vorgaben neu gesetzt.
        self._plan_unit = self.temp_unit

    # ---------------------------------------------------------------- Info

    @property
    def cid(self) -> str:
        return self.device.cid

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self.device.cid)},
            name=self.device.device_name,
            manufacturer="COSORI",
            model=self.device.device_type,
        )

    @property
    def temp_unit(self) -> str:
        """Temperatureinheit des Geräts: 'c' oder 'f'."""
        return self.device.temp_unit.code

    # ------------------------------------------------------------- Abfrage

    async def _async_update_data(self) -> DeviceData:
        try:
            await self.device.update()
        except VeSyncLoginError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except (VeSyncError, ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Abfrage fehlgeschlagen: {err}") from err

        now = dt_util.utcnow()
        data = parse_device(self.device, self.data, now)

        if data.online and self._plan_unit != self.temp_unit:
            self._plan_unit = self.temp_unit
            for plan in self.plan.values():
                plan.temp = self.limits(plan.mode).temp_default

        self.last_events = _detect_events(self.data, data)
        self.event_seq += 1

        if not data.online:
            seconds = OFFLINE_SCAN
        elif data.busy:
            seconds = self.scan_active
        else:
            seconds = self.scan_idle
        self.update_interval = timedelta(seconds=seconds)
        return data

    # ----------------------------------------------------- Programmgrenzen

    @property
    def mode_keys(self) -> list[str]:
        """Schlüssel der vom Gerät unterstützten Garprogramme."""
        return [str(getattr(key, "value", key)) for key in self.device.cook_modes]

    def limits(self, mode: str) -> ModeLimits:
        """Zeit- und Temperaturgrenzen eines Programms in der Geräteeinheit."""
        config = self.device.cook_modes.get(mode)
        if config is None:
            return ModeLimits(60, 3600, 60, 600, 100, 230, 5, 180)
        celsius = self.temp_unit == "c"
        temp = config.temp_c if celsius else config.temp_f
        tl = config.time_limits
        return ModeLimits(
            time_min=tl.min_seconds if tl else 60,
            time_max=tl.max_seconds if tl else 3600,
            time_step=tl.step_seconds if tl else 60,
            time_default=config.cook_time,
            temp_min=temp.min_temp,
            temp_max=temp.max_temp,
            temp_step=temp.step,
            temp_default=config.default_temp_c if celsius else config.default_temp_f,
        )

    @staticmethod
    def snap(value: float, minimum: int, maximum: int, step: int) -> int:
        """Rastet einen Wert auf das Raster des Programms ein."""
        step = max(step, 1)
        snapped = minimum + round((value - minimum) / step) * step
        return int(min(max(snapped, minimum), maximum))

    # ------------------------------------------------------ lokale Vorgaben

    def set_plan_mode(self, chamber: int, mode: str) -> None:
        """Programm wählen und Zeit/Temperatur auf dessen Standard setzen."""
        limits = self.limits(mode)
        self.plan[chamber] = ChamberPlan(mode, limits.time_default, limits.temp_default)
        self.async_update_listeners()

    def set_plan_time(self, chamber: int, seconds: float) -> None:
        plan = self.plan[chamber]
        lim = self.limits(plan.mode)
        plan.time_s = self.snap(seconds, lim.time_min, lim.time_max, lim.time_step)
        self.async_update_listeners()

    def set_plan_temp(self, chamber: int, temp: float) -> None:
        plan = self.plan[chamber]
        lim = self.limits(plan.mode)
        plan.temp = self.snap(temp, lim.temp_min, lim.temp_max, lim.temp_step)
        self.async_update_listeners()

    # ------------------------------------------------------------- Befehle

    def _require_remote_start(self) -> None:
        if not self.remote_start_allowed:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="remote_start_disabled"
            )

    def build_recipe(self, mode: str, time_s: int, temp: int):
        """Baut ein Rezept aus Programm, Zeit und Temperatur (Geräteeinheit)."""
        base = self.device.get_mode_recipe(mode)
        if base is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="unknown_mode",
                translation_placeholders={"mode": mode},
            )
        return replace(
            base, cook_time=int(time_s), target_temp=int(temp), temp_unit=self.temp_unit
        )

    async def _command(self, action: str, awaitable) -> None:
        try:
            ok = await awaitable
        except (VeSyncError, ClientError, TimeoutError) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_failed",
                translation_placeholders={"action": action, "error": str(err)},
            ) from err
        if not ok:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="command_rejected",
                translation_placeholders={"action": action},
            )
        await asyncio.sleep(SETTLE_SECONDS)
        await self.async_request_refresh()

    async def async_start_chamber(
        self,
        chamber: int,
        mode: str | None = None,
        time_s: int | None = None,
        temp: int | None = None,
    ) -> None:
        """Startet einen Korb (ohne Angaben mit den lokalen Vorgaben)."""
        self._require_remote_start()
        plan = self.plan[chamber]
        recipe = self.build_recipe(
            mode or plan.mode,
            time_s if time_s is not None else plan.time_s,
            temp if temp is not None else plan.temp,
        )
        await self._command(
            "start",
            self.device.set_mode_from_recipe(recipe, chamber=AirFryerChamber(chamber)),
        )

    async def async_start_both_same(self, mode: str, time_s: int, temp: int) -> None:
        """Startet beide Körbe mit identischen Werten (Sync-Start)."""
        self._require_remote_start()
        recipe = self.build_recipe(mode, time_s, temp)
        await self._command(
            "start",
            self.device.set_mode_from_recipe(recipe, chamber=AirFryerChamber.BOTH),
        )

    async def async_start_dual(
        self,
        first: tuple[str, int, int],
        second: tuple[str, int, int],
        sync: str,
    ) -> None:
        """Startet beide Körbe getrennt; sync: off, match oder sync."""
        self._require_remote_start()
        sync_type = {
            "off": AirFryerSyncType.OFF,
            "match": AirFryerSyncType.MATCH,
            "sync": AirFryerSyncType.SYNC,
        }[sync]
        recipe_1 = self.build_recipe(*first)
        recipe_2 = None if sync == "match" else self.build_recipe(*second)
        await self._command(
            "start",
            self.device.set_chamber_modes(recipe_1, recipe_2, sync_type=sync_type),
        )

    async def async_start_from_plan(self) -> None:
        """Startet beide Körbe mit den lokalen Vorgaben und der Startart."""
        p1, p2 = self.plan[1], self.plan[2]
        await self.async_start_dual(
            (p1.mode, p1.time_s, p1.temp),
            (p2.mode, p2.time_s, p2.temp),
            self.sync_choice,
        )

    async def async_end(self, chamber: int) -> None:
        """Beendet einen Korb; CHAMBER_BOTH beendet beide."""
        await self._command("end", self.device.end(AirFryerChamber(chamber)))

    async def async_pause(self, chamber: int) -> None:
        await self._command("pause", self.device.stop(AirFryerChamber(chamber)))

    async def async_resume(self, chamber: int) -> None:
        await self._command("resume", self.device.resume(AirFryerChamber(chamber)))


def fryers_of(manager: VeSync) -> list[VeSyncDualAirFryer]:
    """Alle unterstützten Doppelkorb-Fritteusen des Kontos."""
    return [d for d in manager.devices if isinstance(d, VeSyncDualAirFryer)]


__all__ = [
    "CHAMBER_BOTH",
    "ChamberData",
    "CosoriConfigEntry",
    "CosoriCoordinator",
    "CosoriRuntimeData",
    "DeviceData",
    "fryers_of",
]
