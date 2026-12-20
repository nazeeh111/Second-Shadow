"""Bind every optical, computational and cohort input before signal access."""

import json

from .source import HERE, ROOT, need, package, seal

FRAME = "fd4ddb9b8604d5b07ce090cb329351e5184fd499"
LOCK = HERE / "binding.json"
NAMES = [
    "plan.md",
    "frame.json",
    "inputs.md",
    "challenge.md",
    "labels.json",
    "registry.json",
    "cohort.json",
    "times-a.json",
    "times-b.json",
    "times-c.json",
    "times-d.json",
    "__init__.py",
    "source.py",
    "labels.py",
    "timegate.py",
    "cohort.py",
    "veto.py",
    "inject.py",
    "contrast.cpp",
    "scan.py",
    "independent.py",
    "experiment.py",
    "binding.py",
    "score.py",
    "intervals.py",
    "test_intervals.py",
    "test_source.py",
    "test_labels.py",
    "test_timegate.py",
    "test_veto.py",
    "test_experiment.py",
]
PRIOR = [
    "gaps/linux-profile.b64",
    "gaps/macos-profile.b64",
    "gaps/ports.py",
    "gaps/peaks.py",
    "gaps/boxes.c",
    "disc/optics.py",
    "nights/blind.py",
    "nights/registry.py",
    "nights/recount.py",
]


def snapshot():
    history = json.loads((ROOT / "dips/nights/lock.json").read_bytes())
    old = list(history["files"])
    names = sorted(
        set(
            old
            + ["dips/nights/lock.json"]
            + ["dips/" + n for n in PRIOR]
            + ["dips/sweep/" + n for n in NAMES]
        )
    )
    files = {}
    for name in names:
        need(
            name.startswith("dips/")
            and ".." not in name
            and not (ROOT / name).is_symlink(),
            "wrong analysis input",
        )
        files[name] = seal((ROOT / name).read_bytes())
    need(
        all(files[k] == v for k, v in history["files"].items()),
        "earlier procedure changed",
    )
    return package(
        {
            "files": files,
            "cohort_revision": FRAME,
            "purpose": "arrival-coverage-v1",
            "field_credit": False,
        }
    )


def verify():
    expected = LOCK.read_bytes()
    need(snapshot() == expected, "different detector or cohort")
    return seal(expected)
