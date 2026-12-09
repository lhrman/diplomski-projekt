"""Flask API za ROVD analizu. Cita rezultate iz analiza.db, pokrece pozadina.py.

Endpointi:
  GET  /api/status          radi li analiza, dokle je stigla, broj rupa po klasi
  POST /api/run             pokreni pozadinsku analizu (samo novi podaci + razvrstavanje)
  GET  /api/config          postavke iz config.toml (za stranicu Postavke)
  GET  /api/classes         popis klasa rupa
  GET  /api/gaps            tablica rupa s filterima, sortiranjem i paginacijom
  GET  /api/gaps/summary    broj i trajanje rupa po danu ili mjesecu (za grafove)
  GET  /api/gaps/compare    zadnji mjesec s podacima u odnosu na mjesec prije
  GET  /api/summary         kartice, broj po klasama, raspodjela po trajanju, broj po mjesecima
  GET  /api/data            broj zapisa u sekundi oko jedne rupe (iz InfluxDB-a);
                            /api/detail je isti endpoint pod starim imenom
  GET  /api/dives/summary   kartice i mjesecni graf dubokih zarona
  GET  /api/dives           tablica dubokih zarona s filterima, sortiranjem i paginacijom
  GET  /api/dives/profile   dubina kroz vrijeme za jedan zaron (iz InfluxDB-a, prorijedeno)

Zajednicki filteri za /api/gaps*: signal, klasa (vise odvojeno zarezom; "none" = nerazvrstane),
od, do (ISO vrijeme, UTC; filtrira po pocetku rupe), min_ms, max_ms, min_s (sekunde).
"""
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone

from flask import Flask, jsonify, request, send_from_directory

import config
import pozadina
from config import iso, ts

CFG = pozadina.CFG
DB_FILE = pozadina.DB_FILE

app = Flask(__name__, static_folder=str(config.APP_DIR / "static"))
analysis_proc = None          # pokrenuta pozadinska analiza

pozadina.open_db().close()    # stvori/nadogradi shemu baze (npr. dodaj stupac klasa)


class BadRequest(ValueError):
    pass


@app.errorhandler(BadRequest)
def bad_request(e):
    return jsonify({"error": str(e)}), 400


@app.errorhandler(pozadina.InfluxError)
def influx_error(e):
    return jsonify({"error": str(e)}), 502


def connect():
    # open_db napravi tablice ako ih nema (npr. nakon brisanja analiza.db)
    con = pozadina.open_db()
    con.row_factory = sqlite3.Row          # retci kao rjecnici (po imenu stupca)
    return con


def arg_int(name, default=None, lo=None, hi=None):
    v = request.args.get(name)
    if v in (None, ""):
        return default
    try:
        v = int(v)
    except ValueError:
        raise BadRequest(f"'{name}' mora biti cijeli broj")
    if lo is not None and v < lo or hi is not None and v > hi:
        raise BadRequest(f"'{name}' mora biti u rasponu [{lo}, {hi}]")
    return v


def arg_float(name, default=None, lo=None):
    v = request.args.get(name)
    if v in (None, ""):
        return default
    try:
        v = float(v)
    except ValueError:
        raise BadRequest(f"'{name}' mora biti broj")
    if lo is not None and v < lo:
        raise BadRequest(f"'{name}' mora biti >= {lo}")
    return v


def arg_time(name):
    v = request.args.get(name)
    if v in (None, ""):
        return None
    try:
        return ts(v)
    except ValueError:
        raise BadRequest(f"'{name}' nije ispravno ISO vrijeme")


