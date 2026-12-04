"""Offline test of the badge-tier table and evidence counts of /integrations/vault-factories/ (tools/build_site.py badge_tier_rows();
0 network calls).

4 Dec 2026: the table showed hard-coded example badges, and four of the seven drifted as protocols changed tier (the Unresolved row
showed Lagoon's Delta badge). Each populated tier now shows the badge of one protocol in that tier (the first by slug), with the tier's
label in the alt text and the tier's count; a tier with no protocol shows its label as text, no example badge. The introduction tells
the evidence basis (Base-EAS-attested / RPC-pinned) apart from the Observed tier (RPC-pinned and documentation not assessed).

    python3 -m pytest tools/test_vault_factories_tiers.py   (or: python3 tools/test_vault_factories_tiers.py)
"""
import html
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import build_lookup as LK  # noqa: E402
import build_site as BS  # noqa: E402

DOCS = os.path.join(HERE, "..", "docs")
ROW_RE = re.compile(r'<tr data-tier="([a-z_]+)"><td>(.*?)</td><td class="num">([\d,]+)</td><td>(.*?)</td></tr>', re.S)
IMG_RE = re.compile(r'<img class="cp-badge" src="\.\./\.\./badges/([a-z0-9-]+)\.svg" alt="([^"]*)" height="20">')


def read(*p):
    with open(os.path.join(DOCS, *p), encoding="utf-8") as f:
        return f.read()


def text(h):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def flat(h):
    """the text as read: tags dropped without a space (inline <code> keeps its punctuation next to it)"""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


# the site-wide count phrases of verify_site_v2 M4 ("N RPC-pinned", "N Base-EAS-attested" must equal the catalog totals)
M4_PHRASE = re.compile(r"\b\d[\d,]* (?:RPC-(?:observed|Observed|pinned)|Base-EAS[- ]attested)\b")


def are(n):
    return f"{n:,} {'is' if n == 1 else 'are'}"


class BuiltPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = read("integrations", "vault-factories", "index.html")
        cls.pj = json.loads(read("api", "v1", "protocols.json"))
        cls.tier_of = {p["slug"]: p["badge"]["tier"] for p in cls.pj["protocols"]}
        cls.rows = ROW_RE.findall(cls.page)

    def test_seven_rows_in_order_with_the_catalog_counts(self):
        self.assertEqual([r[0] for r in self.rows], list(BS.VF_TIER_ORDER))
        self.assertEqual(set(BS.VF_TIER_ORDER), set(LK.BADGE_TIERS))
        totals = self.pj["totals"]["badgeTiers"]
        for t, _cell, n, _d in self.rows:
            self.assertEqual(int(n.replace(",", "")), totals.get(t, 0), t)
        self.assertEqual(sum(totals.values()), self.pj["totals"]["protocols"])

    def test_each_example_badge_is_in_its_rows_tier(self):
        shown = 0
        for t, cell, n, d in self.rows:
            label = LK.BADGE_TIERS[t][0]
            m = IMG_RE.fullmatch(cell)
            if int(n.replace(",", "")) == 0:
                self.assertIsNone(m, t)
                self.assertEqual(text(cell), f"{label} no protocol now", t)
                self.assertIn("No protocol is in this tier now, so no example badge is shown.", d, t)
                continue
            self.assertIsNotNone(m, t)
            slug, alt = m.group(1), html.unescape(m.group(2))
            shown += 1
            self.assertEqual(self.tier_of[slug], t, slug)                                   # the catalog puts it in this tier
            self.assertEqual(slug, min(s for s, t_ in self.tier_of.items() if t_ == t), t)   # the first by slug
            self.assertEqual(alt, f"{LK.BADGE_TITLE}: {label} (example: {slug})")
            svg = read("badges", f"{slug}.svg")                                             # the image says the row's tier
            self.assertIn(f"<title>{html.escape(LK.BADGE_TITLE)}: {html.escape(label, quote=False)} ({slug})</title>", svg, slug)
            self.assertIn(f'aria-label="{LK.BADGE_TITLE}: {html.escape(label, quote=False)}"', svg, slug)
        self.assertEqual(shown, sum(1 for v in self.pj["totals"]["badgeTiers"].values() if v))

    def test_meanings_name_the_evidence_basis(self):
        by = {t: text(d) for t, _c, _n, d in self.rows}
        ps = self.pj["protocols"]
        for t, word in (("aligned_rpc_pinned", "matches the documentation"), ("parameter_delta", "differs from the documentation")):
            e = sum(1 for p in ps if p["badge"]["tier"] == t and p["evidenceBasis"] == "eas_attested")
            r = sum(1 for p in ps if p["badge"]["tier"] == t and p["evidenceBasis"] == "rpc_observed")
            self.assertIn(word, by[t])
            self.assertTrue(e and r, t)                                                     # both bases are in both tiers today
            self.assertIn(f"; of these protocols, {are(e)} Base-EAS-attested, {are(r)} RPC-pinned (not EAS-attested) and compared with "
                          f"{'its' if r == 1 else 'their'} documentation.", by[t], t)
        for t, _c, _n, d in self.rows:                                                       # no per-tier number reads as a site-wide count
            self.assertIsNone(M4_PHRASE.search(text(d)), t)
        self.assertTrue(by["aligned"].startswith("Base-EAS-attested;"))
        self.assertFalse([p["slug"] for p in ps if p["badge"]["tier"] == "aligned" and p["evidenceBasis"] != "eas_attested"])
        self.assertTrue(by["rpc_observed"].startswith("RPC-pinned only:"))
        self.assertFalse([p["slug"] for p in ps if p["badge"]["tier"] == "rpc_observed" and p["documentationComparison"] != "not_assessed"])

    def test_introduction_tells_rpc_pinned_from_observed(self):
        ps = self.pj["protocols"]
        n_rpc = sum(1 for p in ps if p["evidenceBasis"] == "rpc_observed")
        n_obs = sum(1 for p in ps if p["evidenceBasis"] == "rpc_observed" and p["documentationComparison"] == "not_assessed")
        n_cmp = sum(1 for p in ps if p["evidenceBasis"] == "rpc_observed" and p["documentationComparison"] == "compared")
        self.assertEqual((n_rpc, n_obs + n_cmp, n_obs), (self.pj["totals"]["rpcObserved"], n_rpc, self.pj["totals"]["badgeTiers"]["rpc_observed"]))
        t = flat(self.page)
        self.assertIn(f'{len(ps)} protocols, of which {self.pj["totals"]["easAttested"]} are Base-EAS-attested (evidenceBasis: "eas_attested", '
                      f'documentation compared) and {n_rpc} are RPC-pinned, not EAS-attested (evidenceBasis: "rpc_observed"): {n_obs} of those '
                      f'are Observed only (documentationComparison: "not_assessed") and {n_cmp} were compared with their documentation '
                      f'(documentationComparison: "compared").', t)
        self.assertNotIn(f"and {n_rpc} are Observed only", t)
        self.assertIn("RPC-pinned protocols (Observed or compared, never EAS-attested) have no attestation to bind", t)


