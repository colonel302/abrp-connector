# ABRP Connector (Home Assistant Add-on)

Sendet Telemetrie des Mercedes (SOC, Ladezustand, Ladeleistung, optional
Reichweite und km-Stand) an [ABRP](https://abetterrouteplanner.com) —
Iternio Telemetry API v2 (`POST https://api.iternio.com/2/app/tlm`).

**Rhythmus:** stündlich (konfigurierbar 5 min – 24 h).

## Voraussetzungen

- Home Assistant mit Supervisor
- mbapi2020-Integration („MercedesME 2020") mit Ladesensoren
  (Standard-Entitäten: `sensor.en_bw_33_e_*`)
- Für historischen Abgleich: Recorder-History muss den Zeitraum umfassen

## Token besorgen

1. **API-Key** (kostenlos, Recht `post_data`):
   <https://abetterrouteplanner.com/home/app/api-keys/telemetry>
2. **User-Token** per OAuth2-Flow oder manueller Token-Abruf:
   <https://abetterrouteplanner.com/resources/api>
3. **Lokale secrets-Datei anlegen** (nie ins Git-Repo!):
   ```bash
   mkdir -p /config/.config
   cp .config/secrets.example.json /config/.config/secrets.json
   # dann echte Token eintragen
   ```
   Standard-Pfad: `/data/.config/secrets.json` (im Container). Alternativ kann der Pfad
   per `secrets_file`-Option geändert werden.

   **Wichtig:** Die Datei `.gitignore` stellt sicher, dass `secrets.json` nie
   versehentlich committet wird.

## Installation

**Local Add-on:** Ordner `abrp-connector/` nach `/config/addons/` kopieren →
Add-on Store → Drei-Punkte-Menü → „Check for updates" → Abschnitt „Local add-ons".

**Repo:** Dieses Repository als Add-on-Repository einbinden
(Add-on Store → Repositories → URL).

## Konfiguration

- `soc_entity`, `charging_power_entity`, optional `odometer_entity`, `range_entity`
- `telemetry_interval: 3600` (Sekunden)
- `start_power_kw: 1.0` — Schwelle für „lädt" (`CHARGING_AC`)

## Historische Telemetrie nachsenden

1. `history_start` / `history_end` setzen (Format `JJJJ-MM-TT HH:MM`)
2. Optional `history_interval` (Schrittweite, Default 3600 s) und
   `history_only: true`
3. Der Backfill sendet die Punkte mit ihren **originalen Zeitstempeln**,
   mit Rate-Limit-Handling (429 + Retry-After, max. 3 Versuche).
   Sehr alte Punkte kann ABRP ablehnen — dann bricht der Backfill mit
   Log-Meldung ab (best effort).

## Quellen

- <https://abetterrouteplanner.com/resources/api>
- <https://documenter.getpostman.com/view/7396339/SWTK5a8w> (Iternio Telemetry API)
- <https://github.com/jirimissbach/ha-abrp-telemetry> (verifizierte v2-Endpoint-/Schema-Details)

## Versionierung

`x.y.z` in `config.yaml`. Releases starting at `0.1.0`, jede Änderung erhöht die
letzte Ziffer und wird als **Pre-Release** auf GitHub veröffentlicht.