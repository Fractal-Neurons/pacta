"""Offline test of the two research briefs (tools/research_briefs.py; 0 network calls).

6 Dec 2026: /briefs/control-plane-2026-12-06/ (the 30-family control-plane brief) and /briefs/post-quantum-readiness-2026-12-06/
(the essay), each
with its JSON twin. Checked here:

1. the sampling frame in data/briefs/ is the pre-registered file byte for byte (sha256 pin); its 30 rows and 11 higher-ranked
   entries left out are the page's and the JSON's, in the frame's order, ranks 1 to the 30th row's rank each once;
2. every row's status is the held scorecard grade (= the frame's preregistered status) and its block, chain and read date are the
   ones /protocols/<slug>.json gives (build_site.status_read); the counts add up (20 Aligned + 7 Delta + 2 Protective +
   1 Unresolved = 30 on the base data), the upgrade-path classes add up to 30 and to the 324 indexed, the controller counts are the
   multisig-quorums snapshot's; a not-a-proxy upgrade sentence counts as not upgradeable only when its reading is determined and it
   leaves no other path, mechanism or contract open (m0-protocol-m, liquity-v2-bold and the other 13 such records are never
   not_proxy; negative controls on the rule itself); a sentence that names a delay but leaves another upgrade path open
   (exactly, noon) counts as not settled, never as an enforced delay;
3. the TVL figures are the frame's (B USD to two decimals, the exact total to the cent), never with a dollar sign;
4. 0 "$" and 0 rating words (fact_pages.banned) in the pages' text and the JSON, 0 /v1/scan/ address, no "N protocols" other than
   the catalogue size (verify_site_v2 M4), the site chrome (top bar, stylesheet, no inline style or script), the head alternate
   ../<slug>.json, OG / canonical, the breadcrumb, the price-free foot (disclosure + free re-check), the self-check links; 0
   "top 30" (any case), 0 "2 December 2026", "asking now" or "DAO governance threads" in the pages, the JSON and the llms lines,
   no "DAO" in the brief's bridge paragraph; the one outside source is NIST IR 8547 at its csrc address, linked once per page;
5. the llms lines (llms.txt, llms-full.txt, the /llms/ mirror) and the sitemap entries (lastmod = the frame's day);
6. the build is the same in UTC and in Pacific/Kiritimati (UTC+14): research_briefs.build() run under each TZ gives the built files.

    python3 -m pytest tools/test_research_briefs.py   (or: python3 tools/test_research_briefs.py)
"""
import collections
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.join(HERE, "..")
DOCS = os.path.join(ROOT, "docs")

import build_site as BS  # noqa: E402
import fact_pages as FP  # noqa: E402
import research_briefs as RB  # noqa: E402

FRAME_SHA256 = "a948efe1e99e3b8cfa0a53e2000bae0d8e659dc33dede39e0ca07425af4ba3b2"   # inputs/control-plane-2026-12-06-sampling-frame.json
LEFT_OUT_RANKS = [6, 12, 16, 18, 28, 31, 32, 33, 36, 38, 39]
BASE_COUNTS = {"aligned": 20, "delta": 7, "protective": 2, "unresolved": 1}
MQ_URL = "https://api.pacta.wtf/v1/snapshots/multisig-quorums"
TITLE_CP = ("30 Highest-Ranked Compared DeFi Protocol Families on Ethereum and Base: Published Control Plane vs Chain "
            "(6 December 2026)")
TITLE_PQ = "DeFi Post-Quantum Migration Readiness: Which Protocols Can Upgrade in Place — and Who Holds the Keys Today"
CRUMBS = {RB.SLUG_CP: "30 compared protocol families brief (6 Dec 2026)", RB.SLUG_PQ: "DeFi post-quantum migration readiness"}
NIST_A = '<a href="https://csrc.nist.gov/pubs/ir/8547/final" rel="noopener noreferrer">NIST IR 8547</a>'   # the final (27 Oct 2026)
# words the two briefs never carry (an unsourced date, forum claims, the "top 30" shorthand for 30 rows taken from ranks 1 to 41)
NEVER = re.compile(r"2 December 2026|asking now|DAO governance threads|top\W*30", re.I)
# records whose upgrade sentence reads a sampled contract as not a proxy (or an empty EIP-1967 slot) while its reading is not
# determined, most of them leaving other paths, mechanisms or contracts not assessed: never "Sampled contract not upgradeable"
PARTIAL = ("across-protocol-hubpool", "angstrom", "aura", "cbridge", "decentralized-euro", "hop-protocol", "layerzero-v2",
           "liquity-v2-bold", "m0-protocol-m", "metric-v1", "pickle", "safe-singleton-core", "stake-dao", "superform-v2-base",
           "sushiswap-v3")
