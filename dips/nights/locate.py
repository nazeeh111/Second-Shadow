"""Distinguish an unavailable public archive from an empty event selection.

Request catalogue metadata only. Never fetch a link returned by the registry.
"""

import json
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from .labels import NASA, SITE, seal


def report():
    key = "uranus_occ_" + SITE[0]
    registry = (
        "https://pds.nasa.gov/api/search/1/products/urn:nasa:pds:" + key + "::1.0"
    )
    sources = {
        "rms-index": NASA,
        "rms-manifest": NASA
        + "checksums_uranus_occs_earthbased/manifest-checksum-"
        + key
        + ".txt",
        "rms-global-index": NASA + key + "/data/global/",
        "opus-catalogue": "https://opus.pds-rings.seti.org/opus/api/files.json?bundleid="
        + key
        + "&limit=1",
        "registry": registry,
        "registry-members": registry + "/members?limit=8",
        "registry-products": registry + "/members/members?limit=6",
    }
    for name, url in sources.items():
        req = Request(
            url,
            headers={
                "User-Agent": "Second-Shadow/1.0 (https://github.com/nazeeh111/Second-Shadow)",
                "Accept": "application/json" if name.startswith("registry") else "*/*",
            },
        )
        try:
            with urlopen(req, timeout=60) as f:
                blob = f.read(5_000_001)
                if len(blob) > 5_000_000:
                    print(name, "oversize")
                    continue
                print(
                    "ORIGIN",
                    name,
                    f.status,
                    f.headers.get_content_type(),
                    len(blob),
                    seal(blob),
                    flush=True,
                )
            if name == "opus-catalogue":
                meta = json.loads(blob)
                print(
                    "OPUS",
                    meta.get("count"),
                    meta.get("available"),
                    sorted(
                        {
                            urlsplit(v).hostname
                            for v in re.findall(r'https://[^"\s]+', json.dumps(meta))
                            if urlsplit(v).hostname
                        }
                    ),
                    flush=True,
                )
            if name.startswith("registry"):
                data = json.loads(blob)
                records = data.get("data", [data])
                if not isinstance(records, list):
                    records = [records]
                for row in records:
                    props = row.get("properties", {})
                    hosts = sorted(
                        {
                            urlsplit(v).hostname
                            for k, vals in props.items()
                            if "file" in k.lower()
                            for v in (vals if isinstance(vals, list) else [vals])
                            if isinstance(v, str)
                            and v.startswith("https://")
                            and urlsplit(v).hostname
                        }
                    )
                    print(
                        "RECORD",
                        json.dumps(
                            {
                                "id": str(row.get("id", ""))[:140],
                                "hosts": hosts,
                                "file_fields": sorted(
                                    k for k in props if "file" in k.lower()
                                )
                                if name == "registry"
                                else [],
                            },
                            separators=(",", ":"),
                        ),
                        flush=True,
                    )
        except HTTPError as ex:
            print("ORIGIN", name, "HTTP", ex.code, flush=True)
        except (URLError, TimeoutError, ValueError, AttributeError) as ex:
            print("ORIGIN", name, type(ex).__name__, flush=True)


if __name__ == "__main__":
    report()
