#!/usr/bin/python3
# Source: https://github.com/librerpi/rpi-tools/blob/master/pi5_voltage.py

import json
import sqlite3
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from statistics import mean, pstdev
from string import Template
from subprocess import SubprocessError
from urllib.parse import urlsplit

from pi5_power import (
    HISTORY_MS,
    HOUR_MS,
    integrate_energy,
    now_ms,
    positive_setting,
    read_history,
    read_rails,
    total_watts,
)


PAGE = Template(Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8"))
RAIL_DESCRIPTIONS = {
    "0V8_AON": "Always-on 0.8 V supply.",
    "0V8_SW": "Switched 0.8 V supply.",
    "1V1_SYS": "1.1 V supply for the RP1 I/O controller.",
    "1V8_SYS": "Main 1.8 V system supply.",
    "3V3_ADC": "3.3 V supply for analog-to-digital converters.",
    "3V3_DAC": "3.3 V supply for digital-to-analog converters.",
    "3V3_SYS": "Main 3.3 V system supply.",
    "3V7_WL_SW": "Switched 3.7 V supply for Wi-Fi and Bluetooth.",
    "BATT": "Real-time clock backup battery voltage.",
    "DDR_VDD2": "Main memory supply for LPDDR4X.",
    "DDR_VDDQ": "Memory input and output supply for LPDDR4X.",
    "EXT5V": "External 5 V input voltage.",
    "HDMI": "5 V supply for the HDMI ports.",
    "VDD_CORE": "Voltage supply for the BCM2712 processor core.",
}


def format_value(value, unit):
    return "—" if value is None else f"{value:.3f} {unit}"


def render_dashboard(rails, current, history, end_ms, sample_seconds, live_error="", history_error=""):
    values = [watts for _, watts in history]
    max_gap_ms = sample_seconds * 1500
    energy_wh, covered_ms = integrate_energy(history, max_gap_ms)
    rows = "".join(
        f"<tr><th scope='row'>{escape(rail.name)}</th>"
        f"<td>{format_value(rail.amps, 'A')}</td>"
        f"<td>{format_value(rail.volts, 'V')}</td>"
        f"<td>{format_value(rail.watts, 'W')}</td>"
        f"<td>{RAIL_DESCRIPTIONS.get(rail.name, 'Rail function unavailable.')}</td></tr>"
        for rail in rails
    )
    chart = json.dumps({
        "start": end_ms - HISTORY_MS,
        "end": end_ms,
        "gap": max_gap_ms,
        "samples": history,
    }, separators=(",", ":"), allow_nan=False)
    return PAGE.substitute(
        current=format_value(current, "W"),
        mean=format_value(mean(values) if values else None, "W"),
        deviation=format_value(pstdev(values) if values else None, "W"),
        energy=format_value(energy_wh, "Wh"),
        coverage=format_value(covered_ms / HOUR_MS, "h"),
        chart=chart,
        rows=rows,
        live_error=live_error,
        history_error=history_error,
    ).encode("utf-8")


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if urlsplit(self.path).path != "/":
            self.send_error(404)
            return

        rails, current, live_error = [], None, ""
        try:
            readings = read_rails()
            current = total_watts(readings)
            rails = readings
        except (OSError, SubprocessError, ValueError) as error:
            self.log_error("PMIC read failed: %s", error)
            live_error = "Live readings are unavailable."

        end_ms = now_ms()
        history, history_error = [], ""
        try:
            history = read_history(end_ms)
        except (OSError, sqlite3.Error) as error:
            self.log_error("Power history read failed: %s", error)
            history_error = "Power history is temporarily unavailable."

        content = render_dashboard(
            rails, current, history, end_ms, self.server.sample_seconds, live_error, history_error,
        )
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)


def serve():
    sample_seconds = positive_setting("POWER_SAMPLE_SECONDS", 10)
    with HTTPServer(("", 9090), DashboardHandler) as server:
        server.sample_seconds = sample_seconds
        print("Starting server on port 9090...")
        server.serve_forever()


if __name__ == "__main__":
    serve()