def item(slug, basis="eas_attested", comparison="compared", status=None, classification="aligned_baseline", note=None):
    it = {"kind": "protocol", "slug": slug, "evidenceBasis": basis, "documentationComparison": comparison, "classification": classification,
          "easAttested": basis == "eas_attested", "surfaces": []}
    if status:
        it["scorecardStatus"] = status
    if note:
        it["scorecardStatusNote"] = note
    return it


class Controls(unittest.TestCase):
    """invented catalogs: the example follows the catalog when a protocol changes tier"""

    def rows(self, items):
        return {t: (k, s_, d) for t, _lab, k, s_, d in BS.badge_tier_rows({i["slug"]: i for i in items})[0]}

    def test_a_tier_move_moves_the_example(self):
        before = [item("a-vault", status="unresolved", classification="parameter_delta"), item("b-dex", classification="parameter_delta"),
                  item("c-bridge", basis="rpc_observed", comparison="not_assessed", classification="rpc_observed")]
        r = self.rows(before)
        self.assertEqual((r["unresolved"][:2], r["parameter_delta"][:2], r["rpc_observed"][:2]), ((1, "a-vault"), (1, "b-dex"), (1, "c-bridge")))
        # a-vault becomes a Delta (as Lagoon on 4 Dec 2026): the Unresolved row has no example any more, the Delta row shows a-vault
        after = [item("a-vault", classification="parameter_delta")] + before[1:]
        r = self.rows(after)
        self.assertEqual(r["unresolved"][:2], (0, None))
        self.assertIn("No protocol is in this tier now", r["unresolved"][2])
        self.assertEqual(r["parameter_delta"][:2], (2, "a-vault"))
        self.assertIn("; of these protocols, 2 are Base-EAS-attested.", r["parameter_delta"][2])
        # c-bridge's RPC-pinned record is compared and differs: it leaves Observed, and the Delta meaning names its basis
        r = self.rows(after[:2] + [item("c-bridge", basis="rpc_observed", comparison="compared", classification="parameter_delta")])
        self.assertEqual((r["rpc_observed"][:2], r["parameter_delta"][:2]), ((0, None), (3, "a-vault")))
        self.assertIn("; of these protocols, 2 are Base-EAS-attested, 1 is RPC-pinned (not EAS-attested) and compared with its documentation.",
                      r["parameter_delta"][2])
        self.assertIsNone(M4_PHRASE.search(r["parameter_delta"][2]))

    def test_split_counts(self):
        _rows, split = BS.badge_tier_rows({i["slug"]: i for i in (
            item("a"), item("b", basis="rpc_observed", comparison="not_assessed", classification="rpc_observed"),
            item("c", basis="rpc_observed", comparison="compared"))})
        self.assertEqual(split, {"eas": 1, "rpc": 2, "rpc_observed": 1, "rpc_compared": 1})


if __name__ == "__main__":
    unittest.main()
