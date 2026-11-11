#!/usr/bin/env python3
"""Blok "rupe u zapisima" (v2): brzo pronalazi rupe u signalu s konzole
i razvrstava ih. Samo cita (read-only).

1. PRONALAZENJE (grubo pa fino)
   - grubo: count po 10 s bez createEmpty, dvije mreze pomaknute za 5 s (pushdown)
   - fino: elapsed nad sirovim zapisima samo oko sumnjivih prozora
2. RAZVRSTAVANJE
   - app_start      rupa zavrsava pokretanjem aplikacije (zapis u Management)
   - logger_stop    referentni signal s drugog uredaja takoder nema zapisa
   - console_break  referentni signal se normalno zapisuje -> prekid komunikacije
   - nema_reference referentni signal ne radi ni prije ni poslije rupe -> ne moze presuditi
   - nejasno        referentni signal ima zapisa, ali manje od ocekivanog

Pokretanje:  python3 rupe_v2.py                 (razdoblje iz postavki ispod)
             python3 rupe_v2.py 2026-07-02 2026-07-11
Rezultat:    ispis u terminalu + rupe_v2.csv
"""
import csv
import io
import statistics
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

# ---- postavke (kasnije idu u konfiguracijsku datoteku) ----
CONTAINER = "influxdb"
BUCKET = "ROVD_2026_LOCAL"
START = "2026-04-01T00:00:00Z"
STOP = "2026-07-11T00:00:00Z"
SIGNAL = "Thruster Enabled"      # signal s konzole, zapisuje se periodicki
REFERENCES = ["KeepAlive Flag",  # signali s drugih uredaja, redom po prioritetu:
              "ROV Depth"]       # KeepAlive Flag (PDU PLC, povrsina), rezerva ROV Depth
MIN_GAP_S = 2.0                  # najkraca rupa koja se trazi
WIN_S = 10                       # prozor grubog prolaza (mora biti <= 2x pomak mreze)
MARGIN_S = 2.0                   # margina oko sumnjivog prozora za fini prolaz
BATCH = 100                      # intervala po finom upitu
START_TOL_S = 2.0                # "zavrsava pokretanjem aplikacije" ako je zapis u Management unutar ove tolerancije
REF_OK_FRACTION = 0.5            # referenca ima barem 50 % ocekivanih zapisa -> radila je
REF_AROUND_S = 30                # referenca mora raditi u ovih N s prije i poslije rupe, inace "nema_reference"
LOCAL_TZ = ZoneInfo("Europe/Zagreb")

N_QUERIES = 0


# ---------------- pomocne funkcije ----------------
def query(flux):
    global N_QUERIES
    N_QUERIES += 1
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


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def flt(measurement):
    return f'filter(fn: (r) => r._measurement == "{measurement}" and r._field == "Value")'


