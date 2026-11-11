"""Ucitavanje config.toml i zajednicke pomocne funkcije za vrijeme."""
import tomllib
from datetime import datetime, timedelta, timezone
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
CONFIG_FILE = APP_DIR / "config.toml"


def load(path=CONFIG_FILE):
    with open(path, "rb") as f:
        return tomllib.load(f)


def parse_duration(s):
    """'30m', '1h', '1d' -> timedelta."""
    n, unit = int(s[:-1]), s[-1]
    units = {"m": timedelta(minutes=n), "h": timedelta(hours=n), "d": timedelta(days=n)}
    if unit not in units:
        raise ValueError(f"Nepoznata jedinica trajanja: {s!r} (koristi m, h ili d)")
    return units[unit]


def ts(s):
    """ISO string -> datetime (UTC). Prihvaca i 'now'."""
    if s == "now":
        return datetime.now(timezone.utc)
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def iso(d):
    """datetime -> ISO string u jednom formatu (bitno: SQLite usporeduje stringove)."""
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
