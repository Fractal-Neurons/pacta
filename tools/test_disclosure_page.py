"""Offline test of /disclosure/ (tools/build_site.py disclosure_page; 0 network calls): the plain ten-clause disclosure policy of
6 Dec 2026, and where it is linked.

1. the ten clauses, in order, each one section with its own id and heading; clause 3 is public notice (publication on pacta.wtf, no
   promise of a separate prior notice), clause 4 says when records are published (Pacta's own checks and the unscheduled checks of the
   public request queue), clause 9 is scope and independence from payment; clause 10 defines the five statuses, the six re-read
   movement states and the evidence grades R1, R2 and R3 (only R1 counts as a closure);
2. no price on the page: no dollar sign anywhere in the file, no fee, USDC or per-call figure, and no rating word in the policy text
   ("verified", "safe" as a word, "score" as a claim of ours: only clause 2 names severity scores and risk ratings, as what Pacta does
   not publish);
3. no promise of what Pacta does not do today: no fixed calendar ("first Tuesday", "publication calendar", "calendar"), no sent notice
   ("sends written notice", "written notice", "hears of") and no "scheduled reads", in the page and in every sibling line (/for-protocols/,
   /methodology/, /request/, llms.txt, llms-full.txt, /llms/);
4. security.txt: Policy is <BASE_URL>/disclosure/, Contact, Expires, Preferred-Languages and Canonical stay;
5. linked from /for-protocols/ (#faq), /methodology/ (#independence) and /request/ (#resolutions), the sitemap, llms.txt, /llms/ and
   llms-full.txt, each with its exact sentence; not from the homepage or the top navigation (both frozen through 16 Dec 2026: the
   homepage file, and the top navigation and footer of the linking pages, are byte-for-byte those of the build at d556c652); the beacon
   keeps /disclosure/ as its own route (docs/b.js).

    python3 -m pytest tools/test_disclosure_page.py   (or: python3 tools/test_disclosure_page.py)
"""
import hashlib
import html
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
DOCS = os.path.join(HERE, "..", "docs")

import build_site as BS  # noqa: E402

CLAUSES = [("publish", "1. What we publish"), ("not-published", "2. What we do not publish"), ("notice", "3. Public notice"),
           ("when-published", "4. When records are published"), ("reply", "5. Right of reply"), ("correction", "6. Correction"),
           ("no-pay-for-silence", "7. No pay-for-silence"), ("no-causation", "8. No causation"),
           ("scope", "9. Scope and independence from payment"), ("definitions", "10. Definitions")]
MOVES = ["CHAIN_ALIGNED", "DOCS_ALIGNED", "CLAIM_WITHDRAWN", "WORSENED", "UNCHANGED", "UNVERIFIABLE"]
# the files that carry the policy or a line about it
SIBLINGS = [("disclosure", "index.html"), ("for-protocols", "index.html"), ("methodology", "index.html"), ("request", "index.html"),
            ("llms.txt",), ("llms-full.txt",), ("llms", "index.html")]
# promises Pacta does not keep today (no fixed calendar, no outbound notice, no scheduled reads); case-insensitive, in every sibling
UNKEPT = ["first tuesday", "publication calendar", "sends written notice", "scheduled reads", "how the protocol hears",
          "calendar", "written notice", "hears of"]
# frozen through 16 Dec 2026: the homepage file and, on the depth-1 pages that link /disclosure/, the top navigation and the footer
# (sha256 of the canonical build at d556c652)
HOME_SHA256 = "511c38900039b7fddd3d6e7b6d0460b241144aa4ea9f1571581e7bedce5834a6"
# 9 Dec 2026: app.src.js moves (/v1/requests/resolutions answers POST), so does the homepage's app.js ?v= stamp; put back exactly once
HOME_STAMP_BACK = (b"app.js?v=2e66861f", b"app.js?v=5cd2998d")
NAV_SHA256 = "8a3c295335ccce0b890b84fb9cc5f54cb9e4778462fa65bd1e391010d26000fe"
FOOTER_SHA256 = "49cd648a94b5b134cc8a5816c493523f88f354a8a770f8389bdf02934b02895c"
NAV_RE = r'<nav data-slot="navigation-menu" class="nav" aria-label="Primary">.*?</nav>'


def read(*p):
    with open(os.path.join(DOCS, *p), encoding="utf-8") as f:
        return f.read()


