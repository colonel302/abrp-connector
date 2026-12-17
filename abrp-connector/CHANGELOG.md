# Changelog

## v0.1.6

- Token koennen jetzt direkt in den App-Optionen eingetragen werden
  (`abrp_api_key` / `abrp_tlm_token`) — keine secrets-Datei noetig.
- Secrets-Datei hat weiterhin Vorrang, falls vorhanden.
- CHANGELOG.md ergaenzt (wird im Update-Dialog angezeigt).

## v0.1.5

- `load_secrets()` sucht jetzt auch `/data/secrets.json` als Fallback
  (Add-on-Ordner statt nur `.config/`).
- Changelog-Feld in `config.yaml` ergaenzt.

## v0.1.3

- Dockerfile legt `/data/.config/` + `secrets.example.json` beim
  Image-Build an.

## v0.1.2

- App als `experimental` markiert (`stage: experimental`) — zeigt das
  Badge im HA App Store.

## v0.1.1

- Schritt-fuer-Schritt-Anleitung (`ANLEITUNG.md`).

## v0.1.0

- Erstes Release: Telemetrie aus MB2020 -> ABRP (Iternio API v2),
  historischer Backfill, Secrets-/Config-Vorlagen.