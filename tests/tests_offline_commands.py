"""Offline-Test der Befehle: Cloud-Aufrufe werden abgefangen und ausgegeben.

Call from the repository root: python tests/tests_offline_commands.py
Es wird NICHTS an die echte VeSync-Cloud gesendet.
"""
import asyncio
import json
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, "custom_components")

from homeassistant.core import HomeAssistant  # noqa: E402
from homeassistant.exceptions import HomeAssistantError  # noqa: E402
from pyvesync import VeSync  # noqa: E402
from pyvesync.models.vesync_models import ResponseDeviceListModel  # noqa: E402

from cosori_airfryer import coordinator as coord_mod  # noqa: E402
from cosori_airfryer.coordinator import CosoriCoordinator, fryers_of  # noqa: E402

coord_mod.SETTLE_SECONDS = 0

STATUS = {
    "code": 0,
    "msg": "request success",
    "result": {
        "code": 0,
        "result": {
            "statusList": [
                {"cookStatus": "standby", "startTime": 0, "recipeType": 3, "recipeId": 14,
                 "recipeName": "", "upc": "", "holdTime": 0, "cookSetTime": 0, "cookTemp": 0,
                 "mode": "AirFry", "currentRemainingTime": 0, "totalTimeRemaining": 0, "chamber": ch}
                for ch in (1, 2)
            ],
            "tempUnit": "c",
            "syncType": 0,
            "workChamber": 0,
        },
    },
}
OK = {"code": 0, "msg": "request success", "result": {"code": 0, "result": {}}}

sent: list[dict] = []


async def fake_call_api(self, api, method, json_object=None, headers=None, **kw):
    req = json_object.to_dict() if hasattr(json_object, "to_dict") else (json_object or {})
    payload = req.get("payload", {})
    name = payload.get("method")
    sent.append({"method": name, "data": payload.get("data")})
    return (STATUS if name == "getAirfryerMultiStatus" else OK), 200


def show(title):
    print(f"\n--- {title}")
    for s in sent:
        if s["method"] != "getAirfryerMultiStatus":
            print("  ", s["method"], json.dumps(s["data"], ensure_ascii=False))
    sent.clear()


async def main():
    hass = HomeAssistant(tempfile.mkdtemp())
    manager = VeSync("user@example.com", "pw", country_code="DE")
    manager.set_credentials("tok", "acc", "DE", "EU")
    device_list = ResponseDeviceListModel.from_dict(
        {
            "traceId": "1", "code": 0, "msg": "ok",
            "result": {"total": 1, "pageSize": 100, "pageNo": 1, "list": [{
                "deviceRegion": "EU", "isOwner": True, "deviceName": "Test Fryer",
                "cid": "TESTCID", "connectionType": "WiFi", "deviceType": "CAF-DC111S-AEU",
                "type": "SKA", "configModule": "VS_WFON_CAF-DC111S-AEU_EU", "uuid": "u",
                "macID": "m", "deviceStatus": "off", "connectionStatus": "online"}]},
        }
    )
    with patch.object(VeSync, "async_call_api", fake_call_api):
        manager.process_devices(device_list)
        fryers = fryers_of(manager)
        print("Fryers:", [f.device_type for f in fryers])
        c = CosoriCoordinator(hass, None, fryers[0])
        print("Plan vor Refresh (pyvesync-Standard °F):", {k: vars_(v) for k, v in c.plan.items()})
        await c.async_refresh()
        print("Refresh ok:", c.last_update_success, "online:", c.data.online, "unit:", c.temp_unit)
        print("Plan nach Refresh:", {k: vars_(v) for k, v in c.plan.items()})
        print("Modi:", c.mode_keys)
        print("Limits dry:", c.limits("dry"))
        print("Limits airfry:", c.limits("airfry"))
        sent.clear()

        # 1. Fernstart gesperrt
        try:
            await c.async_start_chamber(1)
            print("FEHLER: Start trotz Sperre")
        except HomeAssistantError as err:
            print("Sperre greift:", err.translation_key)

        c.remote_start_allowed = True
        await c.async_start_chamber(1)
        show("Start Korb 1 aus Vorgabe (Air Fry, 10 min, 195 C)")

        c.set_plan_mode(2, "bake")
        c.set_plan_time(2, 25 * 60)
        c.set_plan_temp(2, 172)  # soll auf 5er-Raster einrasten
        print("Plan Korb 2:", vars_(c.plan[2]))
        await c.async_start_chamber(2)
        show("Start Korb 2 (Bake, 25 min, 170 C)")

        await c.async_start_both_same("airfry", 600, 190)
        show("Beide identisch (Sync)")

        c.sync_choice = "sync"
        await c.async_start_from_plan()
        show("Beide aus Vorgabe, Startart sync")

        c.sync_choice = "off"
        await c.async_start_from_plan()
        show("Beide aus Vorgabe, Startart off")

        c.sync_choice = "match"
        await c.async_start_from_plan()
        show("Beide aus Vorgabe, Startart match")

        await c.async_pause(1)
        show("Pause Korb 1")
        await c.async_resume(4)
        show("Resume beide")
        await c.async_end(2)
        show("Ende Korb 2")
        await c.async_end(4)
        show("Ende beide")

        # Ungültige Werte
        try:
            await c.async_start_chamber(1, time_s=7 * 60 + 30)
            print("FEHLER: 7,5 min akzeptiert")
        except HomeAssistantError as err:
            print("Ungültige Zeit abgelehnt:", err.translation_key)
        try:
            await c.async_start_chamber(1, mode="gibtsnicht")
        except HomeAssistantError as err:
            print("Unbekanntes Programm abgelehnt:", err.translation_key)


def vars_(plan):
    return {"mode": plan.mode, "time_s": plan.time_s, "temp": plan.temp}


asyncio.run(main())