NOT_PROXY_19 = ("bio-protocol", "centrifuge-liquidity-pools-base", "cvault-finance", "ekubo", "gamma", "index-coop", "liquity-v1-lusd",
                "lusd-chickenbonds", "orderly-bridge", "parallel-protocol-v3", "peapods-finance", "piku-finance", "pooltogether-v3",
                "sofa-org", "sosovalue-basis", "stakestone-stone", "synfutures-v3", "the-idols", "yield-basis")
FAMILY_MOBILITY = {"delay": 2, "no_delay": 8, "unsettled": 5, "not_proxy": 0, "nd": 15}
CATALOG_MOBILITY = {"delay": 28, "no_delay": 48, "unsettled": 52, "not_proxy": 19, "nd": 177}
# records whose sentence names a delay but leaves another upgrade path undetermined: the delay is not settled
DELAY_OPEN = ("exactly", "noon")
M4 = re.compile(r"\b(\d[\d,]*) (?:indexed |published |DeFi |scored )?protocols\b")


def read(*p, mode="r"):
    with open(os.path.join(DOCS, *p), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def jread(*p):
    return json.loads(read(*p))


def visible(page):
    """the text of the page body (the site's top bar and footer included)"""
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page[page.index("<body"):], flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", t))


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield k
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def table_rows(page, attr):
    body = re.search(r"<table [^>]*" + attr + r">.*?<tbody>(.*?)</tbody></table>", page, re.S).group(1)
    return [[html.unescape(re.sub(r"<[^>]+>", " ", c)).split() for c in re.findall(r"<td [^>]*>(.*?)</td>", tr, re.S)]
            for tr in re.findall(r"<tr>(.*?)</tr>", body, re.S)]


class Brief(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, *RB.FRAME_REL), "rb") as f:
            cls.frame_bytes = f.read()
        cls.frame = json.loads(cls.frame_bytes)
        cls.cp, cls.pq = read("briefs", RB.SLUG_CP, "index.html"), read("briefs", RB.SLUG_PQ, "index.html")
        cls.cpj, cls.pqj = jread("briefs", f"{RB.SLUG_CP}.json"), jread("briefs", f"{RB.SLUG_PQ}.json")
        cls.sc = {c["slug"]: c for c in jread("api", "v1", "scorecards.json")["protocols"]}
        with open(os.path.join(ROOT, "data", "snapshots", "multisig-quorums.json"), encoding="utf-8") as f:
            cls.mq = json.load(f)


