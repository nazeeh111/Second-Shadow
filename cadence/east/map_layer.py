"""Vector map of the simulated meridians in the registered chart box."""

import json
import math
from hashlib import sha256

from . import land
from .table import require

W, H = 848, 442
LEFT, TOP = 52, 22
DX, DY = 69, 75.5
RIGHT = LEFT + DX * 11
BOTTOM = TOP + DY * 5
DIGEST = "b168333c43b596d32d73d94cf97ad913eb82da5ff488dffccd3f3325504b703d"


def xy(lon, lat):
    return LEFT + DX * (lon - 111.5), TOP + DY * (26.25 - lat)


def points(rows):
    return [xy(r["east_deg"], r["north_deg"]) for r in rows]


def shore():
    require(sha256(land.OUTPUT.read_bytes()).hexdigest() == DIGEST, "coast changed")
    return [[xy(x / land.D, y / land.D) for x, y in ring] for ring in land.read()]


def kind(r):
    if r["mask"] == "water":
        return "water"
    return "alternate" if r["kind"] == "alternate" else "land"


def graticule():
    for lon in range(112, 123, 2):
        x, _ = xy(lon, 26)
        yield (x, TOP), (x, BOTTOM), str(lon), "E"
    for lat in range(22, 27):
        _, y = xy(112, lat)
        yield (LEFT, y), (RIGHT, y), str(lat), "N"


def svg(rows):
    positions = points(rows)
    layers = " ".join(
        "M" + " ".join(f"{x:.2f},{y:.2f}" for x, y in r) + "Z" for r in shore()
    )
    coords = " ".join(f"{x:.2f},{y:.2f}" for x, y in positions)
    path = [
        f'<svg xmlns="http://www.w3.org/2000/svg" id="track" viewBox="0 0 {W} {H}" role="group" aria-labelledby="map-label map-info">',
        '<title id="map-label">Nominal path, 30 December 2026</title>',
        '<desc id="map-info">From 122 degrees east toward 112 degrees east. The dashed frame marks the regional clock domain. Select a sample or use the longitude menu below. Crosses are over water.</desc>',
        f'<rect x="{LEFT}" y="{TOP}" width="{RIGHT - LEFT}" height="{BOTTOM - TOP}" fill="#d8e9ef"/>',
        f'<path d="{layers}" fill="#f4eee1" stroke="#7c9395" stroke-width="0.9" stroke-linejoin="round"/>',
        '<g fill="#344f59" font-family="system-ui, sans-serif" font-size="18">',
    ]
    for (x, y), (u, v), t, cardinal in graticule():
        path.append(
            f'<path d="M{x} {y}L{u} {v}" stroke="#456875" stroke-opacity=".29" stroke-width="1"/>'
        )
        if cardinal == "E":
            path.append(
                f'<text x="{x}" y="{BOTTOM + 28}" text-anchor="middle">{t}° E</text>'
            )
        else:
            path.append(f'<text x="{x - 7}" y="{y + 6}" text-anchor="end">{t}°</text>')
    path.extend(['<text x="8" y="23" font-size="14">N</text>', "</g>"])
    x, y = xy(112, 25)
    path.extend(
        [
            f'<rect x="{x}" y="{y}" width="{DX * 10}" height="{2 * DY}" fill="none" stroke="#517079" stroke-width="1.7" stroke-dasharray="8 5"/>',
            '<path d="M376 85H202l14 -7m-14 7l14 7" stroke="#355861" stroke-width="2.5" fill="none"/>',
            '<g font-size="19" fill="#294954" font-weight="600"><text x="202" y="73">Westward motion</text>',
            '<rect x="61" y="133" width="99" height="27" rx="4" fill="white"/><rect x="698" y="133" width="99" height="27" rx="4" fill="white"/><text x="68" y="154">15:58:03</text><text x="791" y="154" text-anchor="end">15:56:56</text></g>',
            '<path d="M86 162V193M776 162V195" fill="none" stroke="#315663" stroke-width="1.6"/>',
            '<g font-size="18" letter-spacing="2" fill="#496773"><text x="383" y="354" text-anchor="middle">SOUTH CHINA SEA</text><text x="644" y="323" text-anchor="middle" transform="rotate(-59 644 323)">TAIWAN STRAIT</text></g>',
            f'<polyline points="{coords}" stroke="white" stroke-width="6" fill="none"/>',
            f'<polyline points="{coords}" stroke="#045951" stroke-width="3.2" fill="none"/>',
            '<g stroke="#345966" stroke-width="2"><path d="M211 367v9h68v-9" fill="none"/></g>',
            '<text x="245" y="359" font-size="16" fill="#315663" text-anchor="middle">≈100 km</text>',
        ]
    )
    for i, (r, (px, py)) in enumerate(zip(rows, positions, strict=True)):
        symbol = {
            "land": '<circle r="6.4" fill="#005e54" stroke="white" stroke-width="1.6"/>',
            "alternate": '<path d="M0 -8L8 0 0 8 -8 0Z" fill="#a7461d" stroke="white" stroke-width="1.6"/>',
            "water": '<circle r="7" stroke="#27475a" stroke-width="1.4" fill="white"/><path d="M-3.6 -3.6L3.6 3.6M3.6 -3.6L-3.6 3.6" stroke="#27475a" stroke-width="2"/>',
        }[kind(r)]
        label = f"{r['east_deg']} degrees east, {r['nominal_utc']} UTC, {kind(r)}"
        path.append(
            f'<g class="pick" tabindex="0" role="button" aria-label="{label}" aria-pressed="{str(i == 4).lower()}" data-i="{i}" transform="translate({px:.2f} {py:.2f})"><title>{label}</title><circle r="12" class="focus"/>{symbol}</g>'
        )
    return "\n".join([*path, "</svg>"])


