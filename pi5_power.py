import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from itertools import pairwise
from math import isfinite
from os import getenv
from pathlib import Path
from subprocess import run
from time import time_ns


HOUR_MS = 3_600_000
HISTORY_MS = 24 * HOUR_MS
ADC_LINE = re.compile(
    r"(?P<rail>[A-Z0-9_]+)_[AV]\s+(?P<kind>current|volt)\(\d+\)\s*=\s*"
    r"(?P<value>[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*[AV]"
)


@dataclass(frozen=True)
class Rail:
    name: str
    amps: float | None
    volts: float

    @property
    def watts(self):
        return None if self.amps is None else self.amps * self.volts


def parse_rails(output):
    channels = {}
    for line in output.splitlines():
        if not line.strip():
            continue
        match = ADC_LINE.fullmatch(line.strip())
        if match is None:
            raise ValueError(f"Unexpected PMIC output: {line.strip()}")
        values = channels.setdefault(match["rail"], {})
        value = float(match["value"])
        if not isfinite(value) or match["kind"] in values:
            raise ValueError(f"Invalid PMIC channel: {line.strip()}")
        values[match["kind"]] = value

    if any("volt" not in values for values in channels.values()):
        raise ValueError("A PMIC current channel has no matching voltage")
    if not any("current" in values for values in channels.values()):
        raise ValueError("No complete PMIC power readings")

    return [
        Rail(name, values.get("current"), values["volt"])
        for name, values in channels.items()
    ]


def read_rails():
    result = run(
        ["vcgencmd", "pmic_read_adc"],
        capture_output=True, text=True, check=True, timeout=3,
    )
    return parse_rails(result.stdout)


def total_watts(rails):
    watts = sum(rail.watts for rail in rails if rail.amps is not None)
    if not isfinite(watts):
        raise ValueError("Invalid total PMIC power")
    return watts


def integrate_energy(samples, max_gap_ms):
    """Return watt-hours and covered milliseconds for time-ordered samples."""
    watt_milliseconds = 0.0
    covered_ms = 0
    for (start_ms, start_watts), (end_ms, end_watts) in pairwise(samples):
        elapsed_ms = end_ms - start_ms
        if 0 < elapsed_ms <= max_gap_ms:
            average_watts = (start_watts + end_watts) / 2
            watt_milliseconds += average_watts * elapsed_ms
            covered_ms += elapsed_ms
    energy_wh = watt_milliseconds / HOUR_MS if covered_ms else None
    return energy_wh, covered_ms


def positive_setting(name, default):
    try:
        value = int(getenv(name, str(default)))
        if value > 0:
            return value
    except ValueError:
        pass
    raise ValueError(f"{name} must be a positive integer")


def database_path():
    configured = getenv("POWER_MONITOR_DATA_DIR")
    directory = Path(configured) if configured else Path(__file__).resolve().parent / "data"
    return directory / "power.sqlite3"


def now_ms():
    return time_ns() // 1_000_000


def initialize_history(db):
    with db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS power_samples (
                timestamp_ms INTEGER PRIMARY KEY,
                watts REAL NOT NULL
            )
        """)


def record_sample(db, timestamp_ms, watts, retention_ms):
    with db:
        if watts is not None:
            db.execute("INSERT INTO power_samples VALUES (?, ?)", (timestamp_ms, watts))
        db.execute("DELETE FROM power_samples WHERE timestamp_ms < ?", (timestamp_ms - retention_ms,))


def read_history(end_ms):
    path = database_path().resolve()
    if not path.exists():
        return []
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)) as db:
        return db.execute("""
            SELECT timestamp_ms, watts FROM power_samples
            WHERE timestamp_ms BETWEEN ? AND ?
            ORDER BY timestamp_ms
        """, (end_ms - HISTORY_MS, end_ms)).fetchall()
