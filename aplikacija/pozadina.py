#!/usr/bin/env python3
"""Pozadinska analiza svih zapisa (zapis po zapis). Samo cita iz InfluxDB-a.

1. PRONALAZENJE: za SIGNAL racuna razmak izmedu SVAKA DVA uzastopna zapisa,
   u komadima (CHUNK) s pauzom, i sve nepravilne razmake (> IRREGULAR_MS)
   sprema u SQLite (analiza.db) s klasa = NULL (jos nerazvrstano).
2. RAZVRSTAVANJE: za sve rupe s klasa = NULL u paketima broji zapise reference
   (KeepAlive Flag) prije, unutar i poslije rupe i provjerava pokretanje
   aplikacije (Management), pa upise klasu:
     app_start       rupa zavrsava pokretanjem aplikacije
     nema_reference  referenca nije radila prije ili poslije rupe
     logger_stop     ni referenca nema zapisa unutar rupe (stao logger)
     console_break   referenca se normalno zapisuje (prekid komunikacije s konzolom)
     nejasno         referenca ima zapisa, ali manje od pola ocekivanog
3. ZARONI: najveca dubina (DEPTH) po minuti, u komadima (DIVE_CHUNK). Zaron je
   neprekinuti niz minuta s max > DIVE_START_M (rupa u podacima prekida niz),
   koji traje barem DIVE_MIN_MIN minuta. Duboki zaron: vrh > DEEP_M.
   Sprema se u tablicu dives.

Kad se ponovno pokrene, nastavlja od zadnjeg obradenog komada i razvrstava
samo nove rupe (inkrementalno). Postavke su u config.toml.

Pokretanje:
  python3 pozadina.py                    nastavi gdje je stalo
  python3 pozadina.py --reset            obrisi rezultate i kreni ispocetka
  python3 pozadina.py --reset --chunk 6h velicina komada: npr. 1h, 6h, 1d
"""
import csv
import io
import sqlite3
import statistics
import subprocess
import sys
import threading
import time
from datetime import timedelta

import config
from config import iso, ts

# ---------------- postavke (iz config.toml) ----------------
CFG = config.load()
CONTAINER = CFG["influx"]["container"]
BUCKET = CFG["influx"]["bucket"]
SIGNAL = CFG["rupe"]["signal"]
REFERENCE = CFG["razvrstavanje"]["reference"]
START = CFG["obrada"]["start"]
STOP = CFG["obrada"]["stop"]
CHUNK = config.parse_duration(CFG["obrada"]["chunk"])
PAUSE_S = CFG["obrada"]["pause_s"]
IRREGULAR_MS = CFG["rupe"]["irregular_ms"]
DB_FILE = config.APP_DIR / CFG["obrada"]["database"]

# razvrstavanje
REF_AROUND_S = CFG["razvrstavanje"]["ref_around_s"]
START_TOL_S = CFG["razvrstavanje"]["start_tol_s"]
REF_OK_FRACTION = CFG["razvrstavanje"]["ref_ok_fraction"]
CLASSIFY_BATCH = CFG["razvrstavanje"]["classify_batch"]
START_MEASUREMENT = CFG["razvrstavanje"]["start_measurement"]
START_FIELD = CFG["razvrstavanje"]["start_field"]

#dubinski zaroni
DEPTH = CFG["zaroni"]["depth"]
DIVE_START_M = CFG["zaroni"]["dive_start_m"]
DIVE_MIN_MIN = CFG["zaroni"]["dive_min_min"]
DEEP_M = CFG["zaroni"]["deep_m"]
DIVE_CHUNK = config.parse_duration(CFG["zaroni"]["dive_chunk"])


class InfluxError(RuntimeError):
    pass

# ---------------- pomocne funkcije ----------------
def query(flux):
    res = subprocess.run(["docker", "exec", CONTAINER, "influx", "query", "--raw", flux],
                         capture_output=True, text=True)
    if res.returncode != 0:
        # iznimka umjesto sys.exit, da server (koji koristi ovu funkciju) ne padne
        raise InfluxError("Greska u upitu:\n" + res.stderr.strip()[:500])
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

def parse_chunk(arg):
    n, unit = int(arg[:-1]), arg[-1]
    return {"h": timedelta(hours=n), "d": timedelta(days=n), "m": timedelta(minutes=n)}[unit]


