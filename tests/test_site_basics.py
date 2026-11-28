from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
import unittest


SITE_ROOT = Path(__file__).resolve().parent.parent
SITE_PAGES = sorted(SITE_ROOT.glob("*.html"))


class SitePageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.language = None
        self.title = []
        self.in_title = False
        self.description = None
        self.links = []

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "html":
            self.language = attributes.get("lang")
        elif tag == "title":
            self.in_title = True
        elif tag == "meta" and attributes.get("name", "").lower() == "description":
            self.description = attributes.get("content")
        elif tag == "a":
            self.links.append(attributes)

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title.append(data)


def parse_page(page):
    parser = SitePageParser()
    parser.feed(page.read_text(encoding="utf-8"))
    return parser


class SiteBasicsTests(unittest.TestCase):
    def test_each_page_has_language_title_and_description(self):
        self.assertTrue(SITE_PAGES, "expected to find site pages")

        for page in SITE_PAGES:
            with self.subTest(page=page.name):
                parsed = parse_page(page)
                self.assertTrue(parsed.language, f"{page.name} is missing html lang")
                self.assertTrue("".join(parsed.title).strip(), f"{page.name} is missing a title")
                self.assertTrue(parsed.description, f"{page.name} is missing a description")

    def test_relative_page_links_resolve_within_site(self):
        for page in SITE_PAGES:
            parsed = parse_page(page)
            for link in parsed.links:
                href = link.get("href", "")
                parts = urlsplit(href)
                if parts.scheme or parts.netloc or href.startswith("#"):
                    continue

                pathname = unquote(parts.path)
                target = SITE_ROOT / pathname.lstrip("/") if pathname.startswith("/") else page.parent / pathname
                target = target.resolve()
                with self.subTest(page=page.name, href=href):
                    self.assertTrue(
                        target == SITE_ROOT or SITE_ROOT in target.parents,
                        f"{page.name} links outside the site: {href}",
                    )
                    if target.is_dir():
                        target /= "index.html"
                    self.assertTrue(target.is_file(), f"{page.name} links to missing file: {href}")

    def test_new_tab_links_use_safe_rel_attributes(self):
        new_tab_links = 0
        for page in SITE_PAGES:
            for link in parse_page(page).links:
                if link.get("target", "").lower() != "_blank":
                    continue

                new_tab_links += 1
                rel = set(link.get("rel", "").lower().split())
                with self.subTest(page=page.name, href=link.get("href")):
                    self.assertIn("noopener", rel)
                    self.assertIn("noreferrer", rel)

        self.assertGreater(new_tab_links, 0, "expected to find at least one link opening a new tab")


if __name__ == "__main__":
    unittest.main()
