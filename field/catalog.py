"""Public, bounded ADQL queries. Catalog rows remain in the local working copy."""

import csv
from hashlib import sha256
import io
import gzip
from xml.etree import ElementTree as ET
import json
import math
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
WORK = HERE.parent / ".work/target"
SEAL = "74a934c79dbdc0721f837390b85b5c347a26679ea152d498101088c88c2e7144"
EVENT = "fd7804339fecfd84d7583732124e0ce65617ef8a86bc834614fc96e5d7ac27a8"
DR3 = "3378935816413954176"
RA = 99.7767375
DEC = 21.517733055555556
SERVICES = {
    "ari": "https://gaia.ari.uni-heidelberg.de/tap/sync",
    "esa": "https://gea.esac.esa.int/tap-server/tap/sync",
    "aip": "https://gaia.aip.de/tap/sync",
}
COMMON = (
    "source_id ref_epoch ra dec pmra pmdec parallax ruwe ipd_frac_multi_peak "
    "ipd_gof_harmonic_amplitude phot_g_mean_mag bp_rp visibility_periods_used "
    "ra_error dec_error pmra_error pmdec_error ra_dec_corr ra_pmra_corr ra_pmdec_corr "
    "dec_pmra_corr dec_pmdec_corr pmra_pmdec_corr"
).split()
EXTRA = {
    "dr3": "non_single_star duplicated_source astrometric_params_solved".split(),
    "dr4": "astrometry_origin unreliable_astrometry unreliable_g_photometry astrometric_params blended".split(),
}
NEIGHBORS = (
    "source_id dr3_source_id angular_distance magnitude_difference "
    "proper_motion_propagation probable_match"
).split()
CAP = 4097


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(raw):
    return sha256(raw).hexdigest()


def encode(data):
    return (json.dumps(data, sort_keys=True, allow_nan=False, indent=2) + "\n").encode()


def event():
    path = HERE.parent / "event.json"
    require(
        digest((HERE / "plan.md").read_bytes()) == SEAL
        and digest(path.read_bytes()) == EVENT,
        "different plan or event",
    )
    v = json.loads(path.read_bytes())
    require(
        v["dr3"] == DR3 and v["icrf"] == "06 39 06.4170 +21 31 03.839",
        "different source",
    )
    return v


def identifier(value):
    require(
        isinstance(value, str)
        and value.isascii()
        and value.isdecimal()
        and value == str(int(value))
        and 0 < int(value) < 2**63,
        "invalid source identifier",
    )
    return value


def number(cell):
    if cell.strip().lower() in ("", "null", "nan"):
        return None
    value = float(cell)
    require(math.isfinite(value), "nonfinite field")
    return value


def bit(cell):
    value = cell.lower()
    if value in ("", "null", "?"):
        return None
    if value in ("true", "t", "1"):
        return True
    if value in ("false", "f", "0"):
        return False
    raise ValueError("invalid flag")


def query(name, ids=()):
    if name == "dr3_neighbourhood":
        table = "gaiadr4.dr3_neighbourhood"
        columns = NEIGHBORS
        where = f"dr3_source_id={DR3}"
    elif name == "nss":
        table = "gaiadr4.nss_multiplicity"
        columns = ["source_id", "number_of_pairs"]
        require(0 < len(ids) < 128, "no usable candidate list")
        where = "source_id IN (" + ",".join(sorted(map(identifier, ids))) + ")"
    else:
        require(name in EXTRA, "unsupported source")
        table = "gaia" + name + ".gaia_source"
        columns = COMMON + EXTRA[name]
        where = f"1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{RA},{DEC},0.05))"
    sql = (
        f"SELECT TOP {CAP} " + ",".join(columns) + " FROM " + table + " WHERE " + where
    )
    count = "SELECT COUNT(*) AS census_n FROM " + table + " WHERE " + where
    return columns, sql, count


def classify_response(raw):
    # Allow only known status descriptions, never service text or raw values.
    preface = raw[:25000].decode("utf-8", errors="ignore").lower()
    keywords = [
        "error",
        "unsupported",
        "invalid",
        "query_status",
        "not found",
        "unauthorized",
        "not available",
        "not supported",
        "unknown column",
        "column",
        "table",
        "not exist",
        "database",
        "incorrect",
        "failed",
        "syntax",
        "timeout",
        "adql",
        "busy",
        "forbidden",
        "unavailable",
        "too many",
        "overload",
        "captcha",
        "votable",
        "html",
        "maintenance",
        "login",
        "authenticated",
        "gateway",
        "archive",
        "redirect",
        "moved",
        "temporary",
        "read-only",
        "access denied",
        "cloudflare",
        "deprecated",
        "disabled",
        "processing",
        "format",
    ]
    print(
        "Service indicators",
        len(raw),
        [k for k in keywords if k in preface],
        flush=True,
    )


