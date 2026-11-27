"""Konstanten für die COSORI-Air-Fryer-Integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "cosori_airfryer"

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.EVENT,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]

CONF_COUNTRY = "country_code"
CONF_SCAN_ACTIVE = "scan_interval_active"
CONF_SCAN_IDLE = "scan_interval_idle"

DEFAULT_COUNTRY = "DE"
DEFAULT_SCAN_ACTIVE = 10  # Sekunden, solange ein Korb arbeitet
DEFAULT_SCAN_IDLE = 30  # Sekunden im Ruhezustand
OFFLINE_SCAN = 60  # Sekunden, wenn die Cloud das Gerät als offline meldet

CHAMBERS: tuple[int, int] = (1, 2)
CHAMBER_BOTH = 4  # Wert von pyvesync AirFryerChamber.BOTH / API workChamber

# cookStatus der Cloud -> interner, übersetzbarer Schlüssel
STATUS_MAP: dict[str, str] = {
    "standby": "standby",
    "ready": "ready",
    "heating": "heating",
    "cooking": "cooking",
    "cookStop": "paused",
    "pullOut": "basket_out",
    "hold": "hold",
    "cookEnd": "finished",
}
STATUS_OPTIONS: list[str] = [*dict.fromkeys(STATUS_MAP.values()), "unknown"]

# Status, in denen ein Korb aktiv Zeit herunterzählt
COUNTING_STATUSES = frozenset({"cooking", "heating", "hold"})
# Alles außer Ruhe zählt für die schnelle Abfrage als "beschäftigt"
IDLE_STATUSES = frozenset({"standby", "unknown"})

WORK_CHAMBER_MAP: dict[int, str] = {
    0: "idle",
    1: "chamber_1",
    2: "chamber_2",
    3: "whole",
    4: "both",
}
WORK_CHAMBER_OPTIONS: list[str] = list(WORK_CHAMBER_MAP.values())

SYNC_MAP: dict[int, str] = {0: "off", 1: "match", 2: "sync"}
SYNC_OPTIONS: list[str] = list(SYNC_MAP.values())

EVENT_TYPES: list[str] = [
    "started",
    "paused",
    "resumed",
    "basket_out",
    "basket_in",
    "finished",
    "stopped",
]

# Ende-Zeitstempel springt sonst bei jeder Abfrage um ein paar Sekunden
END_TIME_JITTER_SECONDS = 6
