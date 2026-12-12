"""Count public B/occ products that could document a whole window by length and count."""

import argparse
import datetime as dt
import hashlib
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import Counter
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from archive import DATA, digest, table

VIZ = "https://vizier.cds.unistra.fr/viz-bin/asu-tsv"
MIRROR = "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv"
FIELDS = ("Date", "Dur", "Np", "Num", "Seq")
PDS = "https://sbnarchive.psi.edu/pds4/non_mission/smallbodiesoccultations_V4_0.zip"
PIN = "751e562971b7f4ba5dd90880c305eef5737c7c173bfad7d66d56d0c50bbfc169"
PRIVATE = ROOT / ".work/catalog"


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def fetch(url, limit):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Second-Shadow/1.0 (stellar photometry study, https://github.com/nazeeh111/Second-Shadow)"
        },
    )
    with urllib.request.urlopen(req, timeout=90) as response:
        data = response.read(limit + 1)
    need(0 < len(data) <= limit, "invalid resource size")
    return data


def pds(download=False):
    path = DATA / "pds.zip"
    if download and not path.exists():
        body = fetch(PDS, 33_000_000)
        need(hashlib.sha256(body).hexdigest() == PIN, "changed PDS source")
        with path.open("xb") as f:
            f.write(body)
    need(digest(path) == PIN, "review PDS source")
    with zipfile.ZipFile(path) as f:
        events = table(f, "Asteroid")
        codes = table(f, "AsteroidTimes")
    flagged = {
        r["SEQ_NUM"]
        for r in codes
        if r["D_EVENTCODE"].lower() == "g" or r["R_EVENTCODE"].lower() == "b"
    }
    rows = [
        (
            e["OBS_DATE"],
            int(e["AST_DESIG"]) if e["AST_DESIG"].isdecimal() else 0,
            e["SEQ_NUM"] in flagged,
        )
        for e in events
        if e["OBS_DATE"] >= "2023-01-01"
    ]
    need(len(rows) == 1227 and sum(r[2] for r in rows) == 7, "PDS holdout changed")
    return rows


def parse(text):
    """Reject extra columns, partial rows and duplicate sequence numbers. No raw log."""
    lines = [r for r in text.splitlines() if r.strip() and not r.startswith("#")]
    need(
        len(lines) > 3 and tuple(s.strip() for s in lines[0].split("\t")) == FIELDS,
        "unexpected response or columns",
    )
    need(set(lines[2]) <= set("-\t "), "header structure")
    seen = set()
    rows = []
    for line in lines[3:]:
        values = [s.strip() for s in line.split("\t")]
        need(len(values) == 5, "wrong column count")
        date, duration, samples, number, seq = values
        need(
            date[:4].isdigit()
            and samples.isdecimal()
            and seq.isdecimal()
            and (number.isdecimal() or not number),
            "unusable row",
        )
        year = dt.date.fromisoformat(date[:10]).isoformat()
        n = int(samples)
        cs = Decimal(duration) * 100
        need(
            cs.is_finite()
            and cs == int(cs)
            and cs > 0
            and n > 0
            and int(seq) not in seen,
            "invalid size or duplicate sequence",
        )
        seen.add(int(seq))
        rows.append((year, int(number or "0"), int(cs), n, int(seq)))
    return sorted(rows)


def admit(row, window):
    return row[2] >= 100 * window and row[3] >= 40 * window


def summary(rows):
    out = {
        "entries": len(rows),
        "max_samples": max((r[3] for r in rows), default=None),
        "max_centiseconds": max((r[2] for r in rows), default=None),
    }
    for w in (20, 240, 241):
        out[str(w)] = {
            "duration": sum(r[2] >= 100 * w for r in rows),
            "samples": sum(r[3] >= 40 * w for r in rows),
            "both": sum(admit(r, w) for r in rows),
        }
    return out


def overlap(pds_rows, index):
    targets = Counter((d, n) for d, n, _ in pds_rows if n > 0)
    proxies = Counter(r[:2] for r in index if r[:2] in targets)
    return {
        "events": len(pds_rows),
        "flagged": sum(g for _, _, g in pds_rows),
        "no_positive_number": sum(n <= 0 for _, n, _ in pds_rows),
        "same_day_repeated_keys": sum(v > 1 for v in targets.values()),
        "matched_keys": len(proxies),
        "entries": sum(proxies.values()),
        "events_with_proxy": sum(bool(proxies[d, n]) for d, n, _ in pds_rows),
        "flagged_with_proxy": sum(bool(proxies[d, n]) and g for d, n, g in pds_rows),
        "matched_pass_241": sum(r[:2] in targets and admit(r, 241) for r in index),
        "matched_pass_240": sum(r[:2] in targets and admit(r, 240) for r in index),
    }


def audit(index, events):
    canon = "".join(
        json.dumps(r, separators=(",", ":")) + "\n" for r in sorted(index)
    ).encode()
    return {
        "scope": "metadata_only",
        "field": "ABSTAIN",
        "field_credit": False,
        "protocol_sha256": digest(HERE / "plan.md"),
        "pds_sha256": PIN,
        "canonical_sha256": hashlib.sha256(canon).hexdigest(),
        "all": summary(index),
        "2024_2025": summary([r for r in index if r[0][:4] in {"2024", "2025"}]),
        "pds_proxy": overlap(events, index),
        "kalliope_proxy": summary([r for r in index if r[:2] == ("2006-11-07", 22)]),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    PRIVATE.mkdir(parents=True, exist_ok=True)
    source = PRIVATE / "metadata.tsv"
    if not source.exists() and args.fetch:
        query = urllib.parse.urlencode(
            {
                "-source": "B/occ/asteroid",
                "-out.max": "50000",
                "-out": " ".join(FIELDS),
            },
            safe="/",
            quote_via=urllib.parse.quote,
        )
        for server in (VIZ, MIRROR):
            try:
                raw = fetch(server + "?" + query, 8_000_000)
                selected = parse(raw.decode("utf8"))
                need(12558 <= len(selected) < 50000, "possible incomplete result")
            except urllib.error.HTTPError as exc:
                print(server, "returned HTTP", exc.code)
            except (ValueError, urllib.error.URLError) as exc:
                print(server, "invalid response", type(exc).__name__, str(exc)[:60])
            else:
                print(server, "validated", len(selected), "rows")
                break
        else:
            raise RuntimeError("no verified five-column response")
        with source.open("xb") as f:
            f.write(raw)
    obs = parse(source.read_text())
    need(12558 <= len(obs) < 50000, "possible incomplete result")
    data = audit(obs, pds(args.fetch))
    blob = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode()
    print("catalog.json", hashlib.sha256(blob).hexdigest())
    print(blob.decode())
    (PRIVATE / "catalog.json").write_bytes(blob)
    if args.check:
        need(
            blob == (HERE / "catalog.json").read_bytes(),
            "index changed. Audit a fresh version separately",
        )