def text(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def flat(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


class DisclosurePage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = read("disclosure", "index.html")
        cls.article = re.search(r'<article class="memo legal">(.*?)</article>', cls.page, re.S).group(1)
        cls.secs = re.findall(r'<section class="memo-sec" id="([a-z-]+)"><h2>(.*?)</h2>(.*?)</section>', cls.article, re.S)

    def test_ten_clauses_in_order(self):
        self.assertEqual([(i, html.unescape(h)) for i, h, _b in self.secs], CLAUSES)
        self.assertIn("<h1>Disclosure policy</h1>", self.page)
        self.assertIn('<link rel="canonical" href="https://pacta.wtf/disclosure/">', self.page)
        self.assertIn("<title>Disclosure policy · Pacta</title>", self.page)
        self.assertIn("Ten plain rules for what Pacta publishes about a protocol, how publication serves as notice, how a protocol can "
                      "reply and how Pacta corrects a mistake.", text(self.page))
        desc = ("Pacta&#x27;s disclosure policy: what it publishes and never publishes, public notice, when records are published, "
                "right of reply, corrections and definitions.")
        for tag in (f'<meta name="description" content="{desc}">', f'<meta property="og:description" content="{desc}">',
                    f'<meta name="twitter:description" content="{desc}">'):
            self.assertIn(tag, self.page)
        b = {i: flat(body) for i, _h, body in self.secs}                       # tags removed without a space ("queue." stays whole)
        for sid, part in (("publish", "(its verbatim quote, URL, capture date and SHA-256 digest)"),
                          ("publish", "at a named finalized block on a named chain, with the read method stated: Base-EAS-attested or RPC-pinned. Nothing else."),
                          ("not-published", "Severity scores, risk ratings, exploitability claims, safety endorsements or audit seals, attack paths, "
                                            "code-audit opinions, or liquidity and economic judgements."),
                          ("notice", "Publication on pacta.wtf is public notice of a record. Pacta does not promise separate prior notice to a "
                                     "protocol before a record is published."),
                          ("when-published", "Pacta publishes records and re-reads from its own checks and from unscheduled checks of the public "
                                             "request queue. A protocol team never sets or alters when a record is published, and payment never "
                                             "delays or suppresses publication."),
                          ("reply", "no length limit. It is published verbatim and unedited and linked from the protocol's record; Pacta never "
                                    "summarises or characterises it."),
                          ("correction", "keeps the prior text visible, struck through and timestamped. Records are never silently deleted."),
                          ("no-pay-for-silence", "Payment never changes a finding, never delays publication and never removes a record."),
                          ("no-causation", "Pacta never asserts intent or cause, or that anyone acted because of Pacta."),
                          ("scope", "Pacta compares documented control-plane commitments with the deployed on-chain control-plane state at a "
                                    "named block. This is not a smart-contract security audit. Whether a check is free and unscheduled or "
                                    "commissioned by arrangement, Pacta applies the identical rule and returns the identical status at an "
                                    "identical block.")):
            self.assertIn(part, b[sid], (sid, part))
        when = dict((i, body) for i, _h, body in self.secs)["when-published"]
        self.assertIn('<a href="../request/">public request queue</a>', when)
        self.assertEqual(flat(dict((i, body) for i, _h, body in self.secs)["notice"]),
                         "Publication on pacta.wtf is public notice of a record. Pacta does not promise separate prior notice to a protocol "
                         "before a record is published.")

    def test_definitions(self):
        d = dict((i, body) for i, _h, body in self.secs)["definitions"]
        terms = lambda attr: re.findall(r"<dt>(.*?)</dt>", re.search(rf'<dl class="deflist" {attr}>(.*?)</dl>', d, re.S).group(1))  # noqa: E731
        self.assertEqual(terms("data-disclosure-statuses"), ["Aligned", "Protective", "Delta", "Unresolved", "Observed"])
        self.assertEqual(terms("data-disclosure-moves"), MOVES)
        self.assertEqual(terms("data-disclosure-grades"), ["R1", "R2", "R3"])
        t = text(d)
        for part in ("R1 Both sides, the documentation and the chain, freshly re-read in the cycle.", "R2 One side re-read in the cycle.",
                     "R3 A third-party trace note only.", "Only R1 counts as a closure", "it does not expire.",
                     "not that the protocol is low-risk."):
            self.assertIn(part, t, part)

    def test_no_price_and_no_rating_word(self):
        self.assertEqual(self.page.count("$"), 0)                                    # the whole file: head, chrome and policy
        self.assertEqual(self.page.count("USDC"), 0)
        for rx in (r"\bUSDC\b", r"\bUSD\b", r"/\s*call\b", r"\bper call\b", r"\d+(?:\.\d+)?\s*%", r"\bfee\b", r"\bprice", r"\bcost"):
            self.assertIsNone(re.search(rx, text(self.article), re.I), rx)
        policy = text(self.article)
        self.assertNotIn("verified", policy.lower())
        self.assertIsNone(re.search(r"\bsafe\b", policy, re.I))
        self.assertIsNone(re.search(r"\b(?:secure|guarantee[sd]?|certif\w*|endorse[sd]?)\b", policy, re.I))
        # every number in the policy text is a clause number, an evidence grade or a hash name; no count, date or figure
        self.assertEqual(sorted(set(re.findall(r"\d+", policy))), ["1", "10", "2", "256", "3", "4", "5", "6", "7", "8", "9"])
        self.assertEqual(re.findall(r"\b\d+\.", policy), [f"{n}." for n in range(1, 11)])

    def test_no_promise_that_is_not_kept_today(self):
        for p in SIBLINGS:
            low = read(*p).lower()
            for phrase in UNKEPT:
                self.assertEqual(low.count(phrase), 0, (os.path.join(*p), phrase))
        import build_b2a_feeds as B2A
        for phrase in UNKEPT:
            self.assertNotIn(phrase, B2A.LLMS_DISCLOSURE_DOC.lower())

    def test_security_txt_policy(self):
        st = read(".well-known", "security.txt")
        self.assertEqual(st, f"Contact: mailto:{BS.CONTACT}\nExpires: 2027-11-13T00:00:00.000Z\nPreferred-Languages: en\n"
                             f"Canonical: {BS.BASE_URL}/.well-known/security.txt\nPolicy: {BS.BASE_URL}/disclosure/\n")
        self.assertNotIn("for-protocols/#faq", st)

    def test_linked_from_the_named_pages_and_feeds(self):
        fp = read("for-protocols", "index.html")
        faq = re.search(r'<section class="sec" id="faq">.*?</section>', fp, re.S).group(0)
        self.assertIn('<p class="s" data-disclosure-link>What Pacta publishes and never publishes, public notice, a protocol\'s right of reply '
                      'and how Pacta corrects a mistake: the <a href="../disclosure/">disclosure policy</a>.</p>', faq)
        me = read("methodology", "index.html")
        ind = re.search(r'<section class="memo-sec" id="independence">.*?</section>', me, re.S).group(0)
        self.assertIn('<p data-disclosure-link>Public notice, when records are published, right of reply and corrections: the '
                      '<a href="../disclosure/">disclosure policy</a>.</p>', ind)
        rq = read("request", "index.html")
        res = re.search(r'<section class="sec" id="resolutions">.*?</section>', rq, re.S).group(0)
        self.assertIn('Public notice of a record, how a protocol replies to it and how a mistake is corrected: the '
                      '<a href="../disclosure/" data-disclosure-link>disclosure policy</a>.</p>', res)
        self.assertIn(f"<loc>{BS.BASE_URL}/disclosure/</loc>", read("sitemap.xml"))
        import build_b2a_feeds as B2A
        line = "- " + B2A.LLMS_DISCLOSURE_DOC
        self.assertIn("; public notice; when records are published; right of reply; corrections; no pay-for-silence; no causation; "
                      "scope and independence from payment;", B2A.LLMS_DISCLOSURE_DOC)
        self.assertEqual(read("llms.txt").splitlines().count(line), 1)
        self.assertEqual(read("llms-full.txt").splitlines().count(line), 1)
        self.assertIn(html.escape(line, quote=False), read("llms", "index.html"))
        self.assertIn(f"{BS.BASE_URL}/disclosure/", B2A.LLMS_DISCLOSURE_DOC)
        self.assertEqual(B2A.LLMS_DISCLOSURE_DOC.count("$"), 0)

    def test_homepage_and_top_navigation_untouched(self):
        with open(os.path.join(DOCS, "index.html"), "rb") as f:
            hb = f.read()
        self.assertEqual(hb.count(HOME_STAMP_BACK[0]), 1)
        self.assertEqual(hashlib.sha256(hb.replace(*HOME_STAMP_BACK)).hexdigest(), HOME_SHA256)   # byte-identical homepage but the stamp
        home = read("index.html")
        self.assertNotIn("disclosure/", home)
        for p in (("disclosure", "index.html"), ("for-protocols", "index.html"), ("methodology", "index.html"), ("request", "index.html")):
            h = read(*p)
            nav = re.search(NAV_RE, h, re.S).group(0)
            self.assertNotIn("disclosure", nav, p)
            self.assertEqual(hashlib.sha256(nav.encode("utf-8")).hexdigest(), NAV_SHA256, p)
            footer = re.search(r"<footer.*?</footer>", h, re.S).group(0)
            self.assertEqual(hashlib.sha256(footer.encode("utf-8")).hexdigest(), FOOTER_SHA256, p)
        footer = re.search(r"<footer.*?</footer>", self.page, re.S).group(0)
        self.assertNotIn("disclosure/", footer)

    def test_beacon_route(self):
        bjs = read("b.js")
        self.assertIn("|privacy|terms|disclosure|control\\/(timelock|multisig)|", bjs)


if __name__ == "__main__":
    unittest.main()
