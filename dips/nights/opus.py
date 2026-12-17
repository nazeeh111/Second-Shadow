"""Resolve only the published RMS mirrors for the same PDS bundle and labels."""

import json
import re
from urllib.request import Request, urlopen

from . import labels as src
from .match import published

API = "https://opus.pds-rings.seti.org/opus/api/files.json?bundleid=uranus_occ_"
SITE = "u11_ctio_400cm"
QUERY = API + SITE + "&limit=100"


def links(obj):
    if isinstance(obj, str) and obj.startswith("https://"):
        yield obj
    elif isinstance(obj, dict):
        for val in obj.values():
            yield from links(val)
    elif isinstance(obj, list):
        for val in obj:
            yield from links(val)


def select(meta):
    """Return a fixed constant only. Never execute a URL from a remote response."""
    src.need(
        isinstance(meta, dict)
        and type(meta["count"]) is int
        and 1 <= meta["count"] == meta["available"] <= 100,
        "incomplete OPUS catalogue",
    )
    entries = sorted(set(links(meta.get("data"))))
    keys = [k for k in published() if k.startswith(SITE + "_")]
    src.need(len(keys) == 1, "U11 frame")
    suffix = "uranus_occ_" + SITE + "/data/global/" + keys[0]
    roots = [
        r
        for r in src.MIRRORS
        if any(r + suffix + "." + k in entries for k in ("tab", "xml"))
    ]
    if len(roots) != 1 and len(entries) > 1:
        sample = [
            x
            for x in entries
            if "uranus_occs_earthbased" in x
            and re.fullmatch(
                r"https://opus\.pds-rings\.seti\.org/[A-Za-z0-9._/-]{1,250}", x
            )
        ]
        print(
            "OPUS listed",
            len(entries),
            "files",
            sample[:1],
            [x for x in sample if "counts-v-time_occult" in x][:1],
            flush=True,
        )
    src.need(
        len(roots) == 1, "OPUS response did not establish one approved product root"
    )
    return roots[0]


def resolve():
    request = Request(
        QUERY,
        headers={
            "Accept": "application/json",
            "User-Agent": "Second-Shadow/1.0 (https://github.com/nazeeh111/Second-Shadow)",
        },
    )
    with urlopen(request, timeout=90) as f:
        src.need(
            f.geturl() == QUERY and f.headers.get_content_type() == "application/json",
            "unexpected OPUS reply",
        )
        data = f.read(5_000_001)
    src.need(len(data) <= 5_000_000, "OPUS result size")
    obj = json.loads(data)
    base = select(obj)
    print("OPUS", obj["count"], "observations for U11", base, flush=True)
    return base


def detached(base):
    """Verify the detached XML directly, including when the manifest is offline."""
    key = next(k for k in published() if k.startswith(SITE + "_"))
    spec = published()[key]
    xml = src.get(key, "xml", spec["xml"]["md5"], True, base=base)
    info = src.label(xml, key)
    src.need(
        len(xml) == spec["xml"]["bytes"]
        and info["lid"] + "::" + info["version"] == spec["lidvid"],
        "different XML from registered U11",
    )
    print("OPUS-XML", key, info["xml_sha256"], flush=True)
