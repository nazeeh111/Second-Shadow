"""Independent check of deployment, response instructions and smallest feasible counts.

Use the original roster and settings. Python 3.11+, standard library only.
"""

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from itertools import combinations, pairwise
from pathlib import Path

P = 1_000_000
CUT = 50_000
HEAD = "site,band,left_km,right_km,miss_ppm,ready_s,group,state"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def dump(x):
    return json.dumps(x, sort_keys=True, allow_nan=False, separators=(",", ":"))


def pairs(values):
    require(len(values) == len(dict(values)), "duplicate field")
    return dict(values)


def natural(s, n):
    require(
        type(s) is str and re.fullmatch("0|[1-9][0-9]*", s) and int(s) <= n, "number"
    )
    return int(s)


def coordinate(s):
    require(re.fullmatch(r"-?(0|[1-9][0-9]{0,5})(\.[0-9]{1,6})?", s), "offset")
    return int(Decimal(s) * P)


def km(x):
    return format(Decimal(x) / P, "f")


def name(s):
    require(re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_ .+-]{0,31}", s), "code")
    return s


def roster(text):
    require(len(text) <= 50000, "roster size")

    def items(row):
        return [v.strip() for v in row.split("\t" if "\t" in row else ",")]

    rows = [
        items(line)
        for line in text.removeprefix("\ufeff")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .split("\n")
        if line.strip()
    ]
    require(2 <= len(rows) <= 193 and rows[0] == HEAD.split(","), "header or length")
    bands, sites, measures = {}, {}, []
    for code, key, u, v, m, s, g, t in rows[1:]:
        key = name(key)
        a, b, q = coordinate(u), coordinate(v), natural(m, P)
        require(a <= b, "endpoints")
        if code == "*":
            require(key not in bands and s == g == "" and t == "target", "target")
            bands[key] = (a, b, q)
            continue
        if g:
            name(g)
        code = name(code)
        require(t in ("fixed", "free", "lost", "spare"), "site state")
        triple = (natural(s, 86400), g, t)
        require(sites.setdefault(code, triple) == triple, "changing site")
        measures.append((code, key, a, b, q))
    for keys in (bands, sites, {v[1] for v in sites.values()}):
        require(len(keys) == len({k.lower() for k in keys}), "capitalization")
    require(0 < len(bands) <= 32 and 0 < len(sites) <= 20, "dimensions")
    require(all(k in bands for _, k, *_ in measures), "band identity")
    clean = [HEAD]
    for k, (a, b, q) in bands.items():
        clean.append(f"*,{k},{km(a)},{km(b)},{q},,,target")
    for code, key, a, b, q in measures:
        delay, group, state = sites[code]
        clean.append(f"{code},{key},{km(a)},{km(b)},{q},{delay},{group},{state}")
    return "\n".join(clean) + "\n", bands, sites, measures


