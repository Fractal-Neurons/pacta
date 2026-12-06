"""Offline test of the machine-readable JSON pointer in <head> (tools/build_site.py head(alt_json=...); 0 network calls).

4 Dec 2026: the homepage and every protocol page name their JSON twin with one <link rel="alternate" type="application/json">:
/ points at api/v1/scorecards.json and /protocols/<slug>/ at ../<slug>.json. The href is relative, so a --base-path staging copy
(stage_site) keeps it pointing inside the mount; it sits beside the llms.txt alternates, after the 1.2 KB social block, and no
other page carries it. A <link> in <head> renders nothing (0 visual change).

6 Dec 2026: /control/multisig/ names its JSON twin too, the multisig-quorums snapshot on the API host. That one is absolute
(https://api.pacta.wtf/v1/snapshots/multisig-quorums: the API host counts the calls, a static file would not be), so a --base-path
staging copy leaves it as it is.

6 Dec 2026: the two research briefs (tools/research_briefs.py) name theirs, relative: /briefs/<slug>/ points at ../<slug>.json.
A record page keeps its one link (the multisig-quorums snapshot it points to in its links block is not its JSON twin).

    python3 -m pytest tools/test_json_alternate_link.py   (or: python3 tools/test_json_alternate_link.py)
"""
import glob
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from urllib.parse import urljoin

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_site as BS  # noqa: E402

DOCS = os.path.join(HERE, "..", "docs")
LINK_RE = re.compile(r'<link rel="alternate" type="application/json" href="([^"]*)">')
HOME_HREF = "api/v1/scorecards.json"
MULTISIG_HREF = "https://api.pacta.wtf/v1/snapshots/multisig-quorums"
BRIEF_SLUGS = ("control-plane-2026-12-06", "post-quantum-readiness-2026-12-06")


def read(*p):
    with open(os.path.join(DOCS, *p), encoding="utf-8") as f:
        return f.read()


def head_of(page):
    return page[:page.index("</head>")]


class HeadUnit(unittest.TestCase):
    def test_head_emits_one_link_only_when_asked(self):
        h = BS.head("T", "D", BS.BASE_URL + "/x/", prefix="../", alt_json="../x.json")
        self.assertEqual(LINK_RE.findall(h), ["../x.json"])
        # beside the other alternates: after the text/html llms.txt mirror, before the scripts
        self.assertLess(h.index('<link rel="alternate" type="text/html"'), h.index('type="application/json"'))
        self.assertLess(h.index('type="application/json"'), h.index("theme.js"))
        self.assertEqual(LINK_RE.findall(BS.head("T", "D", BS.BASE_URL + "/x/")), [], "no alt_json, no link")

    def test_href_is_escaped(self):
        self.assertEqual(LINK_RE.findall(BS.head("T", "D", BS.BASE_URL + "/", alt_json='a"b&c.json')), ["a&quot;b&amp;c.json"])


