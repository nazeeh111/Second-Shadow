"""Generate a local field finder from verified regional records, without distributing it."""

import argparse
from html import escape
from math import isfinite
from xml.etree import ElementTree as ET

from . import catalog as cat
from . import pairs, regional
from . import recheck as calc
from .catalog import require


def point(x, y, size):
    """Map mas to page points, astronomical orientation with east on the left."""
    return -x * 240 / (1000 * size), -y * 240 / (1000 * size)


def render(table, ids, *, synthetic=False):
    catalog = {int(r["source_id"]): r for r in table}
    require(
        len(catalog) == len(table)
        and len(ids) == len(set(ids)) == 2
        and all(i in catalog for i in ids),
        "ambiguous chart",
    )
    center = calc.point(catalog[ids[0]])
    epoch = cat.number(catalog[ids[0]]["ref_epoch"])
    require(epoch is not None and 1990 < epoch < 2040, "missing epoch")
    rows = []
    for k, r in catalog.items():
        x, y = calc.tangent(calc.point(r), center)
        mag = cat.number(r["phot_g_mean_mag"])
        require(
            all(isfinite(t) for t in (x, y)) and cat.number(r["ref_epoch"]) == epoch,
            "mixed epochs",
        )
        rows.append((mag if mag is not None else 99, k, x, y))
    v = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="822" viewBox="0 0 1200 822" role="img" aria-labelledby="title desc">',
        '<title id="title">Local field identification</title><desc id="desc">North up and east left. The two fields show different angular scales at the catalog epoch.</desc>',
        '<rect width="1200" height="822" fill="white"/>',
        '<g font-family="Arial, sans-serif" fill="#14283e">',
    ]

    def text(x, y, s, sz=17, weight=400, color="#14283e", align="start"):
        v.append(
            f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="{weight}" text-anchor="{align}" fill="{color}">{escape(str(s))}</text>'
        )

    text(
        40,
        46,
        "Synthetic finder test" if synthetic else "Aeolia  ·  field identification",
        32,
        700,
    )
    text(1160, 44, "LOCAL ONLY    /    ABSTAIN", 16, 700, "#99442b", "end")
    text(
        40,
        82,
        f"Gaia DR4 positions at J{epoch:g}    ·    North up, east left    ·    Incomplete source-ID region    ·    No apparent-place adjustment",
        18,
    )
    for j, (cx, size, title, scale) in enumerate(
        [(307, 120, "4 arcmin across", 60), (893, 5, "10 arcsec across", 1)]
    ):
        cy = 400
        text(cx - 240, 138, title, 23, 700)
        text(
            cx + 240,
            138,
            "Acquisition" if j == 0 else "Aperture check",
            16,
            400,
            "#446383",
            "end",
        )
        v.append(
            f'<rect x="{cx - 240}" y="{cy - 240}" width="480" height="480" rx="2" fill="#f4f7fb" stroke="#96a9bf"/>'
        )
        for s in range(-192, 193, 96):
            v.append(
                f'<path d="M{cx + s} 160v480 M{cx - 240} {cy + s}h480" stroke="#dee6ee" stroke-width="1"/>'
            )
        if j:
            for r in (1, 3):
                v.append(
                    f'<circle cx="{cx}" cy="{cy}" r="{r * 48}" fill="none" stroke="#70879e" stroke-dasharray="5 4"/>'
                )
                text(cx + r * 48 + 4, cy + 17, str(r) + "″", 14, 500, "#405d78")
        v.append(
            f'<clipPath id="panel{j}"><rect x="{cx - 240}" y="{cy - 240}" width="480" height="480"/></clipPath>'
        )
        v.append(f'<g clip-path="url(#panel{j})">')
        for mag, k, x, y in sorted(rows, reverse=True):
            dx, dy = point(x, y, size)
            if max(abs(dx), abs(dy)) > 240:
                continue
            px, py = cx + dx, cy + dy
            r = max(1.25, min(5.6, 5.6 + (13 - mag) * 0.59))
            if k == ids[0]:
                color = "#04634f"
                r = 6.1
            elif k == ids[1]:
                color = "#ae4208"
                r = 4.1
            else:
                color = "#233b55" if mag != 99 else "#8995a1"
            v.append(
                f'<circle cx="{px:.4f}" cy="{py:.4f}" r="{r:.3f}" fill="{color}"/>'
            )
        v.append(
            f'<circle cx="{cx}" cy="{cy}" r="{12 if j == 0 else 10}" fill="none" stroke="#04634f" stroke-width="2"/>'
        )
        v.append("</g>")
        left = cx - 240
        length = scale * 240 / size
        v.append(
            f'<path d="M{left} 657h{length} m0 -6v12 M{left} 651v12" fill="none" stroke="#234a69" stroke-width="2"/>'
        )
        text(left + length + 9, 663, "1 arcmin" if not j else "1 arcsec", 15)
    text(66, 695, "Green ring", 17, 700, "#04634f")
    text(177, 695, "Probable DR3 association", 17)
    text(652, 695, "Orange point", 17, 700, "#ae4208")
    text(778, 695, "Uncertain DR4 candidate", 17)
    text(
        40,
        729,
        "Match the pattern to a new image. Check the delivered point spread, color response and aperture on site.",
        18,
        600,
    )
    text(
        40,
        757,
        "Symbol sizes illustrate relative G brightness. The inner sources may merge. Treat ambiguous drops as unresolved.",
        17,
    )
    text(
        40,
        798,
        "Synthetic positions only. Do not use on sky."
        if synthetic
        else "Derived locally from ESA Gaia data processed by DPAC. CC BY-NC 3.0 IGO. See field/README.md for provenance.",
        15,
        400,
        "#445f76",
    )
    v.append("</g></svg>")
    out = "\n".join(v) + "\n"
    ET.fromstring(out)
    return out


def generate(online=False):
    inputs, files = regional.acquire(online)
    data, meta = regional.read(inputs)
    ref = calc.load()
    require(meta == ref["inputs"] and files == ref["files"], "unknown finder input")
    body = render(data["dr4"], pairs.candidates(data)).encode()
    target = regional.FILES / "finder.svg"
    if target.exists():
        require(
            target.read_bytes() == body,
            "previous local finder differs, keep for review",
        )
    else:
        with target.open("xb") as f:
            f.write(body)
    print("Local finder verified. Keep .work/target/region/finder.svg private.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    generate(cli.parse_args().fetch)