def decode(raw, columns):
    if raw.lstrip().startswith(b"<"):
        classify_response(raw)
        try:
            root = ET.fromstring(raw)
        except ET.ParseError:
            raise ValueError("invalid TAP document") from None
        require(root.tag.split("}")[-1] == "VOTABLE", "not a table")
        status = [
            v.get("value")
            for v in root.findall(".//{*}INFO")
            if v.get("name") == "QUERY_STATUS"
        ]
        require(status and all(v == "OK" for v in status), "TAP failure or overflow")
        tables = root.findall(".//{*}TABLE")
        require(len(tables) == 1, "expected one table")
        fields = [v.get("name", "").lower() for v in tables[0].findall("{*}FIELD")]
        require(fields == columns, "different fields")
        block = tables[0].find("{*}DATA/{*}TABLEDATA")
        require(block is not None, "unsupported encoding")
        result = []
        for row in block.findall("{*}TR"):
            items = [(cell.text or "").strip() for cell in row.findall("{*}TD")]
            require(len(items) == len(columns), "truncated data row")
            result.append(dict(zip(columns, items, strict=True)))
        require(len(result) < CAP, "incomplete field")
        return result

    rd = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    header = next(rd, [])
    keys = [x.lower().strip() for x in header]
    if keys != columns:
        print(
            "Column count",
            len(keys),
            "absent required fields",
            sorted(set(columns) - set(keys)),
            flush=True,
        )
        classify_response(raw)
    require(keys == columns, "different fields")
    result = []
    for row in rd:
        if not row:
            continue
        require(len(row) == len(columns), "truncated data row")
        result.append(dict(zip(columns, (v.strip() for v in row), strict=True)))
    require(len(result) < CAP, "incomplete field")
    return result


def fetch(host, sql):
    params = urlencode(
        dict(
            REQUEST="doQuery",
            LANG="ADQL",
            FORMAT="votable/td" if host == "ari" else "csv",
            QUERY=sql,
            MAXREC=CAP,
        )
    )
    dest = SERVICES[host]
    # Small, indexed read-only queries. No TAP authentication or async job.
    req = Request(
        dest + "?" + params if host == "esa" else dest,
        data=None if host == "esa" else params.encode(),
        headers={
            "User-Agent": "Second-Shadow/1.0 (https://github.com/nazeeh111/Second-Shadow)"
        },
    )
    try:
        with urlopen(req, timeout=110) as stream:
            require(stream.status == 200, "unavailable service")
            raw = stream.read(5_000_001)
            print(
                "Response type",
                host,
                stream.headers.get_content_type(),
                len(raw),
                flush=True,
            )
    except HTTPError as failed:
        classify_response(failed.read(25000))
        raise
    require(0 < len(raw) <= 5_000_000, "out-of-range response")
    if raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as g:
            raw = g.read(5_000_001)
        require(len(raw) <= 5_000_000, "oversized table")
    return raw


def collect(name, ids=(), *, online=False, base=WORK):
    columns, sql, count = query(name, ids)
    errors = {}
    for host in SERVICES:
        if name == "dr3" and host == "ari":
            continue
        files = [
            base / (host + "-" + name + suffix + ".tap") for suffix in ("", "-count")
        ]
        try:
            if all(p.is_file() for p in files):
                raw, check = [p.read_bytes() for p in files]
            elif online:
                raw = fetch(host, sql)
                decode(raw, columns)
                check = fetch(host, count)
            else:
                continue
            result = decode(raw, columns)
            control = decode(check, ["census_n"])
            require(
                len(control) == 1 and control[0]["census_n"] == str(len(result)),
                "count disagreement",
            )
            keys = [identifier(row["source_id"]) for row in result]
            require(len(keys) == len(set(keys)), "duplicated source")
            result.sort(key=lambda r: r["source_id"])
            base.mkdir(exist_ok=True, parents=True)
            for target, content in zip(files, (raw, check), strict=True):
                if target.exists():
                    require(target.read_bytes() == content, "existing data differ")
                else:
                    with target.open("xb") as f:
                        f.write(content)
            print("Verified", host, name, len(result), flush=True)
            return result, dict(
                service=host,
                rows=len(result),
                query=digest(sql.encode()),
                count_query=digest(count.encode()),
                normalized=digest(encode(result)),
                data=digest(raw),
                control=digest(check),
            )
        except (OSError, ValueError, URLError, csv.Error) as error:
            # No response, user-supplied paths or raw catalog values in public logs.
            status = type(error).__name__
            if isinstance(error, HTTPError):
                status += " " + str(error.code)
            if type(error) is ValueError and str(error) in (
                "different fields",
                "count disagreement",
                "duplicated source",
                "incomplete field",
                "truncated data row",
                "invalid source identifier",
            ):
                status += " " + str(error)
            errors[host] = status
            print("Unusable", host, name, status, flush=True)
    raise ValueError("no complete response for " + name + " " + str(errors))


def load(online=False, base=WORK):
    event()
    records, pins = {}, {}
    for name in ("dr3_neighbourhood", "dr3", "dr4"):
        try:
            records[name], pins[name] = collect(name, online=online, base=base)
        except ValueError:
            continue
    ids = [v["source_id"] for v in records.get("dr3_neighbourhood", [])]
    require(
        ids and all(r["dr3_source_id"] == DR3 for r in records["dr3_neighbourhood"]),
        "no verified DR4 cross-match",
    )
    records["nss"], pins["nss"] = collect("nss", ids, online=online, base=base)
    require(
        set(pins) == {"dr3_neighbourhood", "dr3", "dr4", "nss"}, "missing collection"
    )
    return records, pins
