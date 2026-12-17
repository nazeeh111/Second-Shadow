"""Export compact public counts for a static, network-independent reader."""

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIPS = HERE.parent
WEB = DIPS.parent / "docs"
SITE = {
    (k.split("_")[0]).upper(): k
    for k in (
        "u12_ctio_400cm",
        "u16_palomar_508cm",
        "u23_ctio_400cm",
        "u25_palomar_508cm",
        "u103_palomar_508cm",
        "u9539_ctio_400cm",
    )
}


def need(flag, why):
    if not flag:
        raise ValueError(why)


def load(path):
    return json.loads((DIPS / path).read_bytes())


def extract():
    rows = load("nights/results.json")
    blocks = load("nights/blocks.json")
    rates = load("nights/weights.json")
    pairs = load("gaps/results.json")
    need(
        rows["verdict"] == "ABSTAIN"
        and rows["field_false_exclusion_rate"] is None
        and not pairs["field_credit"]
        and not rates["field_credit"],
        "scope",
    )
    study = {}
    for event, identifier in SITE.items():
        key = identifier + "_2200nm_counts-v-time_occult"
        r = rows["tables"][key]
        series = []
        for b in blocks["by_table"][key]:
            record = [b["block"], b["control_candidates"]]
            for group in ("full", "half"):
                v = b[group]
                record.append(
                    [
                        v["n"],
                        v.get("first", 0),
                        v.get("second_only", 0),
                        v.get("off_time_only", 0),
                        v.get("quiet", 0),
                        v.get("veto_first", 0) + v.get("veto_second", 0),
                    ]
                )
            series.append(record)
        need(r["blocks"] == len(series), "block membership")
        for j, tag in enumerate(("full", "half"), 2):
            c = r[tag]
            actual = [sum(s[j][i] for s in series) for i in range(6)]
            need(
                actual
                == [
                    c["n"],
                    c["first"],
                    c["second_only"],
                    c["off_time_only"],
                    c["quiet"],
                    c["veto_first"] + c["veto_second"],
                ],
                "arithmetic",
            )
        study[event] = {
            "site": "Palomar" if "palomar" in identifier else "Cerro Tololo",
            "items": series,
            "limits": [r[k]["lower_either_ppm"] for k in ("full", "half")],
        }
    prefix = SITE["U16"] + "_2200nm_counts-v-time_occult"
    u16 = rates["uncredited_localization"][prefix]
    need(u16["full"] == u16["half"], "weight result")
    proof = u16["full"]["exact"]
    gaps = [r["gap_us"] for r in pairs["phase"]]
    indices = {k: [] for k in ("geometric", "optical")}
    for item in pairs["cells"]:
        pos = (item["denominator"] - 1) * 2 + int(item["order"] == "after")
        target = indices[item["model"]]
        need(
            pos * len(gaps) + gaps.index(item["gap_us"]) == len(target), "series order"
        )
        target.append(
            [item[k] for k in ("eligible", "joint", "review", "scored", "lower_ppm")]
        )
    need(len(gaps) == 11 and all(len(v) == 44 for v in indices.values()), "settings")
    return {
        "sites": study,
        "weights": [
            len(study["U16"]["items"]),
            proof["bad_lower_ppm"],
            u16["full"]["pooled"]["upper_ppm"],
        ],
        "gaps": gaps,
        "settings": indices,
        "controls": pairs["primary_only"],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    payload = (
        "const recordingStudy = " + json.dumps(extract(), separators=(",", ":")) + ";\n"
    ).encode()
    out = WEB / "recovery-data.js"
    if args.write:
        out.write_bytes(payload)
    need(out.read_bytes() == payload, "derived data changed")
    print("Six recordings, 87 blocks, U16 bounds and 88 two-body cells verified.")


if __name__ == "__main__":
    main()