def merge(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def batched_union(subqueries, tail):
    """Salje podupite u paketima (union), vraca sve retke."""
    rows = []
    for k in range(0, len(subqueries), BATCH):
        part = subqueries[k:k + BATCH]
        src = part[0] if len(part) == 1 else "union(tables: [\n  " + ",\n  ".join(part) + "\n])"
        rows += query(src + tail)
    return rows


# ---------------- 1. pronalazenje ----------------
# Vrati broj zapisa po kutiji od 10 s, samo za kutije koje imaju zapise. 
# Python zbroji sve serije signala po kutiji, jer signal može imati više serija s različitim tagovima.
def coarse_counts(measurement, start, stop, offset_s): 
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {start}, stop: {stop})
  |> {flt(measurement)}
  |> aggregateWindow(every: {WIN_S}s, offset: {offset_s}s, fn: count, createEmpty: false)
  |> keep(columns: ["_time", "_value"])''')
    counts = {}
    for r in rows:                       # zbroji sve serije po prozoru
        t = ts(r["_time"])
        counts[t] = counts.get(t, 0) + int(r["_value"])
    return counts


def suspicious(counts):
    if not counts:
        return []
    w = timedelta(seconds=WIN_S)
    times = sorted(counts)
    med = statistics.median(counts.values())
    low_limit = med - 0.6 * (med / WIN_S) * MIN_GAP_S
    out = []
    for i, t in enumerate(times):
        if counts[t] < low_limit:
            out.append((t - w, t))
        if i + 1 < len(times) and times[i + 1] - t > w:
            out.append((t - w, times[i + 1]))
    return out


def find_gaps(start, stop):
    cands = []
    for off in (0, WIN_S // 2):
        cands += suspicious(coarse_counts(SIGNAL, start, stop, off))
    m = timedelta(seconds=MARGIN_S)
    lo, hi = ts(start), ts(stop)
    intervals = merge((max(a - m, lo), min(b + m, hi)) for a, b in cands)
    subs = [f'''from(bucket: "{BUCKET}") |> range(start: {iso(a)}, stop: {iso(b)})
    |> {flt(SIGNAL)} |> keep(columns: ["_time", "_value"]) |> set(key: "iv", value: "{i}")'''
            for i, (a, b) in enumerate(intervals)]
    rows = batched_union(subs, f'''
  |> group(columns: ["iv"])
  |> sort(columns: ["_time"])
  |> elapsed(unit: 1ms)
  |> filter(fn: (r) => r.elapsed > {int(MIN_GAP_S * 1000)})
  |> keep(columns: ["_time", "elapsed"])''')
    gaps = set()
    for r in rows:
        end = ts(r["_time"])
        dur = int(r["elapsed"]) / 1000.0
        gaps.add((end - timedelta(seconds=dur), end, dur))
    return sorted(gaps), len(intervals)


# ---------------- 2. razvrstavanje ----------------
def app_starts(start, stop):
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {start}, stop: {stop})
  |> filter(fn: (r) => r._measurement == "Management" and r._field == "UserField1")
  |> keep(columns: ["_time"])
  |> group()
  |> unique(column: "_time")''')
    return sorted(ts(r["_time"]) for r in rows)


def reference_coarse(reference, start, stop):
    """Grubo brojanje reference (jedan brzi upit): tipicni razmak + prozori u kojima je radila."""
    counts = coarse_counts(reference, start, stop, 0)
    if not counts:
        return None, {}
    return WIN_S / statistics.median(counts.values()), counts


