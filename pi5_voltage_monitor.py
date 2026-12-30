#!/usr/bin/python3
# Source: https://github.com/librerpi/rpi-tools/blob/master/pi5_voltage.py

import logging
import sqlite3
from contextlib import closing
from subprocess import SubprocessError
from time import monotonic, sleep

from pi5_power import (
    HOUR_MS,
    database_path,
    initialize_history,
    now_ms,
    positive_setting,
    read_rails,
    record_sample,
    total_watts,
)


def collect_data():
    interval = positive_setting("POWER_SAMPLE_SECONDS", 10)
    retention_ms = positive_setting("POWER_RETENTION_HOURS", 24) * HOUR_MS
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    with closing(sqlite3.connect(path, timeout=2)) as db:
        initialize_history(db)
        while True:
            started = monotonic()
            watts = None
            try:
                watts = total_watts(read_rails())
            except (OSError, SubprocessError, ValueError) as error:
                logging.warning("Skipping PMIC sample: %s", error)

            try:
                record_sample(db, now_ms(), watts, retention_ms)
            except sqlite3.Error as error:
                logging.error("Could not update power history: %s", error)
            sleep(max(0, interval - (monotonic() - started)))


if __name__ == "__main__":
    collect_data()
