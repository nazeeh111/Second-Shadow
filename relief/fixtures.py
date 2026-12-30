"""Recover synthetic controls from the published outer bands. No real stations."""

import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HEAD = "site,band,left_km,right_km,miss_ppm,ready_s,group,state\n"


def read(path, digest):
    raw = (ROOT / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(path)
    return json.loads(raw)


def km(x):
    return (
        ("-" if x < 0 else "")
        + str(abs(x) // 1_000_000)
        + "."
        + str(abs(x) % 1_000_000).zfill(6)
    )


def produce():
    src = read(
        "cadence/east/two_images/array.json",
        "852a413b09611afb7e2e6ace7e5fdd025b4eda5daeecdcd848c51f989a187383",
    )
    menu = read(
        "cadence/east/reserves/reserves.json",
        "478e4f2e794262ee7c91cfff90c03efc2afa491922c8a42d61958b913352336f",
    )
    radius = src["credited_core_mm"]
    u, v = src["primary_translation_mm"]
    data = HEAD
    for label, (lower, upper) in zip(
        ("West", "East"), src["design_outer_mm"], strict=True
    ):
        data += f"*,{label},{km(lower + u)},{km(upper + v)},0,,,target\n"
    plain = data
    # Readiness times and group labels below are invented, in seconds.
    delays = [120, 90, 450, 300, 120, 180, 360, 240, 60, 120, 300, 90, 540]
    for offset, t in zip(menu["grid_km"], delays, strict=True):
        name = ("W" if offset < 0 else "E") + str(abs(offset))
        x = offset * 1_000_000
        band = "West" if offset < 0 else "East"
        row = f"{name},{band},{km(x - radius)},{km(x + radius)},40000,"
        group = "Valley" if offset in (67, 68) else ""
        plain += row + "0,,free\n"
        data += row + f"{t},{group},free\n"
    return {"grid.csv": plain, "notice.csv": data}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new", action="store_true")
    args = parser.parse_args()
    for file, text in produce().items():
        p = HERE / file
        if args.new:
            with p.open("x", encoding="ascii") as f:
                f.write(text)
        if p.read_bytes() != text.encode("ascii"):
            raise ValueError(file)
        print(file, hashlib.sha256(p.read_bytes()).hexdigest())
