#!/usr/bin/env python3
"""Prototip bloka "rupe u zapisima": pronalazi rupe u signalu s konzole
i za svaku provjerava sto se tada dogadalo. Samo cita (read-only).

Za svaku rupu u SIGNAL (npr. Thruster Enabled):
  1. zavrsava li rupa pokretanjem aplikacije (zapis u Management, +-START_TOL_S)
  2. koliko je zapisa imao referentni signal s drugog uredaja u tom razdoblju

Razvrstavanje:
  app_start      rupa zavrsava pokretanjem aplikacije -> aplikacija nije radila
  logger_stop    ni referentni signal nema zapisa -> logger nije zapisivao nista
  console_break  referentni signal se normalno zapisuje -> prekid veze s konzolom
  nejasno        referentni signal ima zapisa, ali manje od ocekivanog

Rezultat:    ispis u terminalu + gaps_classified.csv
"""
import csv
import io
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# ---- postavke (kasnije idu u konfiguracijsku datoteku) ----
CONTAINER = "influxdb"
BUCKET = "ROVD_2026_LOCAL"
START = "2026-07-02T00:00:00Z"
STOP = "2026-07-11T00:00:00Z"
SIGNAL = "Thruster Enabled"        # signal s konzole koji se zapisuje periodicki
REFERENCE = "ROV Depth"            # signal s drugog uredaja
MIN_GAP_S = 1.0                    # rupe krace od ovoga se ignoriraju
START_TOL_S = 2.0                  # tolerancija za "zavrsava pokretanjem aplikacije"
REF_OK_FRACTION = 0.5              # referenca ima barem 50 % ocekivanih zapisa -> radila je
PAUSE_S = 0.1                      # pauza izmedu upita
LOCAL_TZ = ZoneInfo("Europe/Zagreb")


def query(flux):
    res = subprocess.run(["docker", "exec", CONTAINER, "influx", "query", "--raw", flux],
                         capture_output=True, text=True)
    time.sleep(PAUSE_S)
    if res.returncode != 0:
        sys.exit("Greska u upitu:\n" + res.stderr)
    return parse_csv(res.stdout)


def parse_csv(raw):
    rows, header = [], None
    for row in csv.reader(io.StringIO(raw)):
        if not row or row[0].startswith("#"):
            continue
        if "result" in row and "table" in row:
            header = row
            continue
        if header and len(row) == len(header):
            rows.append(dict(zip(header, row)))
    return rows


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def find_gaps():
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {START}, stop: {STOP})
  |> filter(fn: (r) => r._measurement == "{SIGNAL}" and r._field == "Value")
  |> group()
  |> elapsed(unit: 1ms)
  |> filter(fn: (r) => r.elapsed > {int(MIN_GAP_S * 1000)})
  |> keep(columns: ["_time", "elapsed"])''')
    gaps = []
    for r in rows:
        end = ts(r["_time"])
        dur = int(r["elapsed"]) / 1000.0
        gaps.append((end - timedelta(seconds=dur), end, dur))
    return gaps


def app_starts():
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {START}, stop: {STOP})
  |> filter(fn: (r) => r._measurement == "Management" and r._field == "UserField1")
  |> group()
  |> keep(columns: ["_time"])
  |> unique(column: "_time")''')
    return sorted(ts(r["_time"]) for r in rows)


def reference_period_s():
    """Tipicni razmak referentnog signala (medijan) u prvom satu podataka."""
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {START}, stop: {STOP})
  |> filter(fn: (r) => r._measurement == "{REFERENCE}" and r._field == "Value")
  |> group()
  |> limit(n: 2000)
  |> elapsed(unit: 1ms)
  |> keep(columns: ["elapsed"])''')
    vals = sorted(int(r["elapsed"]) for r in rows)
    return vals[len(vals) // 2] / 1000.0 if vals else None


def reference_count(start, end):
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {iso(start)}, stop: {iso(end)})
  |> filter(fn: (r) => r._measurement == "{REFERENCE}" and r._field == "Value")
  |> group()
  |> count()''')
    return int(rows[0]["_value"]) if rows else 0


def main():
    gaps = find_gaps()
    starts = app_starts()
    ref_period = reference_period_s()
    print(f"Rupa > {MIN_GAP_S} s u '{SIGNAL}': {len(gaps)}")
    print(f"Pokretanja aplikacije (Management) u razdoblju: {len(starts)}")
    print(f"Tipicni razmak referentnog signala '{REFERENCE}': {ref_period} s\n")
    if not ref_period:
        sys.exit("Referentni signal nema podataka.")

    out = []
    for i, (gs, ge, dur) in enumerate(gaps, 1):
        near_start = any(abs((ge - s).total_seconds()) <= START_TOL_S for s in starts)
        # unutrasnjost rupe, bez rubova
        inner_s, inner_e = gs + timedelta(seconds=0.5), ge - timedelta(seconds=0.5)
        n_ref = reference_count(inner_s, inner_e) if inner_e > inner_s else 0
        expected = max((inner_e - inner_s).total_seconds() / ref_period, 0)
        if near_start:
            cls = "app_start"
        elif n_ref == 0:
            cls = "logger_stop"
        elif expected and n_ref >= REF_OK_FRACTION * expected:
            cls = "console_break"
        else:
            cls = "nejasno"
        local = gs.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M:%S")
        out.append([iso(gs), iso(ge), local, round(dur, 3), n_ref, round(expected), cls])
        print(f"\r{i}/{len(gaps)}", end="", file=sys.stderr)
    print(file=sys.stderr)

    with open("gaps_classified.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start_utc", "end_utc", "start_zagreb", "trajanje_s", "ref_zapisa", "ref_ocekivano", "klasa"])
        w.writerows(out)

    print(f"{'pocetak (Zagreb)':<20} {'trajanje_s':>10} {'ref':>7} {'ocek.':>7}  klasa")
    for r in out:
        print(f"{r[2]:<20} {r[3]:>10} {r[4]:>7} {r[5]:>7}  {r[6]}")

    print("\nSazetak po klasi:")
    for cls in ["console_break", "app_start", "logger_stop", "nejasno"]:
        sel = [r for r in out if r[6] == cls]
        print(f"  {cls:<14} broj: {len(sel):>4}   ukupno: {sum(r[3] for r in sel) / 60:8.1f} min")
    print("\nSpremljeno u gaps_classified.csv")


if __name__ == "__main__":
    main()