class Frame(Brief):
    def test_frame_is_the_preregistered_file(self):
        self.assertEqual(hashlib.sha256(self.frame_bytes).hexdigest(), FRAME_SHA256)
        self.assertEqual(self.frame["schema"], RB.FRAME_SCHEMA)
        self.assertEqual(self.frame["briefSlug"], RB.SLUG_CP)
        self.assertEqual(self.frame["fetchedAtUtc"][:10], RB.DAY)
        self.assertNotIn(b"$", self.frame_bytes)

    def test_rows_and_left_out_entries_follow_the_frame(self):
        sel, left = self.frame["selected30"], self.frame["higherRankedNotIn30"]
        self.assertEqual([len(sel), len(left)], [30, 11])
        self.assertEqual([x["defillamaEthBaseRank"] for x in left], LEFT_OUT_RANKS)
        cut = sel[-1]["defillamaEthBaseRank"]
        self.assertEqual(sorted([r["defillamaEthBaseRank"] for r in sel] + LEFT_OUT_RANKS), list(range(1, cut + 1)))
        # the JSON: the same rows in the same order, the left-out entries word for word
        self.assertEqual([(r["row"], r["slug"], r["defillama"]["rank"], r["defillama"]["slug"]) for r in self.cpj["rows"]],
                         [(r["row"], r["pactaSlug"], r["defillamaEthBaseRank"], r["defillamaSlug"]) for r in sel])
        self.assertEqual(self.cpj["higherRankedNotIn30"], left)
        self.assertEqual(self.cpj["totalsUsd"], self.frame["totalsUsd"])
        self.assertEqual([r["slug"] for r in self.pqj["comparedFamilies"]["rows"]], [r["pactaSlug"] for r in sel])
        self.assertNotIn("top", self.pqj)
        # the page: one table row per frame row, in order, with the rank, the link and the B USD figure
        rows = table_rows(self.cp, "data-brief-rows")
        self.assertEqual(len(rows), 30)
        for cells, r in zip(rows, sel):
            self.assertEqual(" ".join(cells[0]), f'{r["row"]} (Rank {r["defillamaEthBaseRank"]})')
            self.assertIn(f'{r["ethPlusBaseTvlUsd"] / 1e9:.2f}B USD', " ".join(cells[1]))
        self.assertEqual(self.cp.count('<td data-label="Protocol"><a href="../../protocols/'), 30)
        for r in sel:
            self.assertEqual(self.cp.count(f'<a href="../../protocols/{r["pactaSlug"]}/">'), 1, r["pactaSlug"])
            self.assertEqual(self.pq.count(f'<a href="../../protocols/{r["pactaSlug"]}/">'), 1, r["pactaSlug"])
        lrows = table_rows(self.cp, "data-brief-left-out")
        self.assertEqual(len(lrows), 11)
        for cells, x in zip(lrows, left):
            self.assertEqual(cells[0], [str(x["defillamaEthBaseRank"])])
            self.assertEqual(" ".join(cells[1]), " ".join(x["defillamaName"].split()))
            self.assertEqual(" ".join(cells[2]), f'{x["ethPlusBaseTvlUsd"] / 1e9:.2f}B USD')
            self.assertEqual(" ".join(cells[3]), " ".join(x["reason"].split()))

    def test_totals(self):
        t = self.frame["totalsUsd"]
        self.assertEqual(f'{t["ethPlusBaseTvlUsd"]:,.2f} USD', "81,746,198,285.49 USD")
        self.assertEqual(f'{t["ethPlusBaseTvlUsd"] / 1e9:.2f}B USD', "81.75B USD")
        for page in (self.cp, self.pq):
            self.assertIn("81.75B USD", page)
        self.assertIn("81,746,198,285.49 USD", self.cp)
        self.assertEqual(sum(RB._cents(r["ethPlusBaseTvlUsd"]) for r in self.frame["selected30"]), RB._cents(t["ethPlusBaseTvlUsd"]))