class Reference:
    def __init__(self, text, loss):
        self.text, self.bands, sites, data = roster(text)
        self.sites = sites
        self.names = list(sites)
        self.n = len(sites)
        self.bit = {s: 1 << i for i, s in enumerate(sites)}

        def mask(kinds):
            return sum(self.bit[s] for s, v in sites.items() if v[2] in kinds)

        self.initial = mask({"fixed", "free"})
        self.locked = mask({"fixed"})
        self.anywhere = mask({"fixed", "free", "spare"})
        require(loss in ("one", "none", "group"), "loss")
        self.events = (
            []
            if loss == "none"
            else [i for i in self.bit.values() if self.anywhere & i]
        )
        if loss == "group":
            for group in dict.fromkeys(v[1] for v in sites.values() if v[1]):
                group_mask = sum(
                    self.bit[s]
                    for s, (_, g, t) in sites.items()
                    if g == group and t != "lost"
                )
                if group_mask.bit_count() > 1:
                    self.events.append(group_mask)
        self.curves = {}
        self.necessary = set()
        for key, (a, b, q) in self.bands.items():
            cuts = {2 * a, 2 * b}
            curves = []
            for code, k, x, y, r in data:
                if key != k or y < a or x > b:
                    continue
                x, y = max(a, x), min(b, y)
                # Sum of common failure and the conditional component in trillionths.
                score = P * P - (P - r) * (P - q)
                curves.append((x, y, score, self.bit[code]))
                cuts.update([2 * x, 2 * y])
            points = sorted(cuts)
            probes = cuts | {(l + h) // 2 for l, h in pairwise(points)}
            self.curves[key] = (curves, probes)
            for t in probes:
                eligible = 0
                for x, y, score, site in curves:
                    if 2 * x <= t <= 2 * y and score <= CUT * P:
                        eligible |= site
                self.necessary.add(eligible)

    def ids(self, mask):
        return [s for s in self.sites if mask & self.bit[s]]

    def mobile(self, w):
        return sum(
            self.bit[s]
            for s, (delay, _, t) in self.sites.items()
            if t in {"free", "spare"} and delay <= w
        )

    def examine(self, mask):
        require(not mask & ~self.anywhere, "unavailable site")
        gaps = []
        worst = 0
        for key, (a, b, _) in self.bands.items():
            curves, probes = self.curves[key]
            live = [(x, y, r) for x, y, r, site in curves if mask & site]
            for t in probes:
                worst = max(
                    worst,
                    min((r for x, y, r in live if 2 * x <= t <= 2 * y), default=P * P),
                )
            # Independent closed union, preserving singleton targets and internal points.
            reaches = sorted((x, y) for x, y, r in live if r <= CUT * P)
            last = a
            if a == b and not reaches:
                gaps.append({"band": key, "a": a, "b": b})
            for x, y in reaches:
                if x > last:
                    gaps.append({"band": key, "a": last, "b": x})
                last = max(y, last)
            if last < b:
                gaps.append({"band": key, "a": last, "b": b})
        require(bool(gaps) == (worst > CUT * P), "gap arithmetic")
        return {
            "sites": self.ids(mask),
            "upper_ppm": (worst + P - 1) // P,
            "gaps": gaps,
        }

    def replies(self, mask, r, w):
        start = self.examine(mask)
        require(not start["gaps"], "initial gap")
        actions = []
        for event in self.events:
            remaining = mask & ~event
            allowed = self.mobile(w) & ~(event | mask)
            available = [v for v in self.bit.values() if allowed & v]
            for size in range(r + 1):
                repairs = [
                    sum(combo)
                    for combo in combinations(available, size)
                    if all((remaining | sum(combo)) & c for c in self.necessary)
                ]
                if repairs:
                    break
            require(repairs, "unrepaired outage")
            add = min(repairs)
            audit = self.examine(remaining | add)
            require(not audit["gaps"], "repair gap")
            actions.append(
                {
                    "out": self.ids(event),
                    "add": self.ids(add),
                    "upper_ppm": audit["upper_ppm"],
                }
            )
        return {"initial": start, "action": actions}

    def blocked(self, w):
        start = self.examine(self.initial)
        if start["gaps"]:
            return {"kind": "initial", "all": start}
        for event in self.events:
            any_site = self.examine(self.anywhere & ~event)
            timely = self.examine((self.initial | self.mobile(w)) & ~event)
            yield_case = {"out": self.ids(event), "all": any_site, "timely": timely}
            if any_site["gaps"]:
                kind = "geometry"
            elif timely["gaps"]:
                kind = "notice"
            else:
                kind = "count"
            yield_case["kind"] = kind
            if self.dead[event] & (1 << self.initial):
                return yield_case
        raise ValueError("no obstruction")

    def sets(self, w, r):
        # A bit for every initial subset. Enumerate the failing sets,
        # testing the complement of coverage and universal reserve failure.
        universe = (1 << (1 << self.n)) - 1
        absent = {bit: universe // ((1 << bit) + 1) for bit in self.bit.values()}
        eligible = self.mobile(w)
        base = 0
        for v, z in absent.items():
            if v & self.locked:
                base |= z
            if not v & self.initial:
                base |= universe ^ z

        def misses(out):
            result = 0
            for cell in self.necessary:
                omit = universe
                for v, z in absent.items():
                    if v & cell and not v & out:
                        omit &= z
                result |= omit
            return result

        failed = [base | misses(0)] * (r + 1)
        self.dead = {}
        for event in self.events:
            bad = misses(event)
            for level in range(r + 1):
                failed[level] |= bad
                if level < r:
                    previous = bad
                    for v, z in absent.items():
                        if eligible & v and not event & v:
                            # Every activated eligible reserve must still fail.
                            bad &= (previous >> v) | (universe ^ z)
            self.dead[event] = bad
        return [universe ^ v for v in failed]


def verify(text, loss, spares, warning, usable, claim):
    require(
        type(spares) is int
        and 0 <= spares <= 3
        and type(warning) is int
        and 0 <= warning <= 86400,
        "resources",
    )
    r = Reference(text, loss)
    received = None
    if usable is not None:
        require(
            type(usable) is list
            and len(usable) == len(set(usable))
            and set(usable) <= set(r.names),
            "usable set",
        )
        received = r.examine(sum(r.bit[s] for s in usable))
    base = {
        "format": "ss-relief-2",
        "roster": r.text,
        "warning": warning,
        "spares": spares,
        "loss": loss,
        "field": "ABSTAIN",
        "exclusions": [],
        "received": received,
    }
    require(
        type(claim) is dict
        and all(
            key in claim and dump(claim[key]) == dump(value)
            for key, value in base.items()
        ),
        "wrong inputs or returned set",
    )
    solutions = r.sets(warning, spares)
    require(
        claim.get("status") == ("planned" if solutions[-1] else "blocked"),
        "wrong planning status",
    )
    if not solutions[-1]:
        expected = {**base, "status": "blocked", "reason": r.blocked(warning)}
        conclusion = "No layout under the specified constraints."
    else:
        # Calculate every subset cardinality independently of the solver's bitset construction.
        counts = bytearray(1 << r.n)
        for i in range(1, len(counts)):
            counts[i] = counts[i // 2] + (i % 2)

        def stats(s):
            k, n, first = r.n + 1, 0, None
            for block, byte in enumerate(
                s.to_bytes((s.bit_length() + 7) // 8, "little")
            ):
                while byte:
                    at = block * 8 + (byte & -byte).bit_length() - 1
                    if counts[at] < k:
                        k, n, first = counts[at], 0, at
                    if counts[at] == k:
                        n += 1
                    byte &= byte - 1
            return k, n, first

        frontier = []
        options = []
        for k, s in enumerate(solutions):
            if not s:
                frontier.append(None)
                continue
            a, total, first = stats(s)
            frontier.append(dict(active=a, count=total, **r.replies(first, k, warning)))
            options.append((a + k, k))
        price, reserves = min(options)
        active = price - reserves
        witness = claim["best"]["notice"]
        require(type(witness) is int and 0 <= witness <= warning, "notice")
        k, _, first = stats(r.sets(witness, reserves)[-1])
        require(k == active, "declared warning insufficient")
        if witness:
            require(
                stats(r.sets(witness - 1, reserves)[-1])[0] > active,
                "earlier notice also works",
            )
        best = dict(
            total=price,
            active=active,
            reserves=reserves,
            notice=witness,
            **r.replies(first, reserves, witness),
        )
        flexible = claim["flexible"]["notice"]
        require(type(flexible) is int and 0 <= flexible <= witness, "fleet warning")
        tied = [k for cost, k in options if cost == price]

        def available(lead):
            ready = r.sets(lead, spares)
            for j in tied:
                size, _, start = stats(ready[j])
                if size + j == price:
                    return j, start
            return None

        selected = available(flexible)
        require(selected is not None, "no plan at this warning")
        require(
            flexible == 0 or available(flexible - 1) is None,
            "faster assignment available",
        )
        standby, assignment = selected
        alternative = {
            "total": price,
            "active": price - standby,
            "reserves": standby,
            "notice": flexible,
            **r.replies(assignment, standby, flexible),
        }
        expected = {
            **base,
            "status": "planned",
            "frontier": frontier,
            "best": best,
            "flexible": alternative,
        }
        conclusion = (
            f"Minimum {price} telescopes. {active} active and {reserves} in reserve require at least {witness} s. "
            f"Allowing reassignment before deployment requires at least {flexible} s for the same total."
        )
    require(dump(expected) == dump(claim), "certificate mismatch")
    if received is not None:
        conclusion += f" Returned subset bound {received['upper_ppm']} ppm."
    return "VERIFIED. " + conclusion + " Field ABSTAIN."


class Arguments(argparse.ArgumentParser):
    def error(self, message):
        self.exit(1, "REJECTED. Check arguments and paths.\n")


def main():
    cli = Arguments(description=__doc__, allow_abbrev=False)
    cli.add_argument("roster", type=Path)
    cli.add_argument("proof", type=Path)
    for key in ("loss", "spares", "warning", "usable"):
        cli.add_argument("--" + key, action="append")
    args = cli.parse_args()

    def unique(items, default):
        if items is None:
            return default
        require(len(items) == 1, "repeated option")
        return items[0]

    try:
        names = None
        if args.usable:
            source = Path(unique(args.usable, None))
            require(source.stat().st_size <= 2048, "usable size")
            names = [
                v.strip()
                for v in source.read_text(encoding="utf8").splitlines()
                if v.strip()
            ]
        require(
            args.roster.stat().st_size <= 60000
            and args.proof.stat().st_size <= 3000000,
            "size",
        )
        claim = json.loads(args.proof.read_bytes(), object_pairs_hook=pairs)
        print(
            verify(
                args.roster.read_text(encoding="utf8"),
                unique(args.loss, "one"),
                natural(unique(args.spares, "2"), 3),
                natural(unique(args.warning, "0"), 86400),
                names,
                claim,
            )
        )
    except (
        ValueError,
        InvalidOperation,
        OSError,
        KeyError,
        IndexError,
        TypeError,
        RecursionError,
    ):
        print(
            "REJECTED. Use the original inputs, usable set, settings and unmodified proof.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
