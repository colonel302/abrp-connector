#!/usr/bin/env python3
"""ABRP Connector — Home Assistant Add-on.

Sendet Telemetrie (SOC, Ladezustand, Ladeleistung, optional Reichweite
und km-Stand) des Mercedes an ABRP (Iternio Telemetry API v2,
POST https://api.iternio.com/2/app/tlm mit X-API-KEY und X-TLM-TOKEN).

Live-Modus: sendet im Konfiguriert-Intervall (Standard 3600 s = 1 Std.)
einen aktuellen Messpunkt.

Historischer Abgleich: Mit history_start/history_end (Format:
JJJJ-MM-TT HH:MM) werden beim Start SOC/Leistung aus der HA-History
abgetastet (Schrittweite history_interval) und die Punkte mit ihrem
originalen Zeitstempel nach ABRP gesendet.

Nur Standardbibliothek. Laeuft als Add-on mit SUPERVISOR_TOKEN.
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

OPTIONS_PATH = "/data/options.json"
SECRETS_PATH = "/data/.config/secrets.json"
ALT_SECRETS_PATH = "/data/secrets.json"  # Fallback: /config/addons/<slug>/secrets.json
STATE_PATH = "/data/state.json"
SUPERVISOR_URL = os.environ.get("SUPERVISOR_URL", "http://supervisor")
SUPERVISOR_TOKEN = os.environ.get("SUPERVISOR_TOKEN", "")
HA_API = f"{SUPERVISOR_URL}/core/api"

ABRP_TLM_URL = "https://api.iternio.com/2/app/tlm"
ABRP_PROVIDER = "APP_AUTO"
REQUEST_PAUSE_SECONDS = 1.0  # Pause zwischen Requests (schont Rate-Limits)

DEFAULTS = {
    "soc_entity": "sensor.mein_auto_soc",
    "charging_power_entity": "sensor.mein_auto_ladeleistung",
    "odometer_entity": "",
    "range_entity": "",
    "start_power_kw": 1.0,
    "timezone": "Europe/Berlin",
    "telemetry_interval": 3600,
    "secrets_file": "/data/.config/secrets.json",
    "history_start": "",
    "history_end": "",
    "history_interval": 3600,
    "history_only": False,
}


def log(msg: str) -> None:
    print(f"[{datetime.now(timezone.utc).astimezone().isoformat(timespec='seconds')}] {msg}", flush=True)


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_options() -> dict:
    opts = dict(DEFAULTS)
    try:
        with open(OPTIONS_PATH, encoding="utf-8") as fh:
            opts.update(json.load(fh))
    except FileNotFoundError:
        log("WARNING: keine options.json gefunden, starte mit Defaults")
    except (json.JSONDecodeError, OSError) as err:
        log(f"WARNING: options.json unlesbar ({err}), starte mit Defaults")
    return opts


def load_local_config(opts: dict) -> dict:
    """Liest individuelle Konfiguration aus /data/.config/config.json.

    Ueberschreibt die Add-on-Options (entities, Intervalle etc.).
    Die Datei liegt NIE im Git-Repo (siehe .gitignore), sondern nur auf dem HA-Host.
    Vorlage: .config/config.example.json.
    """
    path = os.path.join(os.path.dirname(opts.get("secrets_file") or SECRETS_PATH), "config.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            log(f"WARNING: {path} enthaelt kein JSON-Objekt — ignoriert")
            return {}
        log(f"Lokale Konfiguration geladen: {path}")
        return data
    except FileNotFoundError:
        return {}
    except (json.JSONDecodeError, OSError) as err:
        log(f"WARNING: config-Datei {path} unlesbar ({err})")
        return {}


def load_secrets(opts: dict) -> dict:
    """Liest die Token aus einer lokalen Datei.

    Suchreihenfolge:
      1. Pfad aus Option secrets_file (falls gesetzt)
      2. /data/.config/secrets.json  (Host: /config/addons/<slug>/.config/secrets.json)
      3. /data/secrets.json          (Host: /config/addons/<slug>/secrets.json)

    Die Datei liegt NIE im Git-Repo (siehe .gitignore), sondern nur auf dem HA-Host.
    Vorlage: secrets.example.json. Format:
      {"abrp_api_key": "...", "abrp_tlm_token": "..."}
    """
    candidates = []
    if opts.get("secrets_file"):
        candidates.append(opts["secrets_file"])
    candidates.extend([SECRETS_PATH, ALT_SECRETS_PATH])

    for path in candidates:
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            if not isinstance(data, dict):
                log(f"WARNING: {path} enthaelt kein JSON-Objekt — ignoriert")
                continue
            log(f"Secrets geladen: {path}")
            return data
        except FileNotFoundError:
            continue
        except (json.JSONDecodeError, OSError) as err:
            log(f"WARNING: secrets-Datei {path} unlesbar ({err})")
            continue

    log("KEINE secrets-Datei gefunden. Gesucht unter: " + ", ".join(candidates)
        + " (Vorlage: secrets.example.json)")
    return {}


def load_state() -> dict:
    try:
        with open(STATE_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {"last_telemetry": None}


def save_state(state: dict) -> None:
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp, STATE_PATH)


def get_tz(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except Exception:  # noqa: BLE001
        log(f"WARNING: Zeitzone '{name}' unbekannt, nutze UTC")
        return ZoneInfo("UTC")


def parse_user_dt(value: str, tz: ZoneInfo) -> datetime | None:
    value = value.strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(value, fmt).replace(tzinfo=tz)
        except ValueError:
            continue
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=tz)
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Home-Assistant-Zugriff (Supervisor-API)
# --------------------------------------------------------------------------

def ha_request(path: str):
    req = urllib.request.Request(f"{HA_API}{path}",
                                 headers={"Authorization": f"Bearer {SUPERVISOR_TOKEN}"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as err:
        log(f"WARNING: HA-API {path} -> HTTP {err.code}")
        return None
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as err:
        log(f"WARNING: HA-API {path} nicht erreichbar: {err}")
        return None


def ha_get_state(entity_id: str):
    if not entity_id:
        return None
    data = ha_request(f"/states/{urllib.parse.quote(entity_id, safe='')}")
    if isinstance(data, dict):
        return data.get("state")
    return None


def ha_history(entity_ids: list[str], start: datetime, end: datetime) -> dict[str, list[tuple[datetime, float | None]]]:
    params = urllib.parse.urlencode({
        "filter_entity_id": ",".join(e for e in entity_ids if e),
        "end_time": end.astimezone(timezone.utc).isoformat(),
        "significant_changes_only": 0,
    })
    start_iso = start.astimezone(timezone.utc).isoformat()
    data = ha_request(f"/history/period/{start_iso}?{params}")
    series: dict[str, list[tuple[datetime, float | None]]] = {}
    if not isinstance(data, list):
        return series
    for block in data:
        if not isinstance(block, list):
            continue
        for st in block:
            eid = st.get("entity_id")
            if not eid:
                continue
            try:
                ts = datetime.fromisoformat(st.get("last_updated", "")).astimezone(timezone.utc)
            except ValueError:
                continue
            series.setdefault(eid, []).append((ts, to_float(st.get("state"))))
    for values in series.values():
        values.sort(key=lambda item: item[0])
    return series


# --------------------------------------------------------------------------
# ABRP
# --------------------------------------------------------------------------

def iso_z(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def abrp_send(api_key: str, token: str, point: dict) -> None:
    body = json.dumps([point]).encode()
    req = urllib.request.Request(ABRP_TLM_URL, data=body, method="POST")
    req.add_header("X-API-KEY", api_key)
    req.add_header("X-TLM-TOKEN", token)
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json")
    with urllib.request.urlopen(req, timeout=20) as resp:
        resp.read()


def resolve_credentials(opts: dict, secrets: dict) -> tuple[str, str]:
    """Token aus secrets-Datei (bevorzugt), sonst Options-Fallback."""
    api_key = str(secrets.get("abrp_api_key") or opts.get("abrp_api_key") or "")
    tlm_token = str(secrets.get("abrp_tlm_token") or opts.get("abrp_tlm_token") or "")
    return api_key, tlm_token


def build_point(measure_time: datetime, soc, power_kw, odometer_km, range_km,
                charging: bool) -> dict | None:
    """Baut einen ABRP-InputPoint. Einheiten gemäss aktueller API:
    SOC als Bruchteil, Leistung/Reichweite/Weg in W/m, Zeit als UTC-Z."""
    point: dict = {"provider": ABRP_PROVIDER}
    t = iso_z(measure_time)
    if soc is not None:
        point["soc"] = {"time": t, "frac": round(max(0.0, min(1.0, soc / 100.0)), 4)}
    state = "CHARGING_AC" if charging else "NOT_CHARGING"
    point["chargingState"] = {"time": t, "state": state}
    if power_kw is not None and charging and power_kw > 0:
        point["power"] = {"time": t, "w": -round(power_kw * 1000)}  # laden = negativ
    if odometer_km is not None:
        point["odometer"] = {"time": t, "m": round(odometer_km * 1000)}
    if range_km is not None:
        point["estimatedBatteryRange"] = {"time": t, "m": round(range_km * 1000)}
    if len(point) == 1:
        return None
    return point


def nearest_before(samples: list[tuple[datetime, float | None]], ts: datetime,
                   max_age_minutes: int = 240):
    best_ts, best_val = None, None
    for sample_ts, value in samples:
        if value is None or sample_ts > ts:
            continue
        if (ts - sample_ts).total_seconds() > max_age_minutes * 60:
            continue
        if best_ts is None or sample_ts > best_ts:
            best_ts, best_val = sample_ts, value
    return best_ts, best_val


# --------------------------------------------------------------------------
# Historischer Abgleich
# --------------------------------------------------------------------------

def run_history_backfill(opts: dict, tz: ZoneInfo, api_key: str, tlm_token: str) -> None:
    start = parse_user_dt(opts["history_start"], tz)
    end = parse_user_dt(opts["history_end"], tz)
    if not start or not end:
        log("WARNING: history_start/history_end ungueltig — Backfill uebersprungen")
        return
    if end <= start:
        log("WARNING: history_end liegt nicht nach history_start — Backfill uebersprungen")
        return

    log(f"ABRP-Backfill: hole History von {start} bis {end} "
        f"(Schrittweite {opts['history_interval']} s) ...")
    series = ha_history([opts["soc_entity"], opts["charging_power_entity"],
                         opts["odometer_entity"], opts["range_entity"]], start, end)
    soc_samples = series.get(opts["soc_entity"], [])
    power_samples = series.get(opts["charging_power_entity"], [])
    odo_samples = series.get(opts["odometer_entity"], []) if opts["odometer_entity"] else []
    range_samples = series.get(opts["range_entity"], []) if opts["range_entity"] else []
    if not soc_samples:
        log("WARNING: keine SOC-Daten im gewuenschten Zeitraum")
        return

    step = opts["history_interval"]
    sent = 0
    skipped = 0
    retries = 0
    last_sent_ts: datetime | None = None
    cursor = start
    while cursor <= end:
        soc_ts, soc = nearest_before(soc_samples, cursor)
        if soc is None:
            cursor = cursor + step
            continue
        # Doppelte Messzeit vermeiden (Recorder liefert ggf. viele gleiche Werte)
        if last_sent_ts is not None and soc_ts <= last_sent_ts:
            skipped += 1
            cursor = cursor + step
            continue
        _, power = nearest_before(power_samples, soc_ts, max_age_minutes=120)
        _, odo = nearest_before(odo_samples, soc_ts, max_age_minutes=240) if odo_samples else (None, None)
        _, rng = nearest_before(range_samples, soc_ts, max_age_minutes=240) if range_samples else (None, None)
        charging = power is not None and power >= opts["start_power_kw"]
        point = build_point(soc_ts, soc, power, odo, rng, charging)
        if point is None:
            cursor = cursor + step
            continue
        try:
            abrp_send(api_key, tlm_token, point)
            sent += 1
            last_sent_ts = soc_ts
            if sent % 50 == 0:
                log(f"ABRP-Backfill: {sent} Punkte gesendet (bei {cursor:%d.%m. %H:%M}) ...")
        except urllib.error.HTTPError as err:
            if err.code == 429 and retries < 3:
                retries += 1
                retry_after = err.headers.get("Retry-After")
                wait = float(retry_after) if retry_after else 30.0
                log(f"WARNING: ABRP-Rate-Limit, warte {wait:.0f}s (Versuch {retries}/3)")
                time.sleep(min(wait, 300))
                continue
            log(f"WARNING: ABRP lehnte Punkt ab (HTTP {err.code}) — breche Backfill ab")
            return
        except (urllib.error.URLError, OSError) as err:
            log(f"WARNING: ABRP nicht erreichbar: {err} — versuche es weiter")
            time.sleep(5)
        cursor = cursor + step
        time.sleep(REQUEST_PAUSE_SECONDS)

    log(f"ABRP-Backfill abgeschlossen: {sent} Punkte gesendet, {skipped} uebersprungen.")


# --------------------------------------------------------------------------
# Live-Modus
# --------------------------------------------------------------------------

def send_live_point(opts: dict, api_key: str, tlm_token: str) -> bool:
    now = datetime.now(timezone.utc)
    soc = to_float(ha_get_state(opts["soc_entity"]))
    power = to_float(ha_get_state(opts["charging_power_entity"]))
    odometer = to_float(ha_get_state(opts["odometer_entity"])) if opts["odometer_entity"] else None
    range_km = to_float(ha_get_state(opts["range_entity"])) if opts["range_entity"] else None
    charging = power is not None and power >= opts["start_power_kw"]
    point = build_point(now, soc, power, odometer, range_km, charging)
    if point is None:
        log("WARNING: kein verwertbarer Messwert — Punkt nicht gesendet")
        return False
    abrp_send(api_key, tlm_token, point)
    log(f"ABRP: Telemetrie gesendet (SOC {soc}%, Leistung {power} kW, laedt={charging})")
    return True


def main() -> None:
    opts = load_options()
    # Lokale Konfiguration ueberschreibt die Add-on-Options (Entities, Intervalle etc.)
    opts.update(load_local_config(opts))
    state = load_state()
    tz = get_tz(opts.get("timezone", "Europe/Berlin"))  # fuer history_start/history_end

    # Token: erst secrets-Datei, dann Options-Fallback (UI)
    secrets = load_secrets(opts)
    api_key, tlm_token = resolve_credentials(opts, secrets)

    if not SUPERVISOR_TOKEN:
        log("FEHLER: SUPERVISOR_TOKEN fehlt — Add-on muss ueber den Supervisor laufen.")
        sys.exit(1)

    if not (api_key and tlm_token):
        log("FEHLER: abrp_api_key und abrp_tlm_token fehlen. "
            "Bitte in den Konfigurationsoptionen oder in der secrets-Datei eintragen.")
        sys.exit(1)

    if opts["history_start"] and opts["history_end"]:
        run_history_backfill(opts, tz, api_key, tlm_token)
        if opts["history_only"]:
            log("history_only=true — Add-on wird beendet (kein Live-Modus).")
            return

    log(f"ABRP Connector laeuft. Intervall={opts['telemetry_interval']}s")

    while True:
        try:
            last = state.get("last_telemetry")
            due = last is None or (time.time() - datetime.fromisoformat(last).timestamp()) >= opts["telemetry_interval"]
            if due and send_live_point(opts, api_key, tlm_token):
                state["last_telemetry"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
                save_state(state)
        except urllib.error.HTTPError as err:
            log(f"WARNING: ABRP ablehnen HTTP {err.code}")
        except (urllib.error.URLError, OSError, json.JSONDecodeError, ValueError) as err:
            log(f"WARNING: Zyklus-Fehler: {err}")
        except Exception as err:  # noqa: BLE001
            log(f"ERROR: Unerwarteter Fehler: {err}")
        time.sleep(max(30, opts["telemetry_interval"]))


if __name__ == "__main__":
    main()