class Statuses(Brief):
    def test_each_row_is_its_held_record(self):
        for r in self.cpj["rows"]:
            d = jread("protocols", f'{r["slug"]}.json')
            self.assertEqual(r["status"], self.sc[r["slug"]]["grade"], r["slug"])
            self.assertEqual(r["status"], d["statusKey"], r["slug"])
            self.assertEqual(r["statusRead"], {"recordId": d["statusRecordId"], "chain": d["chain"], "pinnedBlock": d["pinnedBlock"],
                                               "blockHash": d["blockHash"], "readMethod": d["readMethod"], "readDate": d["readDate"]}, r["slug"])
            self.assertEqual(r["name"], self.sc[r["slug"]]["name"])
            want = f'{BS.CHAINS[d["chain"]][0]} <span class="num">#{d["pinnedBlock"]:,}</span> ({BS.day_short(d["readDate"])})'
            self.assertEqual(self.cp.count(want) >= 1 and self.pq.count(want) >= 1, True, r["slug"])
        self.assertEqual({r["slug"]: r["status"] for r in self.cpj["rows"]},
                         {r["pactaSlug"]: r["preregisteredStatus"] for r in self.frame["selected30"]})

    def test_counts_add_up(self):
        c = collections.Counter(r["status"] for r in self.cpj["rows"])
        self.assertEqual(dict(c), BASE_COUNTS)
        self.assertEqual(sum(c.values()), 30)
        self.assertEqual(self.cpj["statusCounts"], {**BASE_COUNTS, "total": 30})
        self.assertIn("20 Aligned, 7 Delta, 2 Protective (on-chain control stricter than documented), 1 Unresolved = 30", self.cp)
        fam = self.pqj["comparedFamilies"]
        self.assertEqual(sum(fam["upgradePath"].values()), 30)
        self.assertEqual(sum(self.pqj["catalog"]["upgradePath"].values()), 324)
        self.assertEqual(fam["upgradePath"], dict(collections.Counter(r["upgradePath"]["class"] for r in self.cpj["rows"]),
                                                  **{k: 0 for k, _ in RB.MOBILITY if k not in {r["upgradePath"]["class"] for r in self.cpj["rows"]}}))
        self.assertEqual(fam["upgradePath"], dict(collections.Counter(r["upgradePath"]["class"] for r in fam["rows"]),
                                                  **{k: 0 for k, _ in RB.MOBILITY if k not in {r["upgradePath"]["class"] for r in fam["rows"]}}))
        ups = [next(f for f in c_["factors"] if f["key"] == "upgrade") for c_ in self.sc.values()]
        cat = collections.Counter(RB.mobility(FP, f["value"], f["state"])[0] for f in ups)
        self.assertEqual(self.pqj["catalog"]["upgradePath"], {k: cat.get(k, 0) for k, _ in RB.MOBILITY})
        self.assertEqual([fam["upgradePath"], self.pqj["catalog"]["upgradePath"]], [FAMILY_MOBILITY, CATALOG_MOBILITY])
        mob = table_rows(self.pq, "data-pq-mobility")
        self.assertEqual(mob[-1], [["Total"], ["30"], ["324"]])
        self.assertIn('<th scope="col">Upgrade path</th><th scope="col">30 compared families</th><th scope="col">All 324 indexed</th>', self.pq)
        self.assertEqual([int(x[-2][0]) for x in mob[:-1]], [fam["upgradePath"][k] for k, _ in RB.MOBILITY])
        self.assertEqual([int(x[-1][0]) for x in mob[:-1]], [self.pqj["catalog"]["upgradePath"][k] for k, _ in RB.MOBILITY])

    def test_snapshot_figures_are_the_snapshots(self):
        s = self.pqj["catalog"]["multisigQuorumsSnapshot"]
        ctl = [x for p in self.mq["protocols"] for x in p["controllers"]]
        k = self.mq["counts"]
        self.assertEqual(s, {"url": MQ_URL, "snapshotDate": self.mq["snapshotDate"], "determinedMinimums": k["determinedMinimums"],
                             "sampledControllers": len(ctl), "safeMultisig": sum(x["controllerKind"] == "safe_multisig" for x in ctl),
                             "singleKey": sum(x["controllerKind"] == "single_key" for x in ctl),
                             "ownerLists": sum(x["observedOwners"] is not None for x in ctl), "docsCompared": k["docsCompared"],
                             "docsDiffer": k["docsDiffer"]})
        self.assertEqual([s["determinedMinimums"], s["sampledControllers"], s["safeMultisig"], s["singleKey"], s["ownerLists"],
                          s["docsCompared"], s["docsDiffer"], s["snapshotDate"]], [191, 202, 185, 17, 117, 148, 48, "2026-12-04"])
        self.assertIn("185 are Safe (Gnosis Safe) multisigs and 17 are single externally owned keys (1 of 1)", self.pq)
        self.assertIn("48 of the 148 rows whose documentation Pacta compared show a Delta", self.pq)
        snap = {p["slug"]: p for p in self.mq["protocols"]}
        for r in self.cpj["rows"]:
            s_ = snap.get(r["slug"])
            if s_:
                self.assertEqual((r["fewestSigners"]["threshold"], r["fewestSigners"]["ownersCount"]),
                                 (s_["fewestSigners"]["threshold"], s_["fewestSigners"]["ownersCount"]), r["slug"])
            else:
                self.assertIsNone(r["sampledControllers"], r["slug"])

    def test_upgrade_classes_read_the_facts(self):
        for r in self.cpj["rows"]:
            f = next(f for f in self.sc[r["slug"]]["factors"] if f["key"] == "upgrade")
            self.assertEqual([r["upgradePath"]["fact"], r["upgradePath"]["factState"]], [f["value"], f["state"]])
            self.assertEqual(r["upgradePath"]["class"], RB.mobility(FP, f["value"], f["state"])[0], r["slug"])
        self.assertEqual(RB.mobility(FP, "Upgrade path not in the published records", "n"), ("nd", None))
        self.assertEqual(RB.mobility(FP, "Upgradeable behind a ≥48h delay (10d)", "g"), ("delay", 10 * 86400))
        self.assertEqual(RB.mobility(FP, "Not upgradeable: the target contract is not a proxy", "g")[0], "not_proxy")
        with self.assertRaises(AssertionError):
            RB.mobility(FP, "Some sentence no class reads", "g")

    def test_partially_assessed_records_are_never_not_proxy(self):
        ups = {s: next(f for f in c_["factors"] if f["key"] == "upgrade") for s, c_ in self.sc.items()}
        cls = {s: RB.mobility(FP, f["value"], f["state"])[0] for s, f in ups.items()}
        # the two records the review named, by name: their sentences read an empty EIP-1967 slot (the not-a-proxy pattern matches)
        # and leave the other upgrade mechanisms not assessed, so they are "Upgrade path not in the published records"
        for slug in ("m0-protocol-m", "liquity-v2-bold"):
            f = ups[slug]
            self.assertTrue(RB._NOT_PROXY.search(f["value"]), slug)
            self.assertTrue(re.search(r"not assessed", f["value"]), slug)
            self.assertEqual(f["state"], "n", slug)
            self.assertEqual(cls[slug], "nd", slug)
        # every record the not-a-proxy pattern reads: not_proxy exactly when the reading is determined and the sentence leaves no
        # path, mechanism or contract open (not assessed / unassessed / not verified / not established / not determined)
        open_ = re.compile(r"not assessed|unassessed|not verified|not established|not determined|not characteri[sz]ed", re.I)
        matched = {s for s, f in ups.items() if RB._NOT_PROXY.search(f["value"]) and FP.upgrade_delay(f["value"]) is None
                   and f["value"] != RB.ND_UPGRADE}       # the sentences that reach the not-a-proxy branch
        self.assertEqual(len(matched), 34)
        for s in matched:
            partial = ups[s]["state"] == "n" or bool(open_.search(ups[s]["value"]))
            self.assertEqual(cls[s], "nd" if partial else "not_proxy", s)
        self.assertEqual(sorted(s for s in matched if cls[s] == "nd"), sorted(PARTIAL))
        self.assertEqual(sorted(s for s, k in cls.items() if k == "not_proxy"), sorted(NOT_PROXY_19))
        for s in NOT_PROXY_19:
            self.assertNotEqual(ups[s]["state"], "n", s)
            self.assertIsNone(open_.search(ups[s]["value"]), s)
        # the pages and the JSON: none of them in the not-upgradeable class, wherever they appear
        for r in self.cpj["rows"] + self.pqj["comparedFamilies"]["rows"]:
            self.assertEqual(r["upgradePath"]["class"], cls[r["slug"]], r["slug"])
        self.assertEqual(self.cpj["rows"][[r["slug"] for r in self.cpj["rows"]].index("layerzero-v2")]["upgradePath"]["class"], "nd")
        self.assertEqual(self.pqj["notProxyRule"], RB.NOT_PROXY_RULE)
        # negative controls on the rule: the same not-a-proxy sentence is not_proxy only with a determined reading and a closed scope
        np_ = "Not upgradeable: the target contract is not a proxy"
        self.assertEqual(RB.mobility(FP, np_, "g")[0], "not_proxy")
        self.assertEqual(RB.mobility(FP, np_, "n")[0], "nd")
        for tail in ("other upgrade mechanisms not assessed", "non-EIP-1967 paths unassessed", "the admin is not verified",
                     "other contracts not established", "the beacon is Not Determined", "the module upgrade gate is not characterized"):
            self.assertEqual(RB.mobility(FP, f"{np_}; {tail}", "g")[0], "nd", tail)
        self.assertEqual(RB.mobility(FP, "Sampled registry has an empty EIP-1967 implementation slot", "g")[0], "not_proxy")
        self.assertEqual(RB.mobility(FP, "Sampled registry has an empty EIP-1967 implementation slot; non-EIP-1967 upgrade paths "
                                         "are not assessed", "g")[0], "nd")
        self.assertEqual(RB.mobility(FP, ups["m0-protocol-m"]["value"], "g")[0], "nd")       # the scope words alone keep it out
        self.assertEqual(RB.mobility(FP, "Immutable core: no proxy, no admin", "g")[0], "not_proxy")

    def test_a_delay_with_another_path_open_is_not_settled(self):
        ups = {s: next(f for f in c_["factors"] if f["key"] == "upgrade") for s, c_ in self.sc.items()}
        cls = {s: RB.mobility(FP, f["value"], f["state"]) for s, f in ups.items()}
        # the two records by name: the sentence names a delay and "1 other upgrade path not determined"
        for slug in DELAY_OPEN:
            self.assertGreater(FP.upgrade_delay(ups[slug]["value"]), 0, slug)
            self.assertIn("other upgrade path not determined", ups[slug]["value"], slug)
            self.assertEqual(cls[slug], ("unsettled", None), slug)
        # every record whose sentence names a delay: delay exactly when nothing is left open
        named = {s for s, f in ups.items() if FP.upgrade_delay(f["value"])}
        self.assertEqual(len(named), 30)
        self.assertEqual(sorted(s for s in named if RB._SCOPE_OPEN.search(ups[s]["value"])), sorted(DELAY_OPEN))
        for s in named:
            self.assertEqual(cls[s][0], "unsettled" if s in DELAY_OPEN else "delay", s)
        # the 30 rows keep their 2 delay rows
        self.assertEqual(sorted(r["slug"] for r in self.cpj["rows"] if r["upgradePath"]["class"] == "delay"), ["kelp-dao-rseth", "re"])
        self.assertEqual(self.pqj["delayRule"], RB.DELAY_RULE)
        # negative controls on the rule: the same sentence with and without the open path
        base = "Upgradeable behind a ≥48h delay (2d)"
        self.assertEqual(RB.mobility(FP, base, "g"), ("delay", 2 * 86400))
        self.assertEqual(RB.mobility(FP, base + " (1 other upgrade path not determined)", "g"), ("unsettled", None))
        self.assertEqual(RB.mobility(FP, base + "; other upgrade mechanisms not assessed", "b"), ("unsettled", None))
        # a sentence that names no delay at all stays no_delay with an open path (zero is already the floor)
        self.assertEqual(RB.mobility(FP, ups["bitfi-basis"]["value"], ups["bitfi-basis"]["state"])[0], "no_delay")


