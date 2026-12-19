"""Metadata-only masks from the 46 confirmed tables. Never index the photometry."""

import argparse
import json
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from dips.nights import maskcheck, opus, screen

from . import labels, source
from .source import HERE, WORK, need, seal

LABELS = "26dbff17748abe2fe67393992ec461c9b9605c3dca4a5c9cd126206f1c93c4f6"
COLUMNS = [
    [0, 16, "second", ""],
    [54, 64, "", ""],
    [96, 109, "Kilometer", ""],
    [111, 123, "Kilometer", ""],
    [200, 204, "", ""],
    [206, 210, "", ""],
]
GROUPS = tuple("abcd")


def read_labels():
    data = (HERE / "labels.json").read_bytes()
    need(seal(data) == LABELS, "different XML inventory")
    doc = json.loads(data)
    meta = labels.catalog()
    need(
        doc["plan"] == source.PLAN
        and doc["registry"] == source.REGISTRY
        and doc["table_downloaded"] is doc["field_credit"] is False
        and set(doc["products"]) == set(meta)
        and set(doc["manifests"]) == set(source.design()["sites"]),
        "changed membership",
    )
    for key, entry in doc["products"].items():
        need(
            entry["layout"] == COLUMNS
            and entry["rows"] * 212 + 264 == meta[key]["tab"]["bytes"],
            "unexpected column order or length",
        )
    return doc


def groups():
    """Balance download size without looking at any sample."""
    counts = dict.fromkeys(GROUPS, 0)
    chunks = {k: [] for k in counts}
    table = labels.catalog()
    for key in sorted(table, key=lambda k: (-table[k]["tab"]["bytes"], k)):
        group = min(counts, key=lambda k: (counts[k], k))
        chunks[group].append(key)
        counts[group] += table[key]["tab"]["bytes"]
    need(
        sum(counts.values()) == 10590254420 and sum(map(len, chunks.values())) == 46,
        "incomplete transfer partition",
    )
    return chunks


def streams(key, folder, base, fetch):
    """Prefer an existing verified local copy. Use only the approved base and paths."""
    catalog = labels.catalog()
    doc = read_labels()
    need(
        key in catalog and base in (labels.rms.NASA, *labels.rms.MIRRORS),
        "unknown table",
    )
    site = source.KEY.fullmatch(key)[1]
    entry = catalog[key]
    reference = doc["products"][key]
    manifest = labels.get(base, site, site + ".txt", 12_000_000, fetch)
    need(seal(manifest) == doc["manifests"][site], "different RMS version")
    labels.agree(site, catalog, manifest)
    source.save_or_check(WORK / (site + ".txt"), manifest)
    xml = labels.get(base, site, key + ".xml", entry["xml"]["bytes"], fetch)
    need(labels.detach(xml, key, entry) == reference, "different XML")
    source.save_or_check(WORK / (key + ".xml"), xml)
    source.save_or_check(folder / (key + ".xml"), xml)
    count = entry["tab"]["bytes"]
    local = WORK / (key + ".tab")
    if local.exists():
        need(
            local.is_file()
            and not local.is_symlink()
            and local.stat().st_size == count,
            "wrong local table",
        )
        data = local.read_bytes()
    else:
        need(fetch, "no cached file")
        url = base + "uranus_occ_" + site + "/data/global/" + key + ".tab"
        data = labels.rms.download(url, count, base)
    need(
        len(data) == count and source.digest_md5(data) == entry["tab"]["md5"],
        "different global time series",
    )
    with (folder / (key + ".tab")).open("xb") as file:
        file.write(data)
    return (
        xml,
        data,
        {
            "xml_sha256": reference["xml_sha256"],
            "tab": entry["tab"]["md5"],
            "rows": reference["rows"],
        },
    )


def scan(xml, key, data):
    info, cols, banned = screen.structure(xml, key)
    need(
        4 not in cols
        and set(cols) == {1, 7, 8, 14, 15}
        and all(w.stop <= 54 or w.start >= 64 for w in cols.values()),
        "photometry in timing pass",
    )
    result = screen.screen(list(screen.unpack(data, info, cols, banned)))
    return {**result, "tab_sha256": seal(data)}


def second(folder, key, spec):
    """Run the original independent histogram reader in an isolated directory."""
    previous = maskcheck.WORK
    try:
        maskcheck.WORK = folder
        return maskcheck.reconstruct(key, spec)
    finally:
        maskcheck.WORK = previous


@contextmanager
def staging():
    # Some managed filesystems permit unlinking generated files but leave
    # a protected empty directory. Never tolerate a leftover raw file.
    WORK.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(
        dir=WORK, prefix="timing-", ignore_cleanup_errors=True
    ) as scratch:
        folder = Path(scratch)
        yield folder
    need(not folder.exists() or not any(folder.iterdir()), "scratch files remain")


def both(key, base, fetch):
    with staging() as folder:
        xml, data, spec = streams(key, folder, base, fetch)
        result = scan(xml, key, data)
        del data
        verify = second(folder, key, spec)
        need(verify == result, "different time readers")
    return result


def run(group, fetch):
    base = opus.resolve() if fetch else labels.rms.NASA
    items = groups()[group]
    rows = {}
    for key in items:
        try:
            rows[key] = both(key, base, fetch)
            print("Timing agreement", key, len(rows[key]["eligible"]), flush=True)
        except (ValueError, OSError, KeyError, TypeError, ArithmeticError) as err:
            source.fail(key, err)
    need(set(rows) == set(items), "incomplete timing group")
    return {
        "frame": source.SCOPE,
        "labels": LABELS,
        "registry": source.REGISTRY,
        "plan": source.PLAN,
        "group": group,
        "tables": rows,
        "field_credit": False,
        "flux_parsed": False,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("group", choices=GROUPS)
    cli.add_argument("--fetch", action="store_true")
    opt = cli.parse_args()
    source.expose("times-" + opt.group, run(opt.group, opt.fetch))
