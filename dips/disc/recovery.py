"""Paired conditional sensitivity on real baselines. Pinned, isolated detector."""

import argparse
import json
import os
import random
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from math import comb, isfinite, sqrt

from optics import DEPTH, HERE, IMPACTS, WORK, build, diagnostics, read

DIPS = HERE.parent
DETECTOR = DIPS / "detector.py"
HASH = "fcbddd851d9581dae7544d1e57c842828f6fd42b2952fcb1e2f1b978f4406d88"
TRIAL = "b80196f65d6e44ddd0b48e2b1d474637409ea13114f1a2cb67475b46a0d0ee4b"
FILES = {
    "20230824_SOAR.txt": "6173d38389fda34b165e18a335128564ef3336321edf052937c74f465ef566f0",
    "20230824_Silla.txt": "33f800977ff7d7944cd12f274078055197b86aa0b26279bf0b2d799dd1a7af03",
}


def lower(k, n, cells):
    """Bonferroni, one-sided 95 percent CP lower endpoint floored to ppm.

    At p=u/10^6 compare exact integer binomial tails to 1/(20*cells).
    """
    if not (0 <= k <= n and n > 0 and cells >= 1):
        raise ValueError("invalid binomial counts")
    if k == 0:
        return 0
    d = 10**6
    target = d**n // (20 * cells)
    a, b = 0, d
    c = comb(n, k)
    while b - a > 1:
        u = (a + b) // 2
        v = d - u
        term = c * u**k * v ** (n - k)
        total = term
        for i in range(k, n):
            if total > target:
                break
            term = term * (n - i) * u // ((i + 1) * v)
            total += term
        if total <= target:
            a = u
        else:
            b = u
    return a


def infer(trials):
    """A read-only detector sees only centered timestamps and normalized flux."""
    if sha256(DETECTOR.read_bytes()).hexdigest() != HASH:
        raise ValueError("detector changed")
    with subprocess.Popen(
        [sys.executable, "-I", "-u", str(DETECTOR)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    ) as child:
        try:
            for key, t, y in trials:
                child.stdin.write(
                    json.dumps([t, y], allow_nan=False, separators=(",", ":")) + "\n"
                )
                child.stdin.flush()
                answer = json.loads(child.stdout.readline())
                if answer is not None and (
                    type(answer) not in (int, float)
                    or not isfinite(answer)
                    or not t[0] <= answer <= t[-1]
                ):
                    raise ValueError("invalid detector reply")
                yield key, answer
            child.stdin.close()
            if child.stdout.read().strip() or child.wait() != 0:
                raise ValueError("extra output or detector failure")
        finally:
            if child.poll() is None:
                child.kill()


def experiment():
    if sha256((DIPS / "trial.py").read_bytes()).hexdigest() != TRIAL:
        raise ValueError("strip changed")
    sys.path.insert(0, str(DIPS))
    previous = os.getcwd()
    try:
        from trial import clips, profile
    finally:
        os.chdir(previous)
        sys.path.pop(0)
    rng = random.Random(39620261221)
    curves = {f: read(f)[1] for f in (1, 2)}
    strip = {b: profile(2 * sqrt(2.15**2 - b**2)) for b in IMPACTS}
    compare = {}
    frames = {}
    order = []
    blanks = {}
    for file, digest in FILES.items():
        path = DIPS / file
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError("recording changed")
        dt, parts = clips(path)
        frames[file] = (dt, parts)
        for i in range(len(parts)):
            order.append((file, i, None, None, None, None, None))
        blanks[file] = {"blocks": len(parts), "alarms": 0}
        for b in IMPACTS:
            for rep in range(256):
                k, center = rng.randrange(len(parts)), rng.uniform(3, 17)
                for fraction in (1, 0.5):
                    for model in ("strip", 1, 2):
                        order.append((file, k, center, b, fraction, model, rep))
    rng.shuffle(order)

    def challenges():
        for key in order:
            file, k, x, b, fraction, model, _ = key
            dt, parts = frames[file]
            t, y = parts[k]
            if x is not None:
                field = strip[b] if model == "strip" else curves[model][b]
                y = [
                    v - DEPTH * fraction * field(s - x, dt) if abs(s - x) < 2.6 else v
                    for s, v in zip(t, y, strict=True)
                ]
            yield key, t, y

    marks = []
    for key, guess in infer(challenges()):
        file, k, x, b, fraction, model, rep = key
        if x is None:
            blanks[file]["alarms"] += int(guess is not None)
            marks.append("A" if guess is not None else "-")
            continue
        ok = guess is not None and abs(guess - x) <= max(0.1, frames[file][0])
        compare.setdefault((file, b, fraction, rep), {})[model] = ok
        marks.append(str(int(ok)))
    if len(marks) != 9216 + 13 or len(compare) != 3072:
        raise ValueError("unexpected challenge population")
    rows = []
    for file in FILES:
        for b in IMPACTS:
            for f in (1, 0.5):
                counts = Counter()
                for i in range(256):
                    trial = compare[file, b, f, i]
                    s, c, h = trial["strip"], trial[1], trial[2]
                    counts.update(
                        {
                            "strip": s,
                            "circle": c,
                            "fine": h,
                            "gain": c and not s,
                            "loss": s and not c,
                            "refinement_flip": c != h,
                        }
                    )
                rows.append(
                    dict(
                        file=file,
                        impact_km=b,
                        light=f,
                        n=256,
                        circle_lower_ppm=lower(counts["circle"], 256, 24),
                        strip_lower_ppm=lower(counts["strip"], 256, 24),
                        **dict(counts),
                    )
                )
    return {
        "usage": "conditional on two disclosed baselines only",
        "field": "ABSTAIN",
        "detector_sha256": HASH,
        "strip_sha256": TRIAL,
        "photometry": FILES,
        "seed": 39620261221,
        "decisions_sha256": sha256("".join(marks).encode()).hexdigest(),
        "blanks": blanks,
        "paired": rows,
        "optics": diagnostics(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--reuse",
        action="store_true",
        help="development only, use an existing radial grid",
    )
    p.add_argument(
        "--check", action="store_true", help="compare with the published count table"
    )
    a = p.parse_args()
    if not a.reuse:
        build()
    result = experiment()
    path = WORK / "sensitivity.json"
    path.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(path)
    if a.check:
        original = json.loads((HERE / "sensitivity.json").read_text())
        if result != original:
            raise ValueError("paired sensitivity replay changed")
    print("PASS · 6144 paired injections, 3072 refinement replays and 13 blanks")
    for row in result["paired"]:
        print(
            row["file"],
            row["impact_km"],
            row["light"],
            row["strip"],
            row["circle"],
            row["gain"],
            row["loss"],
            row["refinement_flip"],
        )


if __name__ == "__main__":
    main()