class Words(Brief):
    def test_no_dollar_rating_word_or_live_scan(self):
        for name, page in (("cp", self.cp), ("pq", self.pq)):
            self.assertNotIn("$", page, name)
            self.assertNotIn("/v1/scan/", page, name)
            self.assertEqual(FP.banned(visible(page)), [], name)
            self.assertEqual([m.group(0) for m in M4.finditer(page) if int(m.group(1).replace(",", "")) != 324], [], name)
            self.assertNotIn("CLEARANCE", page)
            main = page[page.index('<main id="main"'):page.index("</main>")]       # the brief itself (the site footer names its offers)
            # no amount in USDC, no price word ("Gauntlet USDC Prime" is a protocol name, not a price)
            self.assertIsNone(re.search(r"\d[\d.,]*\s*USDC\b|\bprices?\b|/ year|per month|\bfee\b", visible("<body>" + main)), name)
        for name, d in (("cp", self.cpj), ("pq", self.pqj)):
            text = "\n".join(strings(d))
            self.assertNotIn("$", text, name)
            self.assertNotIn("/v1/scan/", text, name)
            self.assertEqual(FP.banned(text), [], name)
        self.assertEqual(FP.banned("a safe score"), ["safe", "score"])      # the scan reads lowercase words
        # no "top 30" shorthand, no unsourced date or forum claim, in the pages (head and body) and in the JSON, keys included
        for name, text in (("cp", self.cp), ("pq", self.pq), ("cpj", "\n".join(strings(self.cpj))), ("pqj", "\n".join(strings(self.pqj))),
                           ("cp visible", visible(self.cp)), ("pq visible", visible(self.pq))):
            self.assertEqual(NEVER.findall(text), [], name)
            self.assertNotIn("2 December", text, name)
        for bad in ("Top 30 brief", "top 30 rows", "TOP 30", "2 December 2026", "DAO governance threads", "asking now", "Top-30"):
            self.assertTrue(NEVER.search(bad), bad)                                   # the pattern catches each form
        # the one outside source, linked once on each page, in the essay's first section and in the brief's bridge paragraph
        for page in (self.cp, self.pq):
            self.assertEqual(page.count(NIST_A), 1)
            main = page[page.index('<main id="main"'):page.index("</main>")]
            self.assertEqual(sorted(set(re.findall(r'href="(https?://[^"]+)"', main))), sorted({MQ_URL, RB.NIST_IR_8547["url"]}))
        bridge = re.search(r"<p data-pq-bridge>(.*?)</p>", self.cp).group(1)
        self.assertIn(NIST_A, bridge)
        self.assertIn(f'<a href="../{RB.SLUG_PQ}/">', bridge)
        self.assertIsNone(re.search(r"DAO|December", bridge))
        sec1 = self.pq.split('<section class="memo-sec" id="inventory">')[1].split("</section>")[0]
        self.assertIn("<h2>Why cryptographic inventories start with contract upgradeability and signers</h2>", sec1)
        self.assertIn(NIST_A + " (<i>Transition to Post-Quantum Cryptography Standards</i>, setting 2030 deprecation and 2035 "
                      "disallowance milestones for quantum-vulnerable public-key signature algorithms, ECDSA included, under NIST "
                      "standards and guidelines)", sec1)
        for w in ("<code>secp256k1</code> ECDSA", "<code>ecrecover</code>", "<code>EIP-1271</code>",
                  "whether a protocol's contracts can upgrade their logic in place, and who holds the keys on that upgrade path today"):
            self.assertIn(w, sec1)
        self.assertNotIn('id="why-now"', self.pq)
        self.assertEqual(self.pqj["outsideContext"], RB.NIST_IR_8547)
        self.assertEqual(self.pqj["outsideContext"]["url"], "https://csrc.nist.gov/pubs/ir/8547/final")
        for page in (self.cp, self.pq):
            self.assertNotIn("8547/ipd", page)              # not the initial public draft, which the final made obsolete
        # the essay's headings and table names for the 30 rows
        self.assertIn("<h2>What on-chain data shows across all 324 indexed protocols and the 30 compared protocol families (81.75B USD)</h2>", self.pq)
        self.assertIn("<h3>Upgrade and signer mobility across the 30 compared protocol families</h3>", self.pq)
        self.assertIn(">30-family control-plane brief</a>", self.pq)
        self.assertIn(">The 30-family control-plane brief</a>", self.pq)
        # a Safe guard checks owner-signed transactions only; the records do not read installed guards or modules
        self.assertIn("transactions an enabled module sends do not pass that guard", self.pq)
        self.assertIn("Pacta's records do not read which guards or modules a Safe has installed.", self.pq)
        self.assertNotIn("a guard can add checks to every transaction", self.pq)
        self.assertIn(RB.DELTA_NOTE, html.unescape(self.cp))
        self.assertIn(RB.QUESTION, html.unescape(self.cp))

    def test_titles_crumbs_chrome_and_foot(self):
        for slug, page, title in ((RB.SLUG_CP, self.cp, TITLE_CP), (RB.SLUG_PQ, self.pq, TITLE_PQ)):
            self.assertEqual(re.findall(r"<h1>(.*?)</h1>", page), [html.escape(title, quote=False)], slug)
            self.assertIn(f"<title>{html.escape(title)}</title>", page)
            self.assertIn('<meta property="og:type" content="article">', page)
            self.assertIn(f'<link rel="canonical" href="{BS.BASE_URL}/briefs/{slug}/">', page)
            self.assertEqual(re.findall(r'<link rel="alternate" type="application/json" href="([^"]*)">', page), [f"../{slug}.json"])
            self.assertIn('<main id="main" class="memo-wrap">', page)
            self.assertIn('<article class="memo"', page)
            self.assertIn(f'<nav class="crumbs breadcrumb" aria-label="Breadcrumb"><a href="../../">Pacta</a><span aria-hidden="true">/</span>'
                          f'<a href="../../protocols/">Protocols</a><span aria-hidden="true">/</span><span>{html.escape(CRUMBS[slug])}</span></nav>', page)
            self.assertIn('class="topbar"', page)
            self.assertIn('href="../../styles.css?v=', page)
            self.assertNotIn("<style", page)
            self.assertIsNone(re.search(r"<script(?![^>]*\bsrc=)", page), slug)
            foot = re.search(r'<div class="memo-foot">(.*?)</div>', page, re.S).group(1)
            self.assertIn('<a href="../../disclosure/">', foot)
            self.assertIn(f'<a href="../../request/?tier=community" data-recheck>Request a free re-check or doc update{BS.ARR}</a>', foot)
            self.assertIn("<footer", page)
        self.assertEqual(self.cpj["schema"], "pacta.control_plane_brief.v1")
        self.assertEqual(self.pqj["schema"], "pacta.post_quantum_readiness_brief.v1")
        self.assertEqual([self.cpj["slug"], self.pqj["slug"]], [RB.SLUG_CP, RB.SLUG_PQ])

    def test_self_check_and_companion_links(self):
        for href in ('href="../../scan/"', 'href="../../control/multisig/"', f'href="{MQ_URL}"', 'href="../../disclosure/"',
                     'href="../../request/?tier=community"'):
            self.assertIn(href, self.cp.split('id="self-check"')[1], href)
            self.assertIn(href, self.pq.split('id="check"')[1], href)
        self.assertIn(f'href="../{RB.SLUG_PQ}/"', self.cp.split('<article class="memo"')[1].split("</header>")[0])
        self.assertIn(f'href="../{RB.SLUG_CP}/"', self.pq.split('id="check"')[1])
        self.assertIn(f'snapshotDate {self.mq["snapshotDate"]}', self.cp)


