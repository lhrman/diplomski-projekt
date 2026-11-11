#!/usr/bin/env python3
"""Usporeduje rupe koje nade tocna metoda (elapsed nad svim zapisima)
i brza metoda v2 (grubo + fino) te ispisuje razlike. Samo cita.

Pokretanje:  python3 compare_gaps.py
(treba benchmark.py u istoj mapi; traje ~1 min zbog tocne metode)
"""
import benchmark as b

START, STOP = b.RANGES["sve"]


def exact():
    flux = b.STRATEGIES["rupe: elapsed nad sirovim, > 2 s (usporedba)"] \
        .replace("{start}", START).replace("{stop}", STOP)
    raw, err = b.raw_query(flux)
    if err:
        raise SystemExit(err)
    return {(r["_time"], int(r["elapsed"])) for r in b.data_rows(raw)}


def fast():
    cands = []
    for off in (0, b.V2_WIN_S // 2):
        counts, err = b.coarse_counts(START, STOP, off)
        if err:
            raise SystemExit(err)
        cands += b.candidates(counts)
    gaps, _, err = b.fine_gaps(cands, START, STOP)
    if err:
        raise SystemExit(err)
    return {(t, int(e)) for t, e in gaps}


def main():
    e, f = exact(), fast()
    print(f"tocna metoda: {len(e)} rupa, v2: {len(f)} rupa\n")
    only_e = sorted(e - f)
    only_f = sorted(f - e)
    print("Samo u tocnoj metodi (v2 ih je propustio ili izmjerio drukcije):")
    for t, ms in only_e:
        print(f"  kraj rupe {t}   trajanje {ms / 1000:.3f} s")
    print("\nSamo u v2:")
    for t, ms in only_f:
        print(f"  kraj rupe {t}   trajanje {ms / 1000:.3f} s")
    if not only_e and not only_f:
        print("  (nema razlika)")


if __name__ == "__main__":
    main()