#!/usr/bin/env python3
"""Mjeri koliko traju razliciti nacini detekcije rupa u zapisima
(Thruster Enabled) izravno iz InfluxDB-a.
Svaki nacin se pokrece vise puta (RUNS) za vise vremenskih raspona.
Samo cita (read-only).

Pokretanje:  python3 benchmark.py
Rezultat:    ispis u terminalu + benchmark_result.csv
"""
import csv
import io
import statistics
import subprocess
import time
from datetime import datetime, timedelta, timezone

CONTAINER = "influxdb"
BUCKET = "ROVD_2026_LOCAL"
RUNS = 3
PAUSE_S = 1.0

RANGES = {
    "1 dan":    ("2026-07-07T00:00:00Z", "2026-07-08T00:00:00Z"),
    "9 dana":   ("2026-07-02T00:00:00Z", "2026-07-11T00:00:00Z"),
    "sve":      ("2026-04-01T00:00:00Z", "2026-07-11T00:00:00Z"),
}

GAP_SIGNAL = "Thruster Enabled"

STRATEGIES = {
    # --- rupe u zapisima ---
    "rupe: elapsed nad sirovim (server)": f'''from(bucket: "{BUCKET}")
  |> range(start: {{start}}, stop: {{stop}})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> group()
  |> elapsed(unit: 1ms)
  |> filter(fn: (r) => r.elapsed > 1000)
  |> keep(columns: ["_time", "elapsed"])''',

    "rupe: count po 1 s, prazni prozori": f'''from(bucket: "{BUCKET}")
  |> range(start: {{start}}, stop: {{stop}})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> group()
  |> aggregateWindow(every: 1s, fn: count, createEmpty: true)
  |> filter(fn: (r) => r._value == 0)
  |> keep(columns: ["_time", "_value"])''',

    "rupe: count po 10 s, prozori s manjkom": f'''from(bucket: "{BUCKET}")
  |> range(start: {{start}}, stop: {{stop}})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> group()
  |> aggregateWindow(every: 10s, fn: count, createEmpty: true)
  |> filter(fn: (r) => r._value < 60)
  |> keep(columns: ["_time", "_value"])''',

    # --- bez group(): upit u obliku from|>range|>filter|>aggregateWindow
    #     koji InfluxDB moze izvesti izravno u spremistu (pushdown) ---
    "rupe: count po 1 s, bez group()": f'''from(bucket: "{BUCKET}")
  |> range(start: {{start}}, stop: {{stop}})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> aggregateWindow(every: 1s, fn: count, createEmpty: true)
  |> filter(fn: (r) => r._value == 0)
  |> keep(columns: ["_time", "_value"])''',

    "rupe: count po 10 s, bez group()": f'''from(bucket: "{BUCKET}")
  |> range(start: {{start}}, stop: {{stop}})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> aggregateWindow(every: 10s, fn: count, createEmpty: true)
  |> filter(fn: (r) => r._value < 60)
  |> keep(columns: ["_time", "_value"])''',

    "rupe: count po 10 s, bez group(), bez createEmpty": f'''from(bucket: "{BUCKET}")
  |> range(start: {{start}}, stop: {{stop}})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> aggregateWindow(every: 10s, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "_value"])''',
}


QUERY_COUNT = 0


def raw_query(flux):
    global QUERY_COUNT
    QUERY_COUNT += 1
    res = subprocess.run(["docker", "exec", CONTAINER, "influx", "query", "--raw", flux],
                         capture_output=True, text=True)
    if res.returncode != 0:
        return None, res.stderr.strip()[:200]
    return res.stdout, None


def data_rows(raw):
    """Retci podataka iz Influx CSV-a kao rjecnici."""
    out, header = [], None
    for row in csv.reader(io.StringIO(raw)):
        if not row or row[0].startswith("#"):
            continue
        if "result" in row and "table" in row:
            header = row
            continue
        if header and len(row) == len(header):
            out.append(dict(zip(header, row)))
    return out


def run(flux):
    t0 = time.perf_counter()
    raw, err = raw_query(flux)
    dt = time.perf_counter() - t0
    if err:
        return dt, None, err
    return dt, len(data_rows(raw)), None


