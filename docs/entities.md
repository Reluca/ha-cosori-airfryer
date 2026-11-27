# Entities

[Deutsch](entities.de.md) | English

Per air fryer the integration creates **68 entities**, 64 of them enabled by default. Basket 1 is the top basket, basket 2 the bottom one (as defined by `pyvesync`). Entity IDs depend on your device name and area, for example `sensor.<device>_basket_1_status`. Look yours up under *Settings → Devices & services → COSORI Air Fryer → Device*.

Legend: **Default** = enabled by default. **Local** = a pure Home Assistant setting that never talks to the cloud and stays usable when the fryer is reported offline.

## Per basket (×2, 26 each)

### Sensors (12)

| Name | Unit / type | Default | Meaning |
|---|---|---|---|
| Basket N status | enum | on | Current state, see [status values](#status-values). |
| Basket N remaining time | seconds | on | Time left in this basket. Also shown while paused or with the basket pulled out. |
| Basket N total remaining time | seconds | on | Total remaining time as reported by the cloud. Used to calculate "done at". |
| Basket N cook time | seconds | on | Total cook time of the running program. |
| Basket N wait time (sync) | seconds | **off** | Wait time before this basket starts in sync mode (cooking different times to finish together). |
| Basket N target temperature | °C / °F | on | Target temperature of the running program. The cloud reports no actual temperature. |
| Basket N program | text | on | Name of the running program (for example Air Fry, Bake). |
| Basket N progress | % | on | `(cook time − remaining) / cook time`, 100 when finished, unknown while idle. |
| Basket N done at | timestamp | on | Calculated end time (now + remaining time). Stable against small jitter between polls. |
| Basket N started at | timestamp | **off** | Start time reported by the cloud. |
| Basket N preselected time | seconds | on | Time preselected **on the device** but not started yet (read from the raw cloud data). |
| Basket N preselected temperature | °C / °F | on | Temperature preselected **on the device** but not started yet. |

### Binary sensors (5)

| Name | Device class | On when |
|---|---|---|
| Basket N running | running | status is cooking or preheating |
| Basket N paused | – | status is paused |
| Basket N pulled out | opening | basket is pulled out while a program runs |
| Basket N finished | – | program is finished (stays on until all baskets are finished, then the device returns to standby) |
| Basket N waiting (sync) | – | basket is waiting for its start in sync mode |

### Buttons (4)

| Name | Action | Notes |
|---|---|---|
| Basket N start | Starts the basket with the values from the *start program / time / temperature* inputs below | **Blocked unless "Remote start allowed" is on.** |
| Basket N pause | Pauses the basket | Always allowed. |
| Basket N resume | Resumes a paused basket | Always allowed. |
| Basket N end | Ends cooking in this basket | Always allowed. |

### Start inputs (3, all *Local*)

These only prepare the values for the start button. They do not change a running program. Their values are restored after a restart.

| Name | Type | Meaning |
|---|---|---|
| Basket N start program | select | Cook mode for the start button. The options come from the device (for example Air Fry, Bake, Roast, Grill, Reheat, Dry, Proof). |
| Basket N start time | number, minutes | Cook time. Minimum, maximum and step depend on the selected program. |
| Basket N start temperature | number | Temperature in the device unit. Limits depend on the selected program. |

### Switch (1)

| Name | Meaning |
|---|---|
| Basket N pause | On = basket is paused. Turning it on pauses, turning it off resumes. Handy as a toggle on dashboards. |

### Event (1)

| Name | Event types |
|---|---|
| Basket N event | `started`, `paused`, `resumed`, `basket_out`, `basket_in`, `finished`, `stopped` |

The event entity fires once per status change. Use it in automations, for example "basket finished":

```yaml
triggers:
  - trigger: state
    entity_id: event.<device>_basket_1_event
    attribute: event_type
    to: finished
```

## Per device (16)

### Sensors (6)

| Name | Type | Default | Meaning |
|---|---|---|---|
| Active basket | enum | on | None, Basket 1, Basket 2, Whole basket or Both, as reported by the cloud. |
| Sync type | enum | on | Off, Match or Sync (type of the current program). |
| Active baskets | number | on | Number of baskets that are cooking, preheating or waiting. |
| Next done at | timestamp | on | The earliest end time of all active baskets. |
| All done at | timestamp | on | The latest end time of all active baskets. |
| Last update | timestamp | on | Time of the last successful cloud poll (diagnostic). |

### Binary sensors (4)

| Name | Device class | On when |
|---|---|---|
| Connection | connectivity | the last cloud request succeeded. This entity stays available even when the fryer is offline. |
| Running | running | any basket is cooking, preheating or waiting |
| Sync active | – | the current program uses sync mode |
| Both baskets active | – | both baskets are working |

### Buttons (4)

| Name | Action |
|---|---|
| Start both baskets | Starts both baskets with the values of the start inputs and the **start type for both baskets**. **Blocked unless "Remote start allowed" is on.** |
| Pause all / Resume all / End all | Applies to both baskets. Always allowed. |

### Select (1, *Local*)

| Name | Options |
|---|---|
| Start type for both baskets | Independent (each basket on its own), Match (same settings), Sync (finish together). |

### Switch (1, *Local*)

| Name | Meaning |
|---|---|
| **Remote start allowed** | Safety lock, **off by default**, state survives restarts. Only while it is on can buttons and services start a cooking program. Pause, resume and end always work. |

## Status values

| State | Meaning |
|---|---|
| Standby (German UI: "Bereit") | idle |
| Ready | defined by the library, not seen on the CAF-DC111S-AEU yet |
| Preheating | defined by the library, not seen on the CAF-DC111S-AEU yet |
| Cooking | running |
| Paused | paused on the device or from Home Assistant, remaining time is kept |
| Basket pulled out | basket pulled out during a program, remaining time is kept |
| Waiting (sync) | waiting for its start in sync mode, never recorded with real data yet |
| Finished | finished, stays until all baskets are done |
| Unknown | status not recognised |

## Services

Five services are available: `start_cook`, `start_dual`, `pause`, `resume`, `end`. See the [README](../README.md#services).

## Availability

While the VeSync cloud reports the fryer as offline, all entities except **Connection** and the *Local* settings are unavailable.
