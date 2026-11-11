#!/usr/bin/env python3
import csv
import io
import re
import subprocess
import sys
import time

CONTAINER = "influxdb"
BUCKET = "ROVD_2026_LOCAL"
START = "2020-01-01T00:00:00Z"
PAUSE_S = 0.2  # pauza izmedu upita da baza ne bude opterecena

KEYWORDS = r"(?i)depth|dive|deep|console|comm|connect|link|status|alive|watchdog|heartbeat|timeout|scenario|session|mode|altitude|heading"


def q(flux):
    res = subprocess.run(["docker", "exec", CONTAINER, "influx", "query", "--raw", flux],
                         capture_output=True, text=True)
    time.sleep(PAUSE_S)
    if res.returncode != 0:
        return None, res.stderr.strip()
    rows, header = [], None
    for row in csv.reader(io.StringIO(res.stdout)):
        if not row or row[0].startswith("#"):
            continue
        if "result" in row and "table" in row:
            header = row
            continue
        if header and len(row) == len(header):
            rows.append(dict(zip(header, row)))
    return rows, None


def esc(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def main():
    out = []

    def p(line=""):
        print(line)
        out.append(line)

    rows, err = q(f'''import "influxdata/influxdb/schema"
schema.measurements(bucket: "{BUCKET}", start: {START})''')
    if rows is None:
        sys.exit("Greska: " + err)
    all_m = sorted(r["_value"] for r in rows)
    matched = [m for m in all_m if re.search(KEYWORDS, m)]
    p(f"Ukupno measurementa: {len(all_m)}; relevantnih po kljucnim rijecima: {len(matched)}")
    p("=" * 80)

    for m in matched:
        me = esc(m)
        p(f"\n### {m}")
        fields, _ = q(f'''import "influxdata/influxdb/schema"
schema.measurementFieldKeys(bucket: "{BUCKET}", measurement: "{me}", start: {START})''')
        tags, _ = q(f'''import "influxdata/influxdb/schema"
schema.measurementTagKeys(bucket: "{BUCKET}", measurement: "{me}", start: {START})''')
        fl = [r["_value"] for r in (fields or [])]
        tg = [r["_value"] for r in (tags or []) if not r["_value"].startswith("_")]
        p(f"  polja: {fl}")
        p(f"  tagovi: {tg}")
        for t in tg:
            vals, _ = q(f'''import "influxdata/influxdb/schema"
schema.measurementTagValues(bucket: "{BUCKET}", measurement: "{me}", tag: "{esc(t)}", start: {START})''')
            v = [r["_value"] for r in (vals or [])]
            p(f"    {t} = {v[:15]}{' ...' if len(v) > 15 else ''}")
        for f in fl:
            base = f'from(bucket: "{BUCKET}") |> range(start: {START}) |> filter(fn: (r) => r._measurement == "{me}" and r._field == "{esc(f)}")'
            first, _ = q(base + ' |> first() |> group() |> sort(columns: ["_time"]) |> limit(n: 1)')
            last, _ = q(base + ' |> last() |> group() |> sort(columns: ["_time"], desc: true) |> limit(n: 1)')
            if first and last:
                fv = first[0].get("_value", "")[:60]
                lv = last[0].get("_value", "")[:60]
                p(f"  [{f}] od {first[0]['_time']} do {last[0]['_time']} | prva vrijednost: {fv!r} | zadnja: {lv!r}")
            else:
                p(f"  [{f}] nema podataka")

    with open("discover_result.txt", "w") as fh:
        fh.write("\n".join(out) + "\n")
    print("\nSpremljeno u discover_result.txt")


if __name__ == "__main__":
    main()