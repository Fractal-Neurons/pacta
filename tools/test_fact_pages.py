"""Pages for assistants (tools/fact_pages.py): the lists by one checked fact, the chain pages, the use pages, /listed/, the pages by
kind of protocol and the links block on every record page. Every count comes from the records at build time, a count in a page's first lines equals the rows
under it (and a changed count fails the check), a fact that is not determined keeps a protocol off a list, and the new text
carries no grade or judgement word.

    python3 -m unittest tools/test_fact_pages.py
"""
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_site as BS  # noqa: E402
import fact_pages as FP  # noqa: E402


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
        return fh.read()


def built():
    idx, radar = BS.load()
    return BS.wave(idx, radar), idx, radar


# an upgrade sentence that leaves its own delay in doubt (a correction's words)
UNVERIFIED_UPGRADE = ("Upgradeable · Immediate beacon upgrades via 3-of-6 Safe (0s delay on UpgradeableBeacon; coverage by documented 24h "
                      "Opt-in ProxyDelay unverified)")


class Parse(unittest.TestCase):
    def test_durations(self):
        for tok, s in (("7d", 604800), ("1d 12h", 129600), ("1.5h", 5400), ("168h", 604800), ("300s", 300), ("10d", 864000)):
            self.assertEqual(FP.dur_seconds(tok), s, tok)
        for bad in ("7 days", "1h30m", ""):
            with self.assertRaises(AssertionError):
                FP.dur_seconds(bad)
        self.assertEqual([FP.say_dur(s) for s in (604800, 129600, 3600, 43200, 1800, 1)],
                         ["7 days", "1 day 12 hours", "1 hour", "12 hours", "30 minutes", "1 second"])

    def test_upgrade_delay_and_the_timelock_floor(self):
        U = FP.upgrade_delay
        self.assertEqual(U("Upgradeable behind a 1h–47h delay (6h)"), 21600)
        self.assertEqual(U("Upgradeable behind a ≥48h delay (5d TimelockController owner on TREE EIP-1967 proxy)"), 432000)
        self.assertEqual(U("Upgradeable behind a ≥48h delay (2d) (1 other upgrade path not determined)"), 172800)
        self.assertEqual(U("Upgradeable with no enforced delay: CoreProxy owned directly by the 4-of-7 pDAO Safe"), 0)
        for t in ("Upgrade path not in the published records", "Not upgradeable: the target contract is not a proxy", UNVERIFIED_UPGRADE):
            self.assertIsNone(U(t), t)
        K, nd = FP.timelock_kind, "No enforced admin delay in the published records"
        self.assertEqual(K("a", "No enforced delay on at least one sampled control surface (0s)", 21600), ("zero", 0))
        self.assertEqual(K("b", "1d minimum enforced delay on sampled timelocked surfaces", 86400), ("listed", 86400))
        self.assertEqual(K("a", "0s on TREE token blacklisting (5-of-7 Safe); TREE upgrade/owner path and tETH owner path enforce a 5d "
                                "TimelockController", 432000), ("zero", 0))
        # a 0s reading on a named control stands when "unverified" only asks whether a documented delay covers it (Lagoon's fact) ...
        self.assertEqual(K("a", "0s on the legacy cbBTC vault beacon upgrade path (3-of-6 Safe); whether the documented 24h Opt-in delay "
                                "covers this vault is unverified", None), ("zero", 0))
        # ... and not when the reading itself is left open: in its own clause, or in a later clause about anything else
        self.assertEqual(K("a", "0s on the vault beacon upgrade path (3-of-6 Safe, delay reading unverified)", None), ("doubt", None))
        self.assertEqual(K("a", "0s on the vault beacon upgrade path (3-of-6 Safe); the 0s reading is unverified", None), ("doubt", None))
        self.assertEqual(K("a", "0s on the vault beacon upgrade path; whether the documented 24h delay covers this vault is unverified; "
                                "the owner path is unverified", None), ("doubt", None))
        self.assertEqual(K("b", "Long governance timelock: 7d; Short timelock: 1d (per-surface wiring unverified)", None), ("doubt", None))
        self.assertEqual(K("a", "1s DEFAULT_ADMIN role-handover delay (RegistryAccess.defaultAdminDelay); ordinary admin action delay not in "
                                "published records", None), ("doubt", None))
        # an upgrade path with no enforced delay is a sampled control with none; a longer upgrade delay does not settle the shortest
        self.assertEqual(K("n", nd, 0), ("zero", 0))
        self.assertEqual(K("n", nd, None), ("nd", None))
        self.assertEqual(K("n", nd, 172800), ("nd", None))
        self.assertEqual([FP.said_seconds(FP.say_dur(s)) for s in (604800, 129600, 86400, 3600, 21600, 5400, 1800, 1)],
                         [604800, 129600, 86400, 3600, 21600, 5400, 1800, 1])

    def test_the_two_cells_disagree(self):
        D, six = FP.cells_disagree, "Upgradeable behind a 1h–47h delay (6h)"
        self.assertIsNone(D(six, "none on a sampled control; 6 hours on the upgrade path"))
        self.assertIsNone(D(six, "6 hours"))
        for tl in ("none on a sampled control", "not determined", "1 day", "none on a sampled control; 1 day on the upgrade path",
                   "6 hours; 6 hours on the upgrade path", "not determined; 6 hours on the upgrade path"):
            self.assertIsNotNone(D(six, tl), tl)
        self.assertIsNotNone(D("Upgradeable behind a ≥48h delay (5d TimelockController owner on TREE EIP-1967 proxy)", "not determined"))
        none_ = "Upgradeable with no enforced delay: ERC1967Proxy controlled by a 3-of-5 Safe"
        self.assertIsNone(D(none_, "none on a sampled control"))
        for tl in ("not determined", "2 days", "none on a sampled control; 1 day on the upgrade path"):
            self.assertIsNotNone(D(none_, tl), tl)
        # a delay the upgrade sentence names in passing is never below the shortest delay, nor beside "not determined"
        hop = "Sampled L1_ETH_Bridge is not a proxy (non-proxy bytecode; governance() is a 24h Timelock; other bridge contracts not assessed)"
        self.assertIsNone(D(hop, "1 day"))
        self.assertIsNotNone(D(hop, "2 days"))
        self.assertIsNotNone(D(hop, "not determined"))
        self.assertIsNone(D("Upgrade path not in the published records", "not determined"))
        self.assertIsNone(D(UNVERIFIED_UPGRADE, "not determined"))      # the sentence itself leaves the delay in doubt
        self.assertIsNotNone(D("Upgrade path not in the published records", "1 day; 2 days on the upgrade path"))

    def test_banned_words(self):
        self.assertEqual(FP.banned("<p>the best and safest; a risky score</p>"), ["best", "safest", "risky", "score"])
        self.assertEqual(FP.banned("<td>ProxyAdmin owned by a 3-of-5 Safe</td><td>Fail-safe recovery</td>"), [])
        # a word that is only part of a name (a host, Safe's registry) is not counted; a soft break is not a character
        self.assertEqual(FP.banned("<td>(docs.<wbr>parallel.<wbr>best/<wbr>governance)</td><td>safe-deployments registry</td>"), [])
        self.assertEqual(FP.banned("<td>for safe upgrade paths</td><td>it is safe.</td>"), ["safe", "safe"])

    def test_fewest_signers_is_the_smallest_resolved_quorum(self):
        # 4 Dec 2026 (DEC04A): the order of the clauses never decides; a documented quorum never decides; a role holder that is not
        # resolved, not enumerable or not enumerated leaves the minimum not determined
        Q = FP.quorum_kind
        a = "Known role-scoped quorums: 4-of-7 Timelock proposer Safe and 2-of-3 FactoryGovernor Unpause Safe (block #26,544,112)"
        b = "Known role-scoped quorums: 2-of-3 FactoryGovernor Unpause Safe and 4-of-7 Timelock proposer Safe (block #26,544,112)"
        self.assertEqual(Q("b", a), ("listed", 2, 3))
        self.assertEqual(Q("b", b), Q("b", a))
        self.assertEqual(Q("g", "Known controlling quorum: 4-of-5 on EmergencyMultisig for immediate DAO execution (3-of-5 moves standard "
                                "proposals to 7d veto stage)"), ("listed", 3, 5))
        self.assertEqual(Q("g", "InstanceManager owner Safe: 4-of-21; separate Veto Guard Safe: 4-of-12 (Ethereum block 26,403,523)."),
                         ("listed", 4, 12))
        self.assertEqual(Q("g", "Known controlling quorums: 6-of-9 OpsSafe (block #26,448,221) and 3-of-4 EmergencySafe (block #26,400,152)"),
                         ("listed", 3, 4))
        # the documents' number is not a reading, above or below the chain's
        self.assertEqual(Q("b", "Lowest controlling quorum: 3-of-6 (documented 2-of-9)"), ("listed", 3, 6))
        self.assertEqual(Q("b", "Lowest controlling quorum: 3-of-6 (documented 5-of-9)"), ("listed", 3, 6))
        # a single key is 1 of 1, before or after a multisig clause
        self.assertEqual(Q("a", "Lowest controlling quorum: a single key (owner() account with no contract code; multisig() manager is 2-of-3)"),
                         ("listed", 1, 1))
        self.assertEqual(Q("a", "Lowest controlling quorum: 2-of-3 owner Safe; the pauser role is a single key"), ("listed", 1, 1))
        # an open role holder: not determined, whatever quorums the fact names
        for st, v in (("b", a + "; 2-of-3 Timelock canceller Safe (block #26,421,541); 2 PAUSE_GUARDIAN_ROLE members of block #26,421,541 "
                             "not resolved"),
                      ("g", "Known controlling quorum: 4-of-9 via ProtocolGuardian; other ward holders are not enumerable"),
                      ("g", "Known controlling quorum: 3-of-5 owner() Safe (alternate Auth.isAuthorized authority callers are not resolved "
                            "in the published records)"),
                      ("g", "Known controlling quorum: 5-of-8 Base Admin Safe proposer on VaultProxy TimelockController (other proposers "
                            "not enumerated)"),
                      ("b", "Known controlling quorum: 3-of-5 on Governance Safe (documented 4-of-7; 3 Safe modules enabled and role "
                            "holders not enumerable)")):
            self.assertEqual(Q(st, v), ("doubt", None, None), v)
        self.assertEqual(Q("n", "Not determined from the published records"), ("nd", None, None))
        self.assertEqual(Q("b", "DAO Governor (token vote)"), ("governor", None, None))
        self.assertEqual(Q("g", "Signer set not in the published records"), ("doubt", None, None))