class BuiltPages(unittest.TestCase):
    def test_homepage_points_at_scorecards_json(self):
        page = read("index.html")
        self.assertEqual(LINK_RE.findall(page), [HOME_HREF])
        self.assertIn(LINK_RE.search(page).group(0), head_of(page))
        self.assertEqual(urljoin("https://pacta.wtf/", HOME_HREF), "https://pacta.wtf/api/v1/scorecards.json")
        with open(os.path.join(DOCS, *HOME_HREF.split("/")), encoding="utf-8") as f:
            self.assertIsInstance(json.load(f), dict)

    def test_every_protocol_page_points_at_its_json(self):
        pages = sorted(glob.glob(os.path.join(DOCS, "protocols", "*", "index.html")))
        slugs = [os.path.basename(os.path.dirname(p)) for p in pages]
        with open(os.path.join(DOCS, "api", "v1", "scorecards.json"), encoding="utf-8") as f:
            sc = json.load(f)
        self.assertEqual(sorted(slugs), sorted(c["slug"] for c in sc["protocols"]), "one page per scorecard")
        self.assertEqual(len(slugs), 324)
        for slug, p in zip(slugs, pages):
            with open(p, encoding="utf-8") as f:
                page = f.read()
            self.assertEqual(LINK_RE.findall(page), [f"../{slug}.json"], slug)
            self.assertIn(LINK_RE.search(page).group(0), head_of(page), slug)
            target = os.path.join(DOCS, "protocols", f"{slug}.json")
            self.assertTrue(os.path.isfile(target), slug)
            with open(target, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["slug"], slug)
            self.assertEqual(urljoin(f"https://pacta.wtf/protocols/{slug}/", f"../{slug}.json"), f"https://pacta.wtf/protocols/{slug}.json")

    def test_multisig_page_points_at_the_snapshot(self):
        page = read("control", "multisig", "index.html")
        self.assertEqual(LINK_RE.findall(page), [MULTISIG_HREF])
        self.assertIn(LINK_RE.search(page).group(0), head_of(page))
        self.assertEqual(BS.B2A.X402_URL + "/v1/snapshots/multisig-quorums", MULTISIG_HREF)
        # beside the other alternates: after the text/html llms.txt mirror, before the scripts
        self.assertLess(page.index('<link rel="alternate" type="text/html"'), page.index('type="application/json"'))
        self.assertLess(page.index('type="application/json"'), page.index("theme.js"))

    def test_research_briefs_point_at_their_json(self):
        for slug in BRIEF_SLUGS:
            page = read("briefs", slug, "index.html")
            self.assertEqual(LINK_RE.findall(page), [f"../{slug}.json"], slug)
            self.assertIn(LINK_RE.search(page).group(0), head_of(page), slug)
            self.assertEqual(urljoin(f"https://pacta.wtf/briefs/{slug}/", f"../{slug}.json"), f"https://pacta.wtf/briefs/{slug}.json")
            with open(os.path.join(DOCS, "briefs", f"{slug}.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["slug"], slug)

    def test_no_other_page_carries_it(self):
        want = ({os.path.join(DOCS, "index.html"), os.path.join(DOCS, "control", "multisig", "index.html")}
                | {os.path.join(DOCS, "briefs", s, "index.html") for s in BRIEF_SLUGS}
                | set(glob.glob(os.path.join(DOCS, "protocols", "*", "index.html"))))
        for p in glob.glob(os.path.join(DOCS, "**", "*.html"), recursive=True):
            if p in want:
                continue
            with open(p, encoding="utf-8") as f:
                self.assertEqual(LINK_RE.findall(f.read()), [], os.path.relpath(p, DOCS))

    def test_social_block_and_head_budget_hold(self):
        raw = read("index.html").encode()
        hpos, bpos = raw.find(b"<head>"), raw.find(b"<body")
        tw_end = raw.find(b">", raw.find(b'name="twitter:image"')) + 1
        self.assertLessEqual(tw_end - hpos, 1200)
        self.assertLess(raw.find(b'type="application/json"'), bpos)
        self.assertGreater(raw.find(b'type="application/json"'), tw_end, "after the 1.2 KB social block")
        self.assertLess(bpos, 3100)


class StagingCopy(unittest.TestCase):
    def test_base_path_copy_keeps_the_link_inside_the_mount(self):
        tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
        try:
            os.makedirs(os.path.join(tmp, "protocols", "lagoon"))
            os.makedirs(os.path.join(tmp, "control", "multisig"))
            shutil.copy(os.path.join(DOCS, "index.html"), os.path.join(tmp, "index.html"))
            shutil.copy(os.path.join(DOCS, "control", "multisig", "index.html"), os.path.join(tmp, "control", "multisig", "index.html"))
            shutil.copy(os.path.join(DOCS, "protocols", "lagoon", "index.html"), os.path.join(tmp, "protocols", "lagoon", "index.html"))
            BS.stage_site(tmp, "/website-test")
            with open(os.path.join(tmp, "index.html"), encoding="utf-8") as f:
                home = f.read()
            with open(os.path.join(tmp, "protocols", "lagoon", "index.html"), encoding="utf-8") as f:
                lag = f.read()
            self.assertIn('data-base-path="/website-test"', home)
            self.assertEqual(LINK_RE.findall(home), [HOME_HREF])
            self.assertEqual(LINK_RE.findall(lag), ["../lagoon.json"])
            with open(os.path.join(tmp, "control", "multisig", "index.html"), encoding="utf-8") as f:
                self.assertEqual(LINK_RE.findall(f.read()), [MULTISIG_HREF], "absolute: the staging copy leaves it as it is")
            self.assertEqual(urljoin("https://host/website-test/", HOME_HREF), "https://host/website-test/api/v1/scorecards.json")
            self.assertEqual(urljoin("https://host/website-test/protocols/lagoon/", "../lagoon.json"), "https://host/website-test/protocols/lagoon.json")
        finally:
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
