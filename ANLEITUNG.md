# Schritt-für-Schritt-Anleitung: ABRP Connector

## 1. Voraussetzungen

| Voraussetzung | Details |
|---|---|
| **Home Assistant** | Installation mit Supervisor (HAOS, nicht Container/Core) |
| **Mercedes-Konto** | Gültiges Fahrer-Assistance-Paket oder mbapi2020-Unterstützung |
| **ABRP-Konto** | Kostenloses Konto unter [abetterrouteplanner.com](https://abetterrouteplanner.com) |
| **Integration „MercedesME 2020"** | In HA installiert (mbapi2020), mit Fahrzeug verbunden |

## 2. Mercedes-Daten in Home Assistant prüfen

### 2.1 Integration einrichten (falls noch nicht vorhanden)

1. **HA → Einstellungen → Geräte & Dienste → Integration hinzufügen**
2. Nach „MercedesME 2020" suchen und installieren
3. Mercedes-Konto-Daten eingeben (Login, Passwort, Region)
4. Fahrzeug auswählen und SENSOREN aktivieren:
   - `Ladeleistung` (charging_power)
   - `State of Charge` (SOC, Batteriestand in %)
   - `Odometer` (km-Stand)
   - `Range Electric` (elektrische Reichweite)

### 2.2 Entity-IDs herausfinden

1. **HA → Einstellungen → Geräte & Dienste → Entitäten**
2. Nach „Mercedes" oder deinem Fahrzeugnamen suchen
3. Notiere dir die **Entity-IDs** der folgenden Sensoren:
   - `sensor.mein_auto_soc` (Batteriestand)
   - `sensor.mein_auto_ladeleistung` (Ladeleistung in kW)
   - `sensor.mein_auto_odometer` (km-Stand)
   - `sensor.mein_auto_reichweite` (elektrische Reichweite in km)

**Tipp:** Die Entity-IDs sehen oft so aus: `sensor.<fahrzeug_kennung>_<attribut>`  
Beispiel: `sensor.en_bw_33_e_state_of_charge` → Fahrzeug-Kennung = `en_bw_33_e`, Attribut = `state_of_charge`

## 3. ABRP-Token besorgen

### 3.1 API-Key erstellen (Telemetry)

1. Einloggen auf [abetterrouteplanner.com](https://abetterrouteplanner.com)
2. Gehe zu: **Konto → API-Schlüssel** oder direkt:  
   <https://abetterrouteplanner.com/home/app/api-keys/telemetry>
3. Neuen API-Key erstellen mit Recht **`post_data`** (Telemetry senden)
4. **API-Key** kopieren (sieht aus wie: `abc123def456...`)

### 3.2 User-Token (OAuth2 oder manuell)

**Variante A: OAuth2 (empfohlen für Apps)**

Der OAuth2-Flow wird typischerweise von der App selbst ausgelöst. Für den manuellen Bezug:

1. Gehe zu: <https://abetterrouteplanner.com/resources/api>
2. Folge den Anweisungen für „Telemetry API" → „User Token"
3. **User-Token** notieren (sieht aus wie: `eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...`)

**Variante B: Manuell über Browser-DevTools**

1. Auf abetterrouteplanner.com einloggen
2. F12 → Network-Tab → auf „Telemetry" klicken
3. In den Request-Headern nach `Authorization: Bearer ...` suchen
4. Token kopieren

**Wichtig:** Bewahre beide Token sicher auf — sie werden gleich in die secrets-Datei eingetragen.

## 4. Add-on installieren

### Variante A: Über GitHub (empfohlen)

1. **HA → Einstellungen → Add-ons → Add-on Store**
2. Oben rechts: **Repository hinzufügen**
3. URL eintragen: `https://github.com/colonel302/abrp-connector`
4. „ABRP Connector" installieren

### Variante B: Local Add-on

1. Repository klonen oder ZIP herunterladen
2. Ordner `abrp-connector/` nach `/config/addons/` kopieren
3. **HA → Add-ons → Add-on Store → ⋮ (Drei-Punkte) → „Check for updates"**
4. Unter „Local add-ons" erscheint „ABRP Connector" → installieren

## 5. Konfiguration: secrets-Datei anlegen

**Wichtig:** Die secrets-Datei wird **niemals** ins Git-Repo gepusht (steckt in `.gitignore`).

### 5.1 Via SSH/Filebrowser (HAOS)

1. **HA → Einstellungen → Add-ons → „Terminal & SSH" aktivieren** (falls nicht vorhanden)
2. Per SSH verbinden: `ssh root@<deine-ha-ip>`
3. Oder: **File editor** Add-on installieren und nutzen

### 5.2 secrets-Datei erstellen

```bash
# Pfad zum Add-on-Datenverzeichnis (im Container: /data, auf Host: /config/addons/<slug>/)
mkdir -p /config/addons/abrp-connector/.config
cd /config/addons/abrp-connector

# Vorlage kopieren
cp .config/secrets.example.json .config/secrets.json

# Datei bearbeiten (mit nano oder vim)
nano .config/secrets.json
```

Inhalt eintragen:
```json
{
  "abrp_api_key": "DEIN_API_KEY_VON_SCHRITT_3.1",
  "abrp_tlm_token": "DEIN_USER_TOKEN_VON_SCHRITT_3.2"
}
```

Speichern (`Ctrl+O`, `Enter`, `Ctrl+X` bei nano).

### 5.3 Alternative: config.json für individuelle Einstellungen

Falls du die Entity-IDs oder andere Parameter ändern möchtest:

```bash
cp .config/config.example.json .config/config.json
nano .config/config.json
```

Beispiel:
```json
{
  "soc_entity": "sensor.en_bw_33_e_state_of_charge",
  "charging_power_entity": "sensor.en_bw_33_e_charging_power",
  "odometer_entity": "sensor.en_bw_33_e_odometer",
  "range_entity": "sensor.en_bw_33_e_range_electric",
  "telemetry_interval": 3600,
  "timezone": "Europe/Berlin"
}
```

**Achtung:** Diese Datei überschreibt die Add-on-Optionen aus der UI.

## 6. Add-on starten und testen

1. **HA → Add-ons → ABRP Connector**
2. **Konfiguration prüfen:**
   - `secrets_file`: `/data/.config/secrets.json` (Standard, muss existieren)
   - Entity-IDs korrekt? (falls nicht in config.json gesetzt, dann hier)
   - `telemetry_interval`: 3600 Sekunden (1 Stunde)
3. **Add-on starten**
4. **Logs beobachten:** Sollte melden:
   ```
   Lokale Konfiguration geladen: /data/.config/config.json
   ABRP Connector laeuft. Intervall=3600s
   ABRP: Telemetrie gesendet (SOC 85%, Leistung 0 kW, laedt=false)
   ```

### 6.1 In ABRP prüfen

1. Auf [abetterrouteplanner.com](https://abetterrouteplanner.com) einloggen
2. Zu deinem Fahrzeug navigieren
3. Sollte jetzt Telemetrie-Daten sehen (SOC, Position, etc.)
4. **Hinweis:** Es kann 5–10 Minuten dauern, bis die ersten Daten in der ABRP-Karte erscheinen

## 7. Historische Telemetrie nachsenden (optional)

Falls du Ladedaten aus der Vergangenheit haben möchtest, die noch nicht in ABRP sind:

1. **Add-on konfigurieren:**
   - `history_start`: z. B. `2024-01-01 00:00`
   - `history_end`: z. B. `2024-06-30 23:59`
   - `history_interval`: 3600 (Schrittweite in Sekunden)
   - `history_only`: `true` (nur Backfill, dann Stop)
2. **Add-on starten**
3. Logs beobachten:
   ```
   ABRP-Backfill: hole History von 2024-01-01 00:00:00+01:00 bis 2024-06-30 23:59:00+01:00 ...
   ABRP-Backfill abgeschlossen: 4320 Punkte gesendet, 12 uebersprungen.
   ```

**Hinweis:** Sehr alte Punkte kann ABRP ablehnen (Rate-Limit oder Alter) — dann bricht der Backfill mit Log-Meldung ab (best effort).

## 8. Troubleshooting

### „KEINE secrets-Datei unter /data/.config/secrets.json gefunden"

→ Secrets-Datei fehlt oder falscher Pfad. Siehe Schritt 5.

### „ABRP lehnte Punkt ab (HTTP 401)"

→ Token falsch oder abgelaufen. Token neu erstellen (Schritt 3).

### „ABRP-Rate-Limit, warte 30s"

→ Zu viele Requests. Der Backfill pausiert automatisch. Bei Live-Modus: `telemetry_interval` erhöhen.

### Keine Telemetrie in ABRP sichtbar

→ Entity-IDs prüfen (Schritt 2.2). Eventuell heißt die Entität bei dir anders.  
In HA: **Entwicklerwerkzeuge → Zustände** → nach „state_of_charge" oder „charging_power" suchen.

### Recorder-History zu kurz für Backfill

→ In `configuration.yaml` muss der Recorder den Zeitraum umfassen:
```yaml
recorder:
  purge_keep_days: 365  # mindestens so lang wie history_start zurückliegt
```

## 9. Quellen

- [ABRP API-Dokumentation](https://abetterrouteplanner.com/resources/api)
- [Iternio Telemetry API (Postman)](https://documenter.getpostman.com/view/7396339/SWTK5a8w)
- [MercedesME 2020 Integration](https://www.home-assistant.io/integrations/mbapi2020/)