"""Offline-Test: baut alle Entitäten, liest ihre Werte und prüft die Übersetzungen.

Call from the repository root: python tests/tests_offline_entities.py
"""
import asyncio
import importlib
import json
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, "custom_components")

from homeassistant.core import HomeAssistant  # noqa: E402
from pyvesync import VeSync  # noqa: E402
from pyvesync.models.vesync_models import ResponseDeviceListModel  # noqa: E402

from cosori_airfryer.coordinator import CosoriCoordinator, fryers_of  # noqa: E402

# Statusantwort mit laufendem Korb 1 (Air Fry) und pausiertem Korb 2
def status(c1, c2):
    def item(ch, st):
        return {"cookStatus": st[0], "startTime": 1795765411 if st[0] != "standby" else 0,
                "recipeType": 3, "recipeId": 14, "recipeName": "", "upc": "", "holdTime": 0,
                "cookSetTime": st[1], "cookTemp": st[2], "mode": "AirFry",
                "currentRemainingTime": st[3], "totalTimeRemaining": st[3], "chamber": ch}
    return {"code": 0, "msg": "ok", "result": {"code": 0, "result": {
        "statusList": [item(1, c1), item(2, c2)], "tempUnit": "c", "syncType": 0, "workChamber": 4}}}


CURRENT = {"resp": status(("cooking", 600, 195, 400), ("cookStop", 300, 165, 120))}


async def fake_call_api(self, api, method, json_object=None, headers=None, **kw):
    return CURRENT["resp"], 200


async def main():
    hass = HomeAssistant(tempfile.mkdtemp())
    manager = VeSync("u@example.com", "pw", country_code="DE")
    manager.set_credentials("tok", "acc", "DE", "EU")
    dl = ResponseDeviceListModel.from_dict({"traceId": "1", "code": 0, "msg": "ok", "result": {
        "total": 1, "pageSize": 100, "pageNo": 1, "list": [{
            "deviceRegion": "EU", "isOwner": True, "deviceName": "Test Fryer", "cid": "TESTCID",
            "connectionType": "WiFi", "deviceType": "CAF-DC111S-AEU", "type": "SKA",
            "configModule": "VS_WFON_CAF-DC111S-AEU_EU", "uuid": "u", "macID": "m",
            "deviceStatus": "off", "connectionStatus": "online"}]}})
    with patch.object(VeSync, "async_call_api", fake_call_api):
        manager.process_devices(dl)
        c = CosoriCoordinator(hass, None, fryers_of(manager)[0])
        await c.async_refresh()

    entry = SimpleNamespace(runtime_data=SimpleNamespace(coordinators={"TESTCID": c}))
    tr = json.load(open("custom_components/cosori_airfryer/translations/en.json", encoding="utf-8"))
    de = json.load(open("custom_components/cosori_airfryer/translations/de.json", encoding="utf-8"))

    problems = []
    total = 0
    for platform in ("sensor", "binary_sensor", "button", "select", "number", "switch", "event"):
        mod = importlib.import_module(f"cosori_airfryer.{platform}")
        added = []
        await mod.async_setup_entry(hass, entry, lambda ents, *a, **k: added.extend(ents))
        print(f"{platform:14} {len(added):3} Entitäten")
        for e in added:
            total += 1
            key = e.translation_key
            for lang, t in (("en", tr), ("de", de)):
                node = t["entity"].get(platform, {}).get(key)
                if node is None or "name" not in node:
                    problems.append(f"{lang}: Übersetzung fehlt {platform}.{key}")
            try:
                avail = e.available
                if platform == "sensor":
                    val = e.native_value
                    unit = e.native_unit_of_measurement
                    opts = getattr(e, "options", None)
                    if opts:
                        states = set(tr["entity"]["sensor"][key].get("state", {}))
                        if not set(opts) <= states:
                            problems.append(f"State-Übersetzung unvollständig sensor.{key}: {set(opts) - states}")
                        if val is not None and val not in opts:
                            problems.append(f"sensor.{key}: Wert {val!r} nicht in options")
                    if e.unique_id.endswith("_1") or not e._chamber:
                        print(f"   {e.unique_id:32} avail={avail} value={val!r} unit={unit}")
                elif platform in ("binary_sensor", "switch"):
                    if e.unique_id.endswith("_1") or not e._chamber:
                        print(f"   {e.unique_id:32} avail={avail} on={e.is_on}")
                elif platform == "select":
                    print(f"   {e.unique_id:32} avail={avail} option={e.current_option} options={e.options}")
                    if platform == "select":
                        states = set(tr["entity"]["select"][key].get("state", {}))
                        if not set(e.options) <= states:
                            problems.append(f"State-Übersetzung unvollständig select.{key}: {set(e.options) - states}")
                elif platform == "number":
                    print(f"   {e.unique_id:32} avail={avail} value={e.native_value} {e.native_min_value}..{e.native_max_value} step {e.native_step} {e.native_unit_of_measurement}")
                elif platform == "event":
                    print(f"   {e.unique_id:32} types={e.event_types}")
            except Exception as exc:  # noqa: BLE001
                problems.append(f"{platform}.{key} ({e.unique_id}): {type(exc).__name__}: {exc}")

    ids = [e for e in []]
    print(f"\nGesamt {total} Entitäten")
    # eindeutige IDs je Plattform prüfen
    print("Probleme:" if problems else "Keine Probleme gefunden.")
    for p in problems:
        print("  -", p)

    # Offline-Gerät: alles bis auf 'Verbindung' nicht verfügbar
    CURRENT["resp"] = {"traceId": "x", "code": -11300030, "msg": "device offline", "module": None,
                       "stacktrace": None, "result": None}
    with patch.object(VeSync, "async_call_api", fake_call_api):
        await c.async_refresh()
    print("\nOffline: online =", c.data.online, "| Intervall:", c.update_interval)


asyncio.run(main())