# ---- kombinirano: grubo (count po 1 s, pushdown) pa fino (elapsed samo oko kandidata) ----
# Prozor od 1 s sigurno uhvati svaku rupu >= 2 s (takva rupa uvijek pokrije barem
# jedan cijeli prozor), pa se usporeduje s elapsed > 2 s nad svim podacima.
COMBINED_MIN_GAP_S = 2.0
COMBINED_MARGIN_S = 2.0


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def combined(start, stop):
    t0 = time.perf_counter()
    coarse, err = raw_query(f'''from(bucket: "{BUCKET}")
  |> range(start: {start}, stop: {stop})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> aggregateWindow(every: 1s, fn: count, createEmpty: true)
  |> filter(fn: (r) => r._value == 0)
  |> keep(columns: ["_time"])''')
    if err:
        return time.perf_counter() - t0, None, err
    # prazni prozori -> intervali za fini prolaz (prozor [t-1s, t) +- margina), spoji preklapanja
    m = timedelta(seconds=COMBINED_MARGIN_S)
    wins = sorted({ts(r["_time"]) for r in data_rows(coarse)})
    intervals = []
    for t in wins:
        a, b = t - timedelta(seconds=1) - m, t + m
        if intervals and a <= intervals[-1][1]:
            intervals[-1][1] = max(intervals[-1][1], b)
        else:
            intervals.append([a, b])
    if not intervals:
        return time.perf_counter() - t0, 0, None
    lo, hi = ts(start), ts(stop)
    subs = []
    for i, (a, b) in enumerate(intervals):
        a, b = max(a, lo), min(b, hi)
        subs.append(f'''from(bucket: "{BUCKET}") |> range(start: {iso(a)}, stop: {iso(b)})
    |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
    |> keep(columns: ["_time", "_value"]) |> set(key: "iv", value: "{i}")''')
    fine, err = raw_query(f'''union(tables: [
  {",".join(subs)}
])
  |> group(columns: ["iv"])
  |> sort(columns: ["_time"])
  |> elapsed(unit: 1ms)
  |> filter(fn: (r) => r.elapsed > {int(COMBINED_MIN_GAP_S * 1000)})
  |> keep(columns: ["_time", "elapsed"])''')
    if err:
        return time.perf_counter() - t0, None, err
    return time.perf_counter() - t0, len(data_rows(fine)), None


COMBINED_NAME = "KOMBINIRANO grubo 1 s + fino elapsed (> 2 s)"


# ---- kombinirano v2: grubo count po 10 s BEZ createEmpty (najbrzi upit), dvije mreze
#      prozora pomaknute za pola prozora, pa fino elapsed samo oko kandidata ----
# Zasto dvije mreze: rupa od 2 s moze pasti na granicu dva prozora i svakom
# oduzeti samo ~1 s zapisa, sto se gubi u sumu. S drugom mrezom pomaknutom za 5 s
# svaka rupa kraca od 5 s cijela lezi u nekom prozoru, pa tom prozoru fali ~2 s
# zapisa (~16), sto se jasno vidi. Rupe dulje od prozora vide se kao prozori koji
# uopce nedostaju.
V2_NAME = "KOMBINIRANO v2: grubo 10 s x2 mreze + fino (> 2 s)"
V2_WIN_S = 10
V2_BATCH = 100          # koliko intervala ide u jedan fini upit


def coarse_counts(start, stop, offset_s):
    raw, err = raw_query(f'''from(bucket: "{BUCKET}")
  |> range(start: {start}, stop: {stop})
  |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
  |> aggregateWindow(every: {V2_WIN_S}s, offset: {offset_s}s, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "_value"])''')
    if err:
        return None, err
    counts = {}
    for r in data_rows(raw):            # zbroji sve serije (razliciti tagovi) po prozoru
        t = ts(r["_time"])
        counts[t] = counts.get(t, 0) + int(r["_value"])
    return counts, None


def candidates(counts):
    """Intervali [a, b] koje treba fino provjeriti."""
    if not counts:
        return []
    w = timedelta(seconds=V2_WIN_S)
    times = sorted(counts)
    med = statistics.median(counts.values())
    # prozor je sumnjiv ako mu fali barem ~60 % zapisa koje bi pojela rupa od COMBINED_MIN_GAP_S
    low_limit = med - 0.6 * (med / V2_WIN_S) * COMBINED_MIN_GAP_S
    out = []
    for i, t in enumerate(times):
        if counts[t] < low_limit:                        # prozor s manjkom
            out.append((t - w, t))
        if i + 1 < len(times) and times[i + 1] - t > w:  # prozori bez ijednog zapisa
            out.append((t - w, times[i + 1]))
    return out


