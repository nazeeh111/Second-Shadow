"""Date-disjoint replay on the five-column schema, blinded same detector."""

import hashlib
import json
import math
import random
import subprocess
import sys
from pathlib import Path
from statistics import median

from extract import members
from trial import V, profile

out = Path("transfer")
for line in (out / "freeze.sha256").read_text().splitlines():
    digest, name = line.split()
    if hashlib.sha256(Path(name).read_bytes()).hexdigest() != digest:
        raise ValueError(name)


def select(b):
    rows = [tuple(map(float, l.split())) for l in b.splitlines() if l.strip()]
    ts = [r[1] for r in rows]
    dt = median(t - s for s, t in zip(ts, ts[1:]) if t > s)
    for i, start in enumerate(ts):
        if start + 20 > ts[-1]:
            break
        seg = []
        for row in rows[i:]:
            if row[1] >= start + 20:
                break
            seg.append(row)
        if len(seg) < 18 or not all(
            len(r) == 5 and abs(r[3] - 1) <= 0.02 and math.isfinite(r[2]) for r in seg
        ):
            continue
        u = [r[1] - start for r in seg]
        if any(abs(t - s - dt) > 0.2 * dt for s, t in zip(u, u[1:])):
            continue
        scale = median(r[2] for r in seg)
        return dict(start=start, cadence=dt, t=u, y=[r[2] / scale for r in seg])


if len(sys.argv) > 1:
    clips = {}
    for name, b in members(open(sys.argv[1], "rb")):
        if name.startswith("20230824") or len(b.splitlines()[0].split(b"\t")) != 5:
            continue
        clips[name] = dict(sha256=hashlib.sha256(b).hexdigest(), segment=select(b))
    (out / "clips.json").write_text(json.dumps(clips, indent=1) + "\n")
clips = json.loads((out / "clips.json").read_text())
rng = random.Random(40723)
truth = []
report = {}
shapes = {d: profile(d) for d in (4.3, 26.66)}
for name, data in sorted(clips.items()):
    c = data["segment"]
    if not c:
        continue
    dt, t, y = c["cadence"], c["t"], c["y"]
    report[name] = dict(cadence=dt, blank=0, small=0, large=0, decision="ABSTAIN")
    truth.append((name, "blank", None, 0, t, y))
    for d, f in shapes.items():
        for _ in range(128):
            x = rng.uniform(3, 17)
            inj = [
                v - (1 - 10 ** (-0.52)) * f(s - x, dt) if abs(s - x) < 2.6 else v
                for s, v in zip(t, y)
            ]
            truth.append(
                (
                    name,
                    "small" if d == 4.3 else "large",
                    x,
                    max(dt, 0.1, 0.2 * d / V),
                    t,
                    inj,
                )
            )
rng.shuffle(truth)
payload = "".join(json.dumps(row[-2:]) + "\n" for row in truth)
pred = subprocess.run(
    [sys.executable, "-I", "detector.py"],
    input=payload,
    capture_output=True,
    text=True,
    check=True,
).stdout
for (name, key, x, tol, *_), line in zip(truth, pred.splitlines(), strict=True):
    hit = json.loads(line)
    report[name][key] += int(hit is not None and (x is None or abs(hit - x) <= tol))
result = dict(
    selected=report,
    dates=len({k[:8] for k in report}),
    total_files=len(clips),
    total={a: sum(v[a] for v in report.values()) for a in ["small", "large", "blank"]},
    per_size=128 * len(report),
    challenge_sha256=hashlib.sha256(payload.encode()).hexdigest(),
    predictions_sha256=hashlib.sha256(pred.encode()).hexdigest(),
)
(out / "results.json").write_text(json.dumps(result, indent=2) + "\n")
print(result)