class Times(unittest.TestCase):
    def test_block_times_agree_and_cover_the_pins(self):
        _, _, radar = built()
        t = FP.block_times(ROOT, radar)
        pin = json.loads(read("docs", "api", "v1", "rpc-pinned.json"))
        for ch, h in pin["pinned_heads"].items():
            self.assertIn((ch, h["block_number"]), t)
        for ch in ("ethereum", "base"):
            seq = sorted((b, s) for (c, b), s in t.items() if c == ch)
            self.assertTrue(all(a[1] <= b[1] for a, b in zip(seq, seq[1:])), ch)

    def test_newest_day_needs_a_known_block(self):
        with self.assertRaises(AssertionError):
            FP.newest_day([("ethereum", 1)], {})


class Lists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w, cls.idx, cls.radar = built()
        cls.n = len(BS.site_protocols(cls.idx))

    def test_pages(self):
        self.assertEqual(list(self.w["out"]), FP.PAGES + FP.KIND_RELS)
        self.assertNotIn("control/immutable/", FP.PAGES)
        self.assertFalse(os.path.exists(os.path.join(ROOT, "docs", "control", "immutable")))
        for rel, t in self.w["out"].items():
            self.assertEqual(t, read("docs", rel, "index.html"), rel)
            self.assertEqual(re.findall(r"<h1>([^<]*)</h1>", t), [BS.E(FP.TITLES[rel])], rel)
            self.assertEqual(re.findall(r"<title>([^<]*)</title>", t), [BS.E(FP.TITLES[rel])], rel)
        # the chain pages carry no "Kind" column (the basket is a word rule on a free-text field)
        for c in FP.CHAIN_PAGES:
            head = self.w["out"][f"chains/{c}/"].split("data-list-table>", 1)[1].split("</thead>", 1)[0]
            self.assertEqual(re.findall(r'<th scope="col">([^<]+)</th>', head),
                             ["Protocol", "Upgradeability", "Timelock delay", "Fewest signers needed", "Documents and chain", "Newest block"], c)
            self.assertNotIn('data-label="Kind"', self.w["out"][f"chains/{c}/"])

    def test_partitions(self):
        L = self.w["L"]
        tl, ms, dv = L["control/timelock/"], L["control/multisig/"], L["docs-vs-chain/"]
        self.assertEqual(len(tl["rows"]) + len(tl["zero"]) + len(tl["nd"]), self.n)
        self.assertEqual(len(ms["rows"]) + len(ms["governor"]) + len(ms["nd"]), self.n)
        self.assertEqual(len(dv["compared"]) + len(dv["uncompared"]), self.n)
        self.assertEqual(len(dv["rows"]) + len(dv["nd"]) + len(dv["agree"]) + len(dv["stricter"]), len(dv["compared"]))
        for c in FP.CHAIN_PAGES:
            cv = L[f"chains/{c}/"]
            self.assertEqual(len(cv["both"]) + len(cv["one"]) + len(cv["neither"]), self.n, c)
        self.assertEqual(sum(len(L[f"chains/{c}/"]["rows"]) for c in FP.CHAIN_PAGES), len(cv["one"]) + 2 * len(cv["both"]))
        self.assertTrue(all(p["timelock"]["seconds"] > 0 for p in tl["rows"]))
        self.assertEqual([p["timelock"]["seconds"] for p in tl["rows"]], sorted(p["timelock"]["seconds"] for p in tl["rows"]))
        self.assertEqual([(p["quorum"]["k"], p["quorum"]["n"]) for p in ms["rows"]], sorted((p["quorum"]["k"], p["quorum"]["n"]) for p in ms["rows"]))

    def test_not_determined_is_never_listed(self):
        cards = {c["slug"]: c for c in BS.scorecards(self.idx)}
        L = self.w["L"]
        for rel, key in (("control/timelock/", "timelock"), ("control/multisig/", "quorum")):
            self.assertFalse([p["slug"] for p in L[rel]["rows"] if FP._factor(cards[p["slug"]], key)["state"] == "n"], rel)
        self.assertTrue(all(cards[p["slug"]]["grade"] == "delta" for p in L["docs-vs-chain/"]["rows"]))

    def test_fewest_signers_on_the_pages(self):
        # 4 Dec 2026 (DEC04A): euler-v2-evk's quorum fact leaves two PAUSE_GUARDIAN_ROLE members open, so no page states its fewest
        # signers: no link from its page, "not determined" in its chain and kind rows, left out of /control/multisig/; its record
        # prose keeps the re-read's rotation from 2-of-6 to 2-of-3. Every listed quorum is quorum_kind() of the protocol's card.
        cards = {c["slug"]: c for c in BS.scorecards(self.idx)}
        F, L = self.w["F"], self.w["L"]
        e = F["euler-v2-evk"]["quorum"]
        self.assertEqual((e["kind"], e.get("doubt")), ("nd", True))
        t = read("docs", "protocols", "euler-v2-evk", "index.html")
        nav = re.search(r"data-fact-links>(.*?)</nav>", t).group(1)
        self.assertNotIn("control/multisig/", nav)
        self.assertNotIn("Fewest signers needed on any control", t)
        self.assertIn("rotated from 2-of-6 to 2-of-3", t)
        for rel in ("chains/ethereum/", "kinds/lending/"):
            row = re.search(r'<tr><td data-label="Protocol"><a href="\.\./\.\./protocols/euler-v2-evk/">.*?</tr>', self.w["out"][rel]).group(0)
            self.assertIn('<td data-label="Fewest signers needed">not determined</td>', row, rel)
        ms = L["control/multisig/"]
        self.assertIn("euler-v2-evk", [p["slug"] for p in ms["nd"]])
        self.assertNotIn("euler-v2-evk", [p["slug"] for p in ms["rows"]])
        self.assertEqual((F["taiko-bridge"]["quorum"]["k"], F["taiko-bridge"]["quorum"]["n"]), (3, 5))
        self.assertEqual((F["gearbox-v3-v3-1"]["quorum"]["k"], F["gearbox-v3-v3-1"]["quorum"]["n"]), (4, 12))
        for slug, p in F.items():
            f = FP._factor(cards[slug], "quorum")
            k_, k, n = FP.quorum_kind(f["state"], f["value"])
            self.assertEqual(p["quorum"]["kind"], "listed" if k_ == "listed" else "governor" if k_ == "governor" else "nd", slug)
            if k_ == "listed":
                self.assertEqual((p["quorum"]["k"], p["quorum"]["n"]), (k, n), slug)

    def test_known_safe_threshold_with_an_unresolved_module(self):
        # 4 Dec 2026 (DEC04B): Lagoon's UpgradeableBeacon owner is a 3-of-6 Safe, and the same record finds 1 enabled Safe module on it that
        # the published records do not resolve (code, authority, permissions). A module can act without the owners' threshold, so the
        # fact leaves a role holder open and no page states a fewest-signers minimum for Lagoon (as euler-v2-evk); the 3-of-6 role fact,
        # the 0s beacon Delta and the status stay
        Q = FP.quorum_kind
        known = "Known controlling quorum: 3-of-6 Safe (UpgradeableBeacon owner; its 1 enabled Safe module is not resolved in the published records)"
        self.assertEqual(Q("g", known), ("doubt", None, None))
        self.assertEqual(Q("g", "3-of-6 Safe (UpgradeableBeacon owner)"), ("listed", 3, 6))      # control: the same Safe, no open module
        cards = {c["slug"]: c for c in BS.scorecards(self.idx)}
        self.assertEqual(FP._factor(cards["lagoon"], "quorum")["value"], known)
        self.assertEqual(cards["lagoon"]["grade"], "delta")
        F, L = self.w["F"], self.w["L"]
        self.assertEqual((F["lagoon"]["quorum"]["kind"], F["lagoon"]["quorum"].get("doubt")), ("nd", True))
        t = read("docs", "protocols", "lagoon", "index.html")
        nav = re.search(r"data-fact-links>(.*?)</nav>", t).group(1)
        self.assertNotIn("control/multisig/", nav)
        self.assertNotIn("Fewest signers needed on any control", t)
        self.assertIn("3-of-6 Safe (UpgradeableBeacon owner", t)
        self.assertIn("0s on the Flagship cbBTC vault beacon upgrade path", t)
        for rel in ("chains/ethereum/", "kinds/curated-vaults/"):
            row = re.search(r'<tr><td data-label="Protocol"><a href="\.\./\.\./protocols/lagoon/">.*?</tr>', self.w["out"][rel]).group(0)
            self.assertIn('<td data-label="Fewest signers needed">not determined</td>', row, rel)
        ms = L["control/multisig/"]
        self.assertIn("lagoon", [p["slug"] for p in ms["nd"]])
        self.assertNotIn("lagoon", [p["slug"] for p in ms["rows"]])
        self.assertNotIn("protocols/lagoon/", self.w["out"]["control/multisig/"])

    def test_rule_a_check_catches_a_changed_count(self):
        self.assertEqual(len(self.w["check"]), 5 + len(FP.CHAIN_PAGES) + 3 * len(FP.KIND_PAGES) + 3)  # + a side-by-side line per kind page and the hub
        self.assertTrue(all(line.endswith(": OK") for line in self.w["check"]))
        out = dict(self.w["out"])
        t = out["control/timelock/"]
        n = len(self.w["L"]["control/timelock/"]["rows"])
        out["control/timelock/"] = t.replace(f'<span data-n="rows">{n:,}</span>', f'<span data-n="rows">{n + 1:,}</span>', 1)
        self.assertNotEqual(out["control/timelock/"], t)
        with self.assertRaises(AssertionError):
            FP.check(out, self.w["L"], self.w["nums"])
        out = dict(self.w["out"])
        t = out["chains/base/"]
        first = t.split("<tbody data-rows>\n", 1)[1].split("</tr>\n", 1)[0] + "</tr>\n"   # one row twice: 38 rows under "37"
        out["chains/base/"] = t.replace("<tbody data-rows>\n", "<tbody data-rows>\n" + first, 1)
        with self.assertRaises(AssertionError):
            FP.check(out, self.w["L"], self.w["nums"])
        out = dict(self.w["out"])                                                  # the same count marked twice, the second one changed
        t = out["docs-vs-chain/"]
        mc = len(self.w["L"]["docs-vs-chain/"]["compared"])
        tag = f'<span data-n="compared">{mc:,}</span>'
        self.assertGreaterEqual(t.count(tag), 2)
        i = t.index(tag, t.index(tag) + 1)
        out["docs-vs-chain/"] = t[:i] + f'<span data-n="compared">{mc - 1:,}</span>' + t[i + len(tag):]
        self.assertEqual(FP.first_lines_counts(out["docs-vs-chain/"])[0]["compared"], -1)
        with self.assertRaises(AssertionError):
            FP.check(out, self.w["L"], self.w["nums"])

    def test_a_zero_reading_with_an_open_documents_point(self):
        # Lagoon: 0s read on the sampled beacon path, the documented 24h delay's coverage unverified -> no delay on a sampled control;
        # infinifi and usual-money leave the delay itself open -> not determined, on every chain page they are on
        F, L, out = self.w["F"], self.w["L"], self.w["out"]

        def cells(slug):
            p = F[slug]
            got = []
            for c in set(p["chains"]) & set(FP.CHAIN_PAGES):
                tb = out[f"chains/{c}/"].split("<tbody data-rows>", 1)[1].split("</tbody>", 1)[0]
                r = [r for r in re.findall(r"<tr>(.*?)</tr>", tb) if f'href="../../protocols/{slug}/"' in r]
                self.assertEqual(len(r), 1, (slug, c))
                got.append(FP._txt(re.search(r'<td data-label="Timelock delay">(.*?)</td>', r[0]).group(1)))
            return got
        self.assertEqual((F["lagoon"]["timelock"]["kind"], F["lagoon"]["timelock"]["seconds"]), ("zero", 0))
        self.assertIn("lagoon", {p["slug"] for p in L["control/timelock/"]["zero"]})
        self.assertEqual(cells("lagoon"), ["none on a sampled control"])
        for slug in ("infinifi", "usual-money-usd0-usd0"):
            self.assertEqual(F[slug]["timelock"]["kind"], "nd", slug)
            self.assertIn(slug, {p["slug"] for p in L["control/timelock/"]["nd"]})
            self.assertTrue(cells(slug) and all(c == "not determined" for c in cells(slug)), slug)

    def test_a_stricter_chain_is_not_agree(self):
        # grade protective: the parity factor reads as for aligned ("Chain matches or is stronger than the documentation"); the cell
        # says what the grade says. A protocol holding a protective record under another grade keeps the cell its grade gives it.
        F, L, out = self.w["F"], self.w["L"], self.w["out"]
        cards = {c["slug"]: c for c in BS.scorecards(self.idx)}
        sp = {v["slug"]: v for v in BS.site_protocols(self.idx).values()}

        def cells(slug):
            got = []
            for c in set(F[slug]["chains"]) & set(FP.CHAIN_PAGES):
                tb = out[f"chains/{c}/"].split("<tbody data-rows>", 1)[1].split("</tbody>", 1)[0]
                r = [r for r in re.findall(r"<tr>(.*?)</tr>", tb) if f'href="../../protocols/{slug}/"' in r]
                self.assertEqual(len(r), 1, (slug, c))
                got.append(re.search(r'<td data-label="Documents and chain">(.*?)</td>', r[0]).group(1))
            return got
        seven = ["cap", "enzyme-finance", "ethena-usdtb", "ether-fi-core-eeth-weeth", "mantle-liquid-staking-meth-cmeth", "re",
                 "solv-protocol-solvbtc"]
        self.assertEqual(sorted(s for s, c in cards.items() if c["grade"] == "protective"), seven)
        self.assertEqual(sorted(p["slug"] for p in L["docs-vs-chain/"]["stricter"]), seven)
        for slug in seven:
            self.assertEqual(F[slug]["docs"]["kind"], "stricter", slug)
            self.assertEqual(cells(slug), ["chain stricter than documented"], slug)
        self.assertEqual((cards["3jane-lending"]["grade"], cells("3jane-lending")), ("aligned", ["agree"]))
        self.assertTrue(all(F[s]["docs"]["kind"] == "agree" for s, c in cards.items() if c["grade"] == "aligned"))
        # 4 Dec 2026 (DEC04A): yearn-v3 is a Delta on its re-read of 2 December 2026 (it was Changed recently: "not determined")
        for slug, grade, cell in (("inverse-finance-firm", "delta", "differ"), ("stake-dao", "delta", "differ"),
                                  ("yearn-v3", "delta", "differ")):
            self.assertTrue(any(e.get("classification") == "protective_delta" for e in sp[slug]["entries"]), slug)
            self.assertEqual((cards[slug]["grade"], cells(slug)), (grade, [cell]), slug)
        # /docs-vs-chain/: the 7 are counted apart from "agree", and the parts add up to the protocols compared
        ns = FP.first_lines_counts(out["docs-vs-chain/"])[0]
        self.assertEqual((ns["agree"], ns["stricter"]), (len(L["docs-vs-chain/"]["agree"]), len(seven)))
        self.assertEqual(ns["rows"] + ns["nd"] + ns["agree"] + ns["stricter"], ns["compared"])
        lede = re.search(r'<p class="lede" data-first-lines>(.*?)</p>', out["docs-vs-chain/"], re.S).group(1)
        self.assertIn(f'differ and are listed here. Not listed: <span data-n="agree">{ns["agree"]:,}</span> where the two agree, '
                      f'<span data-n="stricter">{ns["stricter"]:,}</span> where the chain is stricter than documented, and '
                      f'<span data-n="nd">{ns["nd"]:,}</span> where a difference is not determined. The list runs', lede)
        o2 = dict(out)                                                             # the new count is held by the build check too
        tag = f'<span data-n="stricter">{ns["stricter"]:,}</span>'
        o2["docs-vs-chain/"] = out["docs-vs-chain/"].replace(tag, f'<span data-n="stricter">{ns["stricter"] + 1:,}</span>', 1)
        self.assertNotEqual(o2["docs-vs-chain/"], out["docs-vs-chain/"])
        with self.assertRaises(AssertionError):
            FP.check(o2, L, self.w["nums"])

    def test_timelock_cell_beside_the_upgrade_cell(self):
        F, out = self.w["F"], self.w["out"]
        rows, raw = {}, {}
        for c in FP.CHAIN_PAGES:
            t = out[f"chains/{c}/"]
            tb = t.split("<tbody data-rows>", 1)[1].split("</tbody>", 1)[0]
            for r in re.findall(r"<tr>(.*?)</tr>", tb):
                d = {k: FP._txt(v) for k, v in re.findall(r'<td data-label="([^"]+)">(.*?)</td>', r)}
                rows[(c, d["Protocol"])], raw[(c, d["Protocol"])] = d, r
                self.assertIsNone(FP.cells_disagree(d["Upgradeability"], d["Timelock delay"]), (c, d))
            how = t.split("</tbody></table></div>", 1)[1].split("</section>", 1)[0]
            self.assertTrue(how.startswith("<p data-how-timelock>How the Timelock delay column picks: a protocol can have more than one "
                                           "timelock. The column gives the shortest delay read on any of its sampled controls, the upgrade "
                                           "path included"), (c, how[:200]))
        # an upgrade path that waits longer than the shortest delay: the Timelock delay cell gives both
        longer = [p for p in F.values() if p["timelock"]["kind"] != "nd" and (p["upgrade"]["seconds"] or 0) > p["timelock"]["seconds"]]
        self.assertTrue(longer)
        for p in longer:
            for c in set(p["chains"]) & set(FP.CHAIN_PAGES):
                self.assertTrue(rows[(c, p["name"])]["Timelock delay"].endswith(f'; {FP.say_dur(p["upgrade"]["seconds"])} on the upgrade path'), p["slug"])
        # an upgrade path with no enforced delay is never "not determined" beside it (the timelock list leaves it out as a zero delay)
        none_ = [p for p in F.values() if p["upgrade"]["seconds"] == 0]
        self.assertTrue(none_)
        zero = {p["slug"] for p in self.w["L"]["control/timelock/"]["zero"]}
        self.assertFalse([p["slug"] for p in none_ if p["slug"] not in zero])
        # the build check fails when a cell loses the upgrade path's delay, or says "not determined" beside a named delay
        cut = "none on a sampled control</td>"
        for k_, want in ((next(k for k, d in rows.items() if "; " in d["Timelock delay"]), cut),
                         (next(k for k, d in rows.items() if FP.upgrade_delay(d["Upgradeability"]) == 0), "not determined</td>")):
            r = raw[k_]
            new = re.sub(r'(<td data-label="Timelock delay">)[^<]*(?:<wbr>[^<]*)*</td>', lambda m_: m_.group(1) + want, r, count=1)
            self.assertNotEqual(new, r, k_)
            o = dict(out)
            o[f"chains/{k_[0]}/"] = out[f"chains/{k_[0]}/"].replace(r, new, 1)
            with self.assertRaises(AssertionError):
                FP.check(o, self.w["L"], self.w["nums"])

    def test_description_count_is_the_row_count(self):
        """W10: the count a description leads with (meta, og:, twitter:) is checked against the rows; one changed copy fails the build"""
        for rel in ("control/timelock/", "chains/ethereum/"):
            out = dict(self.w["out"])
            n = len(self.w["L"][rel]["rows"])
            t = out[rel]
            tag = f'<meta property="og:description" content="{n} DeFi protocols '
            self.assertEqual(t.count(tag), 1, rel)
            out[rel] = t.replace(tag, f'<meta property="og:description" content="{n + 1} DeFi protocols ', 1)
            with self.assertRaises(AssertionError):
                FP.check(out, self.w["L"], self.w["nums"])
        self.assertTrue(FP.DESC["learn/check-before-deposit/"].endswith(" Free within daily limits."), FP.DESC["learn/check-before-deposit/"])
        self.assertIn(f'content="{BS.E(FP.DESC["learn/check-before-deposit/"])}"', self.w["out"]["learn/check-before-deposit/"])

    def test_soft_breaks_keep_the_text(self):
        for v in ('0x5f0DeE98360d8200b20812e174d139A1a633EDd2', 'AccessControlDefaultAdminRules',
                  '<a href="https://registry.modelcontextprotocol.io/v0/servers?search=io.github.Fractal-Neurons/pacta">https://registry.'
                  'modelcontextprotocol.io/v0/servers?search=io.github.Fractal-Neurons/pacta</a>', '&quot;0x99B5FA03a5ea4315725c43346e55a6A6fbd94098&quot;&#x27;',
                  'Ethereum #26,440,048', 'Subscription_decentralization'):
            w = FP._soft(v)
            self.assertEqual(w.replace("<wbr>", ""), v)                                     # the text and every tag unchanged
            self.assertFalse(re.search(r"<[^>]*<wbr>|&[#\w]*<wbr>", w), w)                  # never inside a tag or an entity
            for word in re.findall(r"[A-Za-z]+", re.sub(r"<[^>]+>", " ", v)):
                if not re.search(r"[a-z][A-Z]", word):
                    self.assertIn(word, w.replace("<wbr>", " ") + " " + w, word)          # a plain word is never split
        self.assertIn("<wbr>", FP._soft("0x5f0DeE98360d8200b20812e174d139A1a633EDd2"))
        self.assertNotIn("Subscripti<wbr>on", FP._soft("globalSubscriptionLimits(0x1B19C19393e2d034D8Ff31ff34c81252FcBbee92)"))
        for rel in FP.LIST_PAGES + ("chains/ethereum/", "chains/base/"):
            self.assertIn('<table class="stack w2-table" data-list-table>', self.w["out"][rel], rel)
            self.assertIn('<main id="main" class="memo-wrap memo-wide">', self.w["out"][rel], rel)
        self.assertIn('<table class="stack w2-table" data-listings>', self.w["out"]["listed/"])
        css = read("docs", "styles.css")
        self.assertIn(".w2-table th, .w2-table td { overflow-wrap: normal; word-break: normal; }", css)
        self.assertIn(".memo-wrap.memo-wide { max-width: var(--container-wide); }", css)
        self.assertIn("@media (min-width: 1024px) { .ftr-grid.ftr-cols5 { grid-template-columns: minmax(0, 1.4fr) repeat(5, minmax(0, 1fr)); } }", css)

    def test_documents_words_are_whole_quotes(self):
        rows = self.w["L"]["docs-vs-chain/"]["rows"]
        self.assertTrue(all(FP.quotes_closed(p["docs"]["documented"]) and FP.quotes_closed(p["docs"]["observed"]) for p in rows))
        # 4 Dec 2026: Lagoon's first whole part (two quotes joined by "and", then their one source bracket) runs to 385 characters and is
        # shown whole (doc_words' first-whole-part rule); every other row stays within the limit
        over = {p["slug"]: len(p["docs"]["documented"]) for p in rows if len(p["docs"]["documented"]) > FP.DOC_WORDS}
        self.assertEqual(over, {"lagoon": 385})
        for p in rows:
            self.assertLessEqual(len(p["docs"]["documented"]), 2 * FP.DOC_WORDS, p["slug"])
            if p["slug"] in over:
                self.assertTrue(p["docs"]["documented"].endswith(", read on 4 December 2026)"), p["slug"])
        t = self.w["out"]["docs-vs-chain/"]
        cells = re.findall(r'<td data-label="The documents say">(.*?)</td>', t)
        self.assertEqual(len(cells), len(rows))
        for c, p in zip(cells, rows):
            self.assertEqual("read the record</a>" in c, not p["docs"]["sourced"], p["slug"])
            self.assertEqual("it quotes no words" in c, not p["docs"]["quoted"], p["slug"])
            self.assertEqual("The rest is on" in c, p["docs"]["documented_cut"], p["slug"])
        self.assertNotIn("no row has left", t)
        # the note on quotes stands under the table
        how = t.split('id="how"', 1)[1].split("</section>", 1)[0]
        self.assertTrue(t.index('id="how"') > t.index("data-list-table>"))
        self.assertRegex(how, r"(Every row above quotes|\d+ of the \d+ rows above quote) the documents' own words")
        self.assertNotIn("rows below", t)
        self.assertNotIn("row below", t)
        self.assertNotIn("parameter delta", t.split('<article class="memo" data-page=', 1)[1])
        # the cutter: whole parts only, never inside a quotation; an apostrophe is not a quotation mark
        self.assertEqual(FP.doc_words("'a; b' (x.org/1) / 'c' (y.org)", 20), ("'a; b' (x.org/1)", True))
        # 4 Dec 2026: quoted sources joined only by " and " / ", " are cut right after a whole source, never inside a quote
        self.assertEqual(FP.doc_words("'a b c' (x.org/1) and 'd e f g h' (y.org/2)", 24), ("'a b c' (x.org/1)", True))
        self.assertEqual(FP.doc_words("'a b c' (x.org/1), 'd e f' (L2), and 'g h i j' (L3)", 32), ("'a b c' (x.org/1), 'd e f' (L2)", True))
        # 4 Dec 2026 (Lagoon): no part fits the limit: the first whole part with its source bracket, within twice the limit
        self.assertEqual(FP.doc_words("'a b. c' and 'd e' (x.org/1, read 4 Dec); 'f g' (y.org)", 30), ("'a b. c' and 'd e' (x.org/1, read 4 Dec)", True))
        with self.assertRaises(AssertionError):   # past twice the limit it still fails
            FP.doc_words("'a b. c' and 'd e' (x.org/1, read 4 Dec); 'f g' (y.org)", 15)
        self.assertTrue(FP.quotes_closed("'Puffer's multisig' (docs.puffer.fi)"))
        self.assertFalse(FP.quotes_closed("'Before any minting action occurs."))
        self.assertTrue(FP.quotes_closed("'l1Bridge: '0xb8901acB165ed027E32754E0FFe830802919727f'' (raw.githubusercontent.com/x)"))
        with self.assertRaises(AssertionError):
            FP.doc_words("'" + "word " * 100 + "'", 40)

    def test_use_page_dates(self):
        out = self.w["out"]
        for rel in [f"learn/{k}/" for k in FP.LEARN] + ["listed/"]:
            t = out[rel]
            got = re.findall(r'<time datetime="(\d{4}-\d\d-\d\d)" data-change-date>', t)
            reads = re.findall(r'<time datetime="(\d{4}-\d\d-\d\d)" data-reading-date>', t)
            newest = max(d for *_, d in FP.LISTINGS) if rel == "listed/" else None
            self.assertEqual(got, [max([FP.TEXT_PINS[rel][0]] + reads + ([newest] if newest else []))], rel)
            self.assertEqual(FP.text_fingerprint(t), FP.TEXT_PINS[rel][1], rel)
            self.assertEqual(bool(reads), rel != "listed/", rel)
        p, _, _, _, day = FP._example(BS, self.w["F"], FP.block_times(ROOT, self.radar))
        self.assertIn(f'its newest reading is from <time datetime="{day}" data-reading-date>{day}</time>', out["learn/who-can-upgrade/"])
        # a changed page text fails the build until its pin is set again; a changed example answer or date does not
        html_ = out["learn/who-can-upgrade/"].replace(re.search(r'<time datetime="[^"]+" data-change-date>[^<]*</time>', out["learn/who-can-upgrade/"]).group(0), FP.CHANGED)
        self.assertEqual(FP.changed("learn/who-can-upgrade/", html_, day)[0], out["learn/who-can-upgrade/"])
        with self.assertRaises(AssertionError):
            FP.changed("learn/who-can-upgrade/", html_.replace("One line, no key", "One line and no key"), day)
        ex = re.search(r"<span data-example>(.*?)</span>", html_).group(1)
        self.assertEqual(FP.changed("learn/who-can-upgrade/", html_.replace(ex, ex.replace("7 days", "8 days")), day)[1], FP.TEXT_PINS["learn/who-can-upgrade/"][0])

    def test_the_example_is_generated_from_the_record(self):
        import copy
        F, times = self.w["F"], FP.block_times(ROOT, self.radar)
        slug = BS.HERO_EXAMPLE[0]
        p, _, _, ex, _ = FP._example(BS, F, times)
        tl, q = p["timelock"], p["quorum"]
        self.assertIn(BS.E(ex), self.w["out"]["learn/who-can-upgrade/"])
        for part in (FP.say_dur(tl["seconds"]), f'block #{tl["block"]:,}', f'{q["k"]} of {q["n"]}', f'block #{q["block"]:,}',
                     FP.day_of(times[(tl["chain"], tl["block"])]), FP.day_of(times[(q["chain"], q["block"])])):
            self.assertIn(part, ex)
        G = copy.deepcopy(F)                                                         # a changed record changes the sentence
        G[slug]["timelock"]["seconds"], G[slug]["quorum"]["k"] = 86400, q["n"]
        ex2 = FP._example(BS, G, times)[3]
        self.assertIn("1 day", ex2)
        self.assertIn(f'{q["n"]} of {q["n"]}', ex2)
        G[slug]["timelock"]["kind"] = "nd"                                           # a fact no longer determined fails the build
        with self.assertRaises(AssertionError):
            FP._example(BS, G, times)

    def test_new_text_has_no_judgement_word(self):
        for rel, t in self.w["out"].items():
            art = t.split('<article class="memo" data-page=', 1)[1].split("</article>", 1)[0]
            self.assertEqual(FP.banned(art), [], rel)

    def test_use_pages_are_filled_from_the_site_lists(self):
        out, B = self.w["out"], BS.B2A
        for rel, t in out.items():
            self.assertNotIn("data-fill", t, rel)
        R = FP.prices(BS)
        self.assertEqual(list(R), list(B.REMOTE_TOOLS))
        t = out["learn/connect-mcp-agent/"]
        first = t.split("data-first-lines>", 1)[1].split("</p>", 1)[0]
        self.assertTrue(first.endswith("where a paid call exists, the agent pays for it itself, per call. The table below says which."), first)
        self.assertNotIn("the rest are paid", t)
        want = ("Connect an agent to Pacta's MCP server in one line, make a first call, and see what is free and what an agent "
                "pays for per call over x402.")
        self.assertEqual(FP.DESC["learn/connect-mcp-agent/"], want)
        self.assertIn(f'<meta name="description" content="{want}">', BS.html.unescape(t))
        tb = t.split('data-tool-table>', 1)[1].split("</tbody>", 1)[0]
        self.assertEqual(re.findall(r'<tr><td data-label="Tool"><code>([^<]+)</code>', tb), list(B.REMOTE_TOOLS))
        # free tier first, then the price above the daily allowance
        self.assertEqual(R["pacta_inspect_controls"][1], f"Free, up to {B.WHO_CONTROLS_DAILY_QUOTA}/day (keyless)")
        self.assertEqual(R["pacta_trace_dependencies"][1], f"Free, up to {B.TRACE_DAILY_QUOTA}/day (keyless)")
        for t_, door_ in (("pacta_get_verdict", "verdict"), ("pacta_get_dossier", "dossier")):
            self.assertEqual(R[t_], (f"GET /v1/check/{door_}", f"Free, up to {B.FREE_X402_DAILY_QUOTA}/day (keyless)",
                                     f"${dict((r, u) for r, u, _ in B.X402_ENDPOINTS)['/v1/x402/' + door_]} USDC via x402 above daily allowance "
                                     f"(POST /v1/x402/{door_})"))
        t = out["learn/check-before-deposit/"]
        self.assertIn(B.PAY_TO, t)
        self.assertIn(f"{B.WHO_CONTROLS_TOOL} and {B.TRACE_TOOL} are free for {B.WHO_CONTROLS_DAILY_QUOTA} calls a day each", t)
        # the run is one protocol (the site's example, Stader Labs ETHx): calls 1 and 3 on the token, call 2 on the record's Safe
        safe = FP.lookup_item(BS, BS.HERO_EXAMPLE[0])["preflightArgs"]["address"]
        run = t.split('id="run"', 1)[1].split("</section>", 1)[0]
        self.assertIn(safe, run)
        # three checks, one call each; the preflight after the list; the run = the three checks, then the one-call version
        checks = t.split('id="checks"', 1)[1].split("</section>", 1)[0]
        items = re.findall(r"<li>(.*?)</li>", checks.split("<ol>", 1)[1].split("</ol>", 1)[0], re.S)
        self.assertEqual([re.findall(r"the MCP tool <code>([a-z_]+)</code>", i_)[:1] for i_ in items],
                         [[B.WHO_CONTROLS_TOOL], [B.TRACE_TOOL], ["pacta_get_live_timelocks"]])
        self.assertNotIn("pacta_get_verdict", checks.split("</ol>", 1)[0])
        self.assertIn("<p data-one-call>Or one call for the whole picture: <code>GET https://api.pacta.wtf/v1/check/preflight?chain=ethereum&amp;"
                      "address=0x…</code> (over MCP, <code>pacta_get_verdict</code>)", checks)
        self.assertIn("four calls: the three checks and the one-call version.", run)
        self.assertNotIn("order of the checks above", t)
        self.assertEqual([re.findall(r"<code>([a-z_]+)</code>", i_)[0] for i_ in re.findall(r"<li>(.*?)</li>", run, re.S)],
                         [B.WHO_CONTROLS_TOOL, B.TRACE_TOOL, "pacta_get_live_timelocks", "pacta_get_verdict"])
        self.assertIn(BS.HERO_EXAMPLE[2], run)
        self.assertNotIn("Ethena", run)
        # a tool missing from either list, or a route that is not in openapi.json, fails the build
        what = dict(FP.TOOL_WHAT)
        try:
            del FP.TOOL_WHAT["pacta_diff_proposal"]
            with self.assertRaises(AssertionError):
                FP.prices(BS)
        finally:
            FP.TOOL_WHAT.clear()
            FP.TOOL_WHAT.update(what)
        k = "docs/api/v1/openapi.json"
        oa = FP._json(BS, "docs", "api", "v1", "openapi.json")
        try:
            FP._CACHE[k] = {**oa, "paths": {p_: v for p_, v in oa["paths"].items() if p_ != "/v1/scan/proposal-diff"}}
            with self.assertRaises(AssertionError):
                FP.prices(BS)
        finally:
            FP._CACHE[k] = oa
        self.assertEqual(FP.prices(BS), R)
        # the two request rows: the limit and what happens past it, from the service's API description (openapi.json)
        req = oa["paths"]["/v1/requests"]["post"]
        per_h = re.search(r"(\d+) per hour per caller", req["summary"]).group(1)
        self.assertEqual(R["pacta_submit_request"], ("POST /v1/requests", f"Free, no daily limit ({per_h} an hour)",
                                                     "none: free only, a refused call gives the wait in seconds (Retry-After)"))
        self.assertNotIn("request_feature", R)   # an earlier name (MCP 0.1.9): pacta_submit_request with mcp_or_api_feature
        self.assertFalse([t_ for t_, v in R.items() if v[1] == "free, rate-limited"])
        tb = out["learn/connect-mcp-agent/"].split('data-tool-table>', 1)[1].split("</tbody>", 1)[0]
        row = re.search(r'<tr><td data-label="Tool"><code>pacta_submit_request</code>.*?</tr>', tb).group(0)
        self.assertTrue(row.endswith(f'<td data-label="Free tier first">Free, no daily limit ({per_h} an hour)</td>'
                                     '<td data-label="Above the daily allowance (HTTP x402 on Base)">none: free only, a refused call gives the '
                                     'wait in seconds (Retry-After)</td></tr>'), row)

        def with_paths(**chg):
            return {**oa, "paths": {**oa["paths"], **{p_: {**oa["paths"][p_], "post": {**oa["paths"][p_]["post"], **v}} for p_, v in chg.items()}}}
        try:
            FP._CACHE[k] = with_paths(**{"/v1/requests": {
                "summary": req["summary"].replace(f"{per_h} per hour", "7 per hour"),
                "responses": {**req["responses"], "429": {**req["responses"]["429"], "description": req["responses"]["429"]["description"]
                                                          .replace(f"More than {per_h} requests", "More than 7 requests")}}}})
            self.assertEqual(FP.prices(BS)["pacta_submit_request"][1], "Free, no daily limit (7 an hour)")
            fr = oa["paths"]["/v1/feature-request"]["post"]
            FP._CACHE[k] = with_paths(**{"/v1/feature-request": {"summary": fr["summary"].replace("5 per caller", "6 per caller")}})
            with self.assertRaises(AssertionError):           # the service's figure and the site's constant differ
                FP.prices(BS)
            h200 = fr["responses"]["200"]
            FP._CACHE[k] = with_paths(**{"/v1/feature-request": {"responses": {**fr["responses"], "200": {**h200, "headers": {
                **h200["headers"], "X-Meter-Reset": {"description": "Unix seconds of the end of the caller's hour"}}}}}})
            with self.assertRaises(AssertionError):           # a reset that is not 00:00 UTC
                FP.prices(BS)
        finally:
            FP._CACHE[k] = oa
        self.assertEqual(FP.prices(BS), R)

    def test_copy_markers_and_what_the_buttons_copy(self):
        markers = []
        for k in FP.LEARN:
            art = self.w["out"][f"learn/{k}/"].split('<article class="memo" data-page=', 1)[1].split("</article>", 1)[0]
            boxes = re.findall(r'data-copy-count="([^"]+)".*?<pre>(.*?)</pre>', art, re.S)
            markers += [m for m, _ in boxes]
            self.assertEqual(art.count('class="copy"'), len(boxes), k)
            for m, pre in boxes:                    # the site's copy hook counts copy_curl / copy_mcp_url by what is copied
                pre = BS.html.unescape(pre) if hasattr(BS, "html") else pre
                self.assertTrue(pre.startswith("curl ") or "/mcp" in pre, m)
        self.assertEqual(sorted(markers), sorted(FP.COPY_MARKERS))
        self.assertNotIn("data-copy-count", read("tools", "app.src.js"))

    def test_listed(self):
        t = self.w["out"]["listed/"]
        art = t.split('<article class="memo" data-page=', 1)[1].split("</article>", 1)[0]
        tb = art.split("data-listings>", 1)[1].split("<tbody>", 1)[1].split("</tbody>", 1)[0]
        rows = re.findall(r"<tr>(.*?)</tr>", tb)
        self.assertEqual(len(rows), len(FP.LISTINGS))
        days = [re.sub(r"<[^>]+>", "", re.findall(r'<td data-label="Listed">(.*?)</td>', r)[0]) for r in rows]
        self.assertTrue(all(re.fullmatch(r"\d{4}-\d\d-\d\d", d) for d in days), days)
        self.assertEqual(days, sorted(days, reverse=True))
        self.assertIn(FP.LISTINGS[0][0], rows[0])
        x402l = [r for r in rows if "x402-list.com" in r]
        self.assertEqual(len(x402l), 1)
        self.assertIn('href="https://x402-list.com/services/pacta-control-plane-verification"', x402l[0])
        self.assertIn("our entry in the directory", x402l[0])
        self.assertEqual(len(rows), 9)
        self.assertIn("Each link goes to our entry there. If you run", art)
        for gone in ("front page", "page our row is on"):
            self.assertNotIn(gone, art)
        hrefs = re.findall(r'<a href="(https://[^"]+)" target="_blank"', tb)
        self.assertEqual(len(hrefs), len(FP.LISTINGS))
        self.assertFalse([u for u in hrefs if re.fullmatch(r"https://[^/]+/?", u)], hrefs)
        self.assertIn(f"<p data-listed-left-out>{len(FP.LISTINGS_LEFT_OUT)} more directories are left out", art)
        self.assertIn(FP.LISTED_DESC, BS.html.unescape(art) if hasattr(BS, "html") else art)
        self.assertNotIn("mailto:", art)

    def test_in_sitemap_with_change_dates_and_not_in_feeds(self):
        for f in ("feed.xml", os.path.join("api", "v1", "feed.json")):
            t = read("docs", f)
            self.assertFalse([r for r in FP.PAGES if f"{BS.BASE_URL}/{r}" in t], f)
        sm = read("docs", "sitemap.xml")
        for r in FP.PAGES:
            chg = re.search(r'<time datetime="(\d{4}-\d\d-\d\d)" data-change-date>', self.w["out"][r]).group(1)
            self.assertEqual(sm.count(f"<url><loc>{BS.BASE_URL}/{r}</loc><lastmod>{chg}</lastmod></url>"), 1, r)

    def test_llms_files_name_each_page_once(self):
        """W9: one Guides and lists section in llms.txt and llms-full.txt, from GUIDES (the page list), each page once, no figure"""
        self.assertEqual(sorted(g[0] for g in FP.GUIDES), sorted(FP.PAGES))
        for f, md in (("llms.txt", True), ("llms-full.txt", False)):
            t = read("docs", f)
            sec = "\n".join(FP.llms_lines(BS.BASE_URL, md)) + "\n\n"
            self.assertEqual(t.count(sec), 1, f)
            self.assertEqual(t.count("## Guides and lists"), 1, f)
            for rel in FP.PAGES:
                self.assertEqual(sum(f"{BS.BASE_URL}/{rel}" in line for line in t.split("\n")), 1, (f, rel))
        mirror = read("docs", "llms", "index.html")                                     # the /llms/ HTML mirror of llms.txt
        self.assertTrue(all(f"{BS.BASE_URL}/{rel}" in mirror for rel in FP.PAGES))
        for _, _, line in FP.GUIDES:
            self.assertFalse(re.search(r"\d", re.sub(r"\bx402\b|\b1 of 1\b", "", line)), line)

    def test_linked_from_home_footer_and_mcp(self):
        """W8: the home page block, the footer's Guides and lists column on every page with a footer, /mcp/ (the three use pages);
        no link to /learn/ itself"""
        rels = [g[0] for g in FP.FOOTER_GUIDES]
        home = read("docs", "index.html")
        blk = re.search(r'<nav class="home-guides" aria-label="Guides and lists" data-home-guides>(.*?)</nav>', home, re.S).group(1)
        self.assertEqual(re.findall(r'href="([^"]*)"', blk), [g[0] for g in FP.GUIDES] + FP.KIND_RELS)
        mcp = re.search(r"<p data-mcp-guides>(.*?)</p>", read("docs", "mcp", "index.html"), re.S).group(1)
        self.assertEqual(re.findall(r'href="([^"]*)"', mcp), ["../" + g[0] for g in FP.GUIDE_USE])
        self.assertEqual(re.findall(r'">([^<]+)</a>', mcp), [BS.E(FP.TITLES[g[0]]) for g in FP.GUIDE_USE])
        n = 0
        for dp, _, fs in os.walk(os.path.join(ROOT, "docs")):
            for fn in fs:
                if not fn.endswith(".html"):
                    continue
                t = open(os.path.join(dp, fn), encoding="utf-8").read()
                self.assertFalse(re.search(r'href="(?:(?:\.\./)*|/|https://pacta\.wtf/)learn/"', t), fn)
                if 'class="ftr"' not in t:
                    continue
                n += 1
                col = re.search(r'<div class="ftr-grid ftr-cols5">.*?<div><h2>Guides and lists</h2><ul>(.*?)</ul></div><div><h2>Company</h2>', t, re.S)
                self.assertTrue(col, os.path.join(dp, fn))
                hs = re.findall(r'href="([^"]*)"', col.group(1))
                self.assertEqual([h[len(h) - len(r):] for h, r in zip(hs, rels)], rels, os.path.join(dp, fn))
                self.assertEqual(re.findall(r'">([^<]+)</a>', col.group(1)), [BS.E(g[1]) for g in FP.FOOTER_GUIDES])
        self.assertGreater(n, 300)


class RecordLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w, cls.idx, _ = built()
        cls.F = cls.w["F"]

    def test_every_record_page(self):
        for slug, p in self.F.items():
            t = read("docs", "protocols", slug, "index.html")
            nav = re.search(r'<nav class="fact-links" aria-label="Lists this record is on" data-fact-links>(.*?)</nav>', t).group(1)
            self.assertEqual(nav, FP.record_links(BS, self.F, slug)[len('<nav class="fact-links" aria-label="Lists this record is on" data-fact-links>'):-6])
            self.assertLess(t.index('<p class="lede">'), t.index("data-fact-links"), slug)
            self.assertLess(t.index("data-fact-links"), t.index("</header>", t.index('<p class="lede">')), slug)
            for c in p["chains"]:
                self.assertIn(f'href="../../chains/{c}/"', nav)
            self.assertEqual('href="../../control/timelock/"' in nav, p["timelock"]["kind"] == "listed", slug)
            self.assertEqual('href="../../control/multisig/"' in nav, p["quorum"]["kind"] == "listed", slug)
            self.assertEqual('href="../../docs-vs-chain/"' in nav, p["docs"]["kind"] == "listed", slug)
            self.assertIn('href="../../learn/who-can-upgrade/">How to check this yourself</a>', nav)
            self.assertEqual(FP.banned(nav), [], slug)
            # its kind page, and its second kind's page when it has one
            self.assertEqual(re.findall(r'<a href="\.\./\.\./(kinds/[^"]+)">(Kind|Second kind): ', nav),
                             [(FP.kind_href(p["kind"]), "Kind")] + ([(FP.kind_href(p["kind2"]), "Second kind")] if p["kind2"] else []), slug)

    def test_others_like_this(self):
        for slug, p in self.F.items():
            for c in p["chains"]:
                k, os_ = FP.others(self.F, slug, c)
                self.assertLessEqual(len(os_), 5)
                self.assertNotIn(slug, [q["slug"] for q in os_])
                self.assertTrue(all(c in q["chains"] for q in os_))
                self.assertEqual(k, p["kind"])
                self.assertTrue(all(q["kind"] == p["kind"] for q in os_), slug)           # the same FIRST kind, never a second kind
                same = [q for q in self.F.values() if c in q["chains"] and q["kind"] == p["kind"] and q["slug"] != slug]
                self.assertEqual(len(os_), min(5, len(same)), slug)                     # fewer than five only when there are no more
        self.assertEqual(len(FP.others(self.F, "stader-labs-ethx", "ethereum")[1]), 5)

