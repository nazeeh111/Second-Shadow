"""Run the registered December 30 field audit. Keep catalogue rows local."""

import argparse
import json
from pathlib import Path

from field import catalog as cat
from field import diagnostic as diag
from field import pair_index, regional
from field.catalog import require

from ..field23 import stellar as sky
from . import sources as s

INVENTORY = "1cb37c415d9c6bd23798fb925fd5d6be407af101888ad1beec011e6e8086e170"
CHART = {
    "event": 111934,
    "star": s.STAR,
    "plan": s.PLAN,
    "pixels": [900, 720],
    "chart_sha256": "2fdbd98f0b90a723bd4c98bedf9cd438957d2d44e401f3ef0caacf4e67f1effc",
    "page_sha256": "9b40580929afce869619c9c8ca711508731595749e92644fd34c672d75e0e60c",
}
STAR = sky.Target(
    111934,
    s.STAR,
    (15 * (6 + 29 / 60 + 50.6175 / 3600), 21 + 33 / 60 + 0.019 / 3600),
    "2026-12-30T15:57:13.0Z",
    2.1905 * 149597870.7 * diag.MAS,
    1.08,
    "5312",
    s.PLAN,
    s.REV,
)
SUMMARY = s.HOME / "stellar.json"


def prior():
    ref, _ = s.inputs()
    require(
        (s.HOME / "chart.json").read_bytes() == cat.encode(CHART)
        and ref["astrometric"] == "06 29 50.6175 +21 33 00.019"
        and ref["printed"] == STAR.epoch
        and float(ref["pa_deg"]) == STAR.angle
        and float(ref["distance_au"]) == 2.1905,
        "changed field",
    )
    data = s.INVENTORY.read_bytes()
    require(cat.digest(data) == INVENTORY, "manifest")
    inventory = json.loads(data)
    expected = s.catalogue()
    selected = inventory["partitions"]
    require(selected.keys() == expected.keys(), "catalogues")
    paths = []
    for group, r in selected.items():
        reread = s.selected(group, [h + "  " + name for name, h in r["files"].items()])
        require({**expected[group], "files": reread} == r, "changed selection")
        paths.extend(Path(n).name for n in reread)
    require(
        len(paths) == len(set(paths)) == 9
        and set(paths) == inventory["products"].keys()
        and sum(v["bytes"] for v in inventory["products"].values()) == 967194504,
        "file list or size",
    )
    return inventory


def collect(online):
    import duckdb

    prior()
    if online:
        require(s.forecast_page() == CHART, "reassess the live chart first")
    paths = s.release(INVENTORY, online)
    groups = {k: paths[k] for k in regional.BY_FOLDER.values()}
    pairs = {}
    for key in pair_index.LABELS:
        (single,) = paths[key]
        pairs[key] = single
    require(len(groups["dr3"]) == 1 and len(groups["dr4"]) == 3, "wrong region")
    with duckdb.connect(":memory:", config={"threads": "2"}) as db:
        result = sky.objects(groups, pairs, db, STAR)
    require(
        result["event"] == 111934
        and result["dr3_id"] == s.STAR
        and result["region"] == "5312"
        and result["action"] == "ABSTAIN"
        and not any(
            result[key]
            for key in ("exclusion", "path_update", "blend_cleared", "complete_cone")
        ),
        "unexpected credit",
    )
    result["inventory_sha256"] = INVENTORY
    return cat.encode(result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check the identifiers and manifests offline",
    )
    opts = parser.parse_args()
    if opts.check:
        prior()
        print("111934, 9 verified product identities. No observing credit.")
    else:
        output = collect(opts.fetch)
        if SUMMARY.exists():
            require(SUMMARY.read_bytes() == output, "new aggregate")
        print(
            "Stellar30",
            json.dumps(
                json.loads(output),
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            ),
        )
        print("::notice title=EastStellar::" + cat.digest(output))