def to_pdf(rows):
    """A deterministic single vector layer for inclusion in the LaTeX booklet."""

    def path(vertices, seal=False):
        v = [
            f"{x:.2f} {H - y:.2f} {'l' if i else 'm'}"
            for i, (x, y) in enumerate(vertices)
        ]
        return " ".join(v) + (" h" if seal else "")

    def disk(x, y, r, n=20):
        return path(
            [
                (
                    x + r * math.cos(j * 2 * math.pi / n),
                    y + r * math.sin(j * 2 * math.pi / n),
                )
                for j in range(n)
            ],
            True,
        )

    commands = [
        f".85 .92 .94 rg {LEFT} {H - BOTTOM:.2f} {RIGHT - LEFT} {BOTTOM - TOP:.2f} re f",
        "1 j .48 .57 .57 RG .95 .93 .88 rg 0.7 w",
        " ".join(path(r, True) for r in shore()) + " B",
        ".64 .73 .74 RG .65 w",
    ]
    labels = []

    def add(x, y, content, align="c"):
        labels.append(
            r"\put("
            + f"{x:.2f},{H - y:.2f}"
            + r"){\makebox(0,0)["
            + align
            + "]{"
            + content
            + "}}"
        )

    for p, q, t, side in graticule():
        commands.append(path((p, q)) + " S")
        if side == "E":
            add(p[0], BOTTOM + 21, t + r"$^\circ$ E")
        else:
            add(p[0] - 7, p[1], t + r"$^\circ$", "r")
    add(12, 21, "N")
    add(204, 68, r"\textbf{Westward motion}", "l")
    commands.extend(
        [
            ".18 .34 .39 RG 2.5 w "
            + path([(379, 85), (202, 85), (216, 78)])
            + " S "
            + path([(202, 85), (216, 92)])
            + " S",
            ".32 .44 .48 RG 1.8 w [8 5] 0 d "
            + path(
                [
                    xy(lon, lat)
                    for lon, lat in [(112, 23), (112, 25), (122, 25), (122, 23)]
                ],
                True,
            )
            + " S [] 0 d",
            ".14 .32 .37 RG 1.6 w "
            + path([(86, 162), (86, 193)])
            + " S "
            + path([(776, 162), (776, 195)])
            + " S",
            path([(211, 367), (211, 376), (279, 376), (279, 367)]) + " S",
            "1 g 61 282 83 25 re f 716 282 83 25 re f",
            "1 G 6 w " + path(points(rows)) + " S",
            "0 .34 .31 RG 3.2 w " + path(points(rows)) + " S",
        ]
    )
    add(245, 354, r"$\simeq$100 km")
    add(375, 354, r"\textit{South China Sea}")
    add(68, 149, rows[0]["nominal_utc"], "l")
    add(791, 149, rows[-1]["nominal_utc"], "r")
    for r, (x, y) in zip(rows, points(rows), strict=True):
        if kind(r) == "water":
            commands.extend(
                [
                    "1 g .13 .28 .34 RG 1.4 w " + disk(x, y, 7) + " B",
                    "2 w "
                    + path([(x - 3.7, y - 3.7), (x + 3.7, y + 3.7)])
                    + " S "
                    + path([(x + 3.7, y - 3.7), (x - 3.7, y + 3.7)])
                    + " S",
                ]
            )
        elif kind(r) == "alternate":
            commands.append(
                "1 G .66 .22 .05 rg 1.7 w "
                + path([(x, y - 8), (x + 8, y), (x, y + 8), (x - 8, y)], True)
                + " B"
            )
        else:
            commands.append("1 G 0 .35 .32 rg 1.7 w " + disk(x, y, 6.4) + " B")
    return vector(W, H, commands), "\n".join(labels)


def finder():
    # North up and east left, 5.1 pt per arcsecond at DR4 reference epoch.
    offset = json.loads(land.OUTPUT.with_name("offsets.json").read_bytes())["dr4"]
    x = 68 - 5.1 * offset["east_arcsec"]
    y = 60 + 5.1 * offset["north_arcsec"]

    def circle(cx, cy, r):
        return (
            " ".join(
                f"{cx + r * math.cos(i * math.pi / 64):.3f} {cy + r * math.sin(i * math.pi / 64):.3f} {'l' if i else 'm'}"
                for i in range(128)
            )
            + " h"
        )

    return vector(
        145,
        125,
        [
            ".26 .43 .47 RG 0.8 w " + circle(68, 60, 51) + " S",
            "[2 2] 0 d " + circle(68, 60, 25.5) + " S [] 0 d",
            "0 .31 .29 rg " + circle(68, 60, 3) + " f",
            ".66 .17 .04 rg " + circle(x, y, 2.4) + " f",
        ],
    )


def vector(width, height, commands):
    layer = ("\n".join(commands) + "\n").encode("ascii")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] /Resources << >> /Contents 4 0 R >>".encode(
            "ascii"
        ),
        b"<< /Length "
        + str(len(layer)).encode()
        + b" >>\nstream\n"
        + layer
        + b"\nendstream",
    ]
    raw = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    refs = []
    for i, obj in enumerate(objs, 1):
        refs.append(len(raw))
        raw.extend(str(i).encode() + b" 0 obj\n" + obj + b"\nendobj\n")
    start = len(raw)
    raw.extend(b"xref\n0 5\n0000000000 65535 f \n")
    for x in refs:
        raw.extend(f"{x:010} 00000 n \n".encode())
    raw.extend(
        f"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    )
    return bytes(raw)
