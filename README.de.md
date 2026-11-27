# COSORI Air Fryer (VeSync) für Home Assistant

Deutsch | [English](README.md)

Custom Integration für COSORI-Doppelkorb-Heißluftfritteusen: **Lesen und Steuern**, mit getrennten Entitäten für jeden Korb. Sie nutzt die VeSync-Cloud über die Bibliothek [`pyvesync`](https://github.com/webdjoe/pyvesync) (kein lokales API).

> **Inoffiziell.** Dieses Projekt steht in keiner Verbindung zu COSORI, Levoit oder VeSync und wird von ihnen weder unterstützt noch empfohlen. Alle Marken gehören ihren Inhabern.

## Getestete Hardware

| Modell | Stand |
|---|---|
| COSORI Turbo Tower Pro Smart, **CAF-DC111S-AEU** (EU, 2 Körbe) | Lesen und Steuern am echten Gerät getestet |
| Andere VeSync-Fritteusen, die `pyvesync` 3.5.1 kennt | **Ungetestet**, kann funktionieren |

Du hast ein anderes Modell? Bitte eine [Modellmeldung](../../issues/new?template=new_model.yml) eröffnen, das hilft sehr.

## Funktionen

- Domain `cosori_airfryer`, getrennt von der eingebauten VeSync-Integration. Sie ersetzt oder überschreibt diese **nicht** und kann parallel laufen.
- Rund 68 Entitäten je Gerät, 5 Dienste, Config-Flow mit Neu-Anmeldung, Optionen, Übersetzungen (Deutsch, Englisch), Diagnose.
- Pro Korb (Korb 1 = oben, Korb 2 = unten): Status, Restzeit, Gesamt-Restzeit, Garzeit, Solltemperatur, Programm, Fortschritt, Fertig um, am Gerät eingestellte Vorwahl, Binärsensoren (läuft, pausiert, gezogen, fertig, wartet), Buttons starten, pausieren, fortsetzen, beenden, Pause-Schalter, Eingaben für Start-Programm, -Zeit und -Temperatur sowie eine Event-Entität (`started`, `paused`, `resumed`, `basket_out`, `basket_in`, `finished`, `stopped`).
- Pro Gerät: aktiver Korb, Sync-Art, "Alles fertig", Verbindung, Buttons für beide Körbe, Startart (Unabhängig / Match / Sync).

Alle Entitäten mit ihrer Bedeutung stehen in **[docs/entities.de.md](docs/entities.de.md)**.

## Sicherheit: Fernstart ist standardmäßig gesperrt

Starten aus Home Assistant schaltet ein Heizgerät ein. Alle Start-Funktionen (Buttons und Dienste) sind gesperrt, solange der Schalter **Fernstart erlaubt** aus ist. Nach der Installation ist er aus, der Zustand bleibt über Neustarts erhalten. Pause, Fortsetzen und Beenden gehen immer. Nur starten, wenn die Fritteuse beaufsichtigt und korrekt befüllt ist. Die Nutzung erfolgt auf eigene Gefahr, siehe [Lizenz](LICENSE).

## Installation

### HACS (empfohlen)

1. HACS → Integrationen → nach **COSORI Air Fryer (VeSync)** suchen und herunterladen. (Solange das Repository nicht in der HACS-Standardliste ist: HACS → ⋮ → *Benutzerdefinierte Repositories* → `https://github.com/Reluca/ha-cosori-airfryer` als Typ *Integration* hinzufügen.)
2. Home Assistant neu starten.
3. *Einstellungen → Geräte & Dienste → Integration hinzufügen → COSORI Air Fryer (VeSync)*. VeSync-E-Mail, Passwort und Ländercode (z. B. `DE`) eingeben.

### Manuell

Ordner `custom_components/cosori_airfryer` nach `/config/custom_components/` kopieren und neu starten.

## Wichtig: pyvesync-Version

Die Integration braucht `pyvesync>=3.5.1`, ältere Versionen kennen den CAF-DC111S-AEU nicht. `pyvesync` 3.5.1 verlangt `aiohttp>=3.14.4`.

Die eingebaute VeSync-Integration pinnt ihre eigene `pyvesync`-Version. Pinnt deine Home-Assistant-Version eine ältere, lassen sich beide nicht nebeneinander installieren, Abhilfe schafft ein HA-Update. Prüfen: Zeile `requirements` in `homeassistant/components/vesync/manifest.json` deiner HA-Version, oder im HA-Container `pip show pyvesync aiohttp`.

## VeSync-Konto und Sitzungen

VeSync erlaubt normalerweise nur eine aktive Sitzung pro Konto. Eine andere App oder Integration mit demselben Login kann diese Integration abmelden. In dem Fall ein zweites VeSync-Konto anlegen und die Fritteuse dafür freigeben.

## Dienste

`cosori_airfryer.start_cook`, `start_dual`, `pause`, `resume`, `end`. Fehlende Werte werden mit den Standardwerten des Programms ergänzt, Zeit und Temperatur auf das Raster des Programms gerundet.

```yaml
action: cosori_airfryer.start_dual
data:
  device_id: <Geräte-ID>
  sync: sync
  mode: airfry
  duration: 12
  temperature: 190
  mode_2: bake
  duration_2: 20
  temperature_2: 170
```

## Dashboard-Beispiel

![Beispiel-Dashboard](docs/images/dashboard.jpg)

Eine fertige Ansicht liegt in [`examples/airfryer_dashboard_de.yaml`](examples/airfryer_dashboard_de.yaml): Status, Restzeit mit Fortschrittsbalken, Fertig-Zeit, Programm und Temperatur je Korb, Steuerung mit Rückfrage, Start-Vorgaben, Fernstart-Schalter und Verlaufsdiagramm.

So verwendest du sie:

1. `button-card`, `mushroom` und `apexcharts-card` installieren (zum Beispiel über HACS). Die Ansicht nutzt sie.
2. Ein neues, leeres Dashboard anlegen, den Raw-Konfigurationseditor öffnen und die Datei einfügen.
3. Überall `DEVICE_PREFIX` durch das Entity-ID-Präfix deines Geräts ersetzen. Du findest es unter *Entwicklerwerkzeuge → Template* mit `{{ integration_entities('cosori_airfryer') | sort | join('\n') }}`. Es ist alles zwischen dem Domain-Teil und `_korb_1_status`, zum Beispiel `kuche_air_fryer`.
4. Optional: ein eigenes Bild der Fritteuse unter `/config/www/icons/cosori_turbo_tower.png` ablegen. Die Ansicht zeigt es mit einer Status-Plakette auf jedem Korb.

Hinweis: Die Entity-IDs im Beispiel nutzen die deutschen Namen (`..._korb_1_status`). HA bildet die IDs aus den Namen in der Sprache, die beim Anlegen der Entitäten aktiv war. Läuft deine HA auf Englisch, heißen sie `..._basket_1_status` und müssen angepasst werden. Alle Entitäten stehen in [docs/entities.de.md](docs/entities.de.md).

## Abfrageintervall

10 s beim Garen, 30 s im Ruhezustand, 60 s wenn die Cloud das Gerät als offline meldet. Einstellbar unter *Konfigurieren*.

## Bekannte Grenzen

- Nur Cloud: ohne Internet oder bei VeSync-Störung keine Daten. Die Cloud meldet die Fritteuse zeitweise als offline, solange sie inaktiv ist. Dann sind die Entitäten "nicht verfügbar" (Ausnahme: Sensor Verbindung).
- Nur die Solltemperatur ist verfügbar, keine Ist-Temperatur (liefert die Cloud nicht).
- Der Sync-Modus mit unterschiedlichen Zeiten (Status "Wartet") stammt aus der Bibliothek und wurde nie mit echten Daten aufgezeichnet.
- Nur an einem Modell getestet (siehe oben).

## Tests

Zwei Offline-Testskripte mit nachgebauter Cloud liegen in [`tests/`](tests/README.md) (Beschreibung auf Englisch). Sie brauchen eine Python-Umgebung mit Home Assistant und gehören nicht zum CI-Workflow.

## Mitmachen

Issues und Pull Requests sind willkommen. Vor dem Posten bitte E-Mail-Adressen, Konto- und Geräte-IDs aus Logs und Diagnosen entfernen.

## Lizenz

[MIT](LICENSE)