def gap_filter():
    """WHERE dio i parametri iz zajednickih filtera."""
    where = ["signal = ?"]
    params = [request.args.get("signal", pozadina.SIGNAL)]
    klasa = [k for k in request.args.get("klasa", "").split(",") if k]
    if klasa:
        named = [k for k in klasa if k != "none"]
        parts = []
        if named:
            parts.append(f"klasa IN ({','.join('?' * len(named))})")
            params += named
        if "none" in klasa:
            parts.append("klasa IS NULL")
        where.append("(" + " OR ".join(parts) + ")")
    od, do = arg_time("od"), arg_time("do")
    if od:
        where.append("start_utc >= ?")
        params.append(iso(od))
    if do:
        where.append("start_utc < ?")
        params.append(iso(do))
    min_ms, max_ms = arg_int("min_ms", lo=0), arg_int("max_ms", lo=0)
    min_s = arg_float("min_s", lo=0)               # isto kao min_ms, ali u sekundama
    if min_s is not None:
        min_ms = max(min_ms or 0, int(round(min_s * 1000)))
    if min_ms is not None:
        where.append("gap_ms >= ?")
        params.append(min_ms)
    if max_ms is not None:
        where.append("gap_ms <= ?")
        params.append(max_ms)
    return " AND ".join(where), params


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/status")
def status():
    """Radi li analiza, dokle je stigla i koliko je rupa po klasi."""
    running = analysis_proc is not None and analysis_proc.poll() is None
    start, stop = ts(pozadina.START), ts(pozadina.STOP)
    span = (stop - start).total_seconds() or 1
    con = connect()
    progress = []
    for r in con.execute("SELECT signal, done_until FROM progress"):
        pct = 100 * (ts(r["done_until"]) - start).total_seconds() / span
        progress.append({"signal": r["signal"], "done_until": r["done_until"],
                         "percent": round(max(0, min(pct, 100)), 1)})
    counts = [dict(r) for r in con.execute(
        """SELECT klasa, COUNT(*) AS count, SUM(gap_ms) AS total_ms FROM gaps
           WHERE signal = ? GROUP BY klasa""", (pozadina.SIGNAL,))]
    n_dives, n_deep = con.execute(
        "SELECT COUNT(*), COALESCE(SUM(duboki), 0) FROM dives").fetchone()
    con.close()
    return jsonify({
        "running": running,
        "gap_signal": pozadina.SIGNAL,            # koji redak u progress je za rupe
        "depth_signal": pozadina.DEPTH,           # ... a koji za zarone
        "progress": progress,                     # dokle je stigla obrada, po signalu
        "counts": counts,                         # broj rupa po klasi (klasa null = nerazvrstano)
        "dives": {"total": n_dives, "deep": n_deep},
        "thresholds": {"dive_start_m": pozadina.DIVE_START_M, "deep_m": pozadina.DEEP_M},
    })


