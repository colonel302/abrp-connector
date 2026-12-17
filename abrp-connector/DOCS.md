# ABRP Connector

Sendet stündliche Telemetrie (SOC, Ladezustand, Ladeleistung, optional
Reichweite und km-Stand) an ABRP (Iternio Telemetry API v2).

## Token

1. API-Key (kostenlos, `post_data`): <https://abetterrouteplanner.com/home/app/api-keys/telemetry>
2. User-Token per OAuth2 oder manueller Token-Abruf (siehe
   <https://abetterrouteplanner.com/resources/api>)
3. Eintragen als `abrp_api_key` / `abrp_tlm_token`.

## Historische Telemetrie

`history_start` / `history_end` (Format `JJJJ-MM-TT HH:MM`) setzen, optional
`history_interval` (Schrittweite in Sekunden) und `history_only: true`.
Der Backfill sendet die Punkte mit ihrem originalen Zeitstempel.

Details: siehe README im Repository-Root.