#!/usr/bin/env python3
"""Pomaze odrediti prag za pocetak zarona i minimalno trajanje zarona.
Samo cita (read-only). Dva brza upita (max i min po minuti, pushdown).

1. SUM NA POVRSINI: kakve vrijednosti ROV Depth pokazuje kad je ROV pri povrsini
   (minute u kojima je najveca dubina < SURFACE_MAX_M).
2. EPIZODE IZNAD PRAGA: za vise kandidata praga broji neprekinute nizove minuta
   u kojima je dubina presla prag i koliko traju. Vrlo kratke epizode (1-2 min)
   su kandidati za lazne skokove senzora ili kratka uranjanja.

Pokretanje:  python3 dubina_analiza.py
"""
import csv
import io
import statistics
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

CONTAINER = "influxdb"
BUCKET = "ROVD_2026_LOCAL"
START = "2026-04-01T00:00:00Z"
STOP = "2026-07-11T00:00:00Z"
DEPTH = "ROV Depth"
SURFACE_MAX_M = 10.0
THRESHOLDS_M = [1, 2, 3, 5, 10, 20, 50, 100]
LIST_THR_M = 10        # prag za popis epizoda u tocki 4
DEEP_M = 100           # duboki zaron: vrh dublji od ovoga
LOCAL_TZ = ZoneInfo("Europe/Zagreb")


def query(flux):
    res = subprocess.run(["docker", "exec", CONTAINER, "influx", "query", "--raw", flux],
                         capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit("Greska u upitu:\n" + res.stderr.strip()[:500])
    rows, header = [], None
    for row in csv.reader(io.StringIO(res.stdout)):
        if not row or row[0].startswith("#"):
            continue
        if "result" in row and "table" in row:
            header = row
            continue
        if header and len(row) == len(header):
            rows.append(dict(zip(header, row)))
    return rows


def per_minute(fn):
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {START}, stop: {STOP})
  |> filter(fn: (r) => r._measurement == "{DEPTH}" and r._field == "Value")
  |> aggregateWindow(every: 1m, fn: {fn}, createEmpty: false)
  |> keep(columns: ["_time", "_value"])''')
    out = {}
    for r in rows:  # vise serija -> za max uzmi najveci, za min najmanji
        t = datetime.fromisoformat(r["_time"].replace("Z", "+00:00"))
        v = float(r["_value"])
        if t not in out:
            out[t] = v
        else:
            out[t] = max(out[t], v) if fn == "max" else min(out[t], v)
    return out


def pct(vals, p):
    vals = sorted(vals)
    return vals[min(len(vals) - 1, int(p / 100 * len(vals)))]


def episodes(mx, thr):
    """Neprekinuti nizovi minuta s max > thr (rupa u podacima prekida niz)."""
    eps, cur = [], None
    one = timedelta(minutes=1)
    for t in sorted(mx):
        if mx[t] > thr:
            if cur and t - cur["end"] <= one:
                cur["end"] = t
                cur["peak"] = max(cur["peak"], mx[t])
            else:
                if cur:
                    eps.append(cur)
                cur = {"start": t, "end": t, "peak": mx[t]}
        elif cur:
            eps.append(cur)
            cur = None
    if cur:
        eps.append(cur)
    for e in eps:
        e["min"] = int((e["end"] - e["start"]).total_seconds() // 60) + 1
    return eps


def main():
    mx = per_minute("max")
    mn = per_minute("min")
    print(f"Minuta s podacima: {len(mx)}  (od {min(mx)} do {max(mx)})\n")

    surf = [t for t in mx if mx[t] < SURFACE_MAX_M]
    print(f"1. SUM PRI POVRSINI (minute s max < {SURFACE_MAX_M} m: {len(surf)})")
    print(f"   {'':<22}{'p1':>8}{'p50':>8}{'p99':>8}")
    print(f"   {'najmanja u minuti':<22}{pct([mn[t] for t in surf if t in mn], 1):8.2f}"
          f"{pct([mn[t] for t in surf if t in mn], 50):8.2f}{pct([mn[t] for t in surf if t in mn], 99):8.2f}")
    print(f"   {'najveca u minuti':<22}{pct([mx[t] for t in surf], 1):8.2f}"
          f"{pct([mx[t] for t in surf], 50):8.2f}{pct([mx[t] for t in surf], 99):8.2f}")
    spread = [mx[t] - mn[t] for t in surf if t in mn]
    print(f"   {'raspon u minuti':<22}{pct(spread, 1):8.2f}{pct(spread, 50):8.2f}{pct(spread, 99):8.2f}\n")

    print("2. EPIZODE IZNAD PRAGA (broj epizoda po trajanju)")
    bins = [(1, 1), (2, 4), (5, 9), (10, 29), (30, 10**9)]
    labels = ["1 min", "2-4", "5-9", "10-29", ">=30"]
    print(f"   {'prag m':>7}{'ukupno':>8}" + "".join(f"{l:>8}" for l in labels))
    for thr in THRESHOLDS_M:
        eps = episodes(mx, thr)
        cnt = [sum(1 for e in eps if lo <= e["min"] <= hi) for lo, hi in bins]
        print(f"   {thr:>7}{len(eps):>8}" + "".join(f"{c:>8}" for c in cnt))

    print("\n3. KRATKE EPIZODE (<= 4 min) iznad 5 m - kandidati za lazne skokove")
    short = [e for e in episodes(mx, 5) if e["min"] <= 4]
    for e in short[:40]:
        print(f"   {e['start'].astimezone(LOCAL_TZ):%Y-%m-%d %H:%M} (Zagreb)  {e['min']} min  vrh {e['peak']:.1f} m")
    if len(short) > 40:
        print(f"   ... jos {len(short) - 40}")

    print(f"\n4. SVE EPIZODE IZNAD {LIST_THR_M} m (kandidati za zarone)")
    print(f"   {'pocetak (Zagreb)':<18}{'kraj (Zagreb)':<18}{'trajanje':>10}{'vrh m':>9}  duboki")
    for e in episodes(mx, LIST_THR_M):
        print(f"   {e['start'].astimezone(LOCAL_TZ):%Y-%m-%d %H:%M}  {e['end'].astimezone(LOCAL_TZ):%Y-%m-%d %H:%M}"
              f"{e['min']:>7} min{e['peak']:>9.1f}  {'DA' if e['peak'] > DEEP_M else ''}")


if __name__ == "__main__":
    main()