def fine_gaps(intervals, start, stop):
    m = timedelta(seconds=COMBINED_MARGIN_S)
    lo, hi = ts(start), ts(stop)
    merged = []
    for a, b in sorted((max(a - m, lo), min(b + m, hi)) for a, b in intervals):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    gaps = set()
    for k in range(0, len(merged), V2_BATCH):
        subs = [f'''from(bucket: "{BUCKET}") |> range(start: {iso(a)}, stop: {iso(b)})
    |> filter(fn: (r) => r._measurement == "{GAP_SIGNAL}" and r._field == "Value")
    |> keep(columns: ["_time", "_value"]) |> set(key: "iv", value: "{k + i}")'''
                for i, (a, b) in enumerate(merged[k:k + V2_BATCH])]
        src = subs[0] if len(subs) == 1 else "union(tables: [\n  " + ",\n  ".join(subs) + "\n])"
        raw, err = raw_query(f'''{src}
  |> group(columns: ["iv"])
  |> sort(columns: ["_time"])
  |> elapsed(unit: 1ms)
  |> filter(fn: (r) => r.elapsed > {int(COMBINED_MIN_GAP_S * 1000)})
  |> keep(columns: ["_time", "elapsed"])''')
        if err:
            return None, len(merged), err
        for r in data_rows(raw):
            gaps.add((r["_time"], r["elapsed"]))       # set: ista rupa iz dvije mreze broji se jednom
    return gaps, len(merged), None


def combined_v2(start, stop):
    t0 = time.perf_counter()
    cands = []
    for off in (0, V2_WIN_S // 2):
        counts, err = coarse_counts(start, stop, off)
        if err:
            return time.perf_counter() - t0, None, err
        cands += candidates(counts)
    gaps, n_iv, err = fine_gaps(cands, start, stop)
    if err:
        return time.perf_counter() - t0, None, err
    return time.perf_counter() - t0, len(gaps), None

# Sve osim v2 je vec izmjereno (rezultati u prethodnim pokretanjima).
# Za ponovno mjerenje svega: SKIP = set() i RUN_COMBINED_V1 = True.
SKIP = {
    "rupe: elapsed nad sirovim (server)",
    "rupe: count po 1 s, prazni prozori",
    "rupe: count po 10 s, prozori s manjkom",
    "rupe: count po 1 s, bez group()",
    "rupe: count po 10 s, bez group()",
    "rupe: count po 10 s, bez group(), bez createEmpty",
    "rupe: elapsed nad sirovim, > 2 s (usporedba)",
}
RUN_COMBINED_V1 = False
STRATEGIES["rupe: elapsed nad sirovim, > 2 s (usporedba)"] = \
    STRATEGIES["rupe: elapsed nad sirovim (server)"].replace("r.elapsed > 1000", "r.elapsed > 2000")


def main():
    # osnovno vrijeme docker exec + influx CLI (prazan upit), oduzima se od mjerenja
    base = [run('import "array" array.from(rows: [{x: 1}])')[0] for _ in range(RUNS)]
    base_s = statistics.median(base)
    print(f"Osnovno vrijeme pokretanja upita (docker exec + CLI): {base_s:.2f} s (oduzima se)\n")

    out = []
    print(f"{'nacin':<50} {'raspon':<7} {'min s':>7} {'med s':>7} {'max s':>7} {'redaka':>7}")
    global QUERY_COUNT
    jobs = [(n, t) for n, t in STRATEGIES.items() if n not in SKIP]
    if RUN_COMBINED_V1:
        jobs.append((COMBINED_NAME, "v1"))
    jobs.append((V2_NAME, "v2"))
    for name, tpl in jobs:
        for rname, (start, stop) in RANGES.items():
            times, rows, err = [], None, None
            for _ in range(RUNS):
                QUERY_COUNT = 0
                if tpl == "v1":
                    dt, rows, err = combined(start, stop)
                elif tpl == "v2":
                    dt, rows, err = combined_v2(start, stop)
                else:
                    flux = tpl.replace("{start}", start).replace("{stop}", stop)
                    dt, rows, err = run(flux)
                if err:
                    break
                # oduzmi osnovno vrijeme za svaki poslani upit
                times.append(max(dt - QUERY_COUNT * base_s, 0))
                time.sleep(PAUSE_S)
            if err:
                print(f"{name:<50} {rname:<7} GRESKA: {err}")
                out.append([name, rname, "", "", "", "", err])
                continue
            mn, md, mx = min(times), statistics.median(times), max(times)
            print(f"{name:<50} {rname:<7} {mn:7.2f} {md:7.2f} {mx:7.2f} {rows:>7}")
            out.append([name, rname, round(mn, 2), round(md, 2), round(mx, 2), rows, ""])

    with open("benchmark_result.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["nacin", "raspon", "min_s", "medijan_s", "max_s", "redaka", "greska"])
        w.writerows(out)
    print("\nSpremljeno u benchmark_result.csv")


if __name__ == "__main__":
    main()