"""Documentation and website integrity tests (no network).

Checks that every relative link and image in the README, Markdown documentation and research
website resolves; that every SVG is well-formed and carries <title>/<desc> for accessibility; that
website images have alt text and no link escapes the Pages root (docs/); and that badges point to
workflows that exist. Run: python -m unittest tests/test_documentation.py -v
"""
from __future__ import annotations

import re
import sys
import unittest
import xml.dom.minidom
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MD_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s#]+)(?:#[^)]*)?\)")
HTML_ATTR = re.compile(r"""(?:src|href)=["']([^"'#]+)(?:#[^"']*)?["']""")


def markdown_files():
    return [ROOT / "README.md", ROOT / "DATA_AVAILABILITY.md", ROOT / "CHANGELOG.md", *sorted(DOCS.glob("*.md"))]


def local(target: str) -> bool:
    return not target.startswith(("http://", "https://", "mailto:", "data:"))


class _Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.imgs, self.links, self.ids = [], [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "img":
            self.imgs.append(a)
        if tag == "a" and "href" in a:
            self.links.append(a["href"])


class DocumentationTests(unittest.TestCase):
    def test_markdown_relative_links_resolve(self):
        broken = []
        for f in markdown_files():
            text = f.read_text(encoding="utf-8")
            targets = MD_LINK.findall(text) + HTML_ATTR.findall(text)
            for t in targets:
                if local(t) and not (f.parent / t).exists():
                    broken.append(f"{f.relative_to(ROOT)} -> {t}")
        self.assertEqual(broken, [])

    def test_svg_assets_are_well_formed_and_accessible(self):
        svgs = sorted((DOCS / "assets").glob("*.svg"))
        self.assertGreaterEqual(len(svgs), 4)
        for p in svgs:
            dom = xml.dom.minidom.parse(str(p))
            root = dom.documentElement
            self.assertEqual(root.tagName, "svg", p.name)
            self.assertTrue(root.getAttribute("viewBox"), f"{p.name}: viewBox missing")
            self.assertTrue(root.getElementsByTagName("title"), f"{p.name}: <title> missing")
            if p.name.startswith(("architecture", "reproducibility", "quality", "renal-faers")):
                self.assertTrue(root.getElementsByTagName("desc"), f"{p.name}: <desc> missing")

    def test_website_assets_alt_text_and_pages_root(self):
        html = (DOCS / "index.html").read_text(encoding="utf-8")
        c = _Collector(); c.feed(html)
        self.assertTrue(c.imgs)
        for img in c.imgs:
            self.assertTrue(img.get("alt", "").strip(), f"image without alt text: {img.get('src')}")
            self.assertTrue((DOCS / img["src"]).is_file(), f"missing image: {img['src']}")
        for href in c.links:
            if href.startswith("#"):
                self.assertIn(href[1:], c.ids, f"broken in-page anchor {href}")
            elif local(href):
                self.assertFalse(href.startswith("../"), f"link escapes the Pages root: {href}")
                self.assertTrue((DOCS / href.split("#")[0]).exists(), f"missing local target: {href}")
        self.assertIn('name="viewport"', html)
        self.assertIn('lang="en"', html)

    def test_readme_badges_reference_existing_workflows(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for wf in set(re.findall(r"actions/workflows/([\w.-]+\.yml)", readme)):
            self.assertTrue((ROOT / ".github" / "workflows" / wf).is_file(), wf)

    def test_readme_contains_no_absolute_local_paths(self):
        for f in markdown_files():
            self.assertIsNone(re.search(r"(?i)\b[A-Z]:[\\/](Users|RENAL|R_Temp)", f.read_text(encoding="utf-8")), f.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
