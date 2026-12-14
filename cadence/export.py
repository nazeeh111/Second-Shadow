"""Export only verified prediction metadata. No observer returns or coordinates."""

import argparse
import json
from fractions import Fraction as Q
from pathlib import Path

from .check import verify

ROOT = Path(__file__).resolve().parents[1]


def render():
    result = json.loads((ROOT / "cadence/results.json").read_bytes())
    verify(result)
    cases = result["models"]
    model = cases["GM1.1"]["schedules"]
    modes = {}
    for code in model:
        rows = [entry["schedules"][code] for entry in cases.values()]
        proven = all(row["protrusion"] for row in rows)
        if proven != (("1" in code) or ("2" in code and "3" in code)):
            raise ValueError("revise the schedule display")
        modes[code] = {"floor": min(r["positive_excess_mm"] for r in rows) // 10000}
        if mode := model[code]["hidden_interval"]:
            modes[code]["hidden"] = [
                int(Q(mode["period_hours"]) * 10**6),
                mode["width"] // 10**8,
            ]
    if {k for k, x in modes.items() if "hidden" in x} != {
        "0",
        "01",
        "02",
        "03",
        "012",
        "013",
    }:
        raise ValueError("unexpected witness inventory")
    curves = {
        "tt": result["time_tenths_s"],
        "models": modes,
        "threshold": result["extended"]["largest_proved_integer_half_window_s"],
        "periods": [7088, 14293, 14270, 14540],
    }
    return (
        "const scheduleInputs = "
        + json.dumps(curves, separators=(",", ":"), sort_keys=True)
        + ";\n"
        'if (typeof module === "object") module.exports = scheduleInputs;\n'
    ).encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    output = ROOT / "docs/calendar-data.js"
    if parser.parse_args().check:
        if output.read_bytes() != render():
            raise ValueError("calendar data drift")
        print("PASS eight schedules and four nominal period curves.")
    else:
        output.write_bytes(render())