class Discovery(Brief):
    def test_llms_lines(self):
        txt, full, mirror = read("llms.txt"), read("llms-full.txt"), read("llms", "index.html")
        md, plain = RB.llms_lines(BS.BASE_URL, md=True), RB.llms_lines(BS.BASE_URL, md=False)
        self.assertEqual(md[0], "## Research briefs (block-pinned)")
        self.assertIn("\n" + "\n".join(md) + "\n", txt)
        self.assertIn("\n" + "\n".join(plain) + "\n", full)
        self.assertIn(html.escape("\n".join(md)), mirror)
        for s in RB.SLUGS:
            for f_ in (txt, full):
                self.assertIn(f"{BS.BASE_URL}/briefs/{s}/", f_)
                self.assertIn(f"{BS.BASE_URL}/briefs/{s}.json", f_)
        for line in md + plain:
            self.assertNotIn("$", line)
            self.assertNotIn(MQ_URL, line)
            self.assertIsNone(re.search(r"regenerat|whenever|nightly|every day|daily|weekly|scheduled", line, re.I), line)
            self.assertEqual(FP.banned(line), [])
            self.assertEqual(NEVER.findall(line), [], line)
        section = txt[txt.index(md[0]):].split("\n## ")[0]
        self.assertEqual(NEVER.findall(section), [])

    def test_sitemap(self):
        sm = read("sitemap.xml")
        for s in RB.SLUGS:
            self.assertEqual(sm.count(f"<loc>{BS.BASE_URL}/briefs/{s}/</loc>"), 1, s)
            self.assertIn(f"<url><loc>{BS.BASE_URL}/briefs/{s}/</loc><lastmod>{RB.DAY}</lastmod></url>", sm)
            self.assertNotIn(f"{BS.BASE_URL}/briefs/{s}.json", sm)

    def test_not_a_lookup_or_radar_brief(self):
        for s in RB.SLUGS:
            self.assertNotIn(s, BS.BRIEFS)
            self.assertNotIn(s, read("api", "v1", "lookup.json"))
            self.assertNotIn(s, read("feed.xml"))