def open_db(reset=False):
    """gaps      - pronadeni nepravilni razmaci (+ klasa nakon razvrstavanja)
       progress  - do kojeg trenutka je signal obraden + zadnji zapis (za rub komada)"""
    db = sqlite3.connect(DB_FILE)
    if reset:
        db.execute("DROP TABLE IF EXISTS gaps")
        db.execute("DROP TABLE IF EXISTS progress")
        db.execute("DROP TABLE IF EXISTS dives")
    db.execute("""CREATE TABLE IF NOT EXISTS gaps (
        signal TEXT, start_utc TEXT, end_utc TEXT, gap_ms INTEGER,
        klasa TEXT, ref_zapisa INTEGER, ref_ocekivano INTEGER,
        PRIMARY KEY (signal, end_utc))""")
    db.execute("""CREATE TABLE IF NOT EXISTS progress (
        signal TEXT PRIMARY KEY, done_until TEXT, last_record TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS dives (
        start_utc TEXT PRIMARY KEY, end_utc TEXT, trajanje_min INTEGER,
        vrh_m REAL, duboki INTEGER)""")
    db.commit()
         
    return db

def load_progress(db, signal):
    """Dokle je obrada stigla: (done_until, last_record) ili (None, None) prvi put."""
    row = db.execute("SELECT done_until, last_record FROM progress WHERE signal = ?",
                     (signal,)).fetchone()
    if not row:
        return None, None
    return ts(row[0]), (ts(row[1]) if row[1] else None)


def save_progress(db, signal, done_until, last_record):
    db.execute("INSERT OR REPLACE INTO progress VALUES (?, ?, ?)",
               (signal, iso(done_until), iso(last_record) if last_record else None))


# ---------------- mjerenje opterecenja InfluxDB-a ----------------
class CpuSampler(threading.Thread):
    """U pozadini svakih par sekundi ocita CPU % kontejnera (docker stats)."""
    def __init__(self):
        super().__init__(daemon=True)
        self.samples, self.stop_flag = [], False

    def run(self):
        while not self.stop_flag:
            res = subprocess.run(["docker", "stats", CONTAINER, "--no-stream", "--format", "{{.CPUPerc}}"],
                                 capture_output=True, text=True)
            try:
                self.samples.append(float(res.stdout.strip().rstrip("%")))
            except ValueError:
                pass


# ---------------- 1. pronalazenje ----------------
def chunk_query(a, b):
    """Samo vremena zapisa signala u [a, b), sve serije zajedno, poredano po vremenu."""
    return f'''from(bucket: "{BUCKET}")
  |> range(start: {iso(a)}, stop: {iso(b)})
  |> filter(fn: (r) => r._measurement == "{SIGNAL}" and r._field == "Value")
  |> keep(columns: ["_time"])
  |> group()
  |> sort(columns: ["_time"])'''


def find_irregular(times, prev_last):
    """Razmaci > IRREGULAR_MS izmedu uzastopnih zapisa.
    prev_last (zadnji zapis prethodnog komada) se stavlja ispred, da se uhvati rupa na rubu."""
    if prev_last:
        times = [prev_last] + times
    out = []
    for t1, t2 in zip(times, times[1:]):
        gap_ms = (t2 - t1).total_seconds() * 1000
        if gap_ms > IRREGULAR_MS:
            out.append((t1, t2, int(round(gap_ms))))
    return out


def find_all(db, stats):
    done_until, prev_last = load_progress(db, SIGNAL)
    a = done_until or ts(START)
    stop = ts(STOP)
    while a < stop:
        b = min(a + CHUNK, stop)
        t0 = time.perf_counter()
        times = [ts(r["_time"]) for r in query(chunk_query(a, b))]
        gaps = find_irregular(times, prev_last)
        db.executemany(
            "INSERT OR IGNORE INTO gaps (signal, start_utc, end_utc, gap_ms) VALUES (?, ?, ?, ?)",
            [(SIGNAL, iso(g1), iso(g2), ms) for g1, g2, ms in gaps])
        if times:
            prev_last = times[-1]
        save_progress(db, SIGNAL, b, prev_last)
        db.commit()

        stats["chunks"].append((time.perf_counter() - t0, a, len(times)))
        stats["records"] += len(times)
        stats["gaps"] += len(gaps)
        print(f"\r[1/3] {iso(b)[:16]}  komada: {len(stats['chunks'])}  zapisa: {stats['records']}"
              f"  rupa: {stats['gaps']}", end="", file=sys.stderr)
        a = b
        time.sleep(PAUSE_S)
    print(file=sys.stderr)


