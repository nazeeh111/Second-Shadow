"""Export only verified prediction metadata. No observer returns or coordinates."""

import argparse
import json
from pathlib import Path

from .precision import checked

ROOT = Path(__file__).resolve().parents[1]


def render():
    result = json.loads((ROOT / "cadence/results.json").read_bytes())
    joint = checked()
    modes = joint["calendar"]
    for code, entry in modes.items():
        if (entry["floor"] > 0) != (("1" in code) or ("2" in code and "3" in code)):
            raise ValueError("revise the schedule display")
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
        "threshold": joint["joint_limit_s"],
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
