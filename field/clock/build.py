"""Build an offline-only document with an independent browser reader for four clock windows."""

import argparse
import json
from base64 import b64encode
from hashlib import sha256
from pathlib import Path

from field import frames
from regional import bounds

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEST = ROOT / "docs" / "frame-check.html"
PINS = {
    "cadence/north.json": "b7f641ad09913a5808ebfbbe9ee2bb36b63ce16ba2713ab1277dc41dc8eaf024",
    "cadence/east/clock.json": "21a46b1853363e74eae83eedfecfbd049f213c2475260f3a71695cb52aa7e739",
    "cadence/north_frames.py": "c0c87c41dc8cedea255b8323d652b46fe2b27bf7ba1a4f25029ab8a68d56c466",
    "cadence/east/returns.py": "171dd03b971cf69a1786477421f1f9862694f52773ef3b07ffb20ae88e65c08f",
    "field/frames.py": "58e3688ba090dbb24e7b221091c68e64c4cc429391e9b3950b21cfa441df2363",
    "regional/clip.py": "838c546714c2629a3b8ae157c9554997035c6185d6e94c81a883cc8731d56e9a",
    "regional/window.json": "ec1ee3bedd3fbf2bcc4e9db06a6da17f429d6526e769784d7e3caedfcd9b71e8",
}


def metadata():
    for key, value in PINS.items():
        if sha256((ROOT / key).read_bytes()).hexdigest() != value:
            raise ValueError("review current observer inputs")
    start, ids = frames.pins()
    us = json.loads((ROOT / "regional/window.json").read_bytes())
    if (
        us != bounds.clock_enclosure()
        or us["duration_s"] != 315
        or us["recording_utc"][0] != "2026-12-21T00:41:30+00:00"
        or start.isoformat() != "2026-12-21T00:36:00+00:00"
    ):
        raise ValueError("review window and ID changes")
    return {
        "north": {
            "ids": ["LOCAL"],
            "event": 111927,
            "prefix": "second-shadow/111927/clock/2026-12-23/v1",
            "seed": PINS["cadence/north.json"],
        },
        "east": {
            "ids": ["LOCAL"],
            "event": 111934,
            "prefix": "second-shadow/111934/clock/2026-12-30/v1",
            "seed": PINS["cadence/east/clock.json"],
        },
        "de": {
            "ids": sorted(ids),
            "prefix": "second-shadow/frame-log/v1",
            "seed": frames.FORECAST + frames.PLAN + frames.SITES,
        },
        "us": {
            "ids": ["LOCAL"],
            "prefix": "Second Shadow / 396 / regional times / v2",
            "seed": PINS["regional/window.json"],
        },
    }


def render():
    doc = (HERE / "page.in.html").read_text()
    css = (HERE / "clock.css").read_text()
    data = json.dumps(metadata(), sort_keys=True, separators=(",", ":"))
    js = (
        (HERE / "log.js").read_text()
        + "\n"
        + (HERE / "app.js").read_text().replace("__CLOCK_INPUTS__", data)
    )

    def pin(content):
        return "sha256-" + b64encode(sha256(content.encode()).digest()).decode("ascii")

    if "</script" in js.lower() or "</style" in css.lower():
        raise ValueError("untrusted markup")
    for key, value in (("STYLE", css), ("SCRIPT", js)):
        mark = "@@" + key + "@@"
        if doc.count(mark) != 1:
            raise ValueError("missing page token")
        doc = doc.replace(mark, value)
    # The hash includes template whitespace inside each finished tag.
    for tag, token in (("script", "CSPJS"), ("style", "CSPCSS")):
        start, end = f"<{tag}>", f"</{tag}>"
        if doc.count(start) != 1 or doc.count(end) != 1:
            raise ValueError("unexpected executable content")
        block = doc.split(start, 1)[1].split(end, 1)[0]
        marker = "@@" + token + "@@"
        if doc.count(marker) != 1:
            raise ValueError("missing policy token")
        doc = doc.replace(marker, pin(block))
    if (
        "@@" in doc
        or "https://" in doc
        or "http://" in doc
        or "__CLOCK_INPUTS__" in doc
    ):
        raise ValueError("unexpected link")
    return doc.encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    body = render()
    if DEST.is_symlink() or DEST.parent.is_symlink():
        raise ValueError("linked file")
    if args.write:
        DEST.write_bytes(body)
    if body != DEST.read_bytes():
        raise ValueError("rebuild the frame checker")
    print(len(body), "bytes", sha256(body).hexdigest(), "clock screen, ABSTAIN")


if __name__ == "__main__":
    main()