class Kinds(unittest.TestCase):
    """The pages by kind: the table decides each record's kind (a broken table fails the build), every count in a page's first
    lines is its printed rows, and each record page links its kind page or pages."""
    @classmethod
    def setUpClass(cls):
        cls.w, cls.idx, _ = built()
        cls.F, cls.L, cls.out = cls.w["F"], cls.w["L"], cls.w["out"]
        cls.raw = open(os.path.join(ROOT, *FP.KINDS_SRC), "rb").read()

    def test_the_table_is_pinned_and_decides(self):
        import hashlib
        self.assertEqual(hashlib.sha256(self.raw).hexdigest(), FP.KINDS_PIN[1])
        kinds, bad = FP.read_kinds(self.raw, set(self.F))
        self.assertEqual(bad, [])
        self.assertEqual({s: (p["kind"], p["kind2"]) for s, p in self.F.items()}, kinds)
        self.assertEqual(sum(len(self.L[f"kinds/{pg}/"]["rows"]) for pg in FP.KIND_PAGES), len(self.F) + sum(1 for p in self.F.values() if p["kind2"]))

    def test_a_changed_table_fails_until_its_pin_is_set(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, FP.KINDS_SRC[0]))
            with open(os.path.join(d, *FP.KINDS_SRC), "wb") as fh:
                fh.write(self.raw.replace(b"\tLending\t", b"\tExchanges\t", 1))
            with self.assertRaisesRegex(AssertionError, "changed; set KINDS_PIN"):
                FP.load_kinds(d, set(self.F))
        self.assertEqual(FP.load_kinds(ROOT, set(self.F))[0], {s: (p["kind"], p["kind2"]) for s, p in self.F.items()})

    def test_a_broken_table_fails(self):
        lines = self.raw.decode("utf-8").split("\n")
        slugs = set(self.F)
        row = lines[1].split("\t")

        def with_row(i, cells):
            ls = list(lines)
            ls[i] = "\t".join(cells)
            return "\n".join(ls).encode("utf-8")
        self.assertEqual(lines[0].split("\t"), list(FP.KINDS_HEAD))
        cases = [
            ("a published record with no row", "\n".join(lines[:1] + lines[2:]).encode("utf-8")),
            ("is no published record", with_row(1, ["no-such-record"] + row[1:])),
            ("outside the closed list", with_row(1, row[:2] + ["Lending protocols"] + row[3:])),
            ("the same first and second kind", with_row(1, row[:3] + [row[2]] + row[4:])),
            ("3 columns", with_row(1, row[:3])),
            ("5 columns", with_row(1, row + ["a note"])),
            ("CR line ends", self.raw.replace(b"\n", b"\r\n")),
            ("header", with_row(0, ["slug", "name", "kind", "kind 2"])),
            ("header", with_row(0, list(FP.KINDS_HEAD) + ["a note"])),
            ("a second time", "\n".join(lines[:2] + lines[1:]).encode("utf-8")),
        ]
        for want, raw in cases:
            _, bad = FP.read_kinds(raw, slugs)
            self.assertTrue([b for b in bad if want in b], (want, bad[:3]))
        self.assertTrue([b for b in FP.read_kinds(self.raw, slugs | {"one-more"})[1] if "first kinds sum to" in b])

    def test_pages_and_columns(self):
        for pg in FP.KIND_PAGES:
            t = self.out[f"kinds/{pg}/"]
            heads = [re.findall(r'<th scope="col">([^<]+)</th>', h) for h in re.findall(r"<thead>(.*?)</thead>", t)]
            want = FP.KIND_COLS[:1] + ["Kind"] + FP.KIND_COLS[1:] if pg == FP.KIND_OTHER else FP.KIND_COLS
            lists = t.split(f'id="{FP.CMP_ID}"', 1)[0]
            self.assertEqual([re.findall(r'<th scope="col">([^<]+)</th>', h) for h in re.findall(r"<thead>(.*?)</thead>", lists)],
                             [want] * len(FP.KINDS_ON[pg]), pg)
            # then the side-by-side tables, one per bucket that has rows, in the bucket order
            side = heads[len(FP.KINDS_ON[pg]):]
            self.assertTrue(side, pg)
            self.assertTrue(all(h[:len(FP.CMP_COLS)] == FP.CMP_COLS and len(h) - len(FP.CMP_COLS) in (0, 1) for h in side), (pg, side))
            self.assertEqual(t.count(f'<p class="s" data-kind-note>{BS.E(FP.KIND_NOTE)}</p>'), 1, pg)
            self.assertEqual(FP.banned(t.split('<article class="memo"', 1)[1].split("</article>", 1)[0]), [], pg)
            self.assertIn('href="../../kinds/"', t)
            for rel in ["control/timelock/", "control/multisig/", "docs-vs-chain/", "chains/ethereum/", "chains/base/"] + [
                    f"kinds/{q}/" for q in FP.KIND_PAGES if q != pg]:
                self.assertIn(f'href="../../{rel}"', t, (pg, rel))
        self.assertEqual(self.out["kinds/"].count(f'<p class="s" data-kind-note>{BS.E(FP.KIND_NOTE)}</p>'), 1)
        # a row here by its second kind says so and links its first kind; a row here by its first kind does not
        for pg in FP.KIND_PAGES:
            for r in self.L[f"kinds/{pg}/"]["rows"]:
                self.assertEqual(r["by"] == "second", r["p"]["kind"] not in FP.KINDS_ON[pg], r["p"]["slug"])
        rows = FP._list_rows(self.out["kinds/lending/"])
        sec = [c for _, c in rows if "data-by-second" in c["Protocol"]]
        self.assertTrue(sec and all("Listed here by its second kind. First kind: " in FP._txt(c["Protocol"]) for c in sec))

    def test_titles(self):
        # a title names protocols: four kinds get "protocols" added in the title alone; the kind's name stays as it is elsewhere
        want = {"kinds/": "DeFi protocols by kind: who can change them, and how fast",
                "kinds/yield-strategies/": "Yield strategies and products: who can change them, and how fast",
                "kinds/bridges-rollups/": "Bridges, rollups and cross-chain messaging: who can change them, and how fast",
                "kinds/staking/": "Staking, liquid staking and restaking protocols: who can change them, and how fast",
                "kinds/stablecoins/": "Stablecoins and synthetic dollars: who can change them, and how fast",
                "kinds/lending/": "Lending protocols: who can change them, and how fast",
                "kinds/curated-vaults/": "Curated and managed vaults: who can change them, and how fast",
                "kinds/exchanges/": "Exchanges: who can change them, and how fast",
                "kinds/derivatives/": "Derivatives and leverage protocols: who can change them, and how fast",
                "kinds/real-world-assets/": "Real-world asset protocols: who can change them, and how fast",
                "kinds/other/": "Other kinds of protocol: who can change them, and how fast"}
        self.assertEqual({r: FP.TITLES[r] for r in FP.KIND_RELS}, want)
        for rel, title in want.items():
            t, e = self.out[rel], BS.E(title)
            self.assertEqual(re.findall(r"<title>([^<]*)</title>", t), [e], rel)
            self.assertEqual(re.findall(r"<h1>([^<]*)</h1>", t), [e], rel)
            self.assertEqual(re.findall(r'<meta (?:property="og:title"|name="twitter:title") content="([^"]*)">', t), [e, e], rel)
            ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', t, re.S).group(1).replace("<\\/", "</"))
            self.assertEqual([i["name"] for i in ld["itemListElement"]][-1], title, rel)
        for pg in FP.KIND_PAGES:
            if pg != FP.KIND_OTHER:
                self.assertIn(f"whose kind is “{BS.E(FP.KINDS_ON[pg][0])}”", self.out[f"kinds/{pg}/"], pg)

    def test_rule_a_on_the_kind_pages(self):
        lines = [l for l in self.w["check"] if l.startswith("/kinds/") or l.startswith("kinds table")]
        self.assertEqual(len(lines), 3 * len(FP.KIND_PAGES) + 3)     # two lines a page and the hub's, then the side-by-side lines
        self.assertTrue(all(l.endswith(": OK") for l in lines), lines)
        rel = "kinds/lending/"
        n = len(self.L[rel]["rows"])
        for old, new in ((f'<span data-n="rows">{n:,}</span>', f'<span data-n="rows">{n + 1:,}</span>'),          # a changed count
                         ('<span data-n="second">', '<span data-n="first">'),                                     # one count marked twice
                         ('<br><span class="s" data-by-second>', '<br><span class="s">'),                          # a lost second-kind mark
                         ('(their shortest delays run from ', '(their shortest delays run from 2 days to 9 days, not ')):
            o = dict(self.out)
            o[rel] = self.out[rel].replace(old, new, 1)
            self.assertNotEqual(o[rel], self.out[rel], old)
            with self.assertRaises(AssertionError, msg=old):
                FP.check(o, self.L, self.w["nums"])
        o = dict(self.out)                                                          # a group count on /kinds/other/
        t = o["kinds/other/"]
        g = len(self.L["kinds/other/"]["groups"]["Privacy"])
        o["kinds/other/"] = t.replace(f'<span data-group-n="privacy">{g}</span>', f'<span data-group-n="privacy">{g + 1}</span>', 1)
        with self.assertRaises(AssertionError):
            FP.check(o, self.L, self.w["nums"])
        o = dict(self.out)                          # one count moved from one hub line to another: the totals still add up
        t = o["kinds/"]
        m = len(self.L["kinds/exchanges/"]["rows"])
        o["kinds/"] = t.replace(f'<a href="lending/">Lending</a>: <span data-n="rows">{n:,}</span>', f'<a href="lending/">Lending</a>: <span data-n="rows">{n - 1:,}</span>', 1) \
            .replace(f'<a href="exchanges/">Exchanges</a>: <span data-n="rows">{m:,}</span>', f'<a href="exchanges/">Exchanges</a>: <span data-n="rows">{m + 1:,}</span>', 1)
        self.assertEqual(o["kinds/"].count(f'<span data-n="rows">{n - 1:,}</span>') + o["kinds/"].count(f'<span data-n="rows">{m + 1:,}</span>'), 2)
        with self.assertRaises(AssertionError):
            FP.check(o, self.L, self.w["nums"])
        o = dict(self.out)                                                          # a Timelock delay cell that loses the upgrade path's delay
        rows = [(a, c) for a, c in FP._list_rows(self.out["kinds/yield-strategies/"]) if "on the upgrade path" in c["Timelock delay"]]
        self.assertTrue(rows)
        cell = rows[0][1]["Timelock delay"]
        o["kinds/yield-strategies/"] = self.out["kinds/yield-strategies/"].replace(
            f'<td data-label="Timelock delay">{cell}</td>', f'<td data-label="Timelock delay">{cell.split(";", 1)[0]}</td>', 1)
        self.assertNotEqual(o["kinds/yield-strategies/"], self.out["kinds/yield-strategies/"])
        with self.assertRaises(AssertionError):
            FP.check(o, self.L, self.w["nums"])

    def test_a_stricter_chain_on_the_kind_pages(self):
        # the kind tables print the chain pages' cells: a protocol graded protective reads "chain stricter than documented" on every
        # page that lists it, the first lines count it apart from "agree", and a moved count fails the build check
        seven = {s for s, p in self.F.items() if p["docs"]["kind"] == "stricter"}
        self.assertEqual(len(seven), 7)
        seen = []
        for pg in FP.KIND_PAGES:
            rel = f"kinds/{pg}/"
            for _, c in FP._list_rows(self.out[rel]):
                slug = re.match(r'<a href="\.\./\.\./protocols/([a-z0-9-]+)/">', c["Protocol"]).group(1)
                self.assertEqual(c["Documents and chain"] == "chain stricter than documented", slug in seven, (rel, slug))
                seen += [slug] if slug in seven else []
            k = sum(r["p"]["slug"] in seven for r in self.L[rel]["rows"])
            part = f'; for <span data-n="stricter">{k:,}</span> the chain is stricter than documented'
            self.assertEqual(self.out[rel].count(part), 1 if k else 0, rel)
            self.assertEqual('data-n="stricter"' in self.out[rel], bool(k), rel)
        self.assertEqual(set(seen), seven)
        self.assertEqual(len(seen), sum(1 + bool(self.F[s]["kind2"]) for s in seven))
        rel = next(f"kinds/{pg}/" for pg in FP.KIND_PAGES if 'data-n="stricter"' in self.out[f"kinds/{pg}/"])
        k = re.search(r'<span data-n="stricter">(\d+)</span>', self.out[rel]).group(1)
        for old, new in ((f'<span data-n="stricter">{k}</span>', f'<span data-n="stricter">{int(k) + 1}</span>'),
                         ("<td data-label=\"Documents and chain\">chain stricter than documented</td>", "<td data-label=\"Documents and chain\">agree</td>")):
            o = dict(self.out)
            o[rel] = self.out[rel].replace(old, new, 1)
            self.assertNotEqual(o[rel], self.out[rel], old)
            with self.assertRaises(AssertionError, msg=old):
                FP.check(o, self.L, self.w["nums"])

    def test_documents_and_chain_side_by_side(self):
        # every page by kind places each protocol in the bucket its own list row names, the rule above the tables and the $0 line below;
        # a changed count, a moved table, a lost source link, a dropped $0 line or a changed hub number fails the build check
        lines = [l for l in self.w["check"] if "documents and chain" in l]
        self.assertEqual(len(lines), len(FP.KIND_PAGES) + 1)
        self.assertTrue(all(l.endswith(": OK") for l in lines), lines)
        rel = "kinds/lending/"
        t = self.out[rel]
        s, got = FP.cmp_parse(t)
        self.assertEqual({b: n for b, (n, _) in got.items()}, {b: self.w["nums"][rel][k] for b, _, k, _ in FP.CMP_BUCKETS})
        self.assertLess(t.index("<ol data-cmp-rules>"), t.index('<h3 id="docs-chain-differ">'))
        zero = "<p data-cmp-zero>Maintainer post-fix re-verification is $0 — nobody pays to change what Pacta reports.</p>"
        self.assertEqual(t.count(zero), 1)
        self.assertGreater(t.index(zero), t.rindex('<h3 id="docs-chain-'))
        self.assertEqual(FP.banned(s), [])
        sl, c = got["agree"][1][0]
        rid = self.F[sl]["cmp"]["rid"]
        n = got["agree"][0]
        for old, new in ((f'<span data-cmp-n="agree">{n}</span>', f'<span data-cmp-n="agree">{n + 1}</span>'),    # a changed count
                         ('data-cmp-table="agree"', 'data-cmp-table="stricter"'),                                   # rows in another bucket
                         (f'href="../../protocols/{sl}/#{rid}"', f'href="../../protocols/{sl}/"'),                  # a lost documents link
                         (zero, "")):                                                                               # no $0 line
            o = dict(self.out)
            o[rel] = t.replace(old, new, 1)
            self.assertNotEqual(o[rel], t, old)
            with self.assertRaises(AssertionError, msg=old):
                FP.check(o, self.L, self.w["nums"])
        o = dict(self.out)
        k = self.w["nums"]["kinds/lending/"]["agree"]
        hub = o["kinds/"]
        i = hub.index('<a href="lending/#docs-chain">')
        o["kinds/"] = hub[:i] + hub[i:].replace(f'<span data-cmp-n="agree">{k:,}</span>', f'<span data-cmp-n="agree">{k + 1:,}</span>', 1)
        self.assertNotEqual(o["kinds/"], hub)
        with self.assertRaises(AssertionError):
            FP.check(o, self.L, self.w["nums"])

    def test_side_by_side_rule_matches_the_cards(self):
        # the printed rule, re-applied to the published cards, gives every protocol's bucket; each compared row is one record's
        for slug, p in self.F.items():
            k = p["docs"]["kind"]
            self.assertEqual(p["cmp"] is None, k == "uncompared", slug)
            if p["cmp"]:
                self.assertIn(p["cmp"]["status"], FP.CMP_STATUS[k], slug)
                self.assertEqual(bool(p["cmp"]["sub"]), k == "listed", slug)
                self.assertRegex(p["cmp"]["target"], r"^0x[0-9a-fA-F]{40}$")
        self.assertEqual(sorted(FP.CMP_CELL.values()), sorted(b for b, *_ in FP.CMP_BUCKETS))

    def test_dates_and_headings_style(self):
        # the pages by kind and their hub carry one page-local <style>: a date stays on one line, a heading's lines are balanced;
        # no other page carries it and docs/styles.css is not edited for it
        self.assertEqual(FP.KIND_CSS, "<style>.memo time{white-space:nowrap}.memo h1,.memo h2,.memo h3{text-wrap:balance}</style>")
        for rel in FP.KIND_RELS:
            head = self.out[rel].split("</head>", 1)[0]
            self.assertEqual(head.count("<style"), 1, rel)
            self.assertIn(FP.KIND_CSS, head, rel)
            body = self.out[rel].split("<main", 1)[1].split("</main>", 1)[0]
            self.assertTrue(re.findall(r"\d{4}-\d\d-\d\d", body), rel)
            # the side-by-side table quotes the records' own words, which can name a source with a date in it
            body = re.sub(r'<td data-label="The documents say">.*?</td>', " ", body)
            self.assertEqual(len(re.findall(r"\d{4}-\d\d-\d\d", re.sub(r"<[^>]+>", " ", body))),
                             len(re.findall(r'<time datetime="(\d{4}-\d\d-\d\d)" data-(?:reading|change)-date>\1</time>', body)), rel)
        for rel in FP.PAGES:
            self.assertNotIn(FP.KIND_CSS, self.out[rel], rel)
        self.assertNotIn("text-wrap", read("docs", "styles.css"))

    def test_order_and_sitemap(self):
        first = self.L["kinds/"]["first"]
        main = [FP.KINDS_ON[pg][0] for pg in FP.KIND_PAGES if pg != FP.KIND_OTHER]
        self.assertEqual(main, sorted(main, key=lambda k: (-first[k], k.lower())))
        self.assertEqual(FP.KIND_PAGES[-1], FP.KIND_OTHER)
        sm = read("docs", "sitemap.xml")
        for rel in FP.KIND_RELS:
            day = re.findall(r'<time datetime="([\d-]+)" data-change-date>', self.out[rel])
            self.assertEqual(len(day), 1, rel)
            self.assertEqual(sm.count(f"<url><loc>{BS.BASE_URL}/{rel}</loc><lastmod>{day[0]}</lastmod></url>"), 1, rel)
            self.assertGreaterEqual(day[0], FP.KINDS_PIN[0])
        for rel in FP.PAGES:   # the pages for assistants are in it too, each once with the change date of its first lines
            day = re.findall(r'<time datetime="([\d-]+)" data-change-date>', self.out[rel])
            self.assertTrue(day, rel)
            self.assertEqual(sm.count(f"<url><loc>{BS.BASE_URL}/{rel}</loc><lastmod>{day[0]}</lastmod></url>"), 1, rel)
        self.assertEqual(sm.count("<url><loc>"), 394 + len(FP.KIND_RELS))   # 6 Dec 2026: + /disclosure/, + the 2 research briefs


if __name__ == "__main__":
    unittest.main()
