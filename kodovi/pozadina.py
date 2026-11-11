#!/usr/bin/env python3
"""Pozadinska analiza svih zapisa (zapis po zapis). Samo cita iz InfluxDB-a.

Za SIGNAL racuna razmak izmedu SVAKA DVA uzastopna zapisa, u komadima (CHUNK)
s pauzom, i sve nepravilne razmake (> IRREGULAR_MS) sprema u SQLite (analiza.db).
Kad se ponovno pokrene, nastavlja od zadnjeg obradenog komada (inkrementalno).
Usput mjeri trajanje komada i opterecenje InfluxDB-a (CPU kontejnera).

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
from datetime import datetime, timedelta, timezone

# ---------------- postavke ----------------
CONTAINER = "influxdb"
BUCKET = "ROVD_2026_LOCAL"
SIGNAL = "Thruster Enabled"
START = "2026-04-01T00:00:00Z"       # odakle krece prva obrada
STOP = "2026-07-11T00:00:00Z"        # do kuda (kasnije: "sada")
CHUNK = timedelta(hours=1)           # velicina komada (moze i --chunk 6h)
PAUSE_S = 0.2                        # pauza izmedu komada
IRREGULAR_MS = 300                   # razmak veci od ovoga se sprema
DB_FILE = "analiza.db"


# ---------------- pomocne funkcije ----------------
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


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def parse_chunk(arg):
    n, unit = int(arg[:-1]), arg[-1]
    return {"h": timedelta(hours=n), "d": timedelta(days=n), "m": timedelta(minutes=n)}[unit]


def open_db(reset=False):
    db = sqlite3.connect(DB_FILE)
    if reset:
        db.execute("DROP TABLE IF EXISTS gaps")
        db.execute("DROP TABLE IF EXISTS progress")
    db.execute("""CREATE TABLE IF NOT EXISTS gaps (
        signal TEXT, start_utc TEXT, end_utc TEXT, gap_ms INTEGER,
        PRIMARY KEY (signal, end_utc))""")
    db.execute("""CREATE TABLE IF NOT EXISTS progress (
        signal TEXT PRIMARY KEY, done_until TEXT, last_record TEXT)""")
    db.commit()
    return db


def load_progress(db):
    row = db.execute("SELECT done_until, last_record FROM progress WHERE signal = ?",
                     (SIGNAL,)).fetchone()
    if not row:
        return None, None
    return ts(row[0]), (ts(row[1]) if row[1] else None)


def save_progress(db, done_until, last_record):
    db.execute("INSERT OR REPLACE INTO progress VALUES (?, ?, ?)",
               (SIGNAL, iso(done_until), iso(last_record) if last_record else None))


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


# ---------------- 1. upit za jedan komad ----------------
def chunk_query(a, b):
    """Samo vremena zapisa signala u [a, b), sve serije zajedno, poredano po vremenu."""
    return f'''from(bucket: "{BUCKET}")
  |> range(start: {iso(a)}, stop: {iso(b)})
  |> filter(fn: (r) => r._measurement == "{SIGNAL}" and r._field == "Value")
  |> keep(columns: ["_time"])
  |> group()
  |> sort(columns: ["_time"])'''


# ---------------- 2. razmaci unutar komada ----------------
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


# ---------------- 3. glavna petlja ----------------
def run(db):
    done_until, prev_last = load_progress(db)
    a = done_until or ts(START)
    stop = ts(STOP)
    if a >= stop:
        print("Sve je vec obradeno.")
        return

    cpu = CpuSampler()
    cpu.start()
    chunk_times, n_records, n_gaps = [], 0, 0
    t_total = time.perf_counter()

    while a < stop:
        b = min(a + CHUNK, stop)
        t0 = time.perf_counter()
        times = [ts(r["_time"]) for r in query(chunk_query(a, b))]
        t_query = time.perf_counter() - t0

        gaps = find_irregular(times, prev_last)
        db.executemany("INSERT OR IGNORE INTO gaps VALUES (?, ?, ?, ?)",
                       [(SIGNAL, iso(g1), iso(g2), ms) for g1, g2, ms in gaps])
        if times:
            prev_last = times[-1]
        save_progress(db, b, prev_last)
        db.commit()

        chunk_times.append((time.perf_counter() - t0, t_query, a, len(times)))
        n_records += len(times)
        n_gaps += len(gaps)
        print(f"\r{iso(b)[:16]}  komada: {len(chunk_times)}  zapisa: {n_records}  razmaka: {n_gaps}",
              end="", file=sys.stderr)
        a = b
        time.sleep(PAUSE_S)

    total = time.perf_counter() - t_total
    cpu.stop_flag = True
    print(file=sys.stderr)

    durs = [c[0] for c in chunk_times]
    slow = max(chunk_times, key=lambda c: c[0])
    work = sum(durs)
    print(f"Signal: {SIGNAL}, velicina komada: {CHUNK}, prag: > {IRREGULAR_MS} ms")
    print(f"Obradeno: {chunk_times[0][2]:%Y-%m-%d %H:%M} - {stop:%Y-%m-%d %H:%M} UTC")
    print(f"Komada: {len(chunk_times)}, zapisa: {n_records:,}, novih nepravilnih razmaka: {n_gaps}")
    print(f"Ukupno vrijeme: {total:.1f} s (od toga pauze {len(chunk_times) * PAUSE_S:.1f} s)")
    print(f"Komad: prosjek {statistics.mean(durs):.2f} s, medijan {statistics.median(durs):.2f} s, "
          f"najsporiji {slow[0]:.2f} s ({slow[2]:%Y-%m-%d %H:%M}, {slow[3]} zapisa)")
    if work:
        print(f"Brzina: {n_records / work:,.0f} zapisa/s (bez pauza)")
        data_span = (stop - chunk_times[0][2]).total_seconds()
        print(f"Omjer: {data_span / work:,.0f} s podataka obradeno u 1 s rada")
    if cpu.samples:
        print(f"CPU InfluxDB-a za vrijeme obrade: prosjek {statistics.mean(cpu.samples):.0f} %, "
              f"najvise {max(cpu.samples):.0f} % ({len(cpu.samples)} ocitanja; 100 % = jedna jezgra)")

    # 4. provjera: rupe > 2 s, usporedi s rupe_v2.csv (408)
    n2 = db.execute("SELECT COUNT(*) FROM gaps WHERE signal = ? AND gap_ms > 2000", (SIGNAL,)).fetchone()[0]
    print(f"\nProvjera: razmaka > 2 s u bazi rezultata: {n2} (grubo pa fino: 408 za cijelu povijest)")
    print("Raspodjela svih spremljenih razmaka:")
    for lo, hi in [(300, 500), (500, 1000), (1000, 2000), (2000, 10000), (10000, 10**12)]:
        c = db.execute("SELECT COUNT(*) FROM gaps WHERE signal = ? AND gap_ms > ? AND gap_ms <= ?",
                       (SIGNAL, lo, hi)).fetchone()[0]
        label = f"{lo / 1000:g}-{hi / 1000:g} s" if hi < 10**12 else f"> {lo / 1000:g} s"
        print(f"  {label:<12} {c}")


if __name__ == "__main__":
    if "--chunk" in sys.argv:
        CHUNK = parse_chunk(sys.argv[sys.argv.index("--chunk") + 1])
    db = open_db(reset="--reset" in sys.argv)
    run(db)