@app.post("/api/run")
def run_analysis():
    """Pokreni pozadina.py (pronadi nove rupe i razvrstaj nerazvrstane)."""
    global analysis_proc
    if analysis_proc is not None and analysis_proc.poll() is None:
        return jsonify({"started": False, "reason": "analiza vec radi"}), 409
    analysis_proc = subprocess.Popen([sys.executable, "pozadina.py"], cwd=config.APP_DIR,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return jsonify({"started": True})


@app.get("/api/config")
def get_config():
    return jsonify(CFG)


@app.get("/api/classes")
def classes():
    return jsonify(CFG.get("klase", []))


SORT_COLUMNS = {"start_utc", "end_utc", "gap_ms", "klasa"}


@app.get("/api/gaps")
def gaps():
    """Rupe iz analiza.db: filteri + sortiranje + paginacija."""
    where, params = gap_filter()
    sort = request.args.get("sort", "start_utc")
    if sort not in SORT_COLUMNS:
        raise BadRequest(f"'sort' mora biti jedno od: {', '.join(sorted(SORT_COLUMNS))}")
    order = "DESC" if request.args.get("order", "asc").lower() == "desc" else "ASC"
    limit = arg_int("limit", 100, 1, 1000)
    offset = arg_int("offset", 0, 0)
    con = connect()
    total, total_ms = con.execute(f"SELECT COUNT(*), COALESCE(SUM(gap_ms), 0) FROM gaps WHERE {where}",
                                  params).fetchone()
    rows = con.execute(f"""SELECT start_utc, end_utc, gap_ms, klasa, ref_zapisa, ref_ocekivano
                           FROM gaps WHERE {where}
                           ORDER BY {sort} {order}, start_utc LIMIT ? OFFSET ?""",
                       params + [limit, offset]).fetchall()
    con.close()
    return jsonify({"total": total, "total_ms": total_ms, "limit": limit, "offset": offset,
                    "rows": [dict(r) for r in rows]})


@app.get("/api/gaps/summary")
def gaps_summary():
    """Broj i ukupno trajanje rupa po danu ili mjesecu (UTC), razdvojeno po klasi."""
    group = request.args.get("group", "day")
    if group not in ("day", "month"):
        raise BadRequest("'group' mora biti 'day' ili 'month'")
    n = 10 if group == "day" else 7               # 'YYYY-MM-DD' ili 'YYYY-MM'
    where, params = gap_filter()
    con = connect()
    rows = con.execute(f"""SELECT substr(start_utc, 1, {n}) AS period, klasa,
                                  COUNT(*) AS count, SUM(gap_ms) AS total_ms
                           FROM gaps WHERE {where}
                           GROUP BY period, klasa ORDER BY period""", params).fetchall()
    con.close()
    return jsonify([dict(r) for r in rows])


def month_stats(con, where, params, month):
    n, total_ms = con.execute(f"""SELECT COUNT(*), COALESCE(SUM(gap_ms), 0) FROM gaps
                                  WHERE {where} AND substr(start_utc, 1, 7) = ?""",
                              params + [month]).fetchone()
    return {"month": month, "count": n, "total_ms": total_ms}


@app.get("/api/gaps/compare")
def gaps_compare():
    """Zadnji mjesec s podacima i mjesec prije njega (za karticu 'ovaj mjesec / prosli')."""
    where, params = gap_filter()
    con = connect()
    last = con.execute(f"SELECT MAX(substr(start_utc, 1, 7)) FROM gaps WHERE {where}",
                       params).fetchone()[0]
    if not last:
        con.close()
        return jsonify({"current": None, "previous": None, "change_percent": None})
    y, m = map(int, last.split("-"))
    prev = f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"
    cur, prv = month_stats(con, where, params, last), month_stats(con, where, params, prev)
    con.close()
    change = (round(100 * (cur["count"] - prv["count"]) / prv["count"], 1)
              if prv["count"] else None)
    return jsonify({"current": cur, "previous": prv, "change_percent": change})


def previous_month(month):
    y, m = map(int, month.split("-"))
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


@app.get("/api/summary")
def summary():
    """Sve za kartice i mjesecni graf jedne stranice analize.
    focus (zadano console_break) je klasa za koju se racunaju kartice;
    broj po klasama i po mjesecima ukljucuje sve klase."""
    signal = request.args.get("signal", pozadina.SIGNAL)
    focus = request.args.get("klasa", "console_break")
    con = connect()

    by_class = [dict(r) for r in con.execute(
        """SELECT klasa, COUNT(*) AS count, COALESCE(SUM(gap_ms), 0) AS total_ms
           FROM gaps WHERE signal = ? GROUP BY klasa ORDER BY count DESC""", (signal,))]
    total_gaps = sum(c["count"] for c in by_class)

    count, total_ms, max_ms, avg_ms = con.execute(
        """SELECT COUNT(*), COALESCE(SUM(gap_ms), 0), MAX(gap_ms), AVG(gap_ms)
           FROM gaps WHERE signal = ? AND klasa = ?""", (signal, focus)).fetchone()

    # raspodjela po trajanju; granice su u config.toml ([sucelje] duration_bins_s)
    edges = [int(s * 1000) for s in CFG["sucelje"]["duration_bins_s"]]
    bounds = [0] + edges + [None]
    bins = []
    for lo, hi in zip(bounds, bounds[1:]):
        q = "SELECT COUNT(*) FROM gaps WHERE signal = ? AND klasa = ? AND gap_ms >= ?"
        p = [signal, focus, lo]
        if hi is not None:
            q += " AND gap_ms < ?"
            p.append(hi)
        bins.append({"min_ms": lo, "max_ms": hi, "count": con.execute(q, p).fetchone()[0]})

    # ovaj mjesec (zadnji s podacima) u odnosu na prosli
    where, params = "signal = ? AND klasa = ?", [signal, focus]
    last = con.execute(f"SELECT MAX(substr(start_utc, 1, 7)) FROM gaps WHERE {where}",
                       params).fetchone()[0]
    compare = None
    if last:
        cur = month_stats(con, where, params, last)
        prv = month_stats(con, where, params, previous_month(last))
        change = (round(100 * (cur["count"] - prv["count"]) / prv["count"], 1)
                  if prv["count"] else None)
        compare = {"current": cur, "previous": prv, "change_percent": change}

    monthly = [dict(r) for r in con.execute(
        """SELECT substr(start_utc, 1, 7) AS month, klasa, COUNT(*) AS count
           FROM gaps WHERE signal = ? GROUP BY month, klasa ORDER BY month""", (signal,))]
    con.close()

    return jsonify({
        "signal": signal,
        "focus": focus,
        "total_gaps": total_gaps,
        "count": count,
        "total_ms": total_ms,
        "max_ms": max_ms,
        "avg_ms": round(avg_ms) if avg_ms is not None else None,
        "compare": compare,
        "duration_bins": bins,
        "by_class": by_class,
        "monthly": monthly,
    })


def flux_str(s):
    """Siguran string literal za Flux (ime signala dolazi iz zahtjeva)."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def per_second_counts(measurement, a, b):
    rows = pozadina.query(f'''from(bucket: {flux_str(pozadina.BUCKET)})
  |> range(start: {iso(a)}, stop: {iso(b)})
  |> filter(fn: (r) => r._measurement == {flux_str(measurement)} and r._field == "Value")
  |> group()
  |> aggregateWindow(every: 1s, fn: count, createEmpty: true)
  |> keep(columns: ["_time", "_value"])''')
    return [{"t": r["_time"], "n": int(r["_value"] or 0)} for r in rows]


@app.get("/api/data")
@app.get("/api/detail")
def detail():
    """Broj zapisa u sekundi za signal i referencu oko rupe [start, end] +- padding."""
    start, end = arg_time("start"), arg_time("end")
    if not start or not end or end < start:
        raise BadRequest("potrebni su 'start' i 'end' (ISO, end >= start)")
    ui = CFG["sucelje"]
    pad = timedelta(seconds=arg_int("pad_s", ui["detail_padding_s"], 0, ui["detail_max_window_s"]))
    a, b = start - pad, end + pad
    if (b - a).total_seconds() > ui["detail_max_window_s"]:
        raise BadRequest(f"Rupa je preduga za detaljni prikaz (prozor veći od {ui['detail_max_window_s']} s).")
    signal = request.args.get("signal", pozadina.SIGNAL)
    reference = pozadina.REFERENCE
    return jsonify({
        "from": iso(a), "to": iso(b),
        "signal": {"name": signal, "points": per_second_counts(signal, a, b)},
        "reference": {"name": reference, "points": per_second_counts(reference, a, b)},
    })


# ---------------- duboki zaroni ----------------
# Zaroni su u tablici dives (pozadina.py): start_utc i end_utc su minute (pocetak zadnje
# minute), trajanje_min je broj minuta, vrh_m najveca dubina, duboki = vrh > deep_m.
DIVE_SORT = {"start_utc", "end_utc", "trajanje_min", "vrh_m"}

# broj prekida konzole unutar zarona (end_utc je pocetak zadnje minute, pa + 1 min)
DIVE_BREAKS = """(SELECT COUNT(*) FROM gaps g WHERE g.signal = ? AND g.klasa = 'console_break'
    AND g.start_utc >= d.start_utc
    AND g.start_utc < strftime('%Y-%m-%dT%H:%M:%S.000000Z', d.end_utc, '+1 minute'))"""


def dive_filter():
    """WHERE za duboke zarone: od, do (po pocetku), min_s (najkrace trajanje u sekundama)."""
    where, params = ["duboki = 1"], []
    od, do = arg_time("od"), arg_time("do")
    if od:
        where.append("start_utc >= ?")
        params.append(iso(od))
    if do:
        where.append("start_utc < ?")
        params.append(iso(do))
    min_s = arg_float("min_s", lo=0)
    if min_s:
        where.append("trajanje_min * 60 >= ?")
        params.append(min_s)
    return " AND ".join(where), params


@app.get("/api/dives/summary")
def dives_summary():
    """Kartice (broj, ukupno, najdulji, prosjek, najdublji) i broj po mjesecima."""
    where, params = dive_filter()
    con = connect()
    count, total_min, avg_min = con.execute(
        f"""SELECT COUNT(*), COALESCE(SUM(trajanje_min), 0), AVG(trajanje_min)
            FROM dives WHERE {where}""", params).fetchone()
    cols = "start_utc, end_utc, trajanje_min, vrh_m"
    longest = con.execute(f"""SELECT {cols} FROM dives WHERE {where}
                              ORDER BY trajanje_min DESC, start_utc LIMIT 1""", params).fetchone()
    deepest = con.execute(f"""SELECT {cols} FROM dives WHERE {where}
                              ORDER BY vrh_m DESC, start_utc LIMIT 1""", params).fetchone()
    monthly = [dict(r) for r in con.execute(
        f"""SELECT substr(start_utc, 1, 7) AS month, COUNT(*) AS count,
                   SUM(trajanje_min) AS total_min
            FROM dives WHERE {where} GROUP BY month ORDER BY month""", params)]
    con.close()
    return jsonify({
        "count": count,
        "total_min": total_min,
        "avg_min": round(avg_min, 1) if avg_min is not None else None,
        "longest": dict(longest) if longest else None,
        "deepest": dict(deepest) if deepest else None,
        "monthly": monthly,
        "thresholds": {"dive_start_m": pozadina.DIVE_START_M, "deep_m": pozadina.DEEP_M},
    })


@app.get("/api/dives")
def dives():
    """Duboki zaroni iz analiza.db: filteri + sortiranje + paginacija.
    prekidi = broj prekida konzole (console_break) koji su poceli tijekom zarona."""
    where, params = dive_filter()
    sort = request.args.get("sort", "start_utc")
    if sort not in DIVE_SORT:
        raise BadRequest(f"'sort' mora biti jedno od: {', '.join(sorted(DIVE_SORT))}")
    order = "DESC" if request.args.get("order", "asc").lower() == "desc" else "ASC"
    limit = arg_int("limit", 100, 1, 1000)
    offset = arg_int("offset", 0, 0)
    con = connect()
    total = con.execute(f"SELECT COUNT(*) FROM dives WHERE {where}", params).fetchone()[0]
    rows = con.execute(f"""SELECT d.start_utc, d.end_utc, d.trajanje_min, d.vrh_m,
                                  {DIVE_BREAKS} AS prekidi
                           FROM dives d WHERE {where}
                           ORDER BY {sort} {order}, start_utc LIMIT ? OFFSET ?""",
                       [pozadina.SIGNAL] + params + [limit, offset]).fetchall()
    con.close()
    return jsonify({"total": total, "limit": limit, "offset": offset,
                    "rows": [dict(r) for r in rows]})


@app.get("/api/dives/profile")
def dive_profile():
    """Dubina kroz vrijeme za zaron [start, end] +- padding, najvise ~max_points tocaka
    (aggregateWindow s max, kao u detekciji). Uz to prekidi konzole u tom prozoru."""
    start, end = arg_time("start"), arg_time("end")
    if not start or not end or end < start:
        raise BadRequest("potrebni su 'start' i 'end' (ISO, end >= start)")
    ui = CFG["sucelje"]
    pad = timedelta(seconds=ui["dive_profile_padding_s"])
    a, b = start - pad, end + timedelta(minutes=1) + pad
    span = (b - a).total_seconds()
    every = max(1, -(-int(span) // ui["dive_profile_points"]))     # sekunde, zaokruzeno gore
    rows = pozadina.query(f'''from(bucket: {flux_str(pozadina.BUCKET)})
  |> range(start: {iso(a)}, stop: {iso(b)})
  |> filter(fn: (r) => r._measurement == {flux_str(pozadina.DEPTH)} and r._field == "Value")
  |> group()
  |> aggregateWindow(every: {every}s, fn: max, createEmpty: false)
  |> keep(columns: ["_time", "_value"])''')
    points = [{"t": r["_time"], "d": round(float(r["_value"]), 2)} for r in rows]
    con = connect()
    breaks = [dict(r) for r in con.execute(
        """SELECT start_utc, end_utc, gap_ms FROM gaps
           WHERE signal = ? AND klasa = 'console_break' AND end_utc > ? AND start_utc < ?
           ORDER BY start_utc""", (pozadina.SIGNAL, iso(a), iso(b)))]
    con.close()
    return jsonify({"from": iso(a), "to": iso(b), "every_s": every,
                    "points": points, "breaks": breaks})


if __name__ == "__main__":
    app.run(port=5000, debug=True)
