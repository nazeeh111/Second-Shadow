"""Run the prespecified blind CTIO sensitivity test. No field credit."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from math import isfinite
from random import Random
from statistics import median
import sys
from xml.etree import ElementTree as ET

from survey import HERE, WORK, describe, encode, raw, need

sys.path.insert(0, str(HERE.parent / "disc"))
from optics import DEPTH, read, build
from recovery import HASH, infer, lower

KEY = "u14_ctio_400cm_880nm_counts-v-time_occult"
MASK = (0, 1, 26, 27, 28)
REPS = 1024
COUNTS = (1, 0.5)
CAMPAIGN = "ea7e95dbe6b1ac87e43169e09150ac5ec8cd435588c2c634a434ab701ba3e996"
CONTRACT = "7213338e05ee058c0bf42f3436fffc753867017a80fc663f02940f9bc0cd7877"
LOCK = {
    "red/clock.md": CONTRACT,
    "red/survey.json": CAMPAIGN,
    "red/survey.py": "e7c1de31cb528ad609a47791b9f9a71294aea3656ee3338ecdcf1ecc8e0745ee",
    "disc/field.c": "c4d0a44f4bb4fda4018323f5c59850864c38d55fc8e0f18680c20a65b1b081eb",
    "disc/optics.py": "65e03178a2955f4f3788afdd6ec83d944b2999c326bf48f1b54ce95f9052b5c9",
    "disc/recovery.py": "fc72fde8bcfaed1d7736d7119189f08fbec18cc3a2c473cd2d02042f56a66cbf",
    "detector.py": HASH,
}


def proof():
    for file, pin in LOCK.items():
        need(
            sha256((HERE.parent / file).read_bytes()).hexdigest() == pin,
            "source drift " + file,
        )
    survey = json.loads((HERE / "survey.json").read_bytes())
    for name in ("plan", "products"):
        f = HERE / ("plan.md" if name == "plan" else "products.json")
        need(
            sha256(f.read_bytes()).hexdigest() == survey[name + "_sha256"],
            "different survey data",
        )
    selected = {
        k: tuple(v["eligible"]) for k, v in survey["records"].items() if v["eligible"]
    }
    need(selected == {KEY: MASK}, "changed time and quality mask")
    return survey["records"][KEY]


def normalize(values, special):
    need(
        all(isfinite(v) and v not in special for v in values),
        "missing brightness, abstain",
    )
    m = median(values)
    need(m > 0, "nonpositive median, abstain")
    return [v / m for v in values]


def blocks(fetch):
    frozen = proof()
    pins = json.loads((HERE / "products.json").read_bytes())[KEY]
    label = raw(KEY, "xml", pins["xml"], fetch)
    meta, _ = describe(label, KEY)
    data = raw(
        KEY, "tab", pins["tab"], fetch, meta["rows"] * meta["size"] + meta["offset"]
    )
    need(
        sha256(data).hexdigest() == frozen["tab_sha256"]
        and sha256(label).hexdigest() == frozen["xml_sha256"]
        and all(frozen[k] == v for k, v in meta.items())
        and frozen["dt_min_us"] == frozen["dt_max_us"] == 10000
        and frozen["block"] == 24101,
        "changed recording or timestamps",
    )
    (field,) = [
        v
        for v in ET.fromstring(label).findall(".//{*}Field_Character")
        if v.findtext("{*}field_number") == "4"
    ]
    need(field.findtext("{*}name") == "Normalized Signal", "different flux")
    start = int(field.findtext("{*}field_location")) - 1
    end = start + int(field.findtext("{*}field_length"))
    special = {
        float(c.text)
        for c in field.findall("{*}Special_Constants/*")
        if not c.tag.split("}")[-1].startswith("valid_")
    }
    need(0 <= start < end <= meta["size"], "bad label")
    result = {}
    for idx in MASK:
        base = meta["offset"] + idx * 24101 * meta["size"]
        values = [
            float(data[p + start : p + end])
            for p in range(base, base + 24101 * meta["size"], meta["size"])
        ]
        result[idx] = normalize(values, special)
    return result


def draws():
    r = Random(39619820422)
    trials = [(i, None, None, None) for i in MASK]
    for j in range(REPS):
        i = r.choice(MASK)
        x = r.uniform(3, 238)
        trials.extend((i, x, light, j) for light in COUNTS)
    r.shuffle(trials)
    return trials


def inject(y, curve, x, f):
    out = y.copy()
    for j in range(max(0, int(x * 100) - 212), min(len(y), int(x * 100) + 213)):
        out[j] -= DEPTH * f * curve(j / 100 - x, 0.01)
    return out


def stream(population, curve, trials):
    t = [j / 100 for j in range(24101)]
    for key in trials:
        i, x, f, _ = key
        y = population[i]
        yield key, t, y if x is None else inject(y, curve, x, f)


def score(samples, curve):
    trials = draws()
    alarms = []
    seen = set()
    masks = Counter()
    locations = Counter()
    totals = Counter()
    for key, guess in infer(stream(samples, curve, trials)):
        i, x, f, j = key
        need(key not in seen, "duplicate reply")
        seen.add(key)
        if x is None:
            if guess is not None:
                alarms.append(i)
        else:
            totals[i, f] += 1
            if guess is not None and abs(guess - x) <= 0.100:
                masks[f] |= 1 << j
                locations[i, f] += 1
        if len(seen) % 512 == 0:
            print("Replies", len(seen), flush=True)
    need(seen == set(trials) and len(seen) == 2053, "incomplete challenge")
    cells = []
    for f in COUNTS:
        n = masks[f].bit_count()
        cells.append(
            dict(
                fraction=f,
                draws=REPS,
                hits=n,
                mask=f"{masks[f]:0256x}",
                by_window=[[i, locations[i, f], totals[i, f]] for i in MASK],
                lower_ppm=lower(n, REPS, 16),
            )
        )
    a, b = (masks[f] for f in COUNTS)
    return dict(
        product=KEY,
        survey=CAMPAIGN,
        clock=CONTRACT,
        detector=HASH,
        schedule_sha256=sha256(encode(trials)).hexdigest(),
        field_credit=False,
        action="ABSTAIN",
        controls=list(MASK),
        alarms=sorted(alarms),
        cells=cells,
        paired=dict(
            both=(a & b).bit_count(),
            full_only=(a & ~b).bit_count(),
            half_only=(b & ~a).bit_count(),
            neither=REPS - (a | b).bit_count(),
        ),
    )


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--fetch", action="store_true")
    cli.add_argument("--check", action="store_true")
    args = cli.parse_args()
    real = blocks(args.fetch)
    build()
    result = score(real, read(2)[1][1.0])
    payload = encode(result)
    print(
        "CTIO_RESULT",
        json.dumps(result, sort_keys=True, separators=(",", ":")),
        flush=True,
    )
    print("CTIO_DIGEST", sha256(payload).hexdigest())
    dest = WORK / "result.json"
    if dest.exists():
        need(dest.read_bytes() == payload, "different existing trial")
    else:
        with dest.open("xb") as f:
            f.write(payload)
    if args.check:
        need(payload == (HERE / "result.json").read_bytes(), "result drift")
