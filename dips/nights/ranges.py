"""Check declared PDS validity and scaling rules in the detached labels only."""

import json
from decimal import Decimal
from xml.etree import ElementTree as ET

from . import maskcheck as audit

EXPECTED = {**audit.FIVE, "normalized signal": 4}


def identify(xml):
    result = {}
    for field in ET.fromstring(xml).findall(
        ".//{*}Record_Character/{*}Field_Character"
    ):
        title = field.findtext("{*}name").casefold()
        if title not in EXPECTED:
            continue
        n = int(field.findtext("{*}field_number"))
        audit.require(n == EXPECTED[title] and n not in result, "ambiguous field")
        limits = {}
        for section in field.findall("{*}Special_Constants"):
            for item in section:
                t = item.tag.rsplit("}", 1)[-1]
                if t.startswith("valid_"):
                    audit.require(t not in limits, "ambiguous bound")
                    limits[t] = str(Decimal(item.text))
        factor = Decimal(field.findtext("{*}scaling_factor", "1"))
        offset = Decimal(field.findtext("{*}value_offset", "0"))
        if (factor, offset) != (1, 0):
            limits["factor"] = str(factor)
            limits["offset"] = str(offset)
        result[n] = limits
    audit.require(len(result) == len(EXPECTED), "incomplete label")
    return {n: v for n, v in result.items() if v}


def check():
    _, labels = audit.inventory()
    rules = {}
    for name, spec in sorted(labels.items()):
        xml = (audit.WORK / (name + ".xml")).read_bytes()
        audit.require(audit.sha(xml) == spec["xml_sha256"], "substituted XML")
        found = identify(xml)
        print(
            "VALIDITY",
            name,
            json.dumps(found, sort_keys=True, separators=(",", ":")),
            flush=True,
        )
        if found:
            rules[name] = found
    audit.require(
        not rules,
        "unhandled bounds or calibration in XML, stop before signal processing",
    )
    print(
        "Checked 66 field definitions in 11 detached labels. No declared validity bounds or nonidentity scaling."
    )


if __name__ == "__main__":
    check()
