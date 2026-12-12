"""Offline Kalliope–Linus refit from de-identified measured contacts."""

import csv
import json
import math

from archive import DATA, R, fit


def replay():
    with (DATA / "archive_contacts.csv").open() as f:
        rows = list(csv.DictReader(f))
    if len(rows) != 30 or any(
        (d["edge"], r["edge"]) != ("D", "R")
        or d["body"] != r["body"]
        or d["video"] != r["video"]
        for d, r in zip(rows[::2], rows[1::2])
    ):
        raise ValueError("incomplete pairs")
    targets = json.loads((DATA / "archive.json").read_text())["development"]
    for weight in (1, 5):
        stats = []
        for code, label, n in [("GB", "linus", 8), ("DR", "primary", 7)]:
            points = [
                (float(r["x_km"]), float(r["y_km"]), weight if int(r["video"]) else 1)
                for r in rows
                if r["body"] == code
            ]
            if len(points) != 2 * n:
                raise ValueError(code)
            stats.append(fit(points, code == "GB"))
            for axis in ["major_km", "minor_km"]:
                if abs(stats[-1][axis] - targets[str(weight)][label][axis]) > 0.01:
                    raise ValueError(label + " refit")
        s, p = stats
        x, y = s["east"] - p["east"], s["north"] - p["north"]
        sep = math.hypot(x, y) * 4730.29 / R
        pa = math.degrees(math.atan2(x, y)) % 360
        if (
            abs(sep - targets[str(weight)]["separation_mas"]) > 0.01
            or abs(pa - targets[str(weight)]["pa_deg"]) > 0.01
        ):
            raise ValueError("astrometry")
        print(
            f"2006-11-07: 7 Kalliope, 8 Linus pairs. Video weight {weight}. "
            f"Linus {s['major_km']:.2f} km, {sep:.2f} mas, PA {pa:.2f} deg."
        )
    return s["major_km"]


if __name__ == "__main__":
    replay()
