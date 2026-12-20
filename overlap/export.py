"""Bind an offline illustration to the independently checked arc fractions."""

import argparse
import json

from . import check

HERE = check.HERE
SITE = HERE.parent / "docs/contact.html"


def render():
    raw = (HERE / "bounds.json").read_bytes()
    check.check(raw)
    payload = json.dumps(json.loads(raw), separators=(",", ":"), sort_keys=True)
    html = (HERE / "layout.html").read_text()
    for marker, source in (
        ("/*CONTACT_STYLE*/", (HERE / "style.css").read_text()),
        ("/*CONTACT_SCRIPT*/", (HERE / "contact.js").read_text()),
        ("__CONTACT_DATA__", payload),
    ):
        check.need(
            html.count(marker) == 1 and "</script" not in source, "unexpected block"
        )
        html = html.replace(marker, source)
    return html.encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true")
    body = render()
    if cli.parse_args().write:
        SITE.write_bytes(body)
    check.need(SITE.read_bytes() == body, "rebuild the interactive comparison")
    print("contact.html", len(body), "bytes. ABSTAIN")
