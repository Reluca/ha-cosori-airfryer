# Entitäten

Deutsch | [English](entities.md)

Pro Fritteuse legt die Integration **68 Entitäten** an, davon 64 standardmäßig aktiv. Korb 1 ist der obere Korb, Korb 2 der untere (so definiert es `pyvesync`). Die Entity-IDs hängen von Gerätename und Bereich ab, zum Beispiel `sensor.<gerät>_korb_1_status`. Deine findest du unter *Einstellungen → Geräte & Dienste → COSORI Air Fryer → Gerät*.

Legende: **Standard** = standardmäßig aktiv. **Lokal** = reine Home-Assistant-Einstellung, die nie mit der Cloud spricht und auch bedienbar bleibt, wenn die Fritteuse als offline gemeldet wird.

## Pro Korb (×2, je 26)

### Sensoren (12)

| Name | Einheit / Typ | Standard | Bedeutung |
|---|---|---|---|
| Korb N Status | Enum | an | Aktueller Zustand, siehe [Statuswerte](#statuswerte). |
| Korb N Restzeit | Sekunden | an | Verbleibende Zeit dieses Korbs. Steht auch bei Pause oder gezogenem Korb. |
| Korb N Gesamt-Restzeit | Sekunden | an | Gesamt-Restzeit laut Cloud. Grundlage für "Fertig um". |
| Korb N Garzeit | Sekunden | an | Gesamt-Garzeit des laufenden Programms. |
| Korb N Wartezeit (Sync) | Sekunden | **aus** | Wartezeit, bevor dieser Korb im Sync-Modus startet (verschiedene Garzeiten, gemeinsam fertig). |
| Korb N Solltemperatur | °C / °F | an | Solltemperatur des laufenden Programms. Eine Ist-Temperatur liefert die Cloud nicht. |
| Korb N Programm | Text | an | Name des laufenden Programms (z. B. Air Fry, Bake). |
| Korb N Fortschritt | % | an | `(Garzeit − Restzeit) / Garzeit`, 100 wenn fertig, unbekannt im Ruhezustand. |
| Korb N Fertig um | Zeitstempel | an | Berechnete Endzeit (jetzt + Restzeit). Stabil gegen kleine Sprünge zwischen den Abfragen. |
| Korb N Gestartet um | Zeitstempel | **aus** | Startzeit laut Cloud. |
| Korb N Vorwahl Zeit | Sekunden | an | Am **Gerät** vorgewählte, noch nicht gestartete Zeit (aus den Rohdaten der Cloud). |
| Korb N Vorwahl Temperatur | °C / °F | an | Am **Gerät** vorgewählte, noch nicht gestartete Temperatur. |

### Binärsensoren (5)

| Name | Geräteklasse | An, wenn |
|---|---|---|
| Korb N läuft | running | Status Gart oder Heizt vor |
| Korb N pausiert | – | Status Pausiert |
| Korb N gezogen | opening | Korb wird während eines Programms herausgezogen |
| Korb N fertig | – | Programm beendet (bleibt an, bis alle Körbe fertig sind, dann geht das Gerät in Standby) |
| Korb N wartet (Sync) | – | Korb wartet im Sync-Modus auf seinen Start |

### Buttons (4)

| Name | Aktion | Hinweis |
|---|---|---|
| Korb N starten | Startet den Korb mit den Werten der Start-Eingaben unten | **Gesperrt, solange "Fernstart erlaubt" aus ist.** |
| Korb N pausieren | Pausiert den Korb | Immer erlaubt. |
| Korb N fortsetzen | Setzt einen pausierten Korb fort | Immer erlaubt. |
| Korb N beenden | Beendet den Garvorgang dieses Korbs | Immer erlaubt. |

### Start-Eingaben (3, alle *Lokal*)

Sie bereiten nur die Werte für den Start-Button vor und ändern kein laufendes Programm. Die Werte bleiben nach einem Neustart erhalten.

| Name | Typ | Bedeutung |
|---|---|---|
| Korb N Start-Programm | Select | Garprogramm für den Start-Button. Die Auswahl kommt vom Gerät (z. B. Air Fry, Bake, Roast, Grill, Reheat, Dry, Proof). |
| Korb N Start-Zeit | Zahl, Minuten | Garzeit. Minimum, Maximum und Schrittweite hängen vom gewählten Programm ab. |
| Korb N Start-Temperatur | Zahl | Temperatur in der Geräteeinheit. Grenzen je nach Programm. |

### Schalter (1)

| Name | Bedeutung |
|---|---|
| Korb N Pause | An = Korb pausiert. Einschalten pausiert, Ausschalten setzt fort. Praktisch als Umschalter im Dashboard. |

### Ereignis (1)

| Name | Ereignistypen |
|---|---|
| Korb N Ereignis | `started`, `paused`, `resumed`, `basket_out`, `basket_in`, `finished`, `stopped` |

Das Ereignis wird einmal je Statuswechsel ausgelöst. Nutzbar in Automationen, zum Beispiel "Korb fertig":

```yaml
triggers:
  - trigger: state
    entity_id: event.<gerät>_korb_1_ereignis
    attribute: event_type
    to: finished
```

## Pro Gerät (16)

### Sensoren (6)

| Name | Typ | Standard | Bedeutung |
|---|---|---|---|
| Aktiver Korb | Enum | an | Keiner, Korb 1, Korb 2, Ganzer Korb oder Beide, laut Cloud. |
| Sync-Art | Enum | an | Aus, Match oder Sync (Art des laufenden Programms). |
| Aktive Körbe | Zahl | an | Anzahl der Körbe, die garen, vorheizen oder warten. |
| Nächstes Ende um | Zeitstempel | an | Früheste Endzeit aller aktiven Körbe. |
| Alles fertig um | Zeitstempel | an | Späteste Endzeit aller aktiven Körbe. |
| Letzte Aktualisierung | Zeitstempel | an | Zeitpunkt der letzten erfolgreichen Cloud-Abfrage (Diagnose). |

### Binärsensoren (4)

| Name | Geräteklasse | An, wenn |
|---|---|---|
| Verbindung | connectivity | die letzte Cloud-Anfrage geklappt hat. Bleibt auch verfügbar, wenn die Fritteuse offline ist. |
| Läuft | running | irgendein Korb gart, vorheizt oder wartet |
| Sync aktiv | – | das laufende Programm den Sync-Modus nutzt |
| Beide Körbe aktiv | – | beide Körbe arbeiten |

### Buttons (4)

| Name | Aktion |
|---|---|
| Beide Körbe starten | Startet beide Körbe mit den Werten der Start-Eingaben und der **Startart beide Körbe**. **Gesperrt, solange "Fernstart erlaubt" aus ist.** |
| Alle pausieren / Alle fortsetzen / Alle beenden | Wirkt auf beide Körbe. Immer erlaubt. |

### Select (1, *Lokal*)

| Name | Optionen |
|---|---|
| Startart beide Körbe | Unabhängig (jeder Korb für sich), Match (gleiche Werte), Sync (gleichzeitig fertig). |

### Schalter (1, *Lokal*)

| Name | Bedeutung |
|---|---|
| **Fernstart erlaubt** | Sicherheitssperre, **standardmäßig aus**, der Zustand bleibt über Neustarts erhalten. Nur wenn er an ist, können Buttons und Dienste einen Garvorgang starten. Pause, Fortsetzen und Beenden gehen immer. |

## Statuswerte

| Zustand | Bedeutung |
|---|---|
| Bereit (intern `standby`) | Ruhezustand |
| Programmiert (intern `ready`) | von der Bibliothek definiert, am CAF-DC111S-AEU bisher nicht gesehen |
| Heizt vor (intern `heating`) | von der Bibliothek definiert, am CAF-DC111S-AEU bisher nicht gesehen |
| Gart | läuft |
| Pausiert | am Gerät oder aus Home Assistant pausiert, Restzeit bleibt erhalten |
| Korb gezogen | Korb während eines Programms herausgezogen, Restzeit bleibt erhalten |
| Wartet (Sync) | wartet im Sync-Modus auf den Start, bisher nicht mit echten Daten aufgezeichnet |
| Fertig | fertig, bleibt bis alle Körbe fertig sind |
| Unbekannt | Status nicht erkannt |

## Dienste

Es gibt fünf Dienste: `start_cook`, `start_dual`, `pause`, `resume`, `end`. Siehe [README](../README.de.md#dienste).

## Verfügbarkeit

Meldet die VeSync-Cloud die Fritteuse als offline, sind alle Entitäten außer **Verbindung** und den *Lokalen* Einstellungen nicht verfügbar.