# ---------------- 2. razvrstavanje ----------------
def app_starts(a, b):
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {iso(a)}, stop: {iso(b)})
  |> filter(fn: (r) => r._measurement == "{START_MEASUREMENT}" and r._field == "{START_FIELD}")
  |> keep(columns: ["_time"])
  |> group()
  |> unique(column: "_time")''')
    return sorted(ts(r["_time"]) for r in rows)


def ref_counts(batch):
    """Za svaku rupu broj zapisa reference: 30 s prije, unutar (bez rubova) i 30 s poslije.
    Sve rupe iz paketa u jednom upitu (union)."""
    d = timedelta(seconds=REF_AROUND_S)
    subs, inner = [], {}
    for i, (gs, ge) in enumerate(batch):
        edge = timedelta(seconds=min(0.5, (ge - gs).total_seconds() * 0.2))   # rubovi rupe se ne broje
        parts = {"prije": (gs - d, gs), "unutar": (gs + edge, ge - edge), "poslije": (ge, ge + d)}
        inner[i] = (ge - gs - 2 * edge).total_seconds()
        for part, (x, y) in parts.items():
            subs.append(f'''from(bucket: "{BUCKET}") |> range(start: {iso(x)}, stop: {iso(y)})
    |> filter(fn: (r) => r._measurement == "{REFERENCE}" and r._field == "Value")
    |> count() |> group() |> sum() |> set(key: "id", value: "{i}:{part}")''')
    src = subs[0] if len(subs) == 1 else "union(tables: [\n  " + ",\n  ".join(subs) + "\n])"
    counts = {(i, p): 0 for i in range(len(batch)) for p in ("prije", "unutar", "poslije")}
    for r in query(src + '\n  |> keep(columns: ["id", "_value"])'):
        i, p = r["id"].split(":")
        counts[(int(i), p)] += int(r["_value"])
    time.sleep(PAUSE_S)
    return counts, inner


def decide(ge, before, inside, after, inner_s, starts):
    """Klasa rupe iz brojeva reference i pokretanja aplikacije."""
    if any(abs((s - ge).total_seconds()) <= START_TOL_S for s in starts):
        return "app_start", None
    if before == 0 or after == 0:
        return "nema_reference", None
    expected = inner_s * before / REF_AROUND_S           # tempo reference iz 30 s prije rupe
    if inside == 0:
        return "logger_stop", round(expected)
    if inside >= REF_OK_FRACTION * expected:
        return "console_break", round(expected)
    return "nejasno", round(expected)


def classify_all(db, stats):
    """Razvrstaj sve jos nerazvrstane rupe. Rupe blizu kraja obrade (bez 30 s 'poslije')
    ostaju nerazvrstane do sljedeceg pokretanja."""
    done_until, _ = load_progress(db, SIGNAL)
    if not done_until:
        return
    limit = iso(done_until - timedelta(seconds=REF_AROUND_S))
    rows = db.execute("""SELECT start_utc, end_utc FROM gaps
                         WHERE signal = ? AND klasa IS NULL AND end_utc <= ?
                         ORDER BY end_utc""", (SIGNAL, limit)).fetchall()
    if not rows:
        return
    gaps = [(ts(s), ts(e)) for s, e in rows]
    starts = app_starts(gaps[0][1] - timedelta(seconds=START_TOL_S),
                        gaps[-1][1] + timedelta(seconds=START_TOL_S + 1))
    for k in range(0, len(gaps), CLASSIFY_BATCH):
        batch = gaps[k:k + CLASSIFY_BATCH]
        counts, inner = ref_counts(batch)
        for i, (gs, ge) in enumerate(batch):
            before, inside, after = counts[(i, "prije")], counts[(i, "unutar")], counts[(i, "poslije")]
            klasa, expected = decide(ge, before, inside, after, inner[i], starts)
            db.execute("""UPDATE gaps SET klasa = ?, ref_zapisa = ?, ref_ocekivano = ?
                          WHERE signal = ? AND end_utc = ?""",
                       (klasa, inside, expected, SIGNAL, iso(ge)))
        db.commit()
        stats["classified"] += len(batch)
        print(f"\r[2/3] razvrstano: {stats['classified']} / {len(gaps)}", end="", file=sys.stderr)
    print(file=sys.stderr)


# ---------------- 3. zaroni ----------------
def depth_per_minute(a, b):
    """Najveca dubina po minuti u [a, b). Vise serija -> za istu minutu uzmi najvecu."""
    rows = query(f'''from(bucket: "{BUCKET}")
  |> range(start: {iso(a)}, stop: {iso(b)})
  |> filter(fn: (r) => r._measurement == "{DEPTH}" and r._field == "Value")
  |> aggregateWindow(every: 1m, fn: max, createEmpty: false)
  |> keep(columns: ["_time", "_value"])''')
    mx = {}
    for r in rows:
        t, v = ts(r["_time"]), float(r["_value"])
        mx[t] = max(mx.get(t, v), v)
    return mx


def save_dive(db, e, stats):
    """Spremi zavrsenu epizodu ako traje barem DIVE_MIN_MIN minuta."""
    e["min"] = int((e["end"] - e["start"]).total_seconds() // 60) + 1
    if e["min"] < DIVE_MIN_MIN:
        return
    db.execute("INSERT OR REPLACE INTO dives VALUES (?, ?, ?, ?, ?)",
               (iso(e["start"]), iso(e["end"]), e["min"], e["peak"], int(e["peak"] > DEEP_M)))
    stats["dives"] += 1


def find_dives(db, stats):
    """Epizode kao episodes() u dubina_analiza.py, ali u komadima i inkrementalno.
    Zaron koji je jos u tijeku na kraju obrade se ne sprema: progress se postavi na
    njegov pocetak, pa ga sljedece pokretanje procita ispocetka."""
    done_until, _ = load_progress(db, DEPTH)
    a = done_until or ts(START)
    stop = ts(STOP)
    one = timedelta(minutes=1)
    cur = None
    while a < stop:
        b = min(a + DIVE_CHUNK, stop)
        mx = depth_per_minute(a, b)
        for t in sorted(mx):
            if mx[t] > DIVE_START_M:
                if cur and t - cur["end"] <= one:
                    cur["end"] = t
                    cur["peak"] = max(cur["peak"], mx[t])
                else:
                    if cur:
                        save_dive(db, cur, stats)
                    cur = {"start": t, "end": t, "peak": mx[t]}
            elif cur:
                save_dive(db, cur, stats)
                cur = None
        # otvoreni zaron: nastavi od njegovog pocetka (aggregateWindow: _time = kraj minute)
        save_progress(db, DEPTH, (cur["start"] - one) if cur else b, None)
        db.commit()
        print(f"\r[3/3] zaroni: {iso(b)[:10]}  pronadeno: {stats['dives']}", end="", file=sys.stderr)
        a = b
        time.sleep(PAUSE_S)
    print(file=sys.stderr)


# ---------------- glavni program ----------------
def run(db):
    stats = {"chunks": [], "records": 0, "gaps": 0, "classified": 0, "dives": 0}
    cpu = CpuSampler()
    cpu.start()
    t0 = time.perf_counter()
    find_all(db, stats)
    t1 = time.perf_counter()
    classify_all(db, stats)
    t2 = time.perf_counter()
    find_dives(db, stats)
    t3 = time.perf_counter()
    cpu.stop_flag = True

    print(f"Signal: {SIGNAL}, referenca: {REFERENCE}, komad: {CHUNK}, prag: > {IRREGULAR_MS} ms")
    if stats["chunks"]:
        durs = [c[0] for c in stats["chunks"]]
        print(f"Pronalazenje: {t1 - t0:.1f} s, komada: {len(durs)}, zapisa: {stats['records']:,}, "
              f"novih rupa: {stats['gaps']} (komad: medijan {statistics.median(durs):.2f} s, "
              f"najsporiji {max(durs):.2f} s)")
    else:
        print("Pronalazenje: nema novih podataka.")
    print(f"Razvrstavanje: {t2 - t1:.1f} s, razvrstano rupa: {stats['classified']}")
    print(f"Zaroni: {t3 - t2:.1f} s, novih zarona: {stats['dives']} "
          f"(prag {DIVE_START_M} m, najmanje {DIVE_MIN_MIN} min, duboki > {DEEP_M} m)")
    if cpu.samples:
        print(f"CPU InfluxDB-a: prosjek {statistics.mean(cpu.samples):.0f} %, najvise {max(cpu.samples):.0f} % "
              f"(100 % = jedna jezgra)")

    print("\nSve rupe u bazi po klasi (> 2 s / sve):")
    for klasa, n_all, n_2s in db.execute("""SELECT COALESCE(klasa, 'nerazvrstano'), COUNT(*),
                                              SUM(gap_ms > 2000) FROM gaps WHERE signal = ?
                                              GROUP BY klasa ORDER BY COUNT(*) DESC""", (SIGNAL,)):
        print(f"  {klasa:<15} {n_2s:>6} / {n_all}")

    n, n_deep = db.execute("SELECT COUNT(*), COALESCE(SUM(duboki), 0) FROM dives").fetchone()
    print(f"\nSvi zaroni u bazi: {n}, od toga dubokih: {n_deep}")


if __name__ == "__main__":
    if "--chunk" in sys.argv:
        CHUNK = parse_chunk(sys.argv[sys.argv.index("--chunk") + 1])
    db = open_db(reset="--reset" in sys.argv)
    try:
        run(db)
    except InfluxError as e:
        sys.exit(str(e))