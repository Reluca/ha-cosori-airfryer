# COSORI Air Fryer (VeSync) for Home Assistant

[Deutsch](README.de.md) | English

Custom integration for COSORI dual-basket air fryers, **read and control**, with separate entities for each basket. It talks to the VeSync cloud through the [`pyvesync`](https://github.com/webdjoe/pyvesync) library (no local API).

> **Unofficial.** This project is not affiliated with, endorsed by or connected to COSORI, Levoit or VeSync. All trademarks belong to their owners.

## Tested hardware

| Model | Status |
|---|---|
| COSORI Turbo Tower Pro Smart, **CAF-DC111S-AEU** (EU, 2 baskets) | Reading and control tested on real hardware |
| Other VeSync air fryers supported by `pyvesync` 3.5.1 | **Untested**, may or may not work |

Own the device but not this model? Please open a [model report](../../issues/new?template=new_model.yml), it helps a lot.

## Features

- Domain `cosori_airfryer`, separate from the built-in VeSync integration. It does **not** replace or override it and can run alongside it.
- About 68 entities per device, 5 services, config flow with re-authentication, options flow, German and English translations, diagnostics.
- Per basket (basket 1 = top, basket 2 = bottom): status, remaining time, total remaining time, cook time, target temperature, program, progress, finish time, preset values set on the device, binary sensors (running, paused, basket pulled out, finished, waiting), start/pause/resume/end buttons, pause switch, start program/time/temperature inputs and an event entity (`started`, `paused`, `resumed`, `basket_out`, `basket_in`, `finished`, `stopped`).
- Per device: active basket, sync type, finish of everything, connection state, buttons for both baskets, start mode (independent / match / sync).

Every entity with its meaning is listed in **[docs/entities.md](docs/entities.md)**.

## Safety: remote start is locked by default

Starting from Home Assistant switches on a heating appliance. All start functions (buttons and services) are blocked while the switch **Remote start allowed** is off. It is off after installation and keeps its state across restarts. Pause, resume and end always work. Start only when the appliance is supervised and loaded correctly. You use this at your own risk, see the [license](LICENSE).

## Installation

### HACS (recommended)

1. HACS → Integrations → search for **COSORI Air Fryer (VeSync)** and download it. (Until the repository is part of the HACS default list: HACS → ⋮ → *Custom repositories* → add `https://github.com/Reluca/ha-cosori-airfryer` as type *Integration*.)
2. Restart Home Assistant.
3. *Settings → Devices & services → Add integration → COSORI Air Fryer (VeSync)*. Enter your VeSync e-mail, password and country code (for example `DE`).

### Manual

Copy `custom_components/cosori_airfryer` to `/config/custom_components/` and restart.

## Important: pyvesync version

The integration needs `pyvesync>=3.5.1`; older versions do not know the CAF-DC111S-AEU. `pyvesync` 3.5.1 requires `aiohttp>=3.14.4`.

The built-in VeSync integration pins its own `pyvesync` version. If your Home Assistant release pins an older one, both integrations cannot be installed side by side, and updating Home Assistant is the fix. Check the `requirements` line of `homeassistant/components/vesync/manifest.json` for your HA version, or run `pip show pyvesync aiohttp` inside the HA container.

## VeSync account and sessions

VeSync normally allows only one active session per account, so another app or integration using the same login may log this one out. If you see this, create a second VeSync account and share the fryer with it.

## Services

`cosori_airfryer.start_cook`, `start_dual`, `pause`, `resume`, `end`. Missing values are filled with the program defaults; time and temperature are rounded to the program's grid.

```yaml
action: cosori_airfryer.start_dual
data:
  device_id: <device id>
  sync: sync
  mode: airfry
  duration: 12
  temperature: 190
  mode_2: bake
  duration_2: 20
  temperature_2: 170
```

## Dashboard example

![Example dashboard](docs/images/dashboard.jpg)

A ready-made view is in [`examples/airfryer_dashboard_de.yaml`](examples/airfryer_dashboard_de.yaml): status, remaining time with progress bar, finish time, program and temperature per basket, controls with confirmation, start presets, the remote-start switch and a history chart. The screenshot shows the German interface.

How to use it:

1. Install `button-card`, `mushroom` and `apexcharts-card` (for example through HACS). The view uses them.
2. Create a new, empty dashboard, open it in the raw configuration editor and paste the file.
3. Replace `DEVICE_PREFIX` everywhere with your device's entity ID prefix. Find it under *Developer tools → Template* with `{{ integration_entities('cosori_airfryer') | sort | join('\n') }}`, it is everything between the domain and `_korb_1_status`, for example `kitchen_air_fryer`.
4. Optional: place your own picture of the fryer at `/config/www/icons/cosori_turbo_tower.png`. The view shows it with a status badge on each basket.

Limitations: texts in the example are German, and its entity IDs use the German names (`..._korb_1_status`). HA creates entity IDs from the names in the language that was active when the entities were created. If your HA runs in English, the IDs read `..._basket_1_status` and have to be adapted. The full entity list is in [docs/entities.md](docs/entities.md).

## Polling

10 s while cooking, 30 s when idle, 60 s when the cloud reports the device as offline. Adjustable under *Configure*.

## Known limitations

- Cloud only: no internet or VeSync outage means no data. The cloud sometimes reports the fryer as offline while it is inactive, then the entities are unavailable (except the connection sensor).
- Only the target temperature is available, no actual temperature (the cloud does not provide it).
- The sync mode with different times (status "waiting") is taken from the library but was never recorded with real data.
- Tested on one model only (see above).

## Tests

Two offline test scripts with a faked cloud are in [`tests/`](tests/README.md). They need a Home Assistant Python environment and are not part of the CI workflow.

## Contributing

Issues and pull requests are welcome. Please remove e-mail addresses, account IDs and device IDs from logs and diagnostics before posting.

## License

[MIT](LICENSE)
