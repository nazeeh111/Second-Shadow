"""Recover the stellar warnings and scales from the published derived records."""

import json
from math import hypot, isclose, pi

from . import catalog as cat
from . import environment as env
from . import environment_index as registry
from . import pair_index as ix
from . import pairs, recheck, regional
from .catalog import require

RECORD = "dd6c5822873df903f778b3e127bd845b10e002456ff3e7042fdcdc4351b35122"


def evaluate(first, second, third):
    require(
        first["plan"] == cat.SEAL
        and second["plan"] == pairs.PLAN
        and third["plan"] == env.PLAN
        and first["manifest"] == regional.PINS
        and first["scope"] == regional.SCOPE
        and second["regional"] == ix.BASE
        and second["pair_index"] == pairs.PINS
        and third["pair_comparison"] == registry.PAIRS
        and third["manifest"] == env.INVENTORY,
        "wrong exercise or partition",
    )
    require(
        all(
            x["action"] == "ABSTAIN" and x["path_update"] is False
            for x in (first, second, third)
        )
        and first["complete_cone"] is second["complete_cone"] is False
        and first["blend_cleared"] is second["blend_cleared"] is False
        and third["field_credit"] is False,
        "unexpected field claim",
    )
    for path, expected in (
        ("pair-plan.md", pairs.PLAN),
        ("pair-files.json", pairs.PINS),
        ("environment-plan.md", env.PLAN),
    ):
        require(
            cat.digest((cat.HERE / path).read_bytes()) == expected, "changed pair input"
        )
    sources = [
        (regional.inputs(), first["files"]),
        (json.loads((cat.HERE / "pair-files.json").read_bytes()), second["files"]),
        (env.inventory(), third["products"]),
    ]
    for index, records in sources:
        require(
            {k.split("/")[-1] for r in index.values() for k in r["files"]}
            == set(records)
            and all(
                len(v["sha256"]) == 64 and 0 < v["bytes"] <= 850_000_000
                for v in records.values()
            ),
            "incomplete file list",
        )
    layers = first["catalog_layers"]
    (old,) = layers["dr3"]
    (star,) = [v for v in layers["dr4"] if v["probable_association"] is True]
    (other,) = [v for v in layers["dr4"] if v["probable_association"] is False]
    require(
        old["source_digest"] == cat.digest(cat.DR3.encode())
        and old["ruwe_matches_forecast"]
        and star["multiplicity_entry"]
        and star["nss_pairs"] == 1
        and other["unreliable_astrometry"]
        and other["unreliable_g_photometry"],
        "changed target or qualifications",
    )
    v = cat.event()
    scale = pi * v["distance_au"] * 149597870.7 / 648000000
    require(
        isclose(scale, first["km_per_mas"], abs_tol=6e-8)
        and isclose(
            scale / abs(v["speed_kms"]), first["seconds_per_mas"], abs_tol=6e-8
        ),
        "different scale",
    )
    ap = star["aperture"]
    require(
        [r["arcsec"] for r in ap] == [1, 2, 3, 5, 10]
        and [r["count"] for r in ap] == [1, 1, 2, 2, 3],
        "unexpected aperture",
    )
    q = ap[0]["other_over_target"]
    z = second["stellar"]
    require(
        q == z["g_ratio"]
        and abs(1 / q - other["aperture"][0]["other_over_target"]) < 0.001
        and abs(z["other_star_light_fraction"] - q / (1 + q)) < 1e-6
        and z["probable_star_light_fraction"] + z["other_star_light_fraction"] == 1,
        "wrong light fraction",
    )
    duo = [r["linear_projection"] for r in (star, other)]
    test = z["linear_at_event"]
    a, b = [abs(duo[0][k] - duo[1][k]) for k in ("delta_east_mas", "delta_north_mas")]
    require(
        abs(hypot(a, b) - test["separation_mas"]) < 0.0003
        and abs(
            abs(duo[0]["cross_scale_km"] - duo[1]["cross_scale_km"]) - test["cross_km"]
        )
        < 0.0002,
        "wrong projected scale",
    )
    for item in [test, z["catalog_epoch"]]:
        distance = hypot(
            item["cross_km"], item["absolute_seconds"] * abs(v["speed_kms"])
        )
        require(
            abs(distance - scale * item["separation_mas"]) < 0.001,
            "inconsistent projected components",
        )
    (ref,) = second["relations"]
    (opt,) = second["pair_tables"]["OpticalPair"]["records"]
    group = third["association"]
    require(
        ref["additional_ids"] == 1
        and not ref["other_candidate_in_list"]
        and not opt["both_candidates"]
        and opt["primary"] == "probable"
        and opt["secondary"] == "additional"
        and group["same_id"]
        and group["both_in_dr4_tile"]
        and not group["optical_same_nearest_mas"]
        and abs(opt["separation_mas_nearest_integer"] - group["optical_catalog_mas"])
        < 1,
        "unexpected membership",
    )
    (join,) = third["joins"]
    require(
        (join["main"], join["environment"]) == ("probable", "probable_sea")
        and {q["component"] for q in third["image_components"]}
        == {"probable_sea", "other"}
        and all(
            u["parent"] == "probable"
            and u["comparison"]["linear_disagreement_mas"] == 0
            for u in third["image_components"]
        ),
        "unverified component mapping",
    )
    (alternative,) = [s for s in third["astrometry"] if s["source"] == "probable"]
    r = alternative["comparison"]
    require(
        alternative["unreliable"]
        and abs(
            r["cross_scale_km"] - duo[0]["cross_scale_km"] - r["cross_disagreement_km"]
        )
        <= 0.0002,
        "primary alternative changed",
    )
    return round((1 - 10 ** (-0.4 * v["drop_mag"])) * q / (1 + q), 6)


def main():
    file = cat.HERE / "environment.json"
    require(cat.digest(file.read_bytes()) == RECORD, "different archive")
    v = evaluate(recheck.load(), registry.previous(), json.loads(file.read_bytes()))
    print(
        "Three stellar IDs, 12 regional files, nominal faint-only depth", v, "ABSTAIN"
    )


if __name__ == "__main__":
    main()