class TwoTimezones(unittest.TestCase):
    def test_same_output_in_utc_and_kiritimati(self):
        code = ("import hashlib, json, sys; sys.path.insert(0, sys.argv[1]); import build_site as BS, research_briefs as RB; "
                "idx, radar = BS.load(); out = RB.build(BS, idx, radar); "
                "print(json.dumps({k: hashlib.sha256(v.encode()).hexdigest() for k, v in sorted(out.items())}))")
        got = {}
        for tz in ("UTC", "Pacific/Kiritimati"):
            env = {k: v for k, v in os.environ.items() if k not in ("TZ",)}
            env["TZ"] = tz
            r = subprocess.run([sys.executable, "-I", "-B", "-c", code, HERE], capture_output=True, text=True, env=env, cwd=ROOT)
            self.assertEqual(r.returncode, 0, r.stderr[-2000:])
            got[tz] = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(got["UTC"], got["Pacific/Kiritimati"])
        built = {}
        for rel in got["UTC"]:
            with open(os.path.join(DOCS, *rel.split("/")), "rb") as f:
                built[rel] = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(got["UTC"], built, "the built files are what research_briefs.build() gives")
        self.assertEqual(sorted(got["UTC"]), sorted([f"briefs/{RB.SLUG_CP}/index.html", f"briefs/{RB.SLUG_CP}.json",
                                                     f"briefs/{RB.SLUG_PQ}/index.html", f"briefs/{RB.SLUG_PQ}.json"]))


if __name__ == "__main__":
    unittest.main()