def reference_active_around(counts, gs, ge):
    """Je li referenca imala zapisa u REF_AROUND_S prije pocetka i poslije kraja rupe."""
    def any_in(a, b):
        # prozor s oznakom t pokriva [t - WIN_S, t)
        t = a + timedelta(seconds=WIN_S)
        t = t.replace(second=(t.second // WIN_S) * WIN_S, microsecond=0)
        while t - timedelta(seconds=WIN_S) < b:
            if counts.get(t, 0) > 0:
                return True
            t += timedelta(seconds=WIN_S)
        return False
    d = timedelta(seconds=REF_AROUND_S)
    return any_in(gs - d, gs) and any_in(ge, ge + d)


def reference_counts(gaps, reference, indices):
    """Broj zapisa referentnog signala unutar zadanih rupa (bez rubova), u paketima upita."""
    subs = []
    for i in indices:
        gs, ge, _ = gaps[i]
        a, b = gs + timedelta(seconds=0.5), ge - timedelta(seconds=0.5)
        if b <= a:
            continue
        subs.append(f'''from(bucket: "{BUCKET}") |> range(start: {iso(a)}, stop: {iso(b)})
    |> {flt(reference)} |> count() |> group() |> sum() |> set(key: "iv", value: "{i}")''')
    counts = {i: 0 for i in indices}
    if subs:
        for r in batched_union(subs, '\n  |> keep(columns: ["iv", "_value"])'):
            counts[int(r["iv"])] += int(r["_value"])
    return counts


def pick_references(gaps, refs_coarse):
    """Za svaku rupu prva referenca (redom iz REFERENCES) koja je radila prije i poslije rupe."""
    chosen = {}
    for i, (gs, ge, _) in enumerate(gaps):
        for ref in REFERENCES:
            if reference_active_around(refs_coarse[ref][1], gs, ge):
                chosen[i] = ref
                break
    return chosen


def classify(gaps, starts, chosen, ref_counts, refs_coarse):
    out = []
    j = 0
    for i, (gs, ge, dur) in enumerate(gaps):
        while j < len(starts) and starts[j] < ge - timedelta(seconds=START_TOL_S):
            j += 1
        near_start = j < len(starts) and abs((starts[j] - ge).total_seconds()) <= START_TOL_S
        ref = chosen.get(i)
        n_ref = ref_counts.get(i, 0)
        period = refs_coarse[ref][0] if ref else None
        expected = max(dur - 1.0, 0) / period if period else 0
        if near_start:
            cls = "app_start"
        elif ref is None:
            cls = "nema_reference"     # nijedna referenca ne radi oko rupe -> ne moze presuditi
        elif n_ref == 0:
            cls = "logger_stop"
        elif expected and n_ref >= REF_OK_FRACTION * expected:
            cls = "console_break"
        else:
            cls = "nejasno"
        out.append([iso(gs), iso(ge), gs.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M:%S"),
                    round(dur, 3), n_ref, round(expected), cls, ref or ""])
    return out


# ---------------- glavni program ----------------
def main():
    start, stop = START, STOP
    if len(sys.argv) == 3:
        start, stop = sys.argv[1] + "T00:00:00Z", sys.argv[2] + "T00:00:00Z"

    t0 = time.perf_counter()
    gaps, n_iv = find_gaps(start, stop)
    t1 = time.perf_counter()
    starts = app_starts(start, stop)
    refs_coarse = {ref: reference_coarse(ref, start, stop) for ref in REFERENCES}
    chosen = pick_references(gaps, refs_coarse)
    ref_counts = {}
    for ref in REFERENCES:
        ref_counts.update(reference_counts(gaps, ref, [i for i, r in chosen.items() if r == ref]))
    rows = classify(gaps, starts, chosen, ref_counts, refs_coarse)
    t2 = time.perf_counter()

    with open("rupe_v2.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["start_utc", "end_utc", "start_zagreb", "trajanje_s", "ref_zapisa", "ref_ocekivano",
                    "klasa", "referenca"])
        w.writerows(rows)

    print(f"Razdoblje: {start} - {stop}")
    print(f"Signal: {SIGNAL}")
    for ref in REFERENCES:
        p = refs_coarse[ref][0]
        print(f"Referenca: {ref} (tipicni razmak {p:.3f} s)" if p else f"Referenca: {ref} (nema podataka)")
    print(f"Rupa > {MIN_GAP_S} s: {len(gaps)} (fini prolaz nad {n_iv} intervala)\n")
    print(f"{'pocetak (Zagreb)':<20} {'trajanje_s':>12} {'ref':>8} {'ocek.':>8}  {'klasa':<15} referenca")
    for r in rows:
        if r[6] != "app_start" or len(rows) <= 60:   # kod dugih popisa ne ispisuj sve restarte
            print(f"{r[2]:<20} {r[3]:>12} {r[4]:>8} {r[5]:>8}  {r[6]:<15} {r[7]}")
    print("\nSazetak po klasi:")
    for cls in ["console_break", "app_start", "logger_stop", "nema_reference", "nejasno"]:
        sel = [r for r in rows if r[6] == cls]
        print(f"  {cls:<14} broj: {len(sel):>5}   ukupno: {sum(r[3] for r in sel) / 60:10.1f} min")
    print(f"\nVrijeme: pronalazenje {t1 - t0:.2f} s, razvrstavanje {t2 - t1:.2f} s, "
          f"ukupno {t2 - t0:.2f} s ({N_QUERIES} upita, ukljucujuci ~0,14 s pokretanja po upitu)")
    print("Spremljeno u rupe_v2.csv")


if __name__ == "__main__":
    main()
