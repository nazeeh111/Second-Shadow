"""Regression checks on the public packet, including metadata added after the freeze."""

import hashlib
import json
import unittest
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path
from unittest.mock import patch

import public_packet

ROOT = Path(__file__).resolve().parent
SITE = "https://nazeeh111.github.io/Second-Shadow/"
DOI = "10.5281/zenodo.25340979"


class Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.links = []

    def handle_starttag(self, tag, attrs):
        row = dict(attrs)
        if tag == "meta" and row.get("name") == "description":
            self.meta["description"] = row["content"]
        if tag == "meta" and row.get("name", "").startswith("citation_"):
            if row["name"] in self.meta:
                raise ValueError("duplicate paper metadata")
            self.meta[row["name"]] = row["content"]
        if tag == "a":
            self.links.append(row["href"])


class Publication(unittest.TestCase):
    def test_authored_metadata(self):
        public = public_packet.public_files()
        for name, data in public.items():
            self.assertEqual(data, (ROOT / "docs" / name).read_bytes())
        doc = public["index.html"].decode()
        head = Meta()
        head.feed(doc)
        data = json.loads(
            doc.split('<script type="application/ld+json">')[1].split("</script>")[0]
        )
        paper, software = data["@graph"]
        self.assertEqual(paper["headline"], head.meta["citation_title"])
        self.assertEqual(software["author"], paper["author"])
        self.assertEqual(paper["identifier"][0]["value"], head.meta["citation_doi"])
        self.assertEqual(head.meta["citation_doi"], DOI)
        self.assertIn('doi: "' + DOI + '"', (ROOT / "CITATION.cff").read_text())
        self.assertIn("https://doi.org/" + DOI, head.links)
        self.assertEqual(paper["encoding"]["contentUrl"], SITE + "aeolia.pdf")
        self.assertEqual(head.meta["citation_pdf_url"], SITE + "aeolia.pdf")
        self.assertIn("aeolia.pdf", head.links)
        self.assertIn("arrivals.html", head.links)
        self.assertIn("frame-check.html", head.links)
        self.assertIn("frame-check.html#111934", head.links)
        self.assertIn("frame-check.html#111927", head.links)
        self.assertIn("contact.html", head.links)
        self.assertIn("aeolia23.html", head.links)
        self.assertIn("aeolia30.html", head.links)
        for file in (
            "aeolia30.zip",
            "aeolia30.pdf",
            "response30.html",
            "coverage30.html",
            "relief.html",
        ):
            self.assertIn(file, head.links)
        self.assertIn("21 December archive · Germany", doc)
        self.assertIn("3376075917951396096", doc)
        self.assertIn("Window closed.", doc)
        self.assertIn("16:56:12 UTC check", doc)
        self.assertIn("The outcome is unknown.", doc)
        self.assertIn("Archive of three", head.meta["description"])
        self.assertNotIn("before travel", doc)
        self.assertIn(
            public_packet.PROJECT + "/blob/main/cadence/east/after.md", head.links
        )
        self.assertNotIn("Field sheet 01", doc)
        self.assertNotIn("21 Dec 2026", head.meta["description"])
        self.assertIn("<b>15:54:45–16:00:15 UTC</b>", doc)
        self.assertLess(doc.index("30 December map"), doc.index("21 December archive"))
        self.assertIn(public_packet.PROJECT + "/blob/main/field/after.md", head.links)
        self.assertIn(
            public_packet.PROJECT + "/blob/main/cadence/field23/after.md", head.links
        )
        self.assertIn("23 December archive", doc)
        self.assertIn("No moon model is excluded", doc)
        self.assertIn("<b>07:12:45–07:18:15 UTC</b>", doc)
        self.assertEqual(public["aeolia.pdf"], (ROOT / "paper/aeolia.pdf").read_bytes())
        self.assertIn(
            public_packet.PROJECT + "/archive/refs/heads/main.zip", head.links
        )
        self.assertEqual(len(public["coverage.csv"].splitlines()), 1)
        self.assertEqual(len(public["contacts23.csv"].splitlines()), 1)
        self.assertEqual(
            public["contacts23.csv"],
            (ROOT / "cadence/field23/contacts.csv").read_bytes(),
        )
        self.assertEqual(len(public["sites.csv"].splitlines()), 57)
        self.assertEqual(sum("openstreetmap.org/" in link for link in head.links), 18)

    def test_sitemap(self):
        pages = ET.parse(ROOT / "docs/sitemap.xml")
        urls = [e.text for e in pages.findall(".//{*}loc")]
        self.assertEqual(len(urls), len(set(urls)))
        for url in urls:
            self.assertTrue(url.startswith(SITE))
            self.assertTrue(
                (ROOT / "docs" / (url[len(SITE) :] or "index.html")).is_file()
            )
        self.assertIn(SITE + "aeolia.pdf", urls)
        self.assertIn(SITE + "recovery.html", urls)
        self.assertIn(SITE + "arrivals.html", urls)
        self.assertIn(SITE + "frame-check.html", urls)
        self.assertIn(SITE + "contact.html", urls)
        self.assertIn(SITE + "aeolia23.html", urls)
        self.assertIn(SITE + "aeolia23.pdf", urls)
        self.assertIn(SITE + "aeolia30.html", urls)
        self.assertIn(SITE + "aeolia30.pdf", urls)

    def test_abort_on_inconsistent_source(self):
        read = Path.read_bytes
        for name in (
            "coverage.csv",
            "paper/aeolia.pdf",
            "publication/head.html",
            "publication/citation.html",
            "field/after.json",
            "cadence/field23/after.json",
            "cadence/field23/contacts.csv",
            "docs/aeolia23.html",
            "cadence/east/forecast.json",
            "cadence/east/after.json",
            "docs/aeolia30.html",
            "docs/aeolia30.zip",
            "docs/response30.html",
            "docs/coverage30.html",
            "docs/relief.html",
            "docs/aeolia30.csv",
            "docs/contacts30.csv",
            "docs/timing30.csv",
        ):

            def corrupt(path, key=name):
                return read(path) + (b"changed" if path == ROOT / key else b"")

            with patch.object(Path, "read_bytes", corrupt):
                self.assertRaisesRegex(
                    ValueError, "unexpected public input", public_packet.public_files
                )

    def test_frozen_inputs(self):
        self.assertEqual(
            hashlib.sha256((ROOT / "forecast.json").read_bytes()).hexdigest(),
            "80bdd37c1412cdd5c9ddeadc9e76a72439a3ade0d31321a21e384817781850f7",
        )


if __name__ == "__main__":
    unittest.main()
