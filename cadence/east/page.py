"""Produce a self-contained local guide using only the public verified files."""

import argparse
import json
from pathlib import Path

from . import map_layer, table
from .table import require

BASE = Path(__file__).resolve().parent
WEB = table.WEB
DEST = WEB / "aeolia30.html"
PIN = "eafda3bf10d66ea8a1431b6cabec4f92be541cbc"
BACKUP = {112: 112.25, 117: 116.75, 121: 120.25}


def render():
    assets = table.assets()
    for name, raw in assets.items():
        path = WEB / name
        require(not path.is_symlink() and path.read_bytes() == raw, "changed map table")
    rows = table.grid()
    mask = [r["east_deg"] for r in rows if r["mask"] == "water"]
    require(mask == [118, 119, 120, 122], "land or water changed")
    require(
        {r["east_deg"] for r in rows if r["kind"] == "alternate"}
        == set(BACKUP.values()),
        "alternates",
    )
    require(
        not (set(mask) & (set(BACKUP) | set(BACKUP.values()))), "unusable alternate"
    )
    opts = []
    tags = []
    for i, r in enumerate(rows):
        lon = r["east_deg"]
        lat = r["north_deg"]
        utc = r["nominal_utc"]
        water = r["mask"] == "water"
        alt = r["kind"] == "alternate"
        picked = i == 4
        kind = "Over water" if water else "Alternate" if alt else "Reference"
        selection = " selected" if picked else ""
        opts.append(f'<option value="{i}"{selection}>{lon}° E · {kind}</option>')
        fallback = BACKUP.get(lon, "")
        tags.append(
            f'<tr data-alt="{str(alt).lower()}" data-fallback="{fallback}" aria-current="{str(picked).lower()}" class="{r["mask"]}">'
            f'<th scope="row" data-value="{lon}°">{"◆ " if alt else ""}{lon}°</th>'
            f'<td>{lat:.5f}°</td><td><time datetime="{r["crossing_utc"]}">{utc}</time></td>'
            f"<td>{r['mask'].title()}</td><td>{r['target_floor_deg']:.2f}°</td>"
            f'<td data-value="{-r["sun_ceiling_deg"]:.2f}°">−{-r["sun_ceiling_deg"]:.2f}°</td></tr>'
        )
    offset = json.loads((BASE / "offsets.json").read_bytes())["dr4"]
    data = (BASE / "page.html.in").read_text()
    for key, value in {
        "MAP": map_layer.svg(rows),
        "REV": PIN,
        "ROWS": "\n".join(tags),
        "OPTIONS": "\n".join(opts),
        "APP": (BASE / "field.js").read_text().strip(),
        "X": f"{99 - 7.4 * offset['east_arcsec']:.3f}",
        "Y": f"{94 - 7.4 * offset['north_arcsec']:.3f}",
    }.items():
        tok = "%%" + key + "%%"
        require(data.count(tok) == 1, "HTML slots")
        data = data.replace(tok, value)
    require(
        all(
            x in data
            for x in (
                "3376075917951396096",
                "15:54:45",
                "16:00:15",
                "ABSTAIN",
                "111934",
            )
        )
        and not any(
            x in data
            for x in (
                "%%",
                "3379109745411574528",
                "3378935816413954176",
                "<form",
                "<script src",
                "localStorage",
                "fetch(",
                "XMLHttpRequest",
                "sendBeacon",
            )
        ),
        "check target and privacy",
    )
    return data.encode("utf-8")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    raw = render()
    if p.parse_args().write:
        require(not DEST.is_symlink(), "unexpected link")
        DEST.write_bytes(raw)
    require(DEST.read_bytes() == raw, "outdated guide")
    print(len(raw), "bytes. No remote data or recording submission.")
