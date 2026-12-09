"""Offline checks of the declarative scorecard corrections (tools/scorecard_corrections.json) against the built site (0 network
calls). Run after tools/build_site.py:  python3 tools/test_scorecard_corrections.py"""
import html
import json
import os
import re
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import scorecard_corrections as CORR  # noqa: E402
import control_diff as CD  # noqa: E402
import build_site as BS  # noqa: E402


def _read(*a, **k):
    with open(*a, **k) as fh:
        return fh.read()


def _load(*a, **k):
    with open(*a, **k) as fh:
        return json.load(fh)


def j(*p):
    return _load(os.path.join(ROOT, "docs", *p), encoding="utf-8")


CARDS = {c["slug"]: c for c in j("api", "v1", "scorecards.json")["protocols"]}
# 25 November 2026 quick batch: RPC-pinned Observed protocols published after the Scorecard-87 base commit
QUICK_BATCH_SLUGS = {"wrapped-ether-weth", "wrapped-ether-weth-base", "unichain-canonical-bridge", "linea-rollup", "sui-canonical-bridge",
                     "arbitrum-canonical-bridge", "spark-usdc-vault-base", "gauntlet-usdc-prime-base"}
from collections import Counter as Counter_  # noqa: E402
# the verifier's rulings wording, as copied verbatim into the registry (headline, pinned block, scope, evidence caption)
RULINGS_WORDING = {s: {"headline": c["headline"], "pinnedBlock": c["pinnedBlock"], "scope": c.get("explanatorySentence"),
                       "evidenceCaption": c.get("evidenceCaption")}
                   for s, c in CORR.data()["protocols"].items() if c.get("rulingsSource")}
UNRES = sorted(s for s, c in CORR.data()["protocols"].items() if c["status"] == "unresolved")


class Registry(unittest.TestCase):
    def test_the_registry_is_valid_and_index_json_carries_it(self):
        self.assertEqual(CORR.check(), [])
        r = subprocess.run([sys.executable, "-B", os.path.join(HERE, "apply_scorecard_corrections.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_twelve_unresolved_protocols(self):
        # 25 Nov 2026: 40-acres-base joins (its prior documentation sentence is no longer published; current docs make no upgradeability claim)
        # 4 Dec 2026 (DEC04A): hakka-finance, infinifi, odyssey-finance, taiko-bridge, whales-market and yo-protocol leave (Delta on their
        # re-reads of 2 December 2026 against the documentation published that day)
        # 4 Dec 2026 (DEC04B): lagoon leaves (Delta on its RPC-pinned record of 4 December 2026, which supersedes its Sprint 29 record)
        self.assertEqual(UNRES, ["40-acres-base", "concrete", "metamorpho-re7-weth-vs-re7-usdt", "renzo-protocol-ezeth",
                                 "seamless-protocol-base"])


class Grades(unittest.TestCase):
    def test_totals(self):
        from collections import Counter
        self.assertEqual(Counter(c["grade"] for c in CARDS.values()),
                         Counter({"aligned": 153, "protective": 7, "delta": 58, "unresolved": 5, "observed": 101}))
        # 2 Dec 2026: chainlink-ccip Delta -> Aligned (the chain changed at block 26,508,507; RPC-pinned re-read, not EAS-attested)
        # 3 Dec 2026 (F3): 3f Observed -> Delta (its RPC-pinned record compares the documentation with the chain; not EAS-attested)
        # 4 Dec 2026 (DEC04): 33 Observed protocols gain a compared RPC-pinned record (not EAS-attested): 5 -> Delta, 28 -> Aligned
        # 4 Dec 2026 (DEC04A): 19 RPC-pinned records of 18 EAS-attested protocols: euler-v2-evk, ipor-fusion (Aligned), yearn-v3 (Changed
        # recently) and six Unresolved protocols -> Delta; tori-finance (Docs updated) -> Aligned; 153 + 7 + 57 + 6 + 101 = 324
        # 4 Dec 2026 (DEC04B): lagoon Unresolved -> Delta; 153 + 7 + 58 + 5 + 101 = 324

    def test_unresolved_is_neither_delta_nor_aligned(self):
        for s in UNRES:
            c = CARDS[s]
            self.assertEqual(c["grade"], "unresolved", s)
            parity = next(f for f in c["factors"] if f["key"] == "parity")
            self.assertEqual(parity["state"], "n", s)                     # hollow: never weak, never strong
            svg = _read(os.path.join(ROOT, "docs", "badges", f"{s}.svg"), encoding="utf-8")
            self.assertNotIn("Parameter Delta", svg, s)
            self.assertNotIn("Aligned", svg, s)
            page = _read(os.path.join(ROOT, "docs", "protocols", s, "index.html"), encoding="utf-8")
            self.assertNotIn('<span class="badge delta">', page, s)
            self.assertNotIn('data-cta="seal_wd"', page, s)
        # DEC04A: tori-finance's re-read of 2 December 2026 matches the updated roles page (Aligned); Docs updated has no member
        self.assertEqual(CARDS["tori-finance"]["grade"], "aligned")


    def test_changed_recently_is_neither_delta_nor_aligned(self):
        # 4 Dec 2026 (DEC04A): yearn-v3, the one Changed recently protocol, is a Delta (bookkeeping): its re-read of 2 December 2026, 344
        # hours past the retained pin, finds the rotated-out signer still listed. Changed recently has no member; the rule stays published.
        self.assertEqual([s for s, c in CARDS.items() if c["grade"] == "recent_change"], [])
        c = CARDS["yearn-v3"]
        self.assertEqual((c["grade"], c["deltaSubcategory"], c["evidence"]["recordId"]),
                         ("delta", "bookkeeping", "yearn-v3-ychad-6-of-9-recheck-past-72h-rpc-20261202"))
        self.assertNotIn("recentChange", c)
        svg = _read(os.path.join(ROOT, "docs", "badges", "yearn-v3.svg"), encoding="utf-8")
        self.assertNotIn("Changed Recently", svg)
        meth = _read(os.path.join(ROOT, "docs", "methodology", "index.html"), encoding="utf-8")
        self.assertIn(CORR.recent_change_rule(), meth)

    def test_neutral_protocols_never_show_a_delta_status_anywhere(self):
        wallet = j("api", "v1", "wallet-tokens.json")["protocols"]
        for s in UNRES:                     # DEC04A: yearn-v3 is a Delta (no Changed recently protocol remains)
            if s in wallet:
                self.assertIn(wallet[s]["status"], ("UNRESOLVED", "CHANGED RECENTLY"), s)
            prot = next(p for p in j("api", "v1", "protocols.json")["protocols"] if p["slug"] == s)
            self.assertIn(prot["badge"]["tier"], ("unresolved", "docs_updated", "recent_change"), s)


class Breakdown(unittest.TestCase):
    def test_the_four_way_breakdown_of_the_56_reviewed_findings(self):
        # 1 Dec 2026: zama joins as a weaker protection (its 1 December 2026 RPC-pinned record); 56 -> 57 reviewed, 42 -> 43 Deltas
        # 2 Dec 2026: chainlink-ccip (a real difference) leaves on its re-read (Aligned); 57 -> 56 reviewed, 43 -> 42 Deltas
        # 3 Dec 2026 (F3): 3f joins as a real difference (its RPC-pinned record: a 3-of-9 Safe documented as 2 of 7); 56 -> 57, 42 -> 43
        # 4 Dec 2026 (DEC04): linea-rollup and nftx join as weaker protections, smardex-usdn as a real difference, k3-capital and concentrator
        # as bookkeeping changes (their compared RPC-pinned records); 57 -> 62, 43 -> 48
        # 4 Dec 2026 (DEC04A): euler-v2-evk and ipor-fusion join as real differences; hakka-finance and infinifi (Unresolved) move to real
        # differences, odyssey-finance, taiko-bridge, whales-market and yo-protocol (Unresolved) to weaker protections, yearn-v3 (Changed
        # recently) to bookkeeping; tori-finance (Docs updated) leaves (Aligned); 62 -> 63 reviewed, 48 -> 57 Deltas
        # 4 Dec 2026 (DEC04B): lagoon (Unresolved) moves to weaker protections; 63 reviewed, 57 -> 58 Deltas
        self.assertEqual(CORR.breakdown(), {"reviewed": 63, "delta": 58, "clearWeaker": 23, "realDifference": 21, "bookkeeping": 14,
                                            "recentChange": 0, "docsUpdated": 0, "unresolved": 5})
        self.assertEqual(j("api", "v1", "scorecards.json")["findingBreakdown"], CORR.breakdown())
        deltas = sorted(s for s, c in CARDS.items() if c.get("deltaSubcategory"))
        self.assertEqual(len(deltas), 58)
        self.assertTrue(all(CARDS[s]["grade"] == "delta" for s in deltas))

    def test_no_adverse_claim_on_home_radar_scorecards_scan_curators(self):
        for page in (("index.html",), ("radar", "index.html"), ("scorecards", "index.html"), ("scan", "index.html"),
                     ("curators", "index.html"), ("miniapp", "index.html")):
            t = _read(os.path.join(ROOT, "docs", *page), encoding="utf-8")
            for bad in ("56 adverse", "Adverse: chain looser than docs", "verified adverse", "Verified Adverse", "ADVERSE DELTA", "ADVERSE GAP"):
                self.assertNotIn(bad, t, (page, bad))
        radar = _read(os.path.join(ROOT, "docs", "radar", "index.html"), encoding="utf-8")
        self.assertIn(CORR.breakdown_text(), radar)


class Upgradeability(unittest.TestCase):
    def test_a_not_a_proxy_target_is_never_labelled_upgradeable(self):
        import scorecard as SC
        idx = j("api", "v1", "index.json")
        hit_r = {e["id"]: e for e in idx["entries"] if SC._target_not_proxy(e, str(e.get("onchain_observed") or ""))}
        hit = {BS.protocol_slug(e["protocol"]) for e in hit_r.values()}
        self.assertIn("bio-protocol", hit)
        pin = j("api", "v1", "rpc-pinned.json")
        recs = {e["id"]: e for e in idx["entries"] + pin["records_in_attested_protocols"]["entries"]}
        upg = set()
        for s in hit:
            up = next(f for f in CARDS[s]["factors"] if f["key"] == "upgrade")
            if up["value"].startswith("Upgradeable"):
                # 1 Dec 2026: a protocol can hold another, upgradeable target in a record of its own (zama: the ZAMA token is not a
                # proxy; its 18 OperatorStaking contracts, an RPC-pinned record, are): the value then cites that record, never a
                # not-a-proxy record or target
                r = recs[up["evidenceRecordId"]]
                self.assertNotIn(r["id"], hit_r, (s, up["value"]))
                self.assertNotIn(r["target_contract"].lower(), {e["target_contract"].lower() for e in hit_r.values()
                                                                if BS.protocol_slug(e["protocol"]) == s}, s)
                upg.add(s)
        self.assertEqual(upg, {"zama"})
        bio = next(f for f in CARDS["bio-protocol"]["factors"] if f["key"] == "upgrade")
        self.assertEqual(bio["value"], "BIO token contract is not a proxy (non-upgradeable); one MINTER_ROLE holder is an ERC-1967 Wormhole NttManager proxy")


class Polish(unittest.TestCase):
    def test_first_sentence_keeps_a_semicolon_inside_parentheses(self):
        t = "docs.obol.org (token distribution; OBOL token): 'The total supply is capped at 500 million tokens.' / more"
        self.assertIn("capped at 500 million tokens", CD.first_sentence(t))
        self.assertEqual(CD.first_sentence("A b; c d."), "A b;")
        obol = _read(os.path.join(ROOT, "docs", "protocols", "obol-network", "index.html"), encoding="utf-8")
        self.assertIn("The total supply is capped at 500 million tokens.", obol)

    def test_upshift_lead_headline_sits_above_its_scope_sentence(self):
        page = _read(os.path.join(ROOT, "docs", "protocols", "upshift", "index.html"), encoding="utf-8")
        lead = page.find("<strong>Vault ProxyAdmin multisig: docs state generally 4 of 6, the Safe is 2-of-3</strong> "
                         '<span class="wd-block mono">(#26,441,165)</span>')
        self.assertGreater(lead, 0)
        self.assertLess(lead, page.find('data-wd-scope>Upshift describes the ProxyAdmin Safe as generally 4-of-6'))


# 4 Dec 2026 (DEC04A): whales-market and yearn-v3 are Deltas (they carry the seal), tori-finance is Aligned; DEC04B: lagoon is a Delta
NEUTRAL7 = ["concrete", "renzo-protocol-ezeth", "metamorpho-re7-weth-vs-re7-usdt"]


def page(slug):
    return _read(os.path.join(ROOT, "docs", "protocols", slug, "index.html"), encoding="utf-8")


class V4(unittest.TestCase):
    def test_1_no_seal_prompt_on_neutral_pages(self):
        for s in NEUTRAL7:
            t = page(s)
            for bad in ('id="seal-cta"', "Fixed this gap?", "Book $99 seal", 'data-cta="seal_wd"'):
                self.assertNotIn(bad, t, (s, bad))
            self.assertIn('id="issuer-clearance"', t, s)                      # the free notice and dossier path remain
        self.assertIn('id="seal-cta"', page("usual-money-usd0-usd0"))           # a Delta page keeps the seal
        for s in ("whales-market", "yearn-v3", "lagoon"):                           # DEC04A, DEC04B: Deltas now
            self.assertIn('id="seal-cta"', page(s), s)
        self.assertNotIn('id="seal-cta"', page("tori-finance"))                    # DEC04A: Aligned

    def test_2_record_cards_carry_the_scoped_wording(self):
        import html as H
        want = {"concrete-vault-owner-safe-1of2-s20": ("concrete", "ctDeltaWeETH: owner, VAULT_MANAGER and factory-manager roles share a 1-of-2 Safe; single-key full control or draining is not established"),
                "lagoon-vault-beacon-upgrade-delay-s29": ("lagoon", "Legacy cbBTC vault: immediate beacon upgrades; coverage by the documented 24-hour Opt-in delay is unverified"),
                "renzo-ezeth-deposit-queue-fee-s29": ("renzo-protocol-ezeth", "DepositQueue fee parameter: 10,000 bps; effective reward fee and onward distribution are not verified"),
                "renzo-ezeth-deposit-queue-fee": ("renzo-protocol-ezeth", "DepositQueue fee parameter at earlier block #26,401,725: 1,500 bps; effective reward fee and onward distribution are not verified"),
                "whales-market-upgradeability-s28": ("whales-market", "Sampled Whales Market proxy is upgradeable; coverage by the pre-market escrow immutability promise is unverified"),
                "metamorpho-re7-weth-guardian-parity": ("metamorpho-re7-weth-vs-re7-usdt", "Re7 WETH has no guardian; Re7 USDT has an Aragon guardian — no promise of matching configurations was verified"),
                "tori-trusd-timelock-admin-undocumented-timelock-s32": ("tori-finance", "trUSD TIMELOCK_ADMIN_ROLE: current documentation names the same 24-hour controller (0xcd3c…667b) as the retained observation"),
                "yearn-v3-ychad-safe-signers-s28": ("yearn-v3", "yChad governance Safe: 6-of-9 threshold retained; signer 0x6F2A…eAD6 rotated to 0x3839…a7F7 41h before pin (docs not yet updated)")}
        sup = CORR.data()["supersededRecords"]["records"]
        for rid, (s, h2) in want.items():
            t = page(s)
            # DEC04A: the whales-market, tori-finance and yearn-v3 records are superseded by re-reads of 2 December 2026; each card stays,
            # marked data-superseded, with its scoped wording
            card = t[t.index(f'<article class="memo-sec" id="{rid}"' + (" data-superseded>" if rid in sup else ">")):]
            card = card[:card.index("</article>")]
            self.assertIn(f"<h2>{H.escape(h2, quote=False)}</h2>", card, rid)
            self.assertNotIn('<span class="badge delta">', card, rid)            # never a Delta pill (both Renzo records included)
        for s, gone in (("lagoon", "Immediate beacon upgrades vs 24h wait"), ("renzo-protocol-ezeth", "100% vs 10%"), ("renzo-protocol-ezeth", "15% vs 10%"),
                        ("whales-market", "docs describe it as immutable"), ("metamorpho-re7-weth-vs-re7-usdt", "documented: Re7 USDT"),
                        ("tori-finance", "a second ToriTimelock, not the documented timelock"), ("tori-finance", "is the timelock the roles page names;"), ("yearn-v3", "documented signer 0x6F2A…eAD6 is no longer an owner")):
            self.assertNotIn(gone, page(s), (s, gone))
        self.assertIn("<b>Sister vault reference.</b>", page("metamorpho-re7-weth-vs-re7-usdt"))
        self.assertIn("21 November 2026", page("tori-finance"))

    def test_3_matched_lists_only_aligned_or_protective_records(self):
        idx = {e["id"]: e for e in j("api", "v1", "index.json")["entries"]}
        # 3 Dec 2026 (F3) / 4 Dec 2026 (DEC04): an RPC-pinned protocol's own compared records may be matched (aligned_baseline) too
        idx.update({e["id"]: e for e in j("api", "v1", "rpc-pinned.json")["entries"] if e.get("documentation_comparison") == "compared"})
        import re
        for s in CARDS:
            t = _read(os.path.join(ROOT, "docs", "protocols", s, "index.html"), encoding="utf-8")
            box = re.search(r'data-what-differs>.*?</(?:section|div)>', t, re.S)
            if box and "Matched" in box.group(0):
                self.assertIn("data-wd-matched", box.group(0), s)
        self.assertNotIn("data-wd-matched", page("tori-finance"))
        self.assertNotIn('<p class="wd-l">Matched</p>', page("tori-finance"))
        for it in j("api", "v1", "lookup.json")["items"]:
            for m in ((it.get("whatDiffers") or {}).get("matched") or []):
                self.assertIn(idx[m["recordId"]]["classification"], ("aligned_baseline", "protective_delta"), (it.get("slug"), m))

    def test_4_evidence_and_x_feed_bind_to_the_lead_record(self):
        idx = {e["id"]: e for e in j("api", "v1", "index.json")["entries"]}
        feed = {i["slug"]: i for i in j("api", "v1", "x-feed.json")["items"] if i["kind"] != "radar_timelock"}
        reg = CORR.data()["protocols"]
        self.assertEqual(len(reg), 27)   # v7: cian-yield-layer and pickle carry scoped timelock rows; v8: bedrock-unibtc emergency
        # 4 Dec 2026 (DEC04A): tori-finance's entry goes (Aligned on its re-read); the seven re-read entries lead with RPC-pinned records
        idx.update({e["id"]: e for e in j("api", "v1", "rpc-pinned.json")["records_in_attested_protocols"]["entries"]})
        for s, c in reg.items():
            r = idx[c["leadRecord"]]
            ev = CARDS[s]["evidence"]
            self.assertEqual((ev["recordId"], ev["block"], ev["blockHash"], ev["baseEasUid"]),
                             (r["id"], int(r["block_number"]), r["block_hash"], r.get("base_eas_uid")), s)
            self.assertEqual((feed[s]["recordId"], feed[s]["pinnedBlock"], feed[s]["blockHash"], feed[s]["easUid"]),
                             (r["id"], int(r["block_number"]), r["block_hash"], r.get("base_eas_uid")), s)
        self.assertEqual(CARDS["renzo-protocol-ezeth"]["evidence"]["block"], 26448221)
        self.assertEqual(CARDS["f-x-protocol-v2"]["evidence"]["recordId"], "f-x-protocol-v2-router-owner-safe-s29")

    def test_5_yearn_rotation_provenance_and_overdue_copy(self):
        # 4 Dec 2026 (DEC04A): the pending fresh read is done: the re-read of 2 December 2026 (344.21 hours past the retained pin) is the
        # card's lead, so the recent-change block, subtitle and overdue copy are removed; the Sprint 28 record stays published, superseded
        c = CARDS["yearn-v3"]
        self.assertNotIn("recentChange", c)
        self.assertNotIn("subtitle", c)
        self.assertEqual((c["grade"], c["evidence"]["block"]), ("delta", 26544112))
        rec = next(e for e in j("api", "v1", "rpc-pinned.json")["records_in_attested_protocols"]["entries"] if e["id"] == c["evidence"]["recordId"])
        self.assertIn("344.21 hours past block 26,441,165", rec["onchain_observed"])
        self.assertNotIn("pending fresh chain and docs re-read", page("yearn-v3"))
        self.assertIn("yearn-v3-ychad-safe-signers-s28", CORR.data()["supersededRecords"]["records"])
        self.assertIn("never reinstates Delta", j("api", "v1", "scorecards.json")["recentChangeRule"])
        meth = _read(os.path.join(ROOT, "docs", "methodology", "index.html"), encoding="utf-8")
        self.assertIn("never reinstates Delta", meth)

    def test_6_no_lending_vault_proxy_anywhere(self):
        import glob
        hits = [f for f in glob.glob(os.path.join(ROOT, "docs", "**", "*"), recursive=True)
                if os.path.isfile(f) and f.endswith((".html", ".json", ".txt", ".xml", ".svg", ".js")) and
                "lending vault proxy" in _read(f, encoding="utf-8", errors="ignore").lower()]
        self.assertEqual(hits, [])

    def test_7_clearance_states_free_self_correction(self):
        import html as H
        self.assertIn(H.escape(BS.CLEARANCE_SELF_CORRECTION, quote=False), page("usual-money-usd0-usd0"))
        self.assertIn("free of charge", BS.CLEARANCE_SELF_CORRECTION)

    def test_8_bounties_page_matches_base_apart_from_asset_keys(self):
        # merged candidate (Item 5): /bounties/ deliberately changes from the base: Wave 3 closed, 8 public Base payouts (2 sign-offs still open)
        now = _read(os.path.join(ROOT, "docs", "bounties", "index.html"), encoding="utf-8")
        self.assertEqual(now.count('<span data-slot="badge" data-variant="neutral">Paid on Base</span>'), 8)
        self.assertIn("Wave 3 closed 20 Nov 2026: $70.00 USDC paid on Base across 8 verified dossiers", now)
        self.assertNotIn("settled in full", now)
        for bad in ("[Wave 3:", "top-up", "in settlement", "verified adverse"):
            self.assertNotIn(bad, now)


class V5(unittest.TestCase):
    def test_r1_yearn_feed_and_card_text(self):
        # 4 Dec 2026 (DEC04A): yearn-v3's item is a Delta on its re-read of 2 December 2026 (no pending-recheck copy remains)
        y = next(i for i in j("api", "v1", "x-feed.json")["items"] if i["slug"] == "yearn-v3")
        self.assertEqual((y["kind"], y["recordId"]), ("adverse_delta", "yearn-v3-ychad-6-of-9-recheck-past-72h-rpc-20261202"))
        self.assertNotIn("recheck pending", y["mainPostText"] + y["docsSay"])
        self.assertNotIn("Re-checked after 72 hours", y["mainPostText"] + y["docsSay"])
        self.assertEqual(y["pinnedBlock"], 26544112)
        self.assertNotIn("RoleManager", y["mainPostText"] + y["chainSays"])      # the #26,401,725 observation is never pinned at #26,441,165

    def test_r2_yearn_provenance_attribution(self):
        # 4 Dec 2026 (DEC04A): the recent-change provenance block left with the status (the card leads with the re-read of 2 December 2026)
        self.assertNotIn("recentChange", CARDS["yearn-v3"])
        self.assertNotIn("recentChange", CORR.data()["protocols"]["yearn-v3"])
        self.assertNotIn("mevblocker", json.dumps(CARDS["yearn-v3"]))

    def test_r3_no_undocumented_timelock_claim_on_tori(self):
        import glob
        hits = [f for f in glob.glob(os.path.join(ROOT, "docs", "**", "*"), recursive=True)
                if os.path.isfile(f) and f.endswith((".html", ".json", ".txt", ".xml", ".js")) and
                "timelock the documentation does not name" in _read(f, encoding="utf-8", errors="ignore")]
        self.assertEqual(hits, [])
        self.assertIn("At the retained pin, trUSD used a different 24-hour controller from the 19 November documentation snapshot; "
                      "the roles page retrieved 21 November now names that controller, pending a fresh chain read.", page("tori-finance"))

    def test_r4_evidence_and_feed_restate_the_cited_record(self):
        # 1 Dec 2026: an attested protocol's card or feed item may cite its RPC-pinned record (rpc-pinned.json
        # records_in_attested_protocols): no sprint, no Base EAS UID
        idx = {e["id"]: e for e in j("api", "v1", "index.json")["entries"]
               + j("api", "v1", "rpc-pinned.json")["records_in_attested_protocols"]["entries"]}
        n = 0
        for s, c in CARDS.items():
            if not c["easAttested"]:
                continue
            ev, r = c["evidence"], idx[c["evidence"]["recordId"]]
            self.assertEqual((ev["sprint"], ev["block"], ev["blockHash"], ev["baseEasUid"]),
                             (r.get("sprint"), int(r["block_number"]), r["block_hash"], r.get("base_eas_uid")), s)
            n += 1
        self.assertEqual(n, 189)
        # 3 Dec 2026 (F3): a protocol with no Base EAS record (3f) may carry a Delta item that cites its own RPC-pinned record comparing
        # the documentation (rpc-pinned.json entries, documentation_comparison compared): no sprint, no Base EAS UID
        idx.update({e["id"]: e for e in j("api", "v1", "rpc-pinned.json")["entries"] if e.get("documentation_comparison") == "compared"})
        for i in j("api", "v1", "x-feed.json")["items"]:
            if i["kind"] in ("radar_timelock", "rpc_observed"):
                continue
            r = idx[i["recordId"]]
            self.assertEqual((i["sprint"], i["pinnedBlock"], i["blockHash"], i["easUid"]),
                             (r.get("sprint"), int(r["block_number"]), r["block_hash"], r.get("base_eas_uid")), i["feedId"])
        beefy = next(i for i in j("api", "v1", "x-feed.json")["items"] if i["slug"] == "beefy-finance-base")
        self.assertEqual((beefy["sprint"], beefy["pinnedBlock"], beefy["recordId"]),
                         (22, 58315414, "beefy-finance-base-vault-owner-timelock-zero-delay-s22"))

RULINGS = CORR.reviewed()


def visible(t):
    """Visible text of a page: scripts, styles and tags (with their attributes) removed."""
    import re
    import html as H
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S)
    return H.unescape(re.sub(r"<[^>]+>", " ", t))


class V6(unittest.TestCase):
    # ---- C13: one table drives every count, tab, pill, sentence and feed
    def test_c13_single_table(self):
        from collections import Counter
        # DEC04A: a status with no member (Changed recently, Docs updated) has no card
        self.assertEqual(dict(Counter(c["grade"] for c in CARDS.values())), {k: v for k, v in RULINGS["fullCatalogueCounts"].items() if v})
        for s, st in RULINGS["partition"].items():
            self.assertEqual(CARDS[s]["grade"], st, s)
        for k, members in RULINGS["deltaGroups"].items():
            self.assertTrue(all(CARDS[s].get("deltaSubcategory") == k for s in members), k)
        self.assertEqual(CORR.breakdown_text(), RULINGS["homeRadarSentence"])
        for page_ in (("index.html",), ("radar", "index.html"), ("scorecards", "index.html")):
            self.assertIn(CORR.breakdown_text(), visible(_read(os.path.join(ROOT, "docs", *page_), encoding="utf-8")), page_)

    def test_c13_tabs_equal_row_counts(self):
        import re
        # 3 Dec 2026 (F3): 3f; 4 Dec 2026: DEC04; DEC04A: the 19 records (an empty status keeps its tab, with 0 rows)
        # DEC04B: lagoon Unresolved -> Delta
        want = {"delta": 58, "recent_change": 0, "docs_updated": 0, "unresolved": 5, "protective": 7, "aligned": 153, "observed": 101}
        hub = _read(os.path.join(ROOT, "docs", "protocols", "index.html"), encoding="utf-8")
        rows = Counter_(re.findall(r'<tr data-ptier="([a-z_]+)"', hub))
        tabs = {k: int(n) for k, n in re.findall(r'data-pfilter-status="([a-z_]+)"[^>]*>[^<]+ <span class="num">\((\d+)\)', hub) if k != "all"}
        self.assertEqual(tabs, want)
        self.assertEqual(dict(rows), {k: v for k, v in want.items() if v})
        for page_ in (("index.html",), ("scorecards", "index.html")):
            t = _read(os.path.join(ROOT, "docs", *page_), encoding="utf-8")
            got = {k: int(n) for k, n in re.findall(r'data-sc-f="([a-z_]+)"[^>]*>[^<]+ <span class="num">\((\d+)\)', t) if k != "all"}
            self.assertEqual(got, want, page_)
        for label in ("Deltas (58)", "Changed recently (0)", "Docs updated (0)", "Unresolved (5)"):      # DEC04B: lagoon moved
            self.assertIn(label, visible(hub).replace("  ", " "))

    def test_c13_neutral_pages_carry_no_delta_or_seal(self):
        for s, st in RULINGS["partition"].items():
            if st == "delta":
                continue
            t = page(s)
            for bad in ('id="seal-cta"', "Fixed this gap?", "Book $99 seal", '<span class="badge delta">', 'class="grade g-delta"',
                        "Delta: docs and chain differ", "Control-plane badge: Parameter Delta"):
                self.assertNotIn(bad, t, (s, bad))
            svg = _read(os.path.join(ROOT, "docs", "badges", f"{s}.svg"), encoding="utf-8")
            self.assertNotIn("Parameter Delta", svg, s)
        for s in ("seamless-protocol-base",):
            w = RULINGS_WORDING[s]
            self.assertEqual(CARDS[s]["finding"], f'{w["headline"]} (#{w["pinnedBlock"]:,})', s)
            self.assertIn("Verification scope", page(s))
        # 4 Dec 2026 (DEC04A): the five other Unresolved protocols checked here are Deltas on their re-reads of 2 December 2026: the finding
        # is the entry's headline at the re-read's block (no rulings wording, no verification-scope sentence)
        for s in ("yo-protocol", "infinifi", "hakka-finance", "taiko-bridge", "odyssey-finance"):
            c = CORR.data()["protocols"][s]
            self.assertEqual((CARDS[s]["grade"], CARDS[s]["finding"]), ("delta", f'{c["headline"]} (#{c["pinnedBlock"]:,})'), s)
            self.assertNotIn("rulingsSource", c)

    def test_c13_no_stale_counts(self):
        for page_ in (("index.html",), ("radar", "index.html"), ("scorecards", "index.html"), ("scan", "index.html"),
                      ("curators", "index.html"), ("methodology", "index.html"), ("miniapp", "index.html")):
            v = visible(_read(os.path.join(ROOT, "docs", *page_), encoding="utf-8"))
            # 4 Dec 2026 (DEC04): "13 bookkeeping changes" is today's count again; the 3 Dec counts (43 Deltas, 11 bookkeeping) are stale
            for bad in ("17 real differences", "11 bookkeeping", "10 unresolved", "Unresolved (6)", "Deltas (49)", "49 Deltas", "Deltas (43)",
                        "43 Deltas", "Observed (134)", "Deltas (57)", "57 Deltas"):
                self.assertNotIn(bad, v, (page_, bad))

    # ---- A1–A8
    def test_a1_gearbox(self):
        w = RULINGS_WORDING["gearbox-v3-v3-1"]
        self.assertEqual(CARDS["gearbox-v3-v3-1"]["finding"], f'{w["headline"]} (#26,403,523)')
        q = next(f for f in CARDS["gearbox-v3-v3-1"]["factors"] if f["key"] == "quorum")
        self.assertEqual(q["value"], "InstanceManager owner Safe: 4-of-21; separate Veto Guard Safe: 4-of-12 (Ethereum block 26,403,523).")
        t = page("gearbox-v3-v3-1")
        self.assertNotIn("lowest controlling quorum: 4-of-12", t.lower())
        for k in ("LegacyTimelock", "0x1E9ec044853611F4bCD4BBcFE7657508BD1c53D3", "0xbb803559B4D58b75E12dd74641AB955e8B0Df40E", "4-of-21"):
            self.assertIn(k, t)

    def test_a2_renzo_single_pin(self):
        t = page("renzo-protocol-ezeth")
        self.assertEqual(t.count("26,433,001") + t.count("26433001"), 0)
        self.assertIn("1,500 at Ethereum block 26,401,725", t)

    def test_a3_lagoon_rows(self):
        f = {x["key"]: x for x in CARDS["lagoon"]["factors"]}
        # 4 Dec 2026 (DEC04B): the rows follow the RPC-pinned record of 4 December 2026, which finds the live v0.6.0 vault on the 0s beacon
        # (the documented 24h-30d DelayProxyAdmin wait is not on that path); the record words the Safe "getThreshold() = 3 of 6 owners",
        # so the registry sets the upgrade and quorum states with evidence quoted from the record
        self.assertEqual(f["upgrade"]["value"], "Upgradeable · Immediate beacon upgrades via 3-of-6 Safe (0s delay on UpgradeableBeacon; the documented "
                                                "24h-30d DelayProxyAdmin wait is not on that path)")
        # DEC04B: the owner Safe's 1 enabled module is not resolved, so the quorum fact leaves a role holder open (no fewest-signers minimum)
        self.assertEqual(f["quorum"]["value"], "Known controlling quorum: 3-of-6 Safe (UpgradeableBeacon owner; its 1 enabled Safe module is "
                                               "not resolved in the published records)")
        self.assertEqual((f["upgrade"]["state"], f["timelock"]["state"], f["quorum"]["state"], f["parity"]["state"]), ("a", "a", "g", "a"))
        rec = next(e for e in j("api", "v1", "rpc-pinned.json")["records_in_attested_protocols"]["entries"]
                   if e["id"] == "lagoon-vault-beacon-upgrade-delay-rpc-20261204")
        for k in ("upgrade", "timelock", "quorum"):
            self.assertEqual(f[k]["evidenceRecordId"], rec["id"], k)
            for part in f[k]["evidence"].split(": ", 1)[1].strip("… ").split(" … "):
                self.assertIn(part, rec["onchain_observed"] + " observed_delay_seconds = 0", k)

    def test_a4_beefy_both_pins(self):
        sc = CARDS["beefy-finance-base"]["scopeNote"]
        self.assertIn("58,315,414", sc)
        self.assertIn("58,885,628", sc)
        self.assertIn("3-of-6 dev multisig", sc)
        # Scorecard-87 R1: the quorum is now derived from the dev-multisig record (no factor override)
        self.assertEqual(next(f for f in CARDS["beefy-finance-base"]["factors"] if f["key"] == "quorum")["value"],
                         "Known controlling quorum: 3-of-6 dev multisig")

    def test_a5_fx_both_safes(self):
        q = next(f for f in CARDS["f-x-protocol-v2"]["factors"] if f["key"] == "quorum")["value"]
        # Scorecard-87 R3 (SC87R2-02): both Safes, each with its own pinned block
        self.assertIn("3-of-4 ProtocolTreasury EmergencySafe (block #26,400,152)", q)
        self.assertIn("6-of-9 V2 Router / ProtocolTreasury OpsSafe (block #26,448,221)", q)
        sc = CARDS["f-x-protocol-v2"]["scopeNote"]
        self.assertIn("6-of-9", sc)
        self.assertIn("3-of-4 EmergencySafe", sc)

    def test_a6_no_breached_dimension_rated_strong(self):
        st = lambda s, k: next(f for f in CARDS[s]["factors"] if f["key"] == k)
        e = st("treehouse-tree-teth", "emergency")
        self.assertEqual(e["state"], "a")
        self.assertEqual(e["value"], "Immediate · TREE transfer blacklister() is a 5-of-7 Safe with 0s enforced delay (5d TimelockController retained on "
                                     "TREE and tETH owner paths)")   # Scorecard-87 R3 (SC87R2-02)
        # the breached dimension of each weaker-protection Delta (where it is a rosette factor) is never Strong
        breached = {"treehouse-tree-teth": "emergency", "usual-money-usd0-usd0": "timelock", "inverse-finance-firm": "quorum",
                    "zircuit-staking": "quorum", "benddao-ape-staking": "timelock", "pickle": "timelock", "cian-yield-layer": "timelock",
                    "circle-gateway": "upgrade", "maple-finance-v2-syrup": "upgrade"}   # 40-acres-base: Unresolved since 25 Nov 2026
        for s, k in breached.items():
            self.assertIn(s, RULINGS["deltaGroups"]["clear_weaker"])
            self.assertNotEqual(st(s, k)["state"], "g", (s, k))

    def test_a7_yearn(self):
        w = CORR.data()["protocols"]["yearn-v3"]        # DEC04A: the re-read's entry (no rulings wording)
        self.assertEqual(CARDS["yearn-v3"]["finding"], f'{w["headline"]} (#26,544,112)')
        self.assertEqual(CARDS["yearn-v3"]["scopeNote"], w["explanatorySentence"])
        y = next(i for i in j("api", "v1", "x-feed.json")["items"] if i["slug"] == "yearn-v3")
        self.assertEqual(y["summaryShort"], CARDS["yearn-v3"]["summary_short"])

    def test_a8_tori_docs_updated_and_human_captions(self):
        import glob
        # 4 Dec 2026 (DEC04A): the fresh chain read is done: tori-finance is Aligned on its re-read of 2 December 2026, which supersedes
        # the Sprint 32 record (reason closed_in_docs: the documentation changed and the chain matches it); that record's card stays
        c = CARDS["tori-finance"]
        self.assertEqual((c["grade"], c["gradeLabel"], c["evidence"]["recordId"]),
                         ("aligned", "ALIGNED", "tori-trusd-24h-timelock-aligned-recheck-rpc-20261202"))
        self.assertNotIn("tori-finance", CORR.data()["protocols"])
        self.assertEqual(CORR.data()["supersededRecords"]["records"]["tori-trusd-timelock-admin-undocumented-timelock-s32"]["reason"], "closed_in_docs")
        t = page("tori-finance")
        self.assertIn("Closed in the docs", t)
        self.assertNotIn("Resolved by a documentation change", t)
        for f in glob.glob(os.path.join(ROOT, "docs", "protocols", "*", "index.html")):
            v = visible(_read(f, encoding="utf-8"))
            self.assertNotIn("Evidence: tori-trusd", v, f)
            self.assertNotIn("undocumented-timelock", v, f)

    # ---- B9–B12
    def test_b9_b10_leads_are_clean(self):
        import re

        def unclosed(t):
            t = re.sub(r"(?<=\w)'(?=\w)|(?<=s)'(?=\s)", "", t)     # apostrophes in words and plural possessives are not quotes
            return t.count('"') % 2 == 1 or len(re.findall(r"(?<!\w)'|'(?!\w)", t)) % 2 == 1
        self.assertEqual(CARDS["bio-protocol"]["finding"], f'{RULINGS_WORDING["bio-protocol"]["headline"]} (#26,451,608)')
        self.assertEqual(CARDS["obol-network"]["finding"], f'{RULINGS_WORDING["obol-network"]["headline"]} (#26,433,001)')
        for s, c in CARDS.items():
            for txt in (c["finding"], c["summary_short"]):
                self.assertFalse(unclosed(txt), (s, txt))
                self.assertNotRegex(txt, r"docs say .* · chain says")
                self.assertIsNone(re.search(r"(?<![0-9A-Fa-fx])\d{18,}", txt), (s, txt))
            t = _read(os.path.join(ROOT, "docs", "protocols", s, "index.html"), encoding="utf-8")
            i = t.find("data-what-differs")
            if i >= 0:
                lead = visible(t[i:t.find("</section>", i)])
                self.assertIsNone(re.search(r"(?<![0-9A-Fa-fx])\d{18,}", lead), s)

    def test_b11_no_markdown_or_tex_in_visible_html(self):
        import glob
        import re
        for f in glob.glob(os.path.join(ROOT, "docs", "**", "*.html"), recursive=True):
            v = visible(_read(f, encoding="utf-8"))
            self.assertIsNone(re.search(r"\*\*[^*\s][^*]*\*\*", v), f)
            self.assertNotIn("$5/9$", v, f)

    def test_b12_re7_prefix_and_dashes(self):
        v = visible(page("metamorpho-re7-weth-vs-re7-usdt"))
        self.assertEqual(v.count("Sister vault reference"), 1)
        self.assertNotIn("guardian—no", v)
        self.assertIn("Aragon guardian — no promise of matching configurations was verified", v)

    # ---- E16–E18
    def test_e16_home_showcase(self):
        home = _read(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8")
        self.assertIn('data-pc-name>Usual Money (USD0 / USD0++)<', home)
        self.assertIn("0xfd7ce0f2b980da6606c8cd755da45d99f9ae4826e6df1321ff52c2b0f8e6a6c2", home)
        self.assertNotIn('data-pf-slug="yo-protocol"', home)
        self.assertNotIn(">GAP<", home)

    def test_e17_ethena(self):
        w = RULINGS_WORDING["ethena-usde-susde"]
        self.assertEqual(CARDS["ethena-usde-susde"]["finding"], f'{w["headline"]} (#26,401,638)')
        home = _read(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8")
        self.assertNotIn(">Timelock delay:", home)
        self.assertNotIn("Timelock delay: docs", home)

    def test_e18_layout_and_footnote(self):
        import glob
        css = _read(os.path.join(ROOT, "docs", "styles.css"), encoding="utf-8")
        home = _read(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8")
        self.assertIn('placeholder="Protocol or 0x…"', home)       # v8 G3 supersedes the v6 / v7 wording
        self.assertIn('.js #how-it-works [data-tabs-stable] > [data-slot="tabs-content"][data-inactive] { display: none; }', css)
        self.assertIn("overflow-wrap: break-word; word-break: normal;", css)
        self.assertNotIn("table.radar .meta { overflow-wrap: anywhere", css)
        self.assertIn('<span class="lb-lead"><span class="dot live"', _read(os.path.join(ROOT, "docs", "radar", "index.html"), encoding="utf-8"))
        self.assertIn(".memo-meta dd .sep { display: none; }", css)
        n_rated = 0
        for f in glob.glob(os.path.join(ROOT, "docs", "protocols", "*", "index.html")):
            s = f.split(os.sep)[-2]
            has = "parity is <i>uncompared</i> for Observed protocols" in _read(f, encoding="utf-8")   # merged candidate (Item 11): Observed
            self.assertEqual(has, CARDS[s]["grade"] == "observed", s)
            n_rated += CARDS[s]["grade"] != "observed"
        # 3 Dec 2026 (F3): the 189 Base-EAS attested protocols and 3f (RPC-pinned, compared); 4 Dec 2026 (DEC04): and 33 more RPC-pinned
        # protocols with a compared record
        self.assertEqual(n_rated, 223)



class V7(unittest.TestCase):
    def test_f1_fx_display_title(self):
        import glob
        want = "V2 Router (Diamond) owner: docs put queued transactions behind a 3-day timelock (oracle updates excepted); owner() is the 6-of-9 Safe"
        t = page("f-x-protocol-v2")
        self.assertIn(f"<h2>{want}</h2>", t.replace("&#x27;", "'"))
        hits = [f for f in glob.glob(os.path.join(ROOT, "docs", "**", "*"), recursive=True)
                if os.path.isfile(f) and f.endswith((".html", ".json", ".txt")) and
                "docs put every transaction behind a 3-day timelock" in _read(f, encoding="utf-8", errors="ignore")]
        self.assertEqual(hits, [])

    def test_f2_no_record_citations_or_ids_in_visible_prose(self):
        import glob
        import re
        import html as H
        ids = {e["id"] for e in j("api", "v1", "index.json")["entries"]} | {"tori-finance-control-plane"}
        id_re = re.compile(r"(?<![a-z0-9-])(" + "|".join(sorted(map(re.escape, ids), key=len, reverse=True)) + r")(?![a-z0-9-])")
        for f in glob.glob(os.path.join(ROOT, "docs", "**", "*.html"), recursive=True):
            t = re.sub(r"<script.*?</script>|<style.*?</style>|<code.*?</code>|<pre.*?</pre>", " ", _read(f, encoding="utf-8"), flags=re.S)
            v = H.unescape(re.sub(r"<[^>]+>", " ", t))
            self.assertIsNone(re.search(r"\(record\s+[a-z0-9_-]+\)", v), f)
            self.assertIsNone(id_re.search(v), f)
        # the attested record text itself is unchanged (the citation is stripped only for display)
        cap = next(e for e in j("api", "v1", "index.json")["entries"] if "(record cap-1d-timelock-min-delay-s20)" in e["onchain_observed"])
        self.assertTrue(cap)

    def _f(self, s, k):
        return next(f for f in CARDS[s]["factors"] if f["key"] == k)

    def test_f3_no_strong_freeze_from_zero_guardian_or_canceller(self):
        e = self._f("metamorpho-re7-weth-vs-re7-usdt", "emergency")
        self.assertEqual((e["state"], e["value"], e["evidenceRecordId"]),
                         ("n", "Re7 WETH has no guardian set (0x0); Re7 USDT assigns an Aragon guardian", "metamorpho-re7-weth-guardian-parity"))
        e = self._f("seamless-protocol-base", "emergency")
        self.assertEqual((e["state"], e["value"], e["evidenceRecordId"]),
                         ("n", "2-of-3 Safe holds timelock CANCELLER_ROLE; pause / freeze binding not in the published records",
                          "seamless-community-guardian-safe-2-of-3-s35"))
        # across all 56 reviewed protocols, a Strong freeze rating never rests on an unset guardian or a CANCELLER_ROLE-only record
        import re
        idx = {x["id"]: x for x in j("api", "v1", "index.json")["entries"]}
        for s in RULINGS["partition"]:
            f = self._f(s, "emergency")
            if f["state"] == "g" and f.get("evidenceRecordId"):
                t = idx[f["evidenceRecordId"]]["onchain_observed"]
                self.assertIsNone(re.search(r"guardian\(\)\s*=\s*0x0{40}\b", t), s)
                self.assertFalse("CANCELLER_ROLE" in t and not re.search(r"pause|freez|blacklist", t, re.I), s)

    def test_f4_no_floor_from_an_unattached_timelock(self):
        t = self._f("cian-yield-layer", "timelock")
        self.assertEqual((t["state"], t["value"], t["evidenceRecordId"]),
                         ("a", "No timelock in the sampled ownership path (3-of-4 Safe direct; listed 1d TimeLock not wired)",
                          "cian-yield-layer-allocation-no-timelock-s31"))
        t = self._f("pickle", "timelock")
        self.assertEqual((t["state"], t["value"], t["evidenceRecordId"]),
                         ("a", "No timelock in the sampled MasterChef path (2-of-6 Safe direct; listed 24h Timelock does not own MasterChef)",
                          "pickle-masterchef-owner-safe-no-timelock-s32"))
        t = self._f("infinifi", "timelock")
        self.assertEqual((t["state"], t["value"], t["evidenceRecordId"], t["evidenceCaption"]),
                         ("b", "Long governance timelock: 7d; Short timelock: 1d (per-surface wiring unverified)", "infinifi-long-timelock-7d-s20",
                          "Long governance timelock delay: 7 days (Short timelock: 1 day) — Ethereum block #26,425,374"))
        # no reviewed protocol's positive timelock floor is cited from a record sentence saying the timelock is not on the path
        import re
        un = re.compile(r"\bowns neither\b|\bdoes not own\b|\bis not the [\w' ()-]*?owner\b|\bnot in the (?:\w+ )*path\b|\bnot wired\b", re.I)
        for s in RULINGS["partition"]:
            f = self._f(s, "timelock")
            if f["state"] in ("g", "b") and f.get("evidence"):
                self.assertIsNone(un.search(f["evidence"]), s)

    def test_f5_curator_matrix(self):
        from collections import Counter
        m = _load(os.path.join(ROOT, "data", "curator-exposure-matrix.json"), encoding="utf-8")
        rows = m["all_55_verified_adverse_gaps"]
        # 3 Dec 2026 (F3): 3f joins; 4 Dec 2026 (DEC04): five more; DEC04A: euler-v2-evk and ipor-fusion join, tori-finance leaves (Aligned)
        self.assertEqual(len(rows), 63)
        self.assertEqual(sorted(r["slug"] for r in rows), sorted(RULINGS["partition"]))
        self.assertEqual(Counter(r["grade"] for r in rows), Counter({"DELTA": 58, "UNRESOLVED": 5}))   # DEC04B: lagoon Unresolved -> Delta
        # 1 Dec 2026: zama's row cites its RPC-pinned record and says so (the listed Base EAS UIDs are the protocol's Sprint 33 attestation)
        # 2 Dec 2026: polygon-bridge's row likewise (its 4-of-12 re-read); chainlink-ccip has left (Aligned); every row and the Inverse
        # Finance priority entry cite the protocol's current evidence record, never a superseded one
        # 3 Dec 2026 (F3): 3f's row cites its RPC-pinned record (no Base EAS UID: easAttested false, baseEasUids empty)
        # 4 Dec 2026 (DEC04): so do the rows of the five protocols rated Delta on their own compared RPC-pinned record
        # 4 Dec 2026 (DEC04A): and the rows of the nine Deltas whose card leads with a record of 4 December 2026 (EAS-attested protocols:
        # their Base EAS UIDs stay listed, as zama's and polygon-bridge's)
        self.assertEqual([r["slug"] for r in rows if r.get("recordProvenance") == "rpc_pinned"],
                         ["3f", "concentrator", "euler-v2-evk", "hakka-finance", "infinifi", "ipor-fusion", "k3-capital", "lagoon", "linea-rollup",
                          "nftx", "odyssey-finance", "polygon-bridge", "smardex-usdn", "taiko-bridge", "whales-market", "yearn-v3", "yo-protocol",
                          "zama"])
        # 4 Dec 2026 (DEC04B): lagoon's row cites its RPC-pinned record of 4 December 2026 (an EAS-attested protocol: its Base EAS UID
        # stays listed, as polygon-bridge's)
        lg = next(r for r in rows if r["slug"] == "lagoon")
        self.assertEqual((lg["grade"], lg["easAttested"], lg["recordId"], lg["surface"], lg["pinnedBlock"], bool(lg["baseEasUids"])),
                         ("DELTA", True, CARDS["lagoon"]["evidence"]["recordId"], CARDS["lagoon"]["evidence"]["surface"], 26558118, True))
        dec04a = {e["slug"] for e in _load(os.path.join(ROOT, "tools", "staged", "rpc-attested-records-20261204.json"), encoding="utf-8")["entries"]}
        for r_ in rows:
            if r_["slug"] in dec04a:
                self.assertEqual((r_["grade"], r_["easAttested"], r_["recordId"], r_["surface"]),
                                 ("DELTA", True, CARDS[r_["slug"]]["evidence"]["recordId"], CARDS[r_["slug"]]["evidence"]["surface"]), r_["slug"])
                self.assertTrue(r_["baseEasUids"], r_["slug"])
        f3 = next(r for r in rows if r["slug"] == "3f")
        self.assertEqual((f3["grade"], f3["easAttested"], f3["baseEasUids"], f3["recordId"]),
                         ("DELTA", False, [], "3f-pm-owner-steakhouse-safe-quorum-rpc-20261202"))
        dec04 = {e["slug"]: e["id"] for e in _load(os.path.join(ROOT, "tools", "staged", "rpc-compared-records-20261203.json"), encoding="utf-8")["entries"]
               if e["classification"] == "parameter_delta" and e["slug"] != "3f"}
        self.assertEqual(sorted(dec04), ["concentrator", "k3-capital", "linea-rollup", "nftx", "smardex-usdn"])
        for s_, rid_ in dec04.items():
            r_ = next(r for r in rows if r["slug"] == s_)
            self.assertEqual((r_["grade"], r_["easAttested"], r_["baseEasUids"], r_["recordId"]), ("DELTA", False, [], rid_), s_)
        sup = CORR.data()["supersededRecords"]["records"]
        for r in rows + m["top_15_priority_flagged_protocols"] + m["institutional_megacap_contagion_companion"]:
            self.assertNotIn(r.get("recordId"), sup, r["slug"])
            self.assertNotEqual(r["slug"], "chainlink-ccip")
        for r in rows:
            if r["slug"] in ("polygon-bridge", "inverse-finance-firm"):
                self.assertEqual((r["recordId"], r["surface"]), (CARDS[r["slug"]]["evidence"]["recordId"], CARDS[r["slug"]]["evidence"]["surface"]))
        top = next(r for r in m["top_15_priority_flagged_protocols"] if r["slug"] == "inverse-finance-firm")
        self.assertEqual(top["recordId"], "inverse-firm-policy-safe-3of6-s30")
        self.assertIn("requires 3 of 6 owners (vs 5 of 9 in the governance docs)", top["clinical_brief_hook"])
        self.assertNotIn("4-of-7", top["clinical_brief_hook"] + top["ecosystem_impact_rationale"])
        self.assertEqual(m["all_56_reviewed_comparisons"], rows)
        raw = json.dumps(m, ensure_ascii=False)
        cur = _read(os.path.join(ROOT, "docs", "curators", "index.html"), encoding="utf-8")
        for txt in (raw, cur):
            self.assertNotIn("Seamless Base (DELTA", txt)
            self.assertNotIn("yearn-v3-op-0x2a14", txt)
        self.assertIn("Seamless Base (UNRESOLVED: 2-of-3 Guardian Safe; retained 3-of-6 docs not verified)", raw)

        def walk(x):
            if isinstance(x, dict):
                h = x.get("clinical_brief_hook")
                if isinstance(h, str) and x.get("grade") != "DELTA":
                    for bad in ("delta", "seal", "re-verification"):
                        self.assertNotIn(bad, h.lower(), x.get("slug"))
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(m)

    def test_f6_placeholder_and_radar_wrap(self):
        home = _read(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8")
        self.assertIn('placeholder="Protocol or 0x…"', home)            # v8 G3 supersedes the v7 wording
        radar = _read(os.path.join(ROOT, "docs", "radar", "index.html"), encoding="utf-8")
        self.assertIn("EtherfiL1SyncPoolETH.<wbr>setDelegate(<wbr>EtherFiTimelock)", radar)
        self.assertNotIn("EtherFiTimelo<wbr>", radar)


class V8(unittest.TestCase):
    def _rec(self, rid):
        return next(e for e in j("api", "v1", "index.json")["entries"] if e["id"] == rid)

    def test_g1_seamless_record_alone_never_rates_freeze(self):
        import scorecard as SC
        f = next(x for x in SC.factors([self._rec("seamless-community-guardian-safe-2-of-3-s35")], True, "unresolved") if x["key"] == "emergency")
        self.assertEqual(f["state"], "n")                         # no controller facts, no post-hoc override
        e = next(x for x in CARDS["seamless-protocol-base"]["factors"] if x["key"] == "emergency")
        self.assertEqual((e["state"], e["value"]), ("n", "2-of-3 Safe holds timelock CANCELLER_ROLE; pause / freeze binding not in the published records"))

    def test_g2_infinifi_short_timelock_suffix(self):
        import glob
        rec = self._rec("infinifi-long-timelock-7d-s20")["onchain_observed"]
        self.assertIn("0x4B174afbeD7b98BA01F50E36109EEE5e6d327c32", rec)
        ev = next(x for x in CARDS["infinifi"]["factors"] if x["key"] == "timelock")["evidence"]
        self.assertIn("0x4B17…7c32", ev)
        self.assertTrue("0x4B174afbeD7b98BA01F50E36109EEE5e6d327c32".endswith("7c32"))
        hits = [f for f in glob.glob(os.path.join(ROOT, "docs", "**", "*"), recursive=True)
                if os.path.isfile(f) and f.endswith((".html", ".json", ".txt")) and "0x4B17…e88c" in _read(f, encoding="utf-8", errors="ignore")]
        self.assertEqual(hits, [])

    def test_g3_hero_input_room(self):
        css = _read(os.path.join(ROOT, "docs", "styles.css"), encoding="utf-8")
        home = _read(os.path.join(ROOT, "docs", "index.html"), encoding="utf-8")
        self.assertIn('placeholder="Protocol or 0x…"', home)
        self.assertIn(".hero .pf-toggle-lbl, .pd-sec-scan .pf-toggle-lbl { display: none; }", css)
        self.assertIn(".hero .pf-combo > input { padding-right: 46px; }", css)
        self.assertIn(".pd-sec-scan .pf-combo > input { padding-right: 40px; }", css)
        self.assertIn('aria-label="Browse', home)                 # the chevron button keeps its accessible name

    def test_g4_bedrock_pause_never_borrows_a_later_safe(self):
        import scorecard as SC
        f = next(x for x in SC.factors([self._rec("bedrock-unibtc-secure-mint-precondition-s30")], True, "delta") if x["key"] == "emergency")
        self.assertEqual(f["state"], "n")
        self.assertNotIn("3-of-5", f["value"])
        e = next(x for x in CARDS["bedrock-unibtc"]["factors"] if x["key"] == "emergency")
        self.assertEqual((e["state"], e["value"], e["evidenceRecordId"]),
                         ("n", "PAUSER_ROLE held by 0x9251…5aaB (EIP-7702 delegated account; delegation authority not in the published records)",
                          "bedrock-unibtc-secure-mint-precondition-s30"))
        self.assertIn("PAUSER_ROLE held by 0x9251…5aaB", page("bedrock-unibtc"))

    def test_g4_no_cross_sentence_pause_quorum_in_reviewed(self):
        # every Strong freeze rating among the 56 reviewed protocols cites one sentence (or a named-holder continuation) that names
        # both the pause / freeze power and the quorum it rates
        import scorecard as SC
        for s in RULINGS["partition"]:
            e = next(x for x in CARDS[s]["factors"] if x["key"] == "emergency")
            if e["state"] != "g":
                continue
            ev = e["evidence"].split(": ", 1)[1]
            # a camelCase pause setter (setChainIdDepositsPaused()) names the pause power too (Scorecard-87, hop-protocol)
            pause_ = SC._EMERGENCY.search(ev) or re.search(r"\b[a-z]\w*Pause[ds]?\w*\(\)", ev)
            # a joined row (Scorecard-87 additionalEvidenceRecordIds) may read its quorum from the explicitly cited sibling record
            sib_ = " ".join(r_["onchain_observed"] for r_ in j("api", "v1", "index.json")["entries"] if r_["id"] in (e.get("additionalEvidenceRecordIds") or []))
            self.assertTrue(pause_ and (SC._nofs(ev) or SC._nofs(sib_) or "-of-N Safe" in e["value"]), s)

class V9(unittest.TestCase):
    INDEX = None

    def _rec(self, rid):
        if V9.INDEX is None:
            # the attested records, and the RPC-pinned records a scorecard may cite (2 Dec 2026: spark-usdc-vault-base's guardian()
            # Safe is the first Strong emergency row that cites one)
            pin = j("api", "v1", "rpc-pinned.json")
            V9.INDEX = {e["id"]: e for e in j("api", "v1", "index.json")["entries"] + pin["entries"] + pin["records_in_attested_protocols"]["entries"]}
        return V9.INDEX[rid]

    def _em(self, rid, g):
        import scorecard as SC
        return next(x for x in SC.factors([self._rec(rid)], True, g) if x["key"] == "emergency")

    def test_h1_deprecated_is_not_a_pause_surface(self):
        # "deprecated" README / docs sentences establish no pause / freeze authority (record-level and on the emitted card)
        for slug, rid in (("ekubo", "ekubo-core-immutable-starknet-owner-s32"),
                          ("inceptionlrt-isolated-restaking", "inception-vault-upgrades-timelock-3d-s32")):
            self.assertIn("deprecated", self._rec(rid)["onchain_observed"])
            for f in (self._em(rid, "aligned"), next(x for x in CARDS[slug]["factors"] if x["key"] == "emergency")):
                self.assertEqual((f["state"], f["value"]), ("n", "No pause / freeze authority in the published records"), slug)
                self.assertNotIn("Pause / freeze authority present", f["value"])
        # Tether's deprecated() getter sits beside its real pause / blacklist surface, which is kept
        import scorecard as SC
        self.assertTrue(SC._EMERGENCY.search("paused() = false") and SC._EMERGENCY.search("blacklist"))
        self.assertFalse(SC._EMERGENCY.search("The docs mark the V2 EVM deployment deprecated."))

    def test_h1_bare_seamless_canceller_role_establishes_no_presence(self):
        f = self._em("seamless-community-guardian-safe-2-of-3-s35", "unresolved")
        self.assertEqual((f["state"], f["value"], f["evidence"]), ("n", "No pause / freeze authority in the published records", None))
        e = next(x for x in CARDS["seamless-protocol-base"]["factors"] if x["key"] == "emergency")   # emitted override unchanged
        self.assertEqual((e["state"], e["value"], e["evidenceRecordId"]),
                         ("n", "2-of-3 Safe holds timelock CANCELLER_ROLE; pause / freeze binding not in the published records",
                          "seamless-community-guardian-safe-2-of-3-s35"))

    def test_h2_euler_multi_member_pause_role_is_not_strong(self):
        want = ("n", "PAUSE_GUARDIAN_ROLE held by 3 addresses (one 2-of-6 Safe; 2 other role members not resolved in the published records)")
        f = self._em("euler-v2-evk-factorygovernor-4d-timelock-s18", "aligned")
        self.assertEqual((f["state"], f["value"]), want)
        e = next(x for x in CARDS["euler-v2-evk"]["factors"] if x["key"] == "emergency")
        # 4 Dec 2026 (DEC04A): the card follows the re-read of 2 December 2026, which reads the Unpause Safe again (2-of-3, rotated from
        # 2-of-6; UNPAUSE_ADMIN_ROLE, no PAUSE_GUARDIAN_ROLE at block 26,544,112); the Sprint 18 members stay cited beside it, by block
        self.assertEqual((e["state"], e["evidenceRecordId"], e["additionalEvidenceRecordIds"]),
                         ("n", "euler-v2-operational-safe-4-of-7-rpc-20261202", ["euler-v2-evk-factorygovernor-4d-timelock-s18"]))
        self.assertEqual(e["value"], "PAUSE_GUARDIAN_ROLE had 3 members at block #26,421,541 (2 not resolved in the published records); at "
                                     "block #26,544,112 the 2-of-3 FactoryGovernor Unpause Safe holds UNPAUSE_ADMIN_ROLE, not PAUSE_GUARDIAN_ROLE")
        self.assertNotIn("2-of-6", e["value"])
        for word in ("EOA", "single key", "single-key", "exploit"):
            self.assertNotIn(word, e["value"])

    def test_h2_no_strong_freeze_rests_on_unresolved_co_holders(self):
        # every Strong emergency row across all scorecards: no pause / freeze role-holder list in its cited record (a "has N members"
        # / getRoleMemberCount list, or "held by / granted to / assigned to / holders / pausers are A and B") leaves a holder without a
        # >= 2-signer Safe quorum or a timelock; addresses before the holder phrase are targets
        import re
        import scorecard as SC
        members = re.compile(r"\b[A-Z][A-Z0-9_]*_ROLE\b[^;()]{0,40}?\bhas (\d+) members(?:\s*\(([^)]*)\))?"
                             r"|getRoleMemberCount\([^)]*\)\s*(?:=|returns)\s*(\d+)")
        phrase = re.compile(r"\b(?:held by|assigned to|granted to|holders?\s*(?::|are|is)|pausers?\s+(?:are|is)|members?\s*(?::|are))\s+", re.I)
        bound = re.compile(r"\b([2-9]|1\d)-of-\d{1,2}\b|[Tt]imelock")
        addr = re.compile(r"0x[0-9a-fA-F]{40}")
        strong = [(s, x) for s, c in CARDS.items() for x in c["factors"] if x["key"] == "emergency" and x["state"] == "g"]
        self.assertEqual(len(CARDS), 324)
        # Scorecard-87: hop-protocol emergency is reviewed down (M-group), 14 -> 13; 2 Dec 2026 (controller re-reads):
        # spark-usdc-vault-base's guardian() Safe 2-of-3, 13 -> 14; 4 Dec 2026 (DEC04): gauntlet-usdc-prime-base's guardian() 3-of-7 Safe
        # on its compared RPC-pinned record, 14 -> 15
        self.assertEqual(len(strong), 15)
        for s, x in strong:
            t = self._rec(x["evidenceRecordId"])["onchain_observed"]
            for sent in re.split(r";|(?<=[a-z0-9)])\.\s+(?=[A-Z])", t):
                if not SC._FREEZE_WORDS.search(sent):
                    continue
                m = members.search(sent)
                if m and int(m.group(1) or m.group(3)) > 1:
                    n = int(m.group(1) or m.group(3))
                    items = [i for i in (m.group(2) or "").split(",") if i.strip()]
                    self.assertEqual(len([i for i in items if bound.search(i)]), n, f"{s}: {n}-member pause role with unresolved members")
                p = phrase.search(sent)
                if p:
                    items = []
                    for it in re.split(r",\s*(?:and\s+)?|\s+and\s+", re.sub(r"\([^()]*\)", lambda q: q.group(0).replace(",", " ").replace(" and ", " "), sent[p.end():])):
                        if not addr.search(it):
                            break
                        items.append(it)
                    if len({addr.search(i).group(0).lower() for i in items}) > 1:
                        self.assertTrue(all(bound.search(i) for i in items), f"{s}: Strong freeze rests on unresolved co-holders: {sent[:120]}")


class V10(unittest.TestCase):
    A, B, V = "0x" + "1" * 40, "0x" + "2" * 40, "0x" + "9" * 40

    def _em(self, text):
        import scorecard as SC
        r = {"id": "synthetic-v10", "onchain_observed": text, "classification": "aligned_baseline"}
        return next(x for x in SC.factors([r], True, "aligned") if x["key"] == "emergency")

    def test_h21_members_list_with_an_unbound_member(self):
        f = self._em(f"PAUSER_ROLE has 2 members (2-of-3 Safe {self.A}, {self.B}).")
        self.assertEqual((f["state"], f["value"]), ("n", "PAUSER_ROLE held by 2 addresses (one 2-of-3 Safe; 1 other role member not resolved in the published records)"))

    def test_h21_held_by_list_with_an_unbound_holder(self):
        for t in (f"PAUSER_ROLE is held by 2-of-3 Safe {self.A} and {self.B}.", f"PAUSER_ROLE is granted to 2-of-3 Safe {self.A}, {self.B}.",
                  f"PAUSER_ROLE is assigned to 2-of-3 Safe {self.A} and {self.B}.", f"PAUSER_ROLE holders: 2-of-3 Safe {self.A}, {self.B}.",
                  f"The pausers are 2-of-3 Safe {self.A} and {self.B}."):
            f = self._em(t)
            self.assertEqual(f["state"], "n", t)
            self.assertIn("held by 2 addresses (one 2-of-3 Safe; 1 other role member not resolved in the published records)", f["value"], t)

    def test_h21_every_holder_bound_stays_strong(self):
        f = self._em(f"PAUSER_ROLE is held by 2-of-3 Safe {self.A} and 3-of-5 Safe {self.B}.")
        self.assertEqual((f["state"], f["value"]), ("g", "Pause / freeze authority scoped behind a multi-signer controller (2-of-3)"))
        self.assertEqual(self._em(f"PAUSER_ROLE holders: 2-of-3 Safe {self.A}, the TimelockController {self.B}.")["state"], "g")

    def test_h21_target_contract_is_not_a_co_holder(self):
        f = self._em(f"On Vault {self.V}, PAUSER_ROLE is held by 2-of-3 Safe {self.A}.")
        self.assertEqual((f["state"], f["value"]), ("g", "Pause / freeze authority scoped behind a multi-signer controller (2-of-3)"))


class Wording(unittest.TestCase):
    def test_no_aggregate_overstatement(self):
        self.assertNotIn("across control surfaces", json.dumps(j("api", "v1", "scorecards.json")))

    def test_headlines_lead_with_their_pinned_blocks(self):
        for s, c in CORR.data()["protocols"].items():
            if c.get("headline"):
                self.assertEqual(CARDS[s]["finding"], f'{c["headline"]} (#{c["pinnedBlock"]:,})', s)
                self.assertLessEqual(len(c["summaryShort"]), 90, s)
                self.assertEqual(CARDS[s]["summary_short"], c["summaryShort"], s)

    def test_40_acres_is_never_called_a_vault(self):
        page = _read(os.path.join(ROOT, "docs", "protocols", "40-acres-base", "index.html"), encoding="utf-8")
        for bad in ("Lending vault proxy", "40 Acres vault proxy", "lending vault (UUPS)"):
            self.assertNotIn(bad, page)
            self.assertNotIn(bad, json.dumps(j("api", "v1", "lookup.json")))
        self.assertIn("AERO USDC Loan", page)

    def test_a_parameter_delta_always_leads_what_differs(self):
        sp = BS.site_protocols(j("api", "v1", "index.json"), BS.load_pinned())
        for v in sp.values():
            wd = CD.what_differs(v["entries"])
            if wd and any(c["classification"] == "parameter_delta" for c in wd["changed"]):
                self.assertEqual(wd["changed"][0]["classification"], "parameter_delta", v["slug"])



class ObolNeutralGovernance(unittest.TestCase):
    """Next site build Part 2: Obol keeps its Delta on the 500M cap; the archived v1.8 governance rows and the Timelock floor are neutral."""

    def test_obol_timelock_floor_and_two_rows_neutral_with_credit(self):
        sc = json.load(open(os.path.join(ROOT, "docs", "api", "v1", "scorecards.json"), encoding="utf-8"))
        ob = next(p for p in sc["protocols"] if p["slug"] == "obol-network")
        tl = next(f for f in ob["factors"] if f["key"] == "timelock")
        self.assertEqual(ob["grade"], "delta")
        self.assertEqual(tl["state"], "n")
        page = open(os.path.join(ROOT, "docs", "protocols", "obol-network", "index.html"), encoding="utf-8").read()
        for rid in ("obol-network-governance-timelock-delay-s24", "obol-network-governor-thresholds-s24"):
            sec = page[page.index(f'id="{rid}"'):]
            sec = sec[:sec.index("</article>")]
            self.assertIn('<span class="badge observed">Observed / Uncompared</span>', sec)
            self.assertNotIn("badge aligned", sec)
            self.assertIn("Current documentation (paused governance, not compared).", sec)
            self.assertIn("Governance within Obol is currently paused and undergoing a transition phase.", sec.replace("&#x27;", "'"))
        self.assertIn('data-research-wave="4"', page)
        self.assertIn("https://github.com/dankezo", page)
        self.assertIn("/pull/171", page)
        self.assertIn("Obol updated those governance pages in August 2026, before Sprint 24", page)
        low = page.lower()
        for bad in ("in response to pacta", "after pacta", "because of pacta", "following pacta", "prompted by"):
            self.assertNotIn(bad, low)
        self.assertNotIn("0xf8d0", low)

    def test_obol_uncompared_rows_never_matched_or_aligned_in_derived_surfaces(self):
        rows = ("obol-network-governance-timelock-delay-s24", "obol-network-governor-thresholds-s24")
        page = open(os.path.join(ROOT, "docs", "protocols", "obol-network", "index.html"), encoding="utf-8").read()
        wd = page[page.index("data-what-differs"):]
        wd = wd[:wd.index("</section>")]
        self.assertEqual(wd.count("<li data-wd-matched>"), 1)
        self.assertIn("stOBOL unstaking", wd)
        self.assertEqual(wd.count("<li data-wd-uncompared>"), 2)
        self.assertIn("governance paused in v1.11 documentation (not compared)", wd)
        lk = json.load(open(os.path.join(ROOT, "docs", "api", "v1", "lookup.json"), encoding="utf-8"))
        ob = next(i for i in lk["items"] if i["slug"] == "obol-network")
        self.assertIsNone(ob["documentedDelaySeconds"])
        self.assertEqual(ob["observedDelaySeconds"], 432000)
        self.assertFalse({m["recordId"] for m in ob["whatDiffers"]["matched"]} & set(rows))
        self.assertEqual({m["recordId"] for m in ob["whatDiffers"]["uncompared"]}, set(rows))
        pr = json.load(open(os.path.join(ROOT, "docs", "api", "v1", "protocols.json"), encoding="utf-8"))
        for doc in (ob, next(p for p in pr["protocols"] if p["slug"] == "obol-network")):
            cls = {s["id"]: s["classification"] for s in doc["surfaces"]}
            self.assertEqual({r: cls[r] for r in rows}, {r: "observed_uncompared" for r in rows})
        full = open(os.path.join(ROOT, "docs", "llms-full.txt"), encoding="utf-8").read()
        for r in rows:
            self.assertIn(f"- {r} [observed_uncompared] ", full)
            self.assertNotIn(f"- {r} [aligned_baseline] ", full)
        ix = json.load(open(os.path.join(ROOT, "docs", "api", "v1", "index.json"), encoding="utf-8"))
        self.assertEqual({e["classification"] for e in ix["entries"] if e["id"] in rows}, {"aligned_baseline"})   # attested data untouched


class Scorecard87(unittest.TestCase):
    """Business receipt 7462: one round, exactly 130 factor slices on 87 pages (87 rule-derived + 43 reviewed); everything else
    byte-identical to BASE (main 7cdc9a96; the scorecard commit b80f21eb was cut on f7ea61a7), apart from the x-feed rosette repair
    (REPAIRED / REDRAWN below), the request form's issuer track (URGENCY_MOVE), the button focus outline (FOCUS_MOVE), the
    protocol combobox's Tab / focus-leave dismissal (COMBO_MOVES) and 40-acres-base's 25 Nov 2026 move to Unresolved (A40)."""
    BASE = "7cdc9a96bd59a2c0b77fb8a46dacc93c12cac814"
    CUT = ("f7ea61a757dc00749dee639105bda3e83b907408", "b80f21ebd9e478d68dd0f60cac9cd7e414b6cdcb")
    # service cleanup: the request form posts the Worker's renamed issuer track, the one moved line of tools/app.src.js and
    # docs/app.js; the app.js?v= stamp of every page moves with app.js (_unstamp). Nothing else of either file or any page moved.
    URGENCY_MOVE = ('clearance: "issuer_24h_clearance_5k"', 'clearance: "issuer_urgent_review"')
    # SC-FOCUS-01: docs/styles.css gains one rule after the button variants (a 2 px --ring outline on :focus-visible over a
    # page-colour gap); the styles.css?v= stamp of every page moves with it (_unstamp). Nothing else of the stylesheet moved.
    FOCUS_ANCHOR = '[data-slot="button"] svg, .btn svg { width: 16px; height: 16px; flex: none; }\n'
    FOCUS_MOVE = (FOCUS_ANCHOR, FOCUS_ANCHOR + '[data-slot="button"]:focus-visible, .btn:focus-visible { outline: 2px solid var(--ring); outline-offset: 2px;'
                  ' box-shadow: 0 0 0 2px var(--background); }   /* SC-FOCUS-01: after the variant rules, several of which reset the box-shadow'
                  ' ring; the page-colour gap keeps the ring visible on the dark code blocks */\n')
    # SC-FOCUS-02: initCombo closes the protocol list on Tab / Shift+Tab from its search input and when focus leaves the combobox
    # (one keydown branch, one focusout listener) in tools/app.src.js and, minified, in docs/app.js. Nothing else of either file moved.
    _BKSP = 'else if (ev.key === "Backspace" && !input.value && selected.length) toggle(selected[selected.length - 1]);\n'
    _TAB = 'else if (ev.key === "Tab") { close(); }'
    _CLICK = 'document.addEventListener("click", function (ev) { if (!root.contains(ev.target)) close(); });\n'
    _LEAVE = ('root.addEventListener("focusout", function (ev) {\n', 'if (ev.relatedTarget && !root.contains(ev.relatedTarget)) close();\n',
              'else setTimeout(function () { if (!root.contains(document.activeElement)) close(); }, 0);\n', '});\n')
    COMBO_MOVES = {
        "tools/app.src.js": (
            ("      " + _BKSP + "    });\n",
             "      " + _BKSP + "      " + _TAB + "   // SC-FOCUS-02: no preventDefault; the list is hidden before Tab / Shift+Tab moves focus on\n"
             "    });\n"),
            ("    " + _CLICK,
             "    " + _CLICK + "    // SC-FOCUS-02: focus leaving the combobox (from the input or a chip Remove button) closes the list, so it never"
             " covers the next field\n    " + _LEAVE[0] + "      " + _LEAVE[1] + "      " + _LEAVE[2] + "    " + _LEAVE[3])),
        "docs/app.js": (
            (_BKSP + "});\n", _BKSP + _TAB + "\n});\n"),
            (_CLICK, _CLICK + "".join(_LEAVE))),
    }
    # /watch/ (one page for a free email sign-up or a pooled check; the commit after WATCH_BASE): every page's top bar and Sheet link
    # "Scan" + "Watch" (was "Instant Scan"), the footer "Scan" + "Watch" (was "Instant scan" + "Timelock watchlist" on /webhook/) and a
    # protocol page's watch card opens /watch/?protocol=<slug> by email (WATCH_PAGE_MOVES, each exactly as often as listed; {name} is the
    # escaped scorecard name). Its site JS (the two asks, the inline /scan/ card, the /webhook/ redirect) is pinned by the app harness in
    # verify_site_v2.py, so app.src.js / app.js are held to BASE + the moves above at WATCH_BASE; docs/styles.css keeps BASE + FOCUS_MOVE
    # as an untouched prefix and only gains rules at its end for the /watch/ and /check/ classes (WATCH_CSS_TAIL).
    WATCH_BASE = "55fbbe5b6dfb157786c015b8692c8f117d401419"
    # MCP 0.1.7: .github/workflows/publish-mcp.yml names the api.pacta.wtf endpoint, documents a re-run, and its last step skips
    # the publish of a version the registry already lists as active, then marks the superseded registry versions deleted
    # (PUBLISH_WORKFLOW_MOVES, each old text exactly once in BASE). Nothing else of it, or of any other workflow, moved.
    # MCP 0.1.8 (control, dependency and wallet-memory registry description): 0.1.7 joins the superseded versions and the delete message names 0.1.8.
    # MCP 0.1.9 (the 11 listed tools, 2 Dec 2026): 0.1.8 joins the superseded versions and the delete message names 0.1.9.
    PUBLISH_WORKFLOW_MOVES = (
        (('# Streamable HTTP endpoint https://pacta-x402.pacta.workers.dev/mcp, no npm package) to registry.modelcontextprotocol.io.\n'),
         ('# Streamable HTTP endpoint https://api.pacta.wtf/mcp, no npm package) to registry.modelcontextprotocol.io.\n')),
        (('# so bump "version" in server.remote.json (and server.json) to publish an update.\n'),
         ('# so bump "version" in server.remote.json (and server.json) to publish an update. A re-run (workflow_dispatch) skips the\n'
         '# publish only while the registry already lists that exact version as active; then the superseded versions 0.1.1, 0.1.3,\n'
         '# 0.1.4, 0.1.5, 0.1.6, 0.1.7 and 0.1.8 are marked deleted (one already marked deleted is skipped). A failed registry read fails the run.\n')),
        (('      - name: Log in with GitHub OIDC and publish io.github.Fractal-Neurons/pacta\n'
         '        run: |\n'
         '          set -euo pipefail\n'
         '          cd "$RUNNER_TEMP/mcp-registry"\n'
         '          mcp-publisher login github-oidc\n'
         '          mcp-publisher publish\n'),
         ('      - name: Log in with GitHub OIDC, publish io.github.Fractal-Neurons/pacta and mark the superseded versions deleted\n'
         '        run: |\n'
         '          set -euo pipefail\n'
         '          cd "$RUNNER_TEMP/mcp-registry"\n'
         '          mcp-publisher login github-oidc\n'
         '          versions="https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Fractal-Neurons%2Fpacta/versions"\n'
         '          # the registry status of one version (active, deprecated or deleted), or none when the registry has no such version;\n'
         '          # any other answer (a network error, HTTP 5xx, a body without a status) fails the step\n'
         '          registry_status() {\n'
         '            code="$(curl -sS --retry 3 -o "$RUNNER_TEMP/registry-version.json" -w \'%{http_code}\' "$versions/$1?include_deleted=true")" || true\n'
         '            case "$code" in\n'
         '              200) jq -er \'._meta["io.modelcontextprotocol.registry/official"].status\' "$RUNNER_TEMP/registry-version.json" ;;\n'
         '              404) echo none ;;\n'
         '              *) echo "registry answered HTTP ${code:-none} for version $1" >&2; return 1 ;;\n'
         '            esac\n'
         '          }\n'
         '          version="$(jq -er .version server.json)"\n'
         '          state="$(registry_status "$version")"\n'
         '          if [ "$state" = "active" ]; then\n'
         '            echo "io.github.Fractal-Neurons/pacta $version is already active in the registry: nothing to publish"\n'
         '          else\n'
         '            mcp-publisher publish\n'
         '          fi\n'
         '          for ver in 0.1.1 0.1.3 0.1.4 0.1.5 0.1.6 0.1.7 0.1.8; do\n'
         '            state="$(registry_status "$ver")"\n'
         '            if [ "$state" = "deleted" ]; then echo "io.github.Fractal-Neurons/pacta $ver is already marked deleted"; continue; fi\n'
         '            mcp-publisher status --status deleted --message "Superseded by 0.1.9 on https://api.pacta.wtf/mcp" io.github.Fractal-Neurons/pacta "$ver"\n'
         '          done\n')),
    )
    WATCH_PAGE_MOVES = (
        ('<a href="../../scan/">Instant Scan</a><a href="../../#pricing">',
         '<a href="../../scan/">Scan</a><a href="../../watch/">Watch</a><a href="../../#pricing">', 2),
        ('<span class="step-k mono">FREE · NO PAYMENT</span><h3>Timelock &amp; Signer Watchlist ($0)</h3><p class="s">Subscribe to the live '
         'timelock RSS / Atom feed, or leave a protocol, timelock or Safe on the watchlist page to join the free pilot. Automated paid webhook '
         'polling is not active.</p><p><a href="../../webhook/" data-cta="watchlist_link">Open the free watchlist',
         '<span class="step-k mono">FREE · BY EMAIL</span><h3>Get an email when {name} changes</h3><p class="s">We read the timelocks and '
         'admin roles of the protocols you pick. When one changes, a person at Pacta emails you, normally within 24 hours. We confirm your '
         'sign-up by email within 24 hours.</p><p><a href="../../watch/?protocol={slug}" data-cta="watchlist_link">Watch by email', 1),
        ('<li><a href="../../scan/">Instant scan</a></li><li><a href="../../webhook/">Timelock watchlist</a></li>',
         '<li><a href="../../scan/">Scan</a></li><li><a href="../../watch/">Watch</a></li>', 1),
        ('First-party telemetry stores aggregate counts without raw IPs;',
         'First-party telemetry stores counts and the few details named in Privacy (zero raw IPs);', 1))
    # (+ the round-2 24 px hit boxes on the /scan/ result links: WATCH-TARGET-02)
    WATCH_CSS_TAIL = re.compile(r'\.watch-|\.combo-count\b|\.pf-watch-inline\b|\.pfw-|\.scan-watch-doors\b|^input\[type="number"\]'
                                r'|^\.topbar \.search-btn kbd$|^\.wl-pos-name$|^\.wl-gap-links > a$|^\.wl-inline-b2b > a$'
                                r'|^\.pf-assess > a$|^\.pf-match-foot > a$'
                                r'|^\.ck-'   # + the /check/ ("Who controls this contract?") page rules, all under the .ck- prefix
                                r'|^\.ftr-grid\.ftr-cols5$')   # + the footer's fifth link column (Guides and lists) from 1024 px
    EXP = {e["slice_id"]: e for e in _load(os.path.join(HERE, "scorecard87_expected_136.json"), encoding="utf-8")["entries"]}
    FORBIDDEN = re.compile(r"\b(?:immutable|renounced|EOA)\b", re.I)
    # 25 Nov 2026 (40 Acres): the documentation sentence 40-acres-base's Delta compared against (last seen 24 November 2026) is no longer
    # published, and current documentation makes no statement on upgradeability or delays, so tools/scorecard_corrections.json moves it
    # from Delta to Unresolved. Against BASE that adds exactly: 3 factor slices (A40_SLICES: its parity "a" -> "n", state and value; the
    # upgrade and quorum evidence captions, which quote the record's corrected surface), its page and card, its feed item (adverse_delta
    # -> unresolved_scope under a new feedId; A40_FEED_FIELDS) and the corrected wording of its one record in index.json
    # (A40_RECORD_FIELDS plus its neutral-status and wording overrides). Nothing else of the comparison moves.
    A40 = "40-acres-base"
    A40_SLICES = {"40-acres-base:parity": {"state", "value"}, "40-acres-base:upgrade": {"evidenceCaption"},
                  "40-acres-base:quorum": {"evidenceCaption"}}
    A40_FEED = ("finding:40-acres-base:S28:adverse_delta", "finding:40-acres-base:S28:unresolved_scope")
    A40_FEED_FIELDS = {"feedId", "kind", "summaryShort", "rosette", "docsSay", "chainSays", "mainPostText"}
    A40_RECORD, A40_RECORD_FIELDS = "40-acres-base-upgradeability-s28", {"surface", "documented_reference", "summary_short"}
    # 1 Dec 2026 (requests of 30 November 2026, REQ-2026-d4da343e and REQ-2026-41721446: two reports came in from outside). Seamless:
    # the re-check of 1 December 2026 (finalized Base block 64,689,602, two RPC providers) is recorded in the wording of its record
    # seamless-community-guardian-safe-2-of-3-s35 (its Unresolved entry: explanatorySentence, summaryShort, recordOverrides; status and
    # pinnedBlock unchanged). Zama: its Sprint 33 attested record stays BASE; the reading of 1 December 2026 (finalized Ethereum block
    # 26,535,283, two RPC providers) is a new RPC-pinned record, not EAS-attested (rpc-pinned.json records_in_attested_protocols), that
    # moves Zama from Aligned to Delta and into the reviewed findings as a weaker protection. Against BASE that adds exactly: 2 factor
    # slices (REQ30_SLICES: Zama's upgrade factor now cites the new record; its parity reads the standard Delta parity), the two
    # protocol pages, Zama's card and feed item (aligned_baseline -> adverse_delta under a new feedId; REQ30_FEED_FIELDS), Seamless's
    # corrected record wording in index.json (REQ30_RECORDS) and its scope in its wording override, and the one record in
    # rpc-pinned.json records_in_attested_protocols.
    REQ30_SLICES = {"zama:upgrade": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"}, "zama:parity": {"state", "value"}}
    REQ30_PAGES = {"zama", "seamless-protocol-base"}
    REQ30_CARDS = {"zama"}
    REQ30_RECORDS = {"seamless-community-guardian-safe-2-of-3-s35": {"documented_reference", "onchain_observed", "summary_short"}}
    REQ30_RPC = "zama-operator-staking-upgradeable-rpc-20261201"
    REQ30_FEED = ("finding:zama:S33:aligned_baseline", "finding:zama:S33:adverse_delta")
    REQ30_FEED_FIELDS = {"feedId", "kind", "pinnedBlock", "blockHash", "easUid", "sprint", "recordId", "summaryShort", "rosette", "docsSay",
                         "chainSays", "mainPostText", "replyPostText", "attestationUrl"}
    # 2 Dec 2026 (DEC02, the re-read of the open Delta records): four attested records are superseded (tools/scorecard_corrections.json
    # supersededRecords); each stays in index.json as attested and on its page, labelled, and nothing is derived from it. Three new
    # RPC-pinned records (rpc-pinned.json records_in_attested_protocols) hold the current readings of chainlink-ccip (the chain changed
    # at block 26,508,507: Delta -> Aligned), polygon-bridge (4 of 12, still a Delta) and ethena-usde-susde (operations executed, still a
    # Delta); inverse-finance-firm's Sprint 30 record holds its current reading. Against BASE that adds exactly: 5 factor slices
    # (DEC02_SLICES; two of them are reference slices whose cited record is superseded: DEC02_REF), the four protocol pages, three cards
    # and three feed items (chainlink-ccip under a new feedId; DEC02_FEED), and the three records. Every protocol page also gains its
    # status header (status, chain, block, read method, read date and its /protocols/<slug>.json link; _unheaded).
    DEC02_SLICES = {"chainlink-ccip:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "chainlink-ccip:parity": {"state", "value"},
                  "inverse-finance-firm:timelock": {"evidence", "evidenceRecordId", "evidenceCaption"},
                  "inverse-finance-firm:emergency": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "polygon-bridge:quorum": {"value", "evidence", "evidenceRecordId", "evidenceCaption"}}
    DEC02_REF = {"chainlink-ccip:quorum", "inverse-finance-firm:emergency"}
    DEC02_PAGES = {"chainlink-ccip", "polygon-bridge", "inverse-finance-firm", "ethena-usde-susde"}
    DEC02_CARDS = {"chainlink-ccip", "polygon-bridge", "inverse-finance-firm"}
    DEC02_RPC = ["chainlink-ccip-timelock-proposers-rpc-20261202", "ethena-minting-ops-executed-rpc-20261202",
               "polygon-bridge-mapping-safe-4of12-rpc-20261202"]
    DEC02_FEED = ("finding:chainlink-ccip:S32:adverse_delta", "finding:chainlink-ccip:S32:aligned_baseline")
    DEC02_MOVED_ITEMS = {"finding:inverse-finance-firm:S30:adverse_delta", "finding:polygon-bridge:S30:adverse_delta"}
    # 2 Dec 2026 (CTRL02, the controller re-reads): two RPC-pinned records in rpc-pinned.json entries are replaced in place by their
    # re-reads (tools/apply_rpc_controller_reads_20261202.py; same id, the same 43 keys in the same order, rpc_observed):
    # harvest-finance-control-plane (governance() Safe 2-of-3, Ethereum #26,544,816) and spark-usdc-vault-base-control-plane (its
    # curator() and guardian() Safes, Base #65,261,872). Against BASE that adds exactly: harvest-finance's quorum slice (CTRL02_SLICES;
    # spark-usdc-vault-base is a quick-batch protocol with no BASE slice), harvest-finance's page and card, and its feed item's block,
    # hash and main post (CTRL02_FEED_FIELDS; the item keeps its feedId; its rosette follows its scorecard like every item).
    # spark-usdc-vault-base's card is redrawn with the quick batch's.
    CTRL02_SLICES = {"harvest-finance:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"}}
    CTRL02_PAGES = {"harvest-finance"}
    CTRL02_CARDS = {"harvest-finance"}
    CTRL02_RPC = {"harvest-finance-control-plane": {"block_hash", "block_number", "call_signature", "controller_address", "controller_kind",
                                                     "extra_calls", "onchain_observed", "repro_calldata", "safe_quorum", "selector_or_slot"}}
    CTRL02_FEED = "finding:harvest-finance:rpc-ethereum-26458556:rpc_observed"
    CTRL02_FEED_FIELDS = {"blockHash", "mainPostText", "pinnedBlock"}
    # 3 Dec 2026 (F3, REQ-2026-600f33ba): 3F's second RPC-pinned record, the one that compares the protocol's documentation with the
    # chain (tools/apply_rpc_record_3f_20261203.py: 3f-pm-owner-steakhouse-safe-quorum-rpc-20261202, parameter_delta, Ethereum
    # #26,545,835), is inserted after its factory record (which stays as it was). Against BASE that adds exactly: 3F's timelock and quorum
    # slices (the new record's evidence) and its parity slice (Delta), 3F's page and card, and its feed item, which takes the new
    # record's kind (rpc_observed -> adverse_delta) and so a new feedId, keeping its priority. The footer's catalogue line names the 135
    # RPC-pinned protocols as such (134 of them are Observed now): FOOTER_NOUN_MOVE, once per page.
    F3_SLICES = {"3f:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                 "3f:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                 "3f:parity": {"state", "value"}}
    F3_PAGES = {"3f"}
    F3_CARDS = {"3f"}
    F3_RPC = "3f-pm-owner-steakhouse-safe-quorum-rpc-20261202"
    F3_FEED = ("finding:3f:rpc-ethereum-26458556:rpc_observed", "finding:3f:rpc-ethereum-26545835:adverse_delta")
    FOOTER_NOUN_MOVE = ("324 protocols (189 Base-EAS attested + 135 Observed)", "324 protocols (189 Base-EAS attested + 135 RPC-pinned)")
    # 4 Dec 2026 (DEC04): 34 more RPC-pinned records that compare the documentation with the chain (tools/staged/
    # rpc-compared-records-20261203.json, written by tools/apply_rpc_records_compared_20261204.py after each protocol's earlier records;
    # 3F's second record of the master file is F3_RPC, already in BASE + F3). 33 Observed protocols move: 5 to Delta (parameter_delta:
    # concentrator, k3-capital, linea-rollup, nftx, smardex-usdn), 28 to Aligned (aligned_baseline; 3F's own aligned_baseline record
    # moves none of its slices). Against BASE that adds exactly: the 67 slices below (DEC04_SLICES) of the 28 protocols published at BASE
    # (the other five are quick-batch protocols with no BASE slice): each parity slice goes from uncompared to Aligned (g) or Delta (a),
    # and every moved evidence cites the protocol's own master record; their 33 pages and cards; and the 28 BASE feed items, each under a
    # new feedId (the new kind and the new record's block) at its priority (DEC04_FEED); the five quick-batch items move kind too.
    DEC04_SLICES = {"anemoy-capital:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "anemoy-capital:parity": {"state", "value"},
                  "arkis:upgrade": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "arkis:timelock": {"evidence", "evidenceRecordId", "evidenceCaption"},
                  "arkis:emergency": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "arkis:parity": {"state", "value"},
                  "baseline-protocol:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "baseline-protocol:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "baseline-protocol:parity": {"state", "value"},
                  "concentrator:upgrade": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "concentrator:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "concentrator:parity": {"state", "value"},
                  "derivadex:parity": {"state", "value"},
                  "drakewell-usddw:parity": {"state", "value"},
                  "extra-finance-base:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "extra-finance-base:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "extra-finance-base:parity": {"state", "value"},
                  "hyperlane:upgrade": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "hyperlane:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "hyperlane:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "hyperlane:parity": {"state", "value"},
                  "juicebox-v1:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "juicebox-v1:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "juicebox-v1:parity": {"state", "value"},
                  "k3-capital:upgrade": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "k3-capital:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "k3-capital:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "k3-capital:parity": {"state", "value"},
                  "metronome-synth:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "metronome-synth:parity": {"state", "value"},
                  "monolith-market:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "monolith-market:parity": {"state", "value"},
                  "morph-bridge:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "morph-bridge:parity": {"state", "value"},
                  "nftx:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "nftx:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "nftx:parity": {"state", "value"},
                  "nucleus:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "nucleus:parity": {"state", "value"},
                  "quickswap-v4:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "quickswap-v4:parity": {"state", "value"},
                  "reflexer:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "reflexer:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "reflexer:parity": {"state", "value"},
                  "ribbon:upgrade": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "ribbon:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "ribbon:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "ribbon:parity": {"state", "value"},
                  "ring-few:parity": {"state", "value"},
                  "saturn:emergency": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "saturn:parity": {"state", "value"},
                  "smardex-usdn:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "smardex-usdn:parity": {"state", "value"},
                  "starknet-bridge:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "starknet-bridge:parity": {"state", "value"},
                  "supernova-cl:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "supernova-cl:parity": {"state", "value"},
                  "theo-network-thusd:upgrade": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "theo-network-thusd:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "theo-network-thusd:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "theo-network-thusd:parity": {"state", "value"},
                  "usdt0:parity": {"state", "value"},
                  "wildcat-protocol:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "wildcat-protocol:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                  "wildcat-protocol:parity": {"state", "value"},
                  "world-chain-bridge:parity": {"state", "value"},
                  "yieldfi:parity": {"state", "value"}}
    DEC04_PAGES = {"anemoy-capital", "arbitrum-canonical-bridge", "arkis", "baseline-protocol", "concentrator", "derivadex",
                 "drakewell-usddw", "extra-finance-base", "gauntlet-usdc-prime-base", "hyperlane", "juicebox-v1", "k3-capital",
                 "linea-rollup", "metronome-synth", "monolith-market", "morph-bridge", "nftx", "nucleus", "quickswap-v4", "reflexer",
                 "ribbon", "ring-few", "saturn", "smardex-usdn", "starknet-bridge", "sui-canonical-bridge", "supernova-cl",
                 "theo-network-thusd", "unichain-canonical-bridge", "usdt0", "wildcat-protocol", "world-chain-bridge", "yieldfi"}
    DEC04_CARDS = DEC04_PAGES
    DEC04_FEED = {"finding:anemoy-capital:rpc-ethereum-26458556:rpc_observed": "finding:anemoy-capital:rpc-ethereum-26545612:aligned_baseline",
                "finding:arkis:rpc-ethereum-26458556:rpc_observed": "finding:arkis:rpc-ethereum-26547942:aligned_baseline",
                "finding:baseline-protocol:rpc-ethereum-26458556:rpc_observed": "finding:baseline-protocol:rpc-ethereum-26547942:aligned_baseline",
                "finding:concentrator:rpc-ethereum-26458556:rpc_observed": "finding:concentrator:rpc-ethereum-26545612:adverse_delta",
                "finding:derivadex:rpc-ethereum-26458556:rpc_observed": "finding:derivadex:rpc-ethereum-26547942:aligned_baseline",
                "finding:drakewell-usddw:rpc-ethereum-26458556:rpc_observed": "finding:drakewell-usddw:rpc-ethereum-26545612:aligned_baseline",
                "finding:extra-finance-base:rpc-base-60070202:rpc_observed": "finding:extra-finance-base:rpc-base-65327002:aligned_baseline",
                "finding:hyperlane:rpc-ethereum-26458556:rpc_observed": "finding:hyperlane:rpc-ethereum-26545229:aligned_baseline",
                "finding:juicebox-v1:rpc-ethereum-26458556:rpc_observed": "finding:juicebox-v1:rpc-ethereum-26545835:aligned_baseline",
                "finding:k3-capital:rpc-ethereum-26458556:rpc_observed": "finding:k3-capital:rpc-ethereum-26545229:adverse_delta",
                "finding:metronome-synth:rpc-ethereum-26458556:rpc_observed": "finding:metronome-synth:rpc-ethereum-26545835:aligned_baseline",
                "finding:monolith-market:rpc-ethereum-26458556:rpc_observed": "finding:monolith-market:rpc-ethereum-26545835:aligned_baseline",
                "finding:morph-bridge:rpc-ethereum-26458556:rpc_observed": "finding:morph-bridge:rpc-ethereum-26545835:aligned_baseline",
                "finding:nftx:rpc-ethereum-26458556:rpc_observed": "finding:nftx:rpc-ethereum-26547942:adverse_delta",
                "finding:nucleus:rpc-ethereum-26458556:rpc_observed": "finding:nucleus:rpc-ethereum-26545835:aligned_baseline",
                "finding:quickswap-v4:rpc-base-60070202:rpc_observed": "finding:quickswap-v4:rpc-base-65450093:aligned_baseline",
                "finding:reflexer:rpc-ethereum-26458556:rpc_observed": "finding:reflexer:rpc-ethereum-26547942:aligned_baseline",
                "finding:ribbon:rpc-ethereum-26458556:rpc_observed": "finding:ribbon:rpc-ethereum-26547942:aligned_baseline",
                "finding:ring-few:rpc-ethereum-26458556:rpc_observed": "finding:ring-few:rpc-ethereum-26545612:aligned_baseline",
                "finding:saturn:rpc-ethereum-26458556:rpc_observed": "finding:saturn:rpc-ethereum-26545229:aligned_baseline",
                "finding:smardex-usdn:rpc-ethereum-26458556:rpc_observed": "finding:smardex-usdn:rpc-ethereum-26547942:adverse_delta",
                "finding:starknet-bridge:rpc-ethereum-26458556:rpc_observed": "finding:starknet-bridge:rpc-ethereum-26545612:aligned_baseline",
                "finding:supernova-cl:rpc-ethereum-26458556:rpc_observed": "finding:supernova-cl:rpc-ethereum-26547942:aligned_baseline",
                "finding:theo-network-thusd:rpc-ethereum-26458556:rpc_observed": "finding:theo-network-thusd:rpc-ethereum-26545229:aligned_baseline",
                "finding:usdt0:rpc-ethereum-26458556:rpc_observed": "finding:usdt0:rpc-ethereum-26545229:aligned_baseline",
                "finding:wildcat-protocol:rpc-ethereum-26458556:rpc_observed": "finding:wildcat-protocol:rpc-ethereum-26545835:aligned_baseline",
                "finding:world-chain-bridge:rpc-ethereum-26458556:rpc_observed": "finding:world-chain-bridge:rpc-ethereum-26545229:aligned_baseline",
                "finding:yieldfi:rpc-ethereum-26458556:rpc_observed": "finding:yieldfi:rpc-ethereum-26545835:aligned_baseline"}
    # 4 Dec 2026 (DEC04A): 19 reviewed RPC-pinned records of 18 EAS-attested protocols (tools/staged/rpc-attested-records-20261204.json,
    # written into rpc-pinned.json records_in_attested_protocols by tools/apply_rpc_records_attested_20261204.py). Ten protocols move
    # status (euler-v2-evk and ipor-fusion Aligned -> Delta; hakka-finance, infinifi, odyssey-finance, taiko-bridge, whales-market and
    # yo-protocol Unresolved -> Delta; yearn-v3 Changed recently -> Delta; tori-finance Docs updated -> Aligned) and eight keep theirs on
    # a newer reading (compound-v3-base, compound-v3-comet, ether-fi-core-eeth-weeth, kelp-dao-rseth, layerzero-v2,
    # lido-steth-dual-governance, lombard-lbtc, umia). Eight attested records are superseded by a re-read of the same surface (seven
    # still_delta, Tori's closed_in_docs), ether.fi's queued-operation record by the record that finds it executed. Against BASE that adds
    # exactly: the 25 slices below (DEC04A_SLICES), every moved evidence citing one of the protocol's 19 records; on 8 reference slices
    # (DEC04A_REF) the superseded record the reference cites gives way to its successor (state and value as the reference); the 18 pages
    # and cards; and the 18 feed items, each citing its RPC-pinned record (no sprint, no Base EAS UID) at its priority, under a new feedId
    # where the kind moves (DEC04A_FEED). euler-v2-evk's re-read reads two Safes its Sprint 18 record names (the Timelock proposer Safe
    # 4-of-7, the Unpause Safe 2-of-3 without PAUSE_GUARDIAN_ROLE): its emergency slice is one of the 26 (it cites the re-read, the
    # Sprint 18 record beside it), and its quorum slice (a reference slice, DEC04A_REREAD) gives the reference's 4-of-8 and 2-of-6
    # readings of those Safes way to the re-read's, the state as the reference, the Sprint 18 record cited beside it.
    DEC04A_SLICES = {"compound-v3-base:emergency": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "compound-v3-base:quorum": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "compound-v3-comet:emergency": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "compound-v3-comet:quorum": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "ether-fi-core-eeth-weeth:quorum": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "euler-v2-evk:emergency": {"value", "evidence", "evidenceRecordId", "evidenceCaption", "additionalEvidenceRecordIds"},
                     "euler-v2-evk:parity": {"state", "value"},
                     "hakka-finance:parity": {"state", "value"},
                     "hakka-finance:quorum": {"evidence", "evidenceRecordId", "evidenceCaption"},
                     "infinifi:parity": {"state", "value"},
                     "infinifi:quorum": {"evidence", "evidenceRecordId", "evidenceCaption"},
                     "ipor-fusion:parity": {"state", "value"},
                     "kelp-dao-rseth:quorum": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "odyssey-finance:parity": {"state", "value"},
                     "odyssey-finance:quorum": {"evidence", "evidenceRecordId", "evidenceCaption"},
                     "taiko-bridge:parity": {"state", "value"},
                     "tori-finance:parity": {"state", "value"},
                     "tori-finance:quorum": {"evidence", "evidenceRecordId", "evidenceCaption"},
                     "tori-finance:timelock": {"evidence", "evidenceRecordId", "evidenceCaption"},
                     "whales-market:parity": {"state", "value"},
                     "whales-market:timelock": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "whales-market:upgrade": {"state", "value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "yearn-v3:parity": {"state", "value"},
                     "yo-protocol:parity": {"state", "value"},
                     "yo-protocol:quorum": {"evidence", "evidenceRecordId", "evidenceCaption"},
                     "yo-protocol:timelock": {"evidence", "evidenceRecordId", "evidenceCaption"}}
    DEC04A_REREAD = {"euler-v2-evk:quorum"}
    DEC04A_REF = {"infinifi:emergency", "odyssey-finance:emergency", "odyssey-finance:timelock", "odyssey-finance:upgrade", "taiko-bridge:quorum",
                  "taiko-bridge:timelock", "taiko-bridge:upgrade", "tori-finance:upgrade"}
    DEC04A_PAGES = {"compound-v3-base", "compound-v3-comet", "ether-fi-core-eeth-weeth", "euler-v2-evk", "hakka-finance", "infinifi", "ipor-fusion",
                    "kelp-dao-rseth", "layerzero-v2", "lido-steth-dual-governance", "lombard-lbtc", "odyssey-finance", "taiko-bridge", "tori-finance",
                    "umia", "whales-market", "yearn-v3", "yo-protocol"}
    DEC04A_CARDS = DEC04A_PAGES
    # a radar item's rosette is its protocol's: the radar cards of ether-fi-core-eeth-weeth (signers: not determined -> strong) and yearn-v3
    # (docs vs chain: not determined -> weak) are redrawn; compound-v3-comet's radar rosette moves values only (its card is not redrawn)
    DEC04A_RADAR_CARDS = {"radar-244e3f6c", "radar-2a14e386"}
    DEC04A_FEED = {"finding:euler-v2-evk:S18:aligned_baseline": "finding:euler-v2-evk:S18:adverse_delta",
                   "finding:hakka-finance:S34:unresolved_scope": "finding:hakka-finance:S34:adverse_delta",
                   "finding:infinifi:S30:unresolved_scope": "finding:infinifi:S30:adverse_delta",
                   "finding:ipor-fusion:S26:aligned_baseline": "finding:ipor-fusion:S26:adverse_delta",
                   "finding:odyssey-finance:S37:unresolved_scope": "finding:odyssey-finance:S37:adverse_delta",
                   "finding:taiko-bridge:S34:unresolved_scope": "finding:taiko-bridge:S34:adverse_delta",
                   "finding:tori-finance:S32:docs_updated": "finding:tori-finance:S32:aligned_baseline",
                   "finding:whales-market:S28:unresolved_scope": "finding:whales-market:S28:adverse_delta",
                   "finding:yearn-v3:S28:recent_change": "finding:yearn-v3:S28:adverse_delta",
                   "finding:yo-protocol:S22:unresolved_scope": "finding:yo-protocol:S22:adverse_delta"}
    DEC04A_FEED_FIELDS = {"feedId", "kind", "recordId", "sprint", "easUid", "attestationUrl", "pinnedBlock", "blockHash", "summaryShort", "docsSay",
                          "chainSays", "mainPostText", "replyPostText"}
    # 4 Dec 2026 (DEC04B): Lagoon's RPC-pinned record of 4 December 2026 (tools/staged/rpc-records-lagoon-3f-20261204.json, under
    # rpc-pinned.json records_in_attested_protocols) reads its Sprint 29 record's surface again against the documentation of the day and
    # supersedes it (still_delta): lagoon moves Unresolved -> Delta. Against BASE that adds exactly the 4 slices below, each moved
    # evidence citing the new record; its page and card; and its feed item, under a new feedId (unresolved_scope -> adverse_delta) at its
    # priority. 3F's REPAYER Safe record (the same file, under entries) adds a second open Delta record to 3F and moves none of its slices
    # (3F's lead record, the STEAKHOUSE Safe's, stays: F3). The quorum value moves too: the owner Safe's 1 enabled module is not resolved,
    # so the fact states the 3-of-6 Safe and leaves a role holder open (no fewest-signers minimum, as stake-dao and metric-v1).
    DEC04B_SLICES = {"lagoon:parity": {"state", "value"},
                     "lagoon:quorum": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "lagoon:timelock": {"value", "evidence", "evidenceRecordId", "evidenceCaption"},
                     "lagoon:upgrade": {"value", "evidence", "evidenceRecordId", "evidenceCaption"}}
    DEC04B_RPC = "lagoon-vault-beacon-upgrade-delay-rpc-20261204"
    DEC04B_PAGES = {"lagoon"}
    DEC04B_FEED = {"finding:lagoon:S29:unresolved_scope": "finding:lagoon:S29:adverse_delta"}
    # 6 Dec 2026 (DEC06, REQ-2026-bcab1290: a report from outside of 5 December 2026): Concrete stays Unresolved at its pinned block; the
    # documentation read on 5 December 2026 and the re-check of 6 December 2026 (finalized Ethereum blocks 26,567,315 and 26,567,410, two
    # RPC providers) are recorded in the wording of its lead record concrete-vault-owner-safe-1of2-s20 (its Unresolved entry:
    # explanatorySentence and recordOverrides; status, pinnedBlock, headline and summaryShort unchanged), as REQ30 records Seamless's.
    # Against BASE that adds exactly: Concrete's page and the record's two wording fields in index.json (DEC06_RECORDS) with its scope in
    # its wording override. No factor slice, card or feed item moves.
    DEC06_PAGES = {"concrete"}
    DEC06_RECORDS = {"concrete-vault-owner-safe-1of2-s20": {"documented_reference", "onchain_observed"}}
    # 9 Dec 2026 (DEC09, REQ-2026-401647eb: a report from outside of 9 December 2026): StableHodl stays Observed; its RPC-pinned record
    # stablehodl-control-plane is read again in place at finalized Ethereum block 26,590,521 (tools/apply_rpc_reread_stablehodl_20261209.py;
    # same id, the same 43 keys in the same order, rpc_observed; DEC09_RPC). Against BASE that adds exactly: StableHodl's upgrade slice's
    # evidence and caption (DEC09_SLICES; its state and value stay), its page, its card (it prints the block) and its feed item's block,
    # hash and main post (DEC09_FEED_FIELDS; the item keeps its feedId and priority, and its rosette follows its scorecard like every item).
    # 9 Dec 2026, later: the slice's value moves too, through a scoped label override (labelOverrides.factorOverrides['stablehodl'],
    # the wording only): it says what the record read again shows, so "not in the published records" is gone from it; its state stays
    DEC09_SLICES = {"stablehodl:upgrade": {"evidence", "evidenceCaption", "value"}}
    DEC09_UPGRADE = ("Upgradeable; one Admin-wallet call (ADMIN_ROLE), no queued step at block 26,590,521 (off-chain MPC unverifiable on "
                     "chain)")
    DEC09_PAGES = {"stablehodl"}
    DEC09_CARDS = {"stablehodl"}
    DEC09_RPC = {"stablehodl-control-plane": {"block_hash", "block_number", "docs_url", "documented_reference", "onchain_observed"}}
    DEC09_FEED = "finding:stablehodl:rpc-ethereum-26458556:rpc_observed"
    DEC09_FEED_FIELDS = {"blockHash", "mainPostText", "pinnedBlock"}

    @staticmethod
    def _dec04a_records():
        """slug -> ids of its DEC04A records (the staged file of 4 December 2026)"""
        out = {}
        for e in _load(os.path.join(ROOT, "tools", "staged", "rpc-attested-records-20261204.json"), encoding="utf-8")["entries"]:
            out.setdefault(e["slug"], set()).add(e["id"])
        return out

    @staticmethod
    def _unheaded(b):
        """a protocol page without its 2 Dec 2026 status header: the header's style block in <head>, the <dl class="status-head">
        after the <h1> and the page's /protocols/<slug>.json download, last in the JSON-LD distribution, each exactly once; and
        without its 4 Dec 2026 <link rel="alternate" type="application/json"> to that JSON (tools/test_json_alternate_link.py)"""
        b, j = re.subn(rb'\n<link rel="alternate" type="application/json" href="\.\./[a-z0-9-]+\.json">', b"", b)
        assert j == 1, j
        b, k = re.subn(re.escape(b"\n" + BS.STATUS_HEAD_CSS.encode("utf-8")), b"", b)
        b, m = re.subn(rb', \{"@type": "DataDownload", "contentUrl": "https://pacta\.wtf/protocols/[a-z0-9-]+\.json", "encodingFormat": "application/json"\}\]', b"]", b)
        b, n = re.subn(rb'\n<dl class="status-head" id="status" data-status="[a-z_]+" data-status-record="[^"]+">.*?</dl>(?=\n<p class="lede">)', b"", b, flags=re.S)
        assert (k, n, m) == (1, 1, 1), (k, n, m)
        return b

    @staticmethod
    def _unstamp(b):
        return re.sub(rb"((?:app\.js|styles\.css)\?v=)[0-9a-f]{8}\b", rb"\1", b)

    @staticmethod
    def _unlinked(b):
        """a record page without what the pages for assistants add to it: the links block under its lede (tools/fact_pages.py
        record_links) and the footer's Guides and lists column (build_site.footer from fact_pages.FOOTER_GUIDES; its grid class with it),
        each exactly once"""
        b, k = re.subn(rb'\n<nav class="fact-links" aria-label="Lists this record is on" data-fact-links>.*?</nav>(?=</header>)', b"", b, count=1)
        b, n = re.subn(rb'<div class="ftr-grid ftr-cols5">', b'<div class="ftr-grid">', b)
        b, m = re.subn(rb'<div><h2>Guides and lists</h2><ul>(?:<li><a href="[^"]*">[^<]*</a></li>){10}</ul></div>(?=<div><h2>Company</h2>)', b"", b)
        assert (k, n, m) == (1, 1, 1), (k, n, m)
        return b

    @classmethod
    def _git(cls, path, binary=False, rev=None):
        rev = rev or cls.BASE
        r = subprocess.run(["git", "-c", "safe.directory=*", "-C", ROOT, "show", f"{rev}:{path}"], capture_output=True)
        if r.returncode:
            raise unittest.SkipTest(f"base commit {rev[:8]} not available")
        return r.stdout if binary else r.stdout.decode("utf-8")

    def _watch_page(self, b, slug):
        """a BASE protocol page (bytes) with the /watch/ commit's WATCH_PAGE_MOVES applied"""
        t = b.decode("utf-8")
        for a, c, n in self.WATCH_PAGE_MOVES:
            self.assertEqual(t.count(a), n, (slug, a[:60]))
            t = t.replace(a, c.format(name=html.escape(CARDS[slug]["name"]), slug=slug))
        # the quick batch moves the footer's catalogue line (316 -> 324 protocols, 127 -> 135 Observed) on every page
        self.assertGreaterEqual(t.count(self.QB_COUNT_MOVE[0]), 1, slug)
        t = t.replace(*self.QB_COUNT_MOVE)
        # 3 Dec 2026 (F3): ... and names the 135 RPC-pinned protocols as such, once per page
        self.assertEqual(t.count(self.FOOTER_NOUN_MOVE[0]), 1, slug)
        t = t.replace(*self.FOOTER_NOUN_MOVE)
        # MCP 0.1.9 (2 Dec 2026): the direct Workers origin leaves every page's CSP connect-src, once per page
        self.assertEqual(t.count(self.CSP_WORKERS_MOVE[0]), 1, slug)
        t = t.replace(*self.CSP_WORKERS_MOVE)
        # ... and the live check's MCP tab calls the listed verdict tool (the earlier name still answers), once per page
        self.assertEqual(t.count(self.MCP_TAB_MOVE[0]), 1, slug)
        t = t.replace(*self.MCP_TAB_MOVE)
        return t.encode("utf-8")

    QB_COUNT_MOVE = ("316 protocols (189 Base-EAS attested + 127 Observed)", "324 protocols (189 Base-EAS attested + 135 Observed)")
    CSP_WORKERS_MOVE = (" https://pacta.fractalneurons.com https://pacta-x402.pacta.workers.dev https://", " https://pacta.fractalneurons.com https://")
    MCP_TAB_MOVE = ("pacta_check_preflight({&quot;", "pacta_get_verdict({&quot;")

    # P2-GT123-01 (the free re-check after a fix): the maintainer card's left half is the free re-check (the card's one solid button,
    # tier=community) and its right half the dossier alone; a neutral page's issuer callout offers the free re-check next to the dossier;
    # the What differs pointer, the badge's free link and both self-correction sentences name the re-check without any price; an Aligned
    # page's dossier is scoped to a pre-launch or multi-contract suite and links the free re-check. Each move exactly as often as the
    # page's own markers say (maintainer card, issuer callout, dossier callout, pointer, badge link). Nothing else on a clean page moved.
    RC_SELF = ("Pacta corrects its own errors immediately and for free, without requiring any protocol change or paid re-check.",
               "Pacta corrects its own errors immediately and for free, without requiring any protocol change or re-check request.")
    RC_CLR_SELF = tuple("Pacta corrects its own scoping errors or overstatements immediately and free of charge, without requiring any "
                        f"protocol change or {x}; otherwise a verified Delta changes only when the onchain state or the public "
                        "documentation changes and aligns at a new finalized block." for x in ("paid re-check", "re-check request"))
    RC_CARD = ("Re-check after a fix — Free. A protocol changed its contracts or its documents after our reading? Ask for a re-check. "
               "We read the chain and the documents again and publish what we find, whatever it says. Nobody pays to change what we say about them.")
    RC_TWO_PATHS = ("<p>Two paths, both public. Merged public docs or on-chain fixes join the free re-scan queue (unscheduled, typically 6–8 weeks); "
                    "anyone can submit it. A Custom Control-Plane Dossier",
                    "<p>Two paths, both public. After a fix, anyone can ask for a free re-check: we read the chain and the documents again and "
                    "publish what we find, whatever it says. A Custom Control-Plane Dossier")
    RC_FREE_BTN = (r'(<a data-slot="button" data-variant="outline" href="\.\./\.\./request/\?tier=community&amp;protocol={slug}(?:&amp;forum=[^"]*)?" '
                   r'data-cta="free_notify">)Submit updated docs(</a>)')

    def _recheck_page(self, b, slug):
        """a clean protocol page (bytes, BASE + the moves above) with the P2-GT123-01 re-check moves applied"""
        t = b.decode("utf-8")
        maint, dossier, issuer = 'id="seal-cta"' in t, 'id="issuer-dossier"' in t, 'id="issuer-clearance"' in t
        n = html.escape(CARDS[slug]["name"])
        self.assertEqual(BS.RECHECK_CARD, self.RC_CARD)
        self.assertEqual((BS.SELF_CORRECTION, BS.CLEARANCE_SELF_CORRECTION), (self.RC_SELF[1], self.RC_CLR_SELF[1]))
        for old, new, k in (
                (f'<h2>Ask for re-verification or scan exposure</h2><p>Ask for a re-verification of {n} by arrangement, or scan any wallet '
                 f'holding {n}. {html.escape(BS.SEAL_GUARANTEE, quote=False)}</p><div class="convert-cta"><a data-slot="button" data-variant="default" '
                 f'href="../../request/?tier=clearance&amp;protocol={slug}" data-cta="reverify_request">Ask about re-verification</a>',
                 f'<h2>Re-check after a fix, or scan exposure</h2><p>{self.RC_CARD} You can also scan any wallet holding {n}.</p><div class="convert-cta">'
                 f'<a data-slot="button" data-variant="default" href="../../request/?tier=community&amp;protocol={slug}" data-cta="reverify_request">'
                 'Request a re-check</a>', int(maint)),
                (self.RC_TWO_PATHS[0], "<p>A Custom Control-Plane Dossier" if maint else self.RC_TWO_PATHS[1], int(issuer)),
                (re.compile(self.RC_FREE_BTN.replace("{slug}", re.escape(slug))), "" if maint else r"\1Request a re-check\2", int(issuer)),
                (self.RC_CLR_SELF[0], self.RC_CLR_SELF[1], int(issuer)),
                (self.RC_SELF[0], self.RC_SELF[1], t.count(self.RC_SELF[0])),
                ('data-cta="seal_wd">Submit it to the free doc-update queue (typically 6–8 weeks)', 'data-cta="seal_wd">Ask for a free re-check',
                 t.count('data-cta="seal_wd"')),
                ('data-cta="badge_free_notify">Submit updated docs <span', 'data-cta="badge_free_notify">Request a re-check <span',
                 t.count('data-cta="badge_free_notify"')),
                ("<p>A custom control-plane dossier (by arrangement, pacta@dri.network) re-reads your control plane after governance proposals, signer "
                 "rotations and timelock upgrades. A dossier",
                 "<p>A custom control-plane dossier (by arrangement, pacta@dri.network) covers a pre-launch or multi-contract suite: proxies, Safes, "
                 "governors and timelocks, reconciled with your docs. Changed your contracts or documents after our reading? "
                 f'<a href="../../request/?tier=community&amp;protocol={slug}" data-cta="dossier_recheck">A re-check is free</a>. A dossier', int(dossier))):
            if isinstance(old, re.Pattern):
                t, got = old.subn(new, t)
            else:
                got, t = t.count(old), t.replace(old, new)
            self.assertEqual(got, k, (slug, str(old)[:60]))
        self.assertNotIn("paid re-check", t, slug)
        return t.encode("utf-8")

    @classmethod
    def setUpClass(cls):
        base = json.loads(cls._git("docs/api/v1/scorecards.json"))["protocols"]
        cls.B = {(p["slug"], f["key"]): f for p in base for f in p["factors"]}
        cls.base_slugs = {p["slug"] for p in base}
        # protocols published after the base commit (25 November 2026 quick batch: 8 RPC-pinned Observed records) have no base slice
        cls.N = {(s, f["key"]): f for s, c in CARDS.items() for f in c["factors"] if s in cls.base_slugs}
        cls.changed = {f"{s}:{k}" for (s, k) in cls.N if cls.N[(s, k)] != cls.B[(s, k)]}
        cls.pages = {e["slug"] for e in cls.EXP.values()}

    def test_only_the_quick_batch_protocols_are_new(self):
        self.assertEqual(set(CARDS) - self.base_slugs, QUICK_BATCH_SLUGS)
        # 4 Dec 2026 (DEC04): five of them gain a compared RPC-pinned record (linea-rollup Delta, four Aligned); the other three stay Observed
        self.assertEqual({s: CARDS[s]["grade"] for s in QUICK_BATCH_SLUGS & self.DEC04_PAGES},
                         {"arbitrum-canonical-bridge": "aligned", "gauntlet-usdc-prime-base": "aligned", "linea-rollup": "delta",
                          "sui-canonical-bridge": "aligned", "unichain-canonical-bridge": "aligned"})
        self.assertTrue(all(CARDS[s]["grade"] == "observed" for s in QUICK_BATCH_SLUGS - self.DEC04_PAGES))

    def test_exactly_the_130_slices_change(self):
        self.assertEqual(len(self.N), 1580)
        self.assertEqual(set(self.B), set(self.N))
        self.assertEqual(self.changed, set(self.EXP) | set(self.A40_SLICES) | set(self.REQ30_SLICES) | set(self.DEC02_SLICES) | set(self.CTRL02_SLICES)
                         | set(self.F3_SLICES) | set(self.DEC04_SLICES) | set(self.DEC04A_SLICES) | set(self.DEC04B_SLICES)
                         | set(self.DEC09_SLICES))
        # 1 Dec 2026 (REQ30): 1441 -> 1439 unchanged slices, Zama's upgrade and parity
        # 2 Dec 2026 (DEC02): 1439 -> 1436, chainlink-ccip's parity, inverse-finance-firm's timelock and polygon-bridge's quorum (the other
        # two are reference slices)
        # 2 Dec 2026 (CTRL02): 1436 -> 1435, harvest-finance's quorum
        # 3 Dec 2026 (F3): 1435 -> 1432, 3F's timelock, quorum and parity
        # 4 Dec 2026 (DEC04): 1432 -> 1365, the 67 DEC04 slices of 28 protocols
        # 4 Dec 2026 (DEC04A): 1365 -> 1339, the 26 DEC04A slices of 14 protocols (the 8 DEC04A_REF slices and the DEC04A_REREAD slice are
        # reference slices)
        # 4 Dec 2026 (DEC04B): 1339 -> 1335, Lagoon's 4 DEC04B slices
        # 9 Dec 2026 (DEC09): 1335 -> 1334, StableHodl's upgrade (its evidence and caption)
        self.assertEqual((len(self.EXP), len(self.pages), len(self.N) - len(self.changed)), (136, 87, 1334))
        self.assertFalse(set(self.DEC09_SLICES) & (set(self.EXP) | set(self.A40_SLICES) | set(self.REQ30_SLICES) | set(self.DEC02_SLICES)
                                                 | set(self.CTRL02_SLICES) | set(self.F3_SLICES) | set(self.DEC04_SLICES) | set(self.DEC04A_SLICES)
                                                 | set(self.DEC04B_SLICES)))
        for sid, moved in self.DEC09_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
            self.assertEqual((f["state"], f["evidenceRecordId"]), (b["state"], "stablehodl-control-plane"), sid)
            self.assertEqual((b["value"], f["value"]), ("Upgradeable; the delay gating the upgrade path is not in the published records", self.DEC09_UPGRADE), sid)
            self.assertNotIn("not in the published records", f["value"], sid)
            self.assertEqual(CORR.data()["labelOverrides"]["factorOverrides"]["stablehodl"], {"upgrade": self.DEC09_UPGRADE})
            self.assertTrue(f["evidenceCaption"].endswith(" — Ethereum block #26,590,521"), f["evidenceCaption"])
        self.assertFalse(set(self.DEC04B_SLICES) & (set(self.EXP) | set(self.A40_SLICES) | set(self.REQ30_SLICES) | set(self.DEC02_SLICES)
                                                  | set(self.CTRL02_SLICES) | set(self.F3_SLICES) | set(self.DEC04_SLICES) | set(self.DEC04A_SLICES)))
        sup_b = CORR.data()["supersededRecords"]["records"]
        self.assertEqual((sup_b["lagoon-vault-beacon-upgrade-delay-s29"]["by"], sup_b["lagoon-vault-beacon-upgrade-delay-s29"]["reason"]),
                         (self.DEC04B_RPC, "still_delta"))
        for sid, moved in self.DEC04B_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
            if "evidenceRecordId" in moved:
                self.assertEqual((b["evidenceRecordId"], f["evidenceRecordId"]), ("lagoon-vault-beacon-upgrade-delay-s29", self.DEC04B_RPC), sid)
                self.assertTrue(f["evidenceCaption"].endswith(" — Ethereum block #26,558,118"), sid)
            if k == "parity":
                self.assertEqual((b["state"], f["state"]), ("n", "a"), sid)
        self.assertFalse(set(self.DEC04A_SLICES) & (set(self.EXP) | set(self.A40_SLICES) | set(self.REQ30_SLICES) | set(self.DEC02_SLICES)
                                                  | set(self.CTRL02_SLICES) | set(self.F3_SLICES) | set(self.DEC04_SLICES)))
        self.assertTrue(self.DEC04A_REF <= set(self.EXP) and {sid.rsplit(":", 1)[0] for sid in set(self.DEC04A_SLICES) | self.DEC04A_REF} <= self.DEC04A_PAGES)
        recs_ = self._dec04a_records()
        sup_ = CORR.data()["supersededRecords"]["records"]
        for sid, moved in self.DEC04A_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
            if "evidenceRecordId" in moved:
                # one of the protocol's 19 records, or (yo-protocol's quorum) another current record where BASE cited a superseded one
                self.assertNotIn(f["evidenceRecordId"], sup_, sid)
                self.assertTrue(f["evidenceRecordId"] in recs_[s] or b.get("evidenceRecordId") in sup_, sid)
            if k == "parity":
                self.assertEqual(f["state"], "a" if CARDS[s]["grade"] == "delta" else "g", sid)
        for sid in self.DEC04A_REREAD:
            # the re-read's quorums of the two Safes it reads again, the other readings by block, the reference's record cited beside it
            s, k = sid.rsplit(":", 1)
            f, a = self.N[(s, k)], self.EXP[sid]["after"]
            self.assertTrue(sid in self.EXP and a["evidenceRecordId"] not in sup_, sid)
            self.assertEqual((f["state"], f["additionalEvidenceRecordIds"]), (a["state"], [a["evidenceRecordId"]]), sid)
            self.assertIn(f["evidenceRecordId"], recs_[s], sid)
            self.assertEqual(f["value"], "Known role-scoped quorums: 4-of-7 Timelock proposer Safe and 2-of-3 FactoryGovernor Unpause Safe "
                                         "(block #26,544,112); 2-of-3 Timelock canceller Safe (block #26,421,541); 2 PAUSE_GUARDIAN_ROLE "
                                         "members of block #26,421,541 not resolved")
            self.assertTrue(all(x in a["value"] for x in ("4-of-8 Timelock proposer Safe", "2-of-6 pause/unpause Safe")), sid)
            self.assertNotRegex(f["value"] + " " + f["evidenceCaption"], self.FORBIDDEN, sid)
        for sid in self.DEC04A_REF:
            s, k = sid.rsplit(":", 1)
            f, a = self.N[(s, k)], self.EXP[sid]["after"]
            self.assertEqual((f["state"], f["value"]), (a["state"], a["value"]), sid)
            self.assertEqual(sup_[a["evidenceRecordId"]]["by"], f["evidenceRecordId"], sid)
            self.assertTrue(set(f.get("additionalEvidenceRecordIds") or []) <= set(a["additionalEvidenceRecordIds"]), sid)
            self.assertFalse(set(f.get("additionalEvidenceRecordIds") or []) & set(sup_), sid)
        self.assertFalse(set(self.DEC04_SLICES) & (set(self.EXP) | set(self.A40_SLICES) | set(self.REQ30_SLICES) | set(self.DEC02_SLICES)
                                                 | set(self.CTRL02_SLICES) | set(self.F3_SLICES)))
        rid_ = {}
        for e in _load(os.path.join(ROOT, "tools", "staged", "rpc-compared-records-20261203.json"), encoding="utf-8")["entries"]:
            rid_.setdefault(e["slug"], set()).add(e["id"])
        self.assertEqual({sid.rsplit(":", 1)[0] for sid in self.DEC04_SLICES}, self.DEC04_PAGES - QUICK_BATCH_SLUGS)
        for sid, moved in self.DEC04_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
            if "evidenceRecordId" in moved:
                self.assertIn(f["evidenceRecordId"], rid_[s], sid)
            if k == "parity":
                self.assertEqual((b["state"], f["state"]), ("u", "a" if CARDS[s]["grade"] == "delta" else "g"), sid)
        self.assertFalse(set(self.F3_SLICES) & (set(self.EXP) | set(self.A40_SLICES) | set(self.REQ30_SLICES) | set(self.DEC02_SLICES)
                                                | set(self.CTRL02_SLICES)))
        for sid, moved in self.F3_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
        got = {k: (self.B[("3f", k)]["state"], self.N[("3f", k)]["state"], self.N[("3f", k)]["value"]) for k in ("timelock", "quorum", "parity")}
        self.assertEqual(got, {"timelock": ("n", "a", "No enforced delay on at least one sampled control surface (0s)"),
                               "quorum": ("n", "b", "Lowest controlling quorum: 2-of-3"),
                               "parity": ("u", "a", "Documentation differs from the chain (parameter delta)")})
        for k in ("timelock", "quorum"):
            self.assertEqual(self.N[("3f", k)]["evidenceRecordId"], self.F3_RPC, k)
            self.assertTrue(self.N[("3f", k)]["evidenceCaption"].endswith(" — Ethereum block #26,545,835"), k)
        self.assertFalse(set(self.CTRL02_SLICES) & (set(self.EXP) | set(self.A40_SLICES) | set(self.REQ30_SLICES) | set(self.DEC02_SLICES)))
        for sid, moved in self.CTRL02_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
        hq = self.N[("harvest-finance", "quorum")]
        self.assertEqual((self.B[("harvest-finance", "quorum")]["state"], hq["state"], hq["value"], hq["evidenceRecordId"]),
                         ("n", "b", "Lowest controlling quorum: 2-of-3", "harvest-finance-control-plane"))
        self.assertTrue(hq["evidenceCaption"].endswith(" — Ethereum block #26,544,816"), hq["evidenceCaption"])
        self.assertEqual(set(self.DEC02_SLICES) & set(self.EXP), self.DEC02_REF)
        sup = CORR.data()["supersededRecords"]["records"]
        for sid, moved in self.DEC02_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
            self.assertNotIn(f.get("evidenceRecordId"), sup, sid)
            self.assertFalse(set(f.get("additionalEvidenceRecordIds") or []) & set(sup), sid)
            if sid in self.DEC02_REF:                            # the reference cites the superseded record; the factor cites its successor
                self.assertIn(self.EXP[sid]["after"]["evidenceRecordId"], sup, sid)
        q, p = self.N[("chainlink-ccip", "quorum")], self.N[("chainlink-ccip", "parity")]
        self.assertEqual((q["state"], q["evidenceRecordId"], p["state"], p["value"]),
                         ("n", self.DEC02_RPC[0], "g", "Chain matches or is stronger than the documentation"))
        self.assertTrue(q["evidenceCaption"].endswith(" — Ethereum block #26,541,944"), q["evidenceCaption"])
        e = self.N[("inverse-finance-firm", "emergency")]
        self.assertEqual((e["state"], e["evidenceRecordId"], e.get("additionalEvidenceRecordIds")), ("n", "inverse-firm-policy-safe-3of6-s30", None))
        self.assertIn("3-of-6 at block #26,449,594", e["value"])
        # polygon-bridge's quorum: the mapping Safe's 4 of 12 at the 2 Dec read (it came from the Safe's Sprint 30 controller fact, 4 of 13)
        pq, bq = self.N[("polygon-bridge", "quorum")], self.B[("polygon-bridge", "quorum")]
        self.assertEqual((bq["state"], bq["value"], bq["evidence"]), ("g", "Lowest controlling quorum: 4-of-13", "controller fact: Safe getThreshold()"))
        self.assertEqual((pq["state"], pq["value"], pq["evidenceRecordId"]), ("g", "Lowest controlling quorum: 4-of-12", self.DEC02_RPC[2]))
        self.assertTrue(pq["evidenceCaption"].endswith(" — Ethereum block #26,541,848"), pq["evidenceCaption"])
        t = self.N[("inverse-finance-firm", "timelock")]
        self.assertEqual((t["state"], t["value"], t["evidenceRecordId"]),
                         (self.B[("inverse-finance-firm", "timelock")]["state"], self.B[("inverse-finance-firm", "timelock")]["value"],
                          "inverse-firm-borrowcontroller-staleness-sentinel"))
        self.assertNotIn("zama-token-not-upgradeable-s33", CORR.data()["labelOverrides"]["recordOverrides"])
        rec = next(e for e in j("api", "v1", "rpc-pinned.json")["records_in_attested_protocols"]["entries"] if e["id"] == self.REQ30_RPC)
        for sid, moved in self.REQ30_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
            if k == "upgrade":
                self.assertEqual((b["state"], f["state"], f["evidenceRecordId"]), ("g", "n", self.REQ30_RPC), sid)
                self.assertTrue(f["value"].startswith("Upgradeable") and f["evidence"].startswith(self.REQ30_RPC + ": "), sid)
                self.assertEqual(f["evidenceCaption"], f"{rec['surface']} — Ethereum block #26,535,283", sid)
            else:
                self.assertEqual((b["state"], f["state"], f["value"]), ("g", "a", "Documentation differs from the chain (parameter delta)"), sid)
        # A40: the parity moves to the standard Unresolved parity; the two captions quote the record's corrected surface
        import scorecard as SC
        surface = CORR.get(self.A40)["recordOverrides"][self.A40_RECORD]["surface"]
        for sid, moved in self.A40_SLICES.items():
            s, k = sid.rsplit(":", 1)
            f, b = self.N[(s, k)], self.B[(s, k)]
            self.assertEqual({x for x in set(f) | set(b) if f.get(x) != b.get(x)}, moved, sid)
            if k == "parity":
                self.assertEqual((b["state"], f["state"], f["value"]), ("a", "n", SC.UNRESOLVED_PARITY), sid)
            else:
                self.assertEqual(f["evidenceCaption"], f"{surface} — Base block #59,025,642", sid)
                self.assertNotRegex(f["evidenceCaption"], self.FORBIDDEN, sid)
        self.assertEqual(sum(e["bucket"] == "B1_RULE" for e in self.EXP.values()), 87)

    def test_every_changed_slice_matches_the_reference(self):
        for sid, e in self.EXP.items():
            if sid in self.DEC02_REF or sid in self.DEC04A_REF or sid in self.DEC04A_REREAD:
                continue                                       # DEC02 / DEC04A: the cited record is superseded or read again (test_exactly_the_130_slices_change)
            s, k = sid.rsplit(":", 1)
            f, a = self.N[(s, k)], e["after"]
            self.assertEqual((f["state"], f["value"], f["evidenceRecordId"], f["evidenceCaption"]),
                             (a["state"], a["value"], a["evidenceRecordId"], a["evidenceCaption"]), sid)
            self.assertEqual(f.get("additionalEvidenceRecordIds", []), a["additionalEvidenceRecordIds"], sid)
            self.assertEqual(f["evidence"].split(": ", 1)[0], a["evidenceRecordId"], sid)
            self.assertNotRegex(f["value"] + " " + f["evidenceCaption"], self.FORBIDDEN, sid)

    def test_rules_derive_state_and_evidence_before_any_override(self):
        # R1-R5 run on exactly the 87 rule slices; with every labelOverride for those slices removed, the raw factors already carry the
        # reference state and cited record and no forbidden word. Their overrides may only carry value / caption / additional ids.
        import copy
        import scorecard as SC
        b1 = {sid for sid, e in self.EXP.items() if e["bucket"] == "B1_RULE"}
        self.assertEqual({f"{s}:{k}" for s, k in SC.RULE_SLICES_87}, b1)
        data = CORR.data()
        lfo = data["labelOverrides"]["factorOverrides"]
        for sid in b1:
            s, k = sid.rsplit(":", 1)
            o = (lfo.get(s) or {}).get(k)
            if sid in self.DEC02_REF:
                # DEC02: the record R1-R5 cite here is superseded; the registry cites the current record (state, value, evidence)
                self.assertEqual(set(o), {"state", "value", "evidence"}, sid)
                self.assertTrue(o["evidence"].startswith(self.N[(s, k)]["evidenceRecordId"] + ": "), sid)
            elif o is not None:
                self.assertTrue(set(o) <= {"value", "evidenceCaption", "additionalEvidenceRecordIds"}, (sid, set(o)))
            self.assertNotIn(k, ((data["protocols"].get(s) or {}).get("factorOverrides") or {}), sid)
        stripped = copy.deepcopy(data)
        for sid in b1:
            s, k = sid.rsplit(":", 1)
            stripped["labelOverrides"]["factorOverrides"].get(s, {}).pop(k, None)
        saved = CORR._DATA
        try:
            CORR._DATA = stripped
            raw = {(c["slug"], f["key"]): f for c in BS.scorecards(j("api", "v1", "index.json")) for f in c["factors"]}
        finally:
            CORR._DATA = saved
        for sid in sorted(b1):
            s, k = sid.rsplit(":", 1)
            if sid in self.DEC02_REF:
                # without the registry the rules find no current record for it (the superseded one is excluded from every rule)
                self.assertEqual((raw[(s, k)]["state"], raw[(s, k)].get("evidenceRecordId"), raw[(s, k)]["evidence"]), ("n", None, None), sid)
                continue
            a, f = self.EXP[sid]["after"], raw[(s, k)]
            if sid in self.DEC04A_REF:
                # DEC04A: the record the reference cites is superseded; the rules cite its successor (the same state)
                self.assertEqual((f["state"], f["evidenceRecordId"]),
                                 (a["state"], CORR.data()["supersededRecords"]["records"][a["evidenceRecordId"]]["by"]), sid)
                self.assertNotRegex(f["value"], self.FORBIDDEN, sid)
                continue
            self.assertEqual((f["state"], f["evidenceRecordId"]), (a["state"], a["evidenceRecordId"]), sid)
            self.assertNotRegex(f["value"], self.FORBIDDEN, sid)
        # and outside the gate the rules never run: every other slice of the stripped build equals f7ea61a7
        for key, f in raw.items():
            if key[0] in QUICK_BATCH_SLUGS:
                continue                                       # published after BASE: no BASE slice (test_only_the_quick_batch_protocols_are_new)
            if f"{key[0]}:{key[1]}" in self.A40_SLICES or f"{key[0]}:{key[1]}" in self.REQ30_SLICES or \
                    f"{key[0]}:{key[1]}" in self.CTRL02_SLICES or f"{key[0]}:{key[1]}" in self.F3_SLICES or \
                    f"{key[0]}:{key[1]}" in self.DEC04_SLICES or f"{key[0]}:{key[1]}" in self.DEC04A_SLICES or \
                    f"{key[0]}:{key[1]}" in self.DEC04B_SLICES or f"{key[0]}:{key[1]}" in self.DEC09_SLICES or \
                    (f"{key[0]}:{key[1]}" in self.DEC02_SLICES and f"{key[0]}:{key[1]}" not in self.EXP):
                self.assertEqual(f, self.N[key], key)          # A40: the Unresolved parity follows from the registry status alone; REQ30, CTRL02, F3, DEC04: the new record
            elif f"{key[0]}:{key[1]}" not in self.EXP:
                self.assertEqual(f, self.B[key], key)

    # x-feed repair on 5392279b: the feed rosettes of the 229 clean protocols had stayed at BASE while their scorecards moved on, 117
    # entries on 111 items: 110 parity values ("(RPC-observed)" -> "(Observed)"), 6 emergency values (pause / freeze authority present,
    # holder not determined) and aave-v3-gho's timelock ("—" not determined -> "M" medium, 1d floor). Every rosette now follows its
    # scorecard; a card draws only the cue and state word of each entry (never the value), so aave-v3-gho.png is the one redrawn card.
    REPAIRED = {("parity", "value"): 110, ("emergency", "value"): 6, ("timelock", "state"): 1, ("timelock", "cue"): 1, ("timelock", "value"): 1}
    REDRAWN = {"aave-v3-gho"}

    def test_clean_pages_and_cards_byte_identical_and_every_feed_rosette_follows_its_scorecard(self):
        clean = sorted(set(CARDS) - self.pages - {self.A40} - QUICK_BATCH_SLUGS - self.REQ30_PAGES - self.DEC02_PAGES - self.CTRL02_PAGES
                       - self.F3_PAGES - self.DEC04_PAGES - self.DEC04A_PAGES - self.DEC04B_PAGES - self.DEC06_PAGES - self.DEC09_PAGES)
        self.assertEqual(len(clean), 185)                       # 9 Dec 2026: less stablehodl (DEC09); 6 Dec 2026: less concrete (DEC06)                       # 1 Dec 2026: 228 less the two REQ30 pages; 2 Dec 2026: less ethena-usde-susde (DEC02) and harvest-finance (CTRL02); 3 Dec 2026: less 3f (F3); 4 Dec 2026: less the 23 DEC04 pages that were clean; DEC04A: less its 12 pages that were clean; DEC04B: less lagoon
        for s in sorted(self.DEC04B_PAGES):                       # DEC04B: the page reads the new record (Delta); its card is redrawn
            for p in (os.path.join("docs", "protocols", s, "index.html"), os.path.join("docs", "cards", f"{s}.png")):
                self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
        for s in sorted(self.DEC04A_PAGES):                       # DEC04A: the page reads the new record; its card is redrawn
            for p in (os.path.join("docs", "protocols", s, "index.html"), os.path.join("docs", "cards", f"{s}.png")):
                self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
        for s in sorted(self.DEC04_PAGES - QUICK_BATCH_SLUGS):     # DEC04: the page reads the new record (Aligned or Delta); its card is redrawn
            for p in (os.path.join("docs", "protocols", s, "index.html"), os.path.join("docs", "cards", f"{s}.png")):
                self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
        for s in sorted(self.F3_PAGES):                           # F3: the page reads the new record (Delta); its card is redrawn
            for p in (os.path.join("docs", "protocols", s, "index.html"), os.path.join("docs", "cards", f"{s}.png")):
                self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
        for s in sorted(self.CTRL02_PAGES):                       # CTRL02: the page reads the re-read record; its card is redrawn
            for p in (os.path.join("docs", "protocols", s, "index.html"), os.path.join("docs", "cards", f"{s}.png")):
                self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
        for s in sorted(self.DEC02_PAGES):                        # DEC02: the page lists the superseded record, labelled; three cards redrawn
            p = os.path.join("docs", "protocols", s, "index.html")
            self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
            c = os.path.join("docs", "cards", f"{s}.png")
            (self.assertNotEqual if s in self.DEC02_CARDS else self.assertEqual)(_read(os.path.join(ROOT, c), "rb"), self._git(c, binary=True), c)
        for s in sorted(self.DEC09_PAGES):                        # DEC09: the page reads the re-read record; its card prints the new block
            for p in (os.path.join("docs", "protocols", s, "index.html"), os.path.join("docs", "cards", f"{s}.png")):
                self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
        for s in sorted(self.DEC06_PAGES):                        # DEC06: the page carries the re-check; no factor moves, so the card stays
            p, c = os.path.join("docs", "protocols", s, "index.html"), os.path.join("docs", "cards", f"{s}.png")
            self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
            (self.assertNotEqual if s in self.REDRAWN else self.assertEqual)(_read(os.path.join(ROOT, c), "rb"), self._git(c, binary=True), c)
        for s in sorted(self.REQ30_PAGES):                      # REQ30: the page carries the re-check; only Zama's card is redrawn
            p = os.path.join("docs", "protocols", s, "index.html")
            self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)
            c = os.path.join("docs", "cards", f"{s}.png")
            if os.path.exists(os.path.join(ROOT, c)):
                (self.assertNotEqual if s in self.REQ30_CARDS else self.assertEqual)(_read(os.path.join(ROOT, c), "rb"), self._git(c, binary=True), c)
        for p in (os.path.join("docs", "protocols", self.A40, "index.html"), os.path.join("docs", "cards", f"{self.A40}.png")):
            self.assertNotEqual(_read(os.path.join(ROOT, p), "rb"), self._git(p, binary=True), p)     # A40: redrawn
        for s in clean:
            p = os.path.join("docs", "protocols", s, "index.html")
            self.assertEqual(self._unstamp(self._unlinked(self._unheaded(_read(os.path.join(ROOT, p), "rb")))), self._unstamp(self._recheck_page(self._watch_page(self._git(p, binary=True), s), s)), s)
            c = os.path.join("docs", "cards", f"{s}.png")
            if os.path.exists(os.path.join(ROOT, c)):
                (self.assertNotEqual if s in self.REDRAWN else self.assertEqual)(_read(os.path.join(ROOT, c), "rb"), self._git(c, binary=True), s)
        base_feed = {i["feedId"]: i for i in json.loads(self._git("docs/api/v1/x-feed.json"))["items"]}
        feed = {i["feedId"]: i for i in j("api", "v1", "x-feed.json")["items"]}
        self.assertIn(self.A40_FEED[0], base_feed)
        self.assertNotIn(self.A40_FEED[0], feed)
        qb = {fid for fid, it in feed.items() if it["slug"] in QUICK_BATCH_SLUGS}
        # 4 Dec 2026 (DEC04): the five quick-batch protocols with a compared record carry its kind
        self.assertEqual(({feed[f]["slug"] for f in qb}, {feed[f]["slug"]: feed[f]["kind"] for f in qb if feed[f]["kind"] != "rpc_observed"}),
                         (QUICK_BATCH_SLUGS, {"arbitrum-canonical-bridge": "aligned_baseline", "gauntlet-usdc-prime-base": "aligned_baseline",
                                              "linea-rollup": "adverse_delta", "sui-canonical-bridge": "aligned_baseline",
                                              "unichain-canonical-bridge": "aligned_baseline"}))
        # the quick batch's items follow every BASE item (BASE priorities unchanged)
        self.assertEqual(min(feed[f]["priority"] for f in qb), len(base_feed) + 1)
        self.assertIn(self.REQ30_FEED[0], base_feed)
        self.assertNotIn(self.REQ30_FEED[0], feed)
        self.assertIn(self.DEC02_FEED[0], base_feed)
        self.assertNotIn(self.DEC02_FEED[0], feed)
        self.assertIn(self.F3_FEED[0], base_feed)
        self.assertNotIn(self.F3_FEED[0], feed)
        self.assertTrue(set(self.DEC04_FEED) <= set(base_feed) and not set(self.DEC04_FEED) & set(feed))
        self.assertTrue(set(self.DEC04A_FEED) <= set(base_feed) and not set(self.DEC04A_FEED) & set(feed))
        self.assertTrue(set(self.DEC04B_FEED) <= set(base_feed) and not set(self.DEC04B_FEED) & set(feed))
        self.assertEqual(set(base_feed) - {self.A40_FEED[0], self.REQ30_FEED[0], self.DEC02_FEED[0], self.F3_FEED[0]} - set(self.DEC04_FEED) - set(self.DEC04A_FEED)
                         - set(self.DEC04B_FEED),
                         set(feed) - {self.A40_FEED[1], self.REQ30_FEED[1], self.DEC02_FEED[1], self.F3_FEED[1]} - set(self.DEC04_FEED.values())
                         - set(self.DEC04A_FEED.values()) - set(self.DEC04B_FEED.values()) - qb)
        dec04b_old = {n: o for o, n in self.DEC04B_FEED.items()}
        dec04a_old = {n: o for o, n in self.DEC04A_FEED.items()}
        dec04a_lead = {s_: c_["evidence"]["recordId"] for s_, c_ in CARDS.items() if s_ in self.DEC04A_PAGES}
        recs_a = self._dec04a_records()
        dec04a_rep = set()
        dec04_new = {n: o for o, n in self.DEC04_FEED.items()}
        dec04_rid = {e["slug"]: e["id"] for e in _load(os.path.join(ROOT, "tools", "staged", "rpc-compared-records-20261203.json"), encoding="utf-8")["entries"]
                   if e["slug"] != "3f"}
        dec04_parity = set()
        # DEC02: chainlink-ccip's item keeps its priority number; the other two moved items keep feedId, kind and priority
        self.assertEqual((feed[self.DEC02_FEED[1]]["priority"], feed[self.DEC02_FEED[1]]["kind"]), (base_feed[self.DEC02_FEED[0]]["priority"], "aligned_baseline"))
        for fid in self.DEC02_MOVED_ITEMS:
            self.assertEqual((feed[fid]["kind"], feed[fid]["priority"]), (base_feed[fid]["kind"], base_feed[fid]["priority"]), fid)
        cue = {"g": "S", "b": "M", "a": "W", "n": "—", "u": "—"}
        repaired, items = Counter_(), set()
        for fid, it in feed.items():
            # all five rosette entries of every item (316 protocols + the radar operations) follow its scorecard (parity included)
            s = it.get("protocolSlug") or it["slug"]
            self.assertEqual([(r["key"], r["label"], r["state"], r["cue"], r["value"]) for r in it["rosette"]],
                             [(f["key"], f["label"], f["state"], cue[f["state"]], f["value"]) for f in CARDS[s]["factors"]], fid)
            if fid == self.A40_FEED[1]:
                # A40: the unresolved_scope item keeps every field of its BASE adverse_delta item but A40_FEED_FIELDS
                b = base_feed[self.A40_FEED[0]]
                self.assertEqual({k for k in set(it) | set(b) if it.get(k) != b.get(k)}, self.A40_FEED_FIELDS, fid)
                self.assertEqual((it["kind"], it["summaryShort"]), ("unresolved_scope", CORR.get(self.A40)["summaryShort"]), fid)
                for k in ("docsSay", "chainSays", "mainPostText"):
                    self.assertNotRegex(it[k], self.FORBIDDEN, fid)
                self.assertLessEqual(len(it["mainPostText"]), 270, fid)
            elif fid == self.REQ30_FEED[1]:
                # REQ30: the adverse_delta item keeps every field of its BASE aligned_baseline item but REQ30_FEED_FIELDS; it cites the
                # RPC-pinned record (no sprint, no Base EAS UID, no attestation link) and its priority number stays
                b = base_feed[self.REQ30_FEED[0]]
                self.assertEqual({k for k in set(it) | set(b) if it.get(k) != b.get(k)}, self.REQ30_FEED_FIELDS, fid)
                self.assertEqual((it["kind"], it["recordId"], it["sprint"], it["easUid"], it["attestationUrl"], it["pinnedBlock"]),
                                 ("adverse_delta", self.REQ30_RPC, None, None, None, 26535283), fid)
                self.assertNotIn("easscan", it["replyPostText"], fid)
                for k in ("docsSay", "chainSays", "mainPostText"):
                    self.assertNotRegex(it[k], self.FORBIDDEN, fid)
                self.assertLessEqual(len(it["mainPostText"]), 270, fid)
            elif fid == self.CTRL02_FEED:
                # CTRL02: the item keeps its feedId, kind and priority; block, hash and main post follow the re-read record
                b = base_feed[fid]
                self.assertEqual({k for k in set(it) | set(b) if k != "rosette" and it.get(k) != b.get(k)}, self.CTRL02_FEED_FIELDS, fid)
                self.assertEqual((it["pinnedBlock"], it["kind"]), (26544816, "rpc_observed"), fid)
                moved_keys = {sid.rsplit(":", 1)[1] for sid in self.CTRL02_SLICES if sid.startswith(it["slug"] + ":")}
                for r, rb in zip(it["rosette"], b["rosette"]):   # its other rosette entries count with the x-feed repair below
                    for k in ("state", "cue", "value"):
                        if r["key"] not in moved_keys and r[k] != rb[k]:
                            repaired[(r["key"], k)] += 1
                            items.add(fid)
            elif fid == self.DEC09_FEED:
                # DEC09: the item keeps its feedId, kind and priority; block, hash and main post follow the record read again; its
                # upgrade rosette value follows the scorecard (state and cue stay); its other rosette entries count with the x-feed
                # repair below
                b = base_feed[fid]
                self.assertEqual({k for k in set(it) | set(b) if k != "rosette" and it.get(k) != b.get(k)}, self.DEC09_FEED_FIELDS, fid)
                self.assertEqual((it["pinnedBlock"], it["blockHash"], it["kind"], it["priority"]),
                                 (26590521, "0x75723f02dd16777d1b3f860e57e0e68583841d938b10cceba06cd45d395117d5", "rpc_observed", b["priority"]), fid)
                self.assertEqual(it["mainPostText"], b["mainPostText"].replace("#26,466,974", "#26,590,521"), fid)
                for r, rb in zip(it["rosette"], b["rosette"]):
                    if r["key"] == "upgrade":
                        self.assertEqual((r["state"], r["cue"], rb["value"], r["value"]), (rb["state"], rb["cue"], "Upgradeable; the delay gating the upgrade path is not in the published records", self.DEC09_UPGRADE), fid)
                        continue
                    for k in ("state", "cue", "value"):
                        if r[k] != rb[k]:
                            repaired[(r["key"], k)] += 1
                            items.add(fid)
            elif fid == self.F3_FEED[1]:
                # F3: the item takes the new record's kind (rpc_observed -> adverse_delta, so a new feedId) and keeps its priority number;
                # it cites the RPC-pinned record (no sprint, no Base EAS UID, no attestation link); the fields that name the record and
                # what it found follow it, every other field stays BASE
                b = base_feed[self.F3_FEED[0]]
                self.assertEqual({k for k in set(it) | set(b) if k != "rosette" and it.get(k) != b.get(k)},
                                 {"feedId", "kind", "recordId", "pinnedBlock", "blockHash", "summaryShort", "docsSay", "chainSays", "mainPostText"}, fid)
                self.assertEqual((it["kind"], it["recordId"], it["sprint"], it["easUid"], it["attestationUrl"], it["pinnedBlock"], it["priority"]),
                                 ("adverse_delta", self.F3_RPC, None, None, None, 26545835, b["priority"]), fid)
                self.assertNotIn("easscan", it["replyPostText"], fid)
                for k in ("docsSay", "chainSays", "mainPostText"):
                    self.assertNotRegex(it[k], self.FORBIDDEN, fid)
                self.assertLessEqual(len(it["mainPostText"]), 270, fid)
                moved_keys = {sid.rsplit(":", 1)[1] for sid in self.F3_SLICES}
                for r, rb in zip(it["rosette"], b["rosette"]):   # its other rosette entries count with the x-feed repair below
                    for k in ("state", "cue", "value"):
                        if r["key"] not in moved_keys and r[k] != rb[k]:
                            repaired[(r["key"], k)] += 1
                            items.add(fid)
                f3_parity = next(rb for rb in b["rosette"] if rb["key"] == "parity")["value"]
            elif fid in dec04_new:
                # DEC04: as F3, the item takes the new record's kind (a new feedId) and keeps its priority number; it cites the protocol's
                # compared RPC-pinned record (no sprint, no Base EAS UID, no attestation link)
                b = base_feed[dec04_new[fid]]
                self.assertEqual({k for k in set(it) | set(b) if k != "rosette" and it.get(k) != b.get(k)},
                                 {"feedId", "kind", "recordId", "pinnedBlock", "blockHash", "summaryShort", "docsSay", "chainSays", "mainPostText"}, fid)
                self.assertEqual((it["kind"], it["recordId"], it["sprint"], it["easUid"], it["attestationUrl"], it["priority"]),
                                 ("adverse_delta" if CARDS[it["slug"]]["grade"] == "delta" else "aligned_baseline", dec04_rid[it["slug"]], None, None, None,
                                  b["priority"]), fid)
                self.assertNotIn("easscan", it["replyPostText"], fid)
                self.assertNotIn("attested on Base", it["mainPostText"], fid)
                for k in ("docsSay", "chainSays", "mainPostText"):
                    self.assertNotRegex(it[k], self.FORBIDDEN, fid)
                self.assertLessEqual(len(it["mainPostText"]), 270, fid)
                self.assertEqual(next(rb for rb in b["rosette"] if rb["key"] == "parity")["value"], "Uncompared: documentation not assessed (RPC-observed)", fid)
                if it["slug"] not in self.pages:
                    # its BASE parity entry was one of the repaired parity values; the new record moves it. Its other rosette entries count
                    # with the x-feed repair below, every changed slice of the protocol aside
                    dec04_parity.add(fid)
                    moved_keys = {sid.rsplit(":", 1)[1] for sid in self.changed if sid.rsplit(":", 1)[0] == it["slug"]}
                    for r, rb in zip(it["rosette"], b["rosette"]):
                        for k in ("state", "cue", "value"):
                            if r["key"] not in moved_keys and r[k] != rb[k]:
                                repaired[(r["key"], k)] += 1
                                items.add(fid)
            elif fid in dec04b_old:
                # DEC04B: Lagoon's item takes the new record's kind (unresolved_scope -> adverse_delta, a new feedId) at its priority; it
                # cites the RPC-pinned record of 4 December 2026 (no sprint, no Base EAS UID, no attestation link)
                b = base_feed[dec04b_old[fid]]
                self.assertTrue({k for k in set(it) | set(b) if k != "rosette" and it.get(k) != b.get(k)} <= self.DEC04A_FEED_FIELDS, fid)
                self.assertEqual((it["kind"], it["recordId"], it["sprint"], it["easUid"], it["attestationUrl"], it["pinnedBlock"], it["priority"]),
                                 ("adverse_delta", self.DEC04B_RPC, None, None, None, 26558118, b["priority"]), fid)
                self.assertNotIn("easscan", it["replyPostText"], fid)
                self.assertNotIn("attested on Base", it["mainPostText"], fid)
                self.assertLessEqual(len(it["mainPostText"]), 270, fid)
                moved_keys = {sid.rsplit(":", 1)[1] for sid in self.DEC04B_SLICES}
                for r, rb in zip(it["rosette"], b["rosette"]):   # its other rosette entries count with the x-feed repair below
                    for k in ("state", "cue", "value"):
                        if r["key"] not in moved_keys and r[k] != rb[k]:
                            repaired[(r["key"], k)] += 1
                            items.add(fid)
            elif it["slug"] in self.DEC04A_PAGES and it["kind"] != "radar_timelock":
                # DEC04A: the item cites the protocol's lead RPC-pinned record of 4 December 2026 (no sprint, no Base EAS UID, no attestation
                # link) and keeps its priority number; a new kind is a new feedId
                b = base_feed[dec04a_old.get(fid, fid)]
                self.assertTrue({k for k in set(it) | set(b) if k != "rosette" and it.get(k) != b.get(k)} <= self.DEC04A_FEED_FIELDS, fid)
                self.assertEqual((it["recordId"], it["sprint"], it["easUid"], it["attestationUrl"], it["priority"]),
                                 (dec04a_lead[it["slug"]], None, None, None, b["priority"]), fid)
                self.assertIn(it["recordId"], recs_a[it["slug"]], fid)
                self.assertNotIn("easscan", it["replyPostText"], fid)
                self.assertNotIn("attested on Base", it["mainPostText"], fid)
                if it["slug"] in self.pages:                   # a Scorecard-87 page's item (whales-market's docsSay quotes the docs' own word)
                    for k in ("docsSay", "chainSays", "mainPostText"):
                        self.assertNotRegex(it[k], self.FORBIDDEN, fid)
                self.assertLessEqual(len(it["mainPostText"]), 270, fid)
                if it["slug"] == "layerzero-v2":               # a reviewed item (SC87): its reviewed text stays
                    self.assertEqual((it["docsSay"], it["chainSays"]),
                                     ("EndpointV2 is documented as a non-upgradeable entrypoint with configurable default message libraries",
                                      "EndpointV2 has an empty EIP-1967 proxy slot (not a proxy); a 5-of-9 OneSig sets default libraries"))
                if it["slug"] not in self.pages:
                    # its other rosette entries count with the x-feed repair below, every changed slice of the protocol aside
                    moved_keys = {sid.rsplit(":", 1)[1] for sid in self.changed if sid.rsplit(":", 1)[0] == it["slug"]}
                    for r, rb in zip(it["rosette"], b["rosette"]):
                        for k in ("state", "cue", "value"):
                            if r["key"] not in moved_keys and r[k] != rb[k]:
                                repaired[(r["key"], k)] += 1
                                items.add(fid)
                            elif r["key"] in moved_keys and r[k] != rb[k] and (r["key"], k) in self.REPAIRED:
                                dec04a_rep.add((fid, r["key"], k))
            elif it["kind"] == "radar_timelock" and it.get("protocolSlug") in self.DEC04A_PAGES:
                # DEC04A: a radar item of a moved protocol keeps every field of BASE but its rosette; its entries count with the x-feed
                # repair below, every changed slice of the protocol aside
                b = base_feed[fid]
                self.assertEqual({k: v for k, v in it.items() if k != "rosette"}, {k: v for k, v in b.items() if k != "rosette"}, fid)
                moved_keys = {sid.rsplit(":", 1)[1] for sid in self.changed if sid.rsplit(":", 1)[0] == it["protocolSlug"]}
                for r, rb in zip(it["rosette"], b["rosette"]):
                    for k in ("state", "cue", "value"):
                        if r["key"] not in moved_keys and r[k] != rb[k]:
                            repaired[(r["key"], k)] += 1
                            items.add(fid)
            elif it["slug"] in QUICK_BATCH_SLUGS:
                continue                                       # new item: its rosette is checked above
            elif it["slug"] not in self.pages:
                # a clean item keeps every other field of BASE
                b = base_feed[fid]
                self.assertEqual({k: v for k, v in it.items() if k != "rosette"}, {k: v for k, v in b.items() if k != "rosette"}, fid)
                for r, rb in zip(it["rosette"], b["rosette"]):
                    for k in ("state", "cue", "value"):
                        if r[k] != rb[k]:
                            repaired[(r["key"], k)] += 1
                            items.add(fid)
            else:
                if it["slug"] in ("layerzero-v2", "m0-protocol-m", "flokifi-locker"):
                    prose = " ".join(str(it.get(k, "")) for k in ("summaryShort", "docsSay", "chainSays", "mainPostText"))
                    self.assertNotRegex(prose, self.FORBIDDEN, fid)
        # F3: 3F's BASE parity entry was one of the 110 repaired parity values ("(RPC-observed)"); the new record moves it (Delta), so
        # 109 of them count here, on 110 items
        self.assertEqual(f3_parity, "Uncompared: documentation not assessed (RPC-observed)")
        # DEC04: 23 more of them (the DEC04 items not on a Scorecard-87 page) move the same way: 86 parity values count here, on 88 items
        # (ring-few's item still counts for its repaired emergency value)
        self.assertEqual(len(dec04_parity), 23)
        self.assertEqual(dict(repaired), {**self.REPAIRED, ("parity", "value"): self.REPAIRED[("parity", "value")] - 1 - len(dec04_parity)})
        self.assertEqual(len(items), 88)

    def test_cards_rerendered_only_where_a_state_changed(self):
        import struct
        moved = {s for s in self.pages if any(self.N[(s, k)]["state"] != self.B[(s, k)]["state"] for k in ("upgrade", "timelock", "quorum", "emergency", "parity"))}
        out = subprocess.run(["git", "-c", "safe.directory=*", "-C", ROOT, "diff", "--name-only", self.BASE, "--", "docs/cards/"], capture_output=True, text=True)
        diff = {os.path.basename(p)[:-4] for p in out.stdout.split()}
        # R2: plus the changed protocols whose card text (docsSay / chainSays) changed in x-feed.json (m0-protocol-m)
        base_feed = {i["feedId"]: i for i in json.loads(self._git("docs/api/v1/x-feed.json"))["items"]}
        feed = j("api", "v1", "x-feed.json")["items"]
        feed = [i for i in feed if i["slug"] not in QUICK_BATCH_SLUGS]   # new cards: rendered once, checked below with the rest
        texted = {i["slug"] for i in feed if i["feedId"] not in (self.A40_FEED[1], self.REQ30_FEED[1], self.DEC02_FEED[1], self.F3_FEED[1])
                  and i["feedId"] not in set(self.DEC04_FEED.values()) and i["slug"] not in self.DEC04A_CARDS
                  and i["feedId"] not in set(self.DEC04B_FEED.values())
                  and any(i.get(k) != base_feed[i["feedId"]].get(k) for k in ("docsSay", "chainSays"))}
        self.assertTrue(texted <= self.pages, sorted(texted - self.pages))
        # x-feed repair: a clean protocol's card is redrawn only where a drawn rosette field (cue / state word) moved: aave-v3-gho alone
        redrawn = {i["slug"] for i in feed if i["slug"] not in self.pages and i["slug"] != self.A40 and i["feedId"] != self.REQ30_FEED[1]
                   and i["slug"] not in self.CTRL02_CARDS and i["feedId"] != self.F3_FEED[1] and i["slug"] not in self.DEC04_CARDS
                   and i["slug"] not in self.DEC04A_CARDS and i.get("protocolSlug") not in self.DEC04A_CARDS
                   and i["feedId"] not in set(self.DEC04B_FEED.values())
                   and any((r["state"], r["cue"]) != (rb["state"], rb["cue"]) for r, rb in zip(i["rosette"], base_feed[i["feedId"]]["rosette"]))}
        self.assertEqual(redrawn, self.REDRAWN)
        # the /seal/ social card (make_og.py, 1200 x 628) is redrawn once: its copy now offers the free re-check after a fix and keeps
        # "by arrangement" for custom dossiers. The /scorecards/ social card is redrawn once too (4 Dec 2026): its sub-line no longer says
        # every protocol is "attested on Base" (only Base-EAS-attested findings are), and its headline prints today's protocol count.
        # Every other changed card is a protocol card.
        social = {s for s in diff if s.startswith("x-card-")}
        self.assertEqual(social, {"x-card-seal99-1200x628", "x-card-scorecards-1200x628"})
        for s in social:
            b = _read(os.path.join(ROOT, "docs", "cards", f"{s}.png"), "rb")
            self.assertEqual((b[:8], struct.unpack(">II", b[16:24])), (b"\x89PNG\r\n\x1a\n", (1200, 628)), s)
        diff -= social
        want = (moved | texted | redrawn | {self.A40} | QUICK_BATCH_SLUGS | self.REQ30_CARDS | self.DEC02_CARDS | self.CTRL02_CARDS | self.F3_CARDS
                | self.DEC04_CARDS | self.DEC04A_CARDS | self.DEC04A_RADAR_CARDS | self.DEC04B_PAGES    # DEC04B: Lagoon's card
                | self.DEC09_CARDS)                                                                    # DEC09: StableHodl's card (its block)
        self.assertEqual(diff, want, sorted(diff ^ want))   # + A40 + the quick batch's 8 new cards + REQ30 (Zama) + DEC02 (three) + CTRL02 (Harvest) + F3 (3F) + DEC04 (33)
        for s in diff:
            b = _read(os.path.join(ROOT, "docs", "cards", f"{s}.png"), "rb")
            self.assertEqual(b[:8], b"\x89PNG\r\n\x1a\n", s)
            self.assertEqual(struct.unpack(">II", b[16:24]), (1200, 675), s)

    @staticmethod
    def _png_rows(b):
        """stdlib PNG decode (8-bit RGB / RGBA, not interlaced): width, bytes per pixel and the unfiltered scanlines."""
        import struct
        import zlib
        assert b[:8] == b"\x89PNG\r\n\x1a\n"
        pos, idat, hdr = 8, [], None
        while pos < len(b):
            n, t = struct.unpack(">I4s", b[pos:pos + 8])
            if t == b"IHDR":
                hdr = struct.unpack(">IIBBBBB", b[pos + 8:pos + 8 + n])
            elif t == b"IDAT":
                idat.append(b[pos + 8:pos + 8 + n])
            pos += 12 + n
        w, h, depth, ctype, _c, _f, interlace = hdr
        assert depth == 8 and ctype in (2, 6) and interlace == 0, hdr
        bpp = 3 if ctype == 2 else 4
        raw, stride, rows, prev = zlib.decompress(b"".join(idat)), w * bpp, [], bytearray(w * bpp)
        for y in range(h):
            f, line = raw[y * (stride + 1)], bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
            if f == 1:
                for i in range(bpp, stride):
                    line[i] = (line[i] + line[i - bpp]) & 255
            elif f == 2:
                line = bytearray((x + u) & 255 for x, u in zip(line, prev))
            elif f == 3:
                for i in range(stride):
                    line[i] = (line[i] + ((line[i - bpp] if i >= bpp else 0) + prev[i]) // 2) & 255
            elif f == 4:
                for i in range(stride):
                    a, u, c = (line[i - bpp] if i >= bpp else 0), prev[i], (prev[i - bpp] if i >= bpp else 0)
                    p = a + u - c
                    pa, pb, pc = abs(p - a), abs(p - u), abs(p - c)
                    line[i] = (line[i] + (a if pa <= pb and pa <= pc else u if pb <= pc else c)) & 255
            rows.append(bytes(line))
            prev = line
        return w, bpp, rows

    def test_redrawn_card_changes_only_its_timelock_cell(self):
        # aave-v3-gho.png against BASE: every changed pixel lies inside the timelock cell of the rosette (cue box + state word; card
        # layout: rosette top y1 - 150 = 489, five 204.8 px cells from x 88), and the cell does change
        new = _read(os.path.join(ROOT, "docs", "cards", "aave-v3-gho.png"), "rb")
        w, bpp, a = self._png_rows(new)
        w0, bpp0, b = self._png_rows(self._git("docs/cards/aave-v3-gho.png", binary=True))
        self.assertEqual((w, bpp, len(a)), (w0, bpp0, len(b)))
        ys = [y for y in range(len(a)) if a[y] != b[y]]
        xs = [x for y in ys for x in range(w) if a[y][x * bpp:(x + 1) * bpp] != b[y][x * bpp:(x + 1) * bpp]]
        self.assertTrue(ys)
        self.assertTrue(292 <= min(xs) and max(xs) < 498 and 489 <= ys[0] and ys[-1] < 545, (min(xs), ys[0], max(xs), ys[-1]))

    def test_attested_rows_js_css_and_mcp_untouched(self):
        # rpc-pinned.json: BASE plus the quick batch's 8 appended records / protocol rows, its summary counts and one appended
        # sentence each in description and verification; every BASE record and protocol row byte-equal
        b_p, n_p = json.loads(self._git("docs/api/v1/rpc-pinned.json")), j("api", "v1", "rpc-pinned.json")
        # 3 Dec 2026 (F3): 3F's second record (47 keys: the 43 plus block_time_utc, read_at_utc, summary_short and verification; the only
        # parameter_delta / compared entry) sits right after its factory record, which stays BASE; 3F's protocol row lists both records
        ids = [e["id"] for e in n_p["entries"]]
        # 4 Dec 2026 (DEC04): the 34 master records (47 keys each, compared, parameter_delta or aligned_baseline, RPC-pinned without a
        # Sprint or UID) each follow their protocol's earlier records and close its row's record_ids; taken out here, BASE + F3 remains
        master = _load(os.path.join(ROOT, "tools", "staged", "rpc-compared-records-20261203.json"), encoding="utf-8")["entries"]
        dec04 = [e["id"] for e in master if e["id"] != self.F3_RPC]
        self.assertEqual(len(dec04), 34)
        rows_ = {x["slug"]: x for x in n_p["protocols"]}
        for rid_ in dec04:
            i = ids.index(rid_)
            e = n_p["entries"][i]
            self.assertEqual(e, next(x for x in master if x["id"] == rid_), rid_)
            self.assertEqual((len(e), e["provenance"], e["base_eas_uid"], "sprint" in e, e["documentation_comparison"]),
                             (47, "rpc_pinned", None, False, "compared"), rid_)
            self.assertEqual(n_p["entries"][i - 1]["slug"], e["slug"], rid_)
            self.assertIn(rid_, rows_[e["slug"]]["record_ids"][1:], rid_)
        for x in n_p["protocols"]:
            x["record_ids"] = [r for r in x["record_ids"] if r not in dec04]
        n_p["entries"] = [e for e in n_p["entries"] if e["id"] not in dec04]
        # 4 Dec 2026 (DEC04B): 3F's REPAYER Safe record (47 keys, compared, parameter_delta, RPC-pinned without a Sprint or UID) sits right
        # after 3F's record of 3 December 2026 and closes 3F's row's record_ids; taken out here, as the DEC04 records are
        staged_b = _load(os.path.join(ROOT, "tools", "staged", "rpc-records-lagoon-3f-20261204.json"), encoding="utf-8")["entries"]
        rep = next(e for e in staged_b if e["slug"] == "3f")
        ids = [e["id"] for e in n_p["entries"]]
        self.assertEqual((n_p["entries"][ids.index(rep["id"])], ids[ids.index(rep["id"]) - 1]), (rep, self.F3_RPC))
        self.assertEqual((len(rep), rep["classification"], rep["documentation_comparison"], rep["base_eas_uid"], "sprint" in rep),
                         (47, "parameter_delta", "compared", None, False))
        self.assertEqual(rows_["3f"]["record_ids"][-1], rep["id"])
        for x in n_p["protocols"]:
            x["record_ids"] = [r for r in x["record_ids"] if r != rep["id"]]
        n_p["entries"] = [e for e in n_p["entries"] if e["id"] != rep["id"]]
        ids = [e["id"] for e in n_p["entries"]]
        f3 = n_p["entries"].pop(ids.index(self.F3_RPC))
        self.assertEqual(ids[ids.index(self.F3_RPC) - 1], "3f-control-plane")
        self.assertEqual((f3["slug"], f3["chain"], f3["classification"], f3["documentation_comparison"], f3["block_number"], len(f3)),
                         ("3f", "ethereum", "parameter_delta", "compared", 26545835, 47))
        self.assertEqual([e["id"] for e in n_p["entries"] if e.get("documentation_comparison") != "not_assessed" or e["classification"] != "rpc_observed"], [])
        row = next(x for x in n_p["protocols"] if x["slug"] == "3f")
        self.assertEqual(row["record_ids"], ["3f-control-plane", self.F3_RPC])
        row["record_ids"] = ["3f-control-plane"]
        # 2 Dec 2026 (CTRL02): a re-read record keeps its place, id, 43 keys, key order and classification; only CTRL02_RPC moves
        for i, (b, n) in enumerate(zip(b_p["entries"], n_p["entries"])):
            if b["id"] in self.CTRL02_RPC or b["id"] in self.DEC09_RPC:     # 9 Dec 2026 (DEC09): StableHodl's record the same way
                self.assertEqual((n["id"], list(n), len(n), n["classification"]), (b["id"], list(b), 43, b["classification"]), b["id"])
                self.assertEqual({k for k in b if b[k] != n[k]}, {**self.CTRL02_RPC, **self.DEC09_RPC}[b["id"]], b["id"])
                n_p["entries"][i] = b
        self.assertEqual(n_p["entries"][:len(b_p["entries"])], b_p["entries"])
        self.assertEqual({e["slug"] for e in n_p["entries"][len(b_p["entries"]):]}, QUICK_BATCH_SLUGS)
        self.assertEqual([x for x in n_p["protocols"] if x["slug"] not in QUICK_BATCH_SLUGS], b_p["protocols"])
        head = re.compile(r"^Read-only control-plane observations of \d+ protocols \(\d+ Ethereum, \d+ Base\)")
        self.assertTrue(head.sub("", n_p["description"]).startswith(head.sub("", b_p["description"])))
        self.assertTrue(n_p["verification"].startswith(b_p["verification"]))
        # 1 Dec 2026 (REQ30): + records_in_attested_protocols with Zama's one record, its summary count and one appended description
        # sentence; entries / protocols / every RPC-pinned protocol count unchanged by it
        self.assertEqual({k for k in set(b_p) | set(n_p) if b_p.get(k) != n_p.get(k)},
                         {"entries", "protocols", "summary", "description", "verification", "records_in_attested_protocols"})
        sec = n_p["records_in_attested_protocols"]
        # 2 Dec 2026 (DEC02): + the re-read's three records; 4 Dec 2026 (DEC04A): + the 19 records of 18 protocols
        # DEC04B: + Lagoon's record of 4 December 2026
        self.assertEqual((sorted(e["id"] for e in sec["entries"]), n_p["summary"]["records_in_attested_protocols"]),
                         (sorted([self.REQ30_RPC] + self.DEC02_RPC + [r for v in self._dec04a_records().values() for r in v] + [self.DEC04B_RPC]), 24))
        self.assertTrue(all(e["provenance"] == "rpc_pinned" and e["base_eas_uid"] is None and "sprint" not in e for e in sec["entries"]))
        # F3: records counts every entry (136, 3F's second record included); protocols, ethereum and base count the protocol rows
        # DEC04: 170 with the 34 master records; DEC04B: 171 with 3F's REPAYER Safe record
        self.assertEqual({k: v for k, v in n_p["summary"].items() if k != "records_in_attested_protocols"},
                         {"protocols": len(n_p["protocols"]), "records": len(n_p["entries"]) + 2 + len(dec04),
                          "ethereum": sum(x["chain"] == "ethereum" for x in n_p["protocols"]), "base": sum(x["chain"] == "base" for x in n_p["protocols"])})
        self.assertEqual((len(n_p["protocols"]), len(n_p["entries"])), (135, 135))
        paths = ["docs/api/v1/onboarding.json", "docs/api/v1/radar.json", "audits/",
                 "tools/pacta_x402_call.py", ".github/workflows/", ":(exclude).github/workflows/publish-mcp.yml"]
        # publish-mcp.yml: BASE + PUBLISH_WORKFLOW_MOVES, byte for byte
        wf = self._git(".github/workflows/publish-mcp.yml")
        for a, c in self.PUBLISH_WORKFLOW_MOVES:
            self.assertEqual(wf.count(a), 1, a[:60])
            wf = wf.replace(a, c)
        self.assertEqual(_read(os.path.join(ROOT, ".github", "workflows", "publish-mcp.yml"), encoding="utf-8"), wf)
        # index.json: BASE apart from A40 (its record's corrected wording fields, its neutral status and its wording override); every
        # attested field of the record (block, hash, classification, summary document and SHA-256, Base EAS UID) stays BASE
        base_ix, ix, rid = json.loads(self._git("docs/api/v1/index.json")), j("api", "v1", "index.json"), self.A40_RECORD
        b_e, n_e = (next(e for e in d["entries"] if e["id"] == rid) for d in (base_ix, ix))
        self.assertEqual({k for k in set(b_e) | set(n_e) if b_e.get(k) != n_e.get(k)}, self.A40_RECORD_FIELDS)
        self.assertNotIn(rid, base_ix["scorecard_status_overrides"])
        self.assertEqual(ix["scorecard_status_overrides"].pop(rid), {"status": "unresolved", "label": "Unresolved"})
        self.assertEqual((base_ix["scorecard_wording_overrides"][rid]["unresolved"], ix["scorecard_wording_overrides"][rid]["unresolved"]),
                         (False, True))
        for d in (base_ix, ix):
            d["entries"] = [e for e in d["entries"] if e["id"] != rid]
            del d["scorecard_wording_overrides"][rid]
        # 1 Dec 2026 (REQ30): Seamless's record's corrected wording fields only (Zama's Sprint 33 record is BASE: compared whole
        # below); every attested field stays BASE; Seamless's scope follows
        # its registry explanatorySentence in its wording override
        for r, fields in self.REQ30_RECORDS.items():
            b_e, n_e = (next(e for e in d["entries"] if e["id"] == r) for d in (base_ix, ix))
            self.assertEqual({k for k in set(b_e) | set(n_e) if b_e.get(k) != n_e.get(k)}, fields, r)
        sr = "seamless-community-guardian-safe-2-of-3-s35"
        b_w, n_w = base_ix["scorecard_wording_overrides"][sr], ix["scorecard_wording_overrides"][sr]
        self.assertEqual({k for k in set(b_w) | set(n_w) if b_w.get(k) != n_w.get(k)}, {"scope"})
        self.assertEqual(n_w["scope"], CORR.get("seamless-protocol-base")["explanatorySentence"])
        for d in (base_ix, ix):
            d["entries"] = [e for e in d["entries"] if e["id"] not in self.REQ30_RECORDS]
            del d["scorecard_wording_overrides"][sr]
        # 2 Dec 2026 (DEC02): + superseded_records (the registry's four records, projected); a superseded record keeps no wording
        # override (Ethena's Sprint record: its protocol's headline and scope follow the current records)
        so = ix.pop("superseded_records")
        self.assertNotIn("superseded_records", base_ix)
        self.assertEqual(set(so), set(CORR.data()["supersededRecords"]["records"]))
        self.assertTrue(all(set(v) == {"by", "reason", "label", "readDate", "changedAtBlock", "notifiedByPacta"} for v in so.values()))
        gone = sorted(set(base_ix["scorecard_wording_overrides"]) - set(ix["scorecard_wording_overrides"]))
        # 4 Dec 2026 (DEC04A): so do the eight attested records the re-reads of 2 December 2026 supersede (Tori's closed_in_docs included)
        self.assertEqual(gone, ["ethena-minting-rlusd-usat-onboarding-ops", "hakka-multisig-undocumented-signer-s34",
                                "infinifi-pause-role-admin-minor-roles-s20", "lagoon-vault-beacon-upgrade-delay-s29",
                                "odyssey-finance-governor-safe-2-of-4-vs-3-of-5-s37",
                                "taiko-dao-emergency-multisig-4-of-5-s34", "tori-trusd-timelock-admin-undocumented-timelock-s32",
                                "whales-market-upgradeability-s28", "yearn-v3-ychad-safe-signers-s28", "yo-protocol-approval-registry-owner-admin-safe-s22"])
        self.assertEqual(set(ix["scorecard_wording_overrides"]) - set(base_ix["scorecard_wording_overrides"]), set())
        for r in gone:
            del base_ix["scorecard_wording_overrides"][r]
        # 4 Dec 2026 (DEC04A): the eight superseded records carry no status override (a superseded record carries no status); the five of
        # them with a one-line summary state their protocol's corrected line (apply_record_overrides), now the re-read's summaryShort
        dec04a_sup = {"hakka-multisig-undocumented-signer-s34": "hakka-finance", "infinifi-pause-role-admin-minor-roles-s20": "infinifi",
                      "odyssey-finance-governor-safe-2-of-4-vs-3-of-5-s37": "odyssey-finance", "taiko-dao-emergency-multisig-4-of-5-s34": "taiko-bridge",
                      "tori-trusd-timelock-admin-undocumented-timelock-s32": "tori-finance", "whales-market-upgradeability-s28": "whales-market",
                      "yearn-v3-ychad-safe-signers-s28": "yearn-v3", "yo-protocol-approval-registry-owner-admin-safe-s22": "yo-protocol"}
        # 4 Dec 2026 (DEC04B): and Lagoon's Sprint 29 record, superseded by its RPC-pinned record of 4 December 2026 (still Delta)
        dec04a_sup["lagoon-vault-beacon-upgrade-delay-s29"] = "lagoon"
        for r in dec04a_sup:
            self.assertIn(r, so)
            self.assertNotIn(r, ix["scorecard_status_overrides"])
            del base_ix["scorecard_status_overrides"][r]
        moved_ss = []
        for r, s_ in dec04a_sup.items():
            b_e, n_e = (next(e for e in d["entries"] if e["id"] == r) for d in (base_ix, ix))
            if b_e != n_e:
                self.assertEqual({k for k in set(b_e) | set(n_e) if b_e.get(k) != n_e.get(k)}, {"summary_short"}, r)
                self.assertEqual(n_e["summary_short"], CORR.get(s_)["summaryShort"], r)
                b_e["summary_short"] = n_e["summary_short"]
                moved_ss.append(s_)
        self.assertEqual(moved_ss, ["hakka-finance", "odyssey-finance", "taiko-bridge", "whales-market", "yearn-v3", "lagoon"])
        # ... and yearn-v3's other flagged record (the RoleManager timelock, current) carries the protocol's new wording: headline, block
        # and scope of the re-read's entry, no longer a recent change
        yw, bw, yc = ix["scorecard_wording_overrides"]["yearn-v3-role-manager-timelock"], base_ix["scorecard_wording_overrides"]["yearn-v3-role-manager-timelock"], CORR.get("yearn-v3")
        self.assertEqual({k for k in set(yw) | set(bw) if yw.get(k) != bw.get(k)}, {"headline", "pinnedBlock", "scope", "recentChange"})
        self.assertEqual((yw["headline"], yw["pinnedBlock"], yw["scope"], yw["recentChange"]), (yc["headline"], yc["pinnedBlock"], yc["explanatorySentence"], False))
        base_ix["scorecard_wording_overrides"]["yearn-v3-role-manager-timelock"] = yw
        # 6 Dec 2026 (DEC06): Concrete's lead record's two wording fields only (every attested field stays BASE); its scope follows its
        # registry explanatorySentence in its wording override
        for r, fields in self.DEC06_RECORDS.items():
            b_e, n_e = (next(e for e in d["entries"] if e["id"] == r) for d in (base_ix, ix))
            self.assertEqual({k for k in set(b_e) | set(n_e) if b_e.get(k) != n_e.get(k)}, fields, r)
            self.assertIn("Re-checked on 6 December 2026 at finalized Ethereum block 26,567,315", n_e["onchain_observed"], r)
            # 7 Dec 2026 (REQ-2026-7b41114e): the clarification at finalized Ethereum block 26,579,859 follows, in the same two fields
            self.assertIn("Clarified on 7 December 2026 at finalized Ethereum block 26,579,859", n_e["onchain_observed"], r)
            self.assertIn("Re-read on 7 December 2026", n_e["documented_reference"], r)
            self.assertTrue(n_e["onchain_observed"].startswith(b_e["onchain_observed"]), r)        # the Sprint 20 reading stays, first
            b_e.update({k: n_e[k] for k in fields})
            cw, bw = ix["scorecard_wording_overrides"][r], base_ix["scorecard_wording_overrides"][r]
            self.assertEqual({k for k in set(cw) | set(bw) if cw.get(k) != bw.get(k)}, {"scope"}, r)
            self.assertEqual(cw["scope"], CORR.get("concrete")["explanatorySentence"])
            bw["scope"] = cw["scope"]
        self.assertEqual(ix, base_ix)
        # packages/mcp-server/ equals BASE while the package is still 0.1.5; the 0.1.6 package is its own later push
        if _load(os.path.join(ROOT, "packages", "mcp-server", "package.json"), encoding="utf-8")["version"] == "0.1.5":
            # the embedded catalogue (src/lookup.mjs, regenerated by build_lookup.py; verify_site_v2 checks it equals lookup.json) and
            # the README's RPC-observed count move with the quick batch; nothing else of the package
            paths += ["packages/mcp-server/", ":(exclude)packages/mcp-server/src/lookup.mjs", ":(exclude)packages/mcp-server/README.md",
                      ":(exclude)packages/mcp-server/test/lookup.test.mjs"]
            self.assertEqual(_read(os.path.join(ROOT, "packages", "mcp-server", "README.md"), encoding="utf-8"),
                             self._git("packages/mcp-server/README.md").replace("127 RPC-observed protocols", "135 RPC-observed protocols", 1))
            # the lookup test's published counts and its list of aliased protocols follow the catalogue; nothing else of the test moved
            t_now = _read(os.path.join(ROOT, "packages", "mcp-server", "test", "lookup.test.mjs"), encoding="utf-8")
            t_base = self._git("packages/mcp-server/test/lookup.test.mjs")
            strip = lambda t: re.sub(r"const PUBLISHED = Object\.freeze\(\{[^\n]*\n", "", re.sub(r"assert\.deepEqual\(aliased\.map\(\(x\) => x\.slug\), \[[^\]]*\]\);", "", t))
            self.assertEqual(strip(t_now), strip(t_base))
            self.assertIn("protocols: 324, briefs: 18, easAttestedProtocols: 189, rpcObservedProtocols: 135", t_now)
        out = subprocess.run(["git", "-c", "safe.directory=*", "-C", ROOT, "diff", self.BASE, "--", *paths], capture_output=True)
        self.assertEqual(out.returncode, 0)
        self.assertEqual(out.stdout, b"")
        # app.src.js / app.js at WATCH_BASE: BASE with the request form's issuer track renamed (URGENCY_MOVE) and the protocol
        # combobox's Tab / focus-leave dismissal (COMBO_MOVES), byte for byte otherwise (the /watch/ commit's JS: the app harness)
        for p in ("tools/app.src.js", "docs/app.js"):
            base = self._git(p)
            self.assertEqual(base.count(self.URGENCY_MOVE[0]), 1, p)
            want = base.replace(*self.URGENCY_MOVE)
            for a, b in self.COMBO_MOVES[p]:
                self.assertEqual(want.count(a), 1, (p, a))
                want = want.replace(a, b)
            self.assertEqual(self._git(p, rev=self.WATCH_BASE), want, p)
        # styles.css: BASE plus the one focus rule after the button variants (FOCUS_MOVE), byte for byte, then only the /watch/ rules
        base = self._git("docs/styles.css")
        self.assertEqual(base.count(self.FOCUS_MOVE[0]), 1)
        css, want = _read(os.path.join(ROOT, "docs", "styles.css"), encoding="utf-8"), base.replace(*self.FOCUS_MOVE)
        self.assertEqual(css[:len(want)], want)
        tail = re.sub(r"/\*.*?\*/", "", css[len(want):], flags=re.S)
        sels = [x.strip() for pre in re.findall(r"([^{}]+)\{", tail) if not pre.strip().startswith("@media") for x in pre.split(",")]
        self.assertTrue(sels)
        self.assertEqual([x for x in sels if not self.WATCH_CSS_TAIL.search(x)], [])
        # the scorecard commit itself never touches packages/mcp-server/ (checked whenever f7ea61a7..b80f21eb is in the history)
        if all(subprocess.run(["git", "-c", "safe.directory=*", "-C", ROOT, "merge-base", "--is-ancestor", c, "HEAD"], capture_output=True).returncode == 0
               for c in self.CUT):
            out = subprocess.run(["git", "-c", "safe.directory=*", "-C", ROOT, "diff", f"{self.CUT[0]}..{self.CUT[1]}", "--", "packages/mcp-server/"],
                                 capture_output=True)
            self.assertEqual((out.returncode, out.stdout), (0, b""))

    def test_joined_rows_cite_their_siblings_on_one_evidence_tag(self):
        joined = {sid: e["after"]["additionalEvidenceRecordIds"] for sid, e in self.EXP.items()
                  if e["after"]["additionalEvidenceRecordIds"] and sid not in self.DEC02_REF and sid not in self.DEC04A_REF}
        # 2 Dec 2026: 19 less inverse-finance-firm:emergency (DEC02: one current record); 4 Dec 2026 (DEC04A): less infinifi:emergency (its
        # successor record reads the role admin and the 4-of-7 Team Safe in one record)
        self.assertEqual(len(joined), 17)
        for sid, ids in joined.items():
            s, k = sid.rsplit(":", 1)
            html = _read(os.path.join(ROOT, "docs", "protocols", s, "index.html"), encoding="utf-8")
            row = re.search(r'<div[^>]*data-factor="%s"[^>]*>.*?</div>' % k, html, re.S).group(0)
            ev = re.findall(r'<small class="ev"[^>]*>', row)
            self.assertEqual(len(ev), 1, sid)
            self.assertIn(f'data-record-id="{self.EXP[sid]["after"]["evidenceRecordId"]}"', ev[0], sid)
            self.assertIn(f'data-additional-record-ids="{",".join(ids)}"', ev[0], sid)
        others = sum(_read(os.path.join(ROOT, "docs", "protocols", s, "index.html"), encoding="utf-8").count("data-additional-record-ids")
                     for s in CARDS)
        # DEC04A: euler-v2-evk's quorum and emergency rows cite the re-read and the Sprint 18 record beside it, on one evidence tag
        html = _read(os.path.join(ROOT, "docs", "protocols", "euler-v2-evk", "index.html"), encoding="utf-8")
        for k in ("quorum", "emergency"):
            row = re.search(r'<div[^>]*data-factor="%s"[^>]*>.*?</div>' % k, html, re.S).group(0)
            ev = re.findall(r'<small class="ev"[^>]*>', row)
            self.assertEqual(ev, ['<small class="ev" data-record-id="euler-v2-operational-safe-4-of-7-rpc-20261202" '
                                  'data-additional-record-ids="euler-v2-evk-factorygovernor-4d-timelock-s18">'], k)
        self.assertEqual(others, len(joined) + 2)


    def test_sc87_01_citation_links_on_changed_cards_only(self):
        # every cited record of a changed card is a link to its row (#<record id>): one per segment of the caption head, the visible text
        # unchanged; one evidence tag (data-record-id only on it); the 229 clean pages carry no citation link at all
        import html as H
        for s in sorted(self.pages):
            page = _read(os.path.join(ROOT, "docs", "protocols", s, "index.html"), encoding="utf-8")
            for k in ("upgrade", "timelock", "quorum", "emergency", "parity"):
                f = self.N[(s, k)]
                if not f.get("evidenceRecordId"):
                    continue
                row = re.search(r'<div data-factor="%s"[^>]*>.*?</div>' % k, page, re.S).group(0)
                tag = re.search(r'<small class="ev"[^>]*>(.*?)</small>', row, re.S)
                ids = [f["evidenceRecordId"]] + list(f.get("additionalEvidenceRecordIds") or [])
                hrefs = re.findall(r'<a href="([^"]+)"', tag.group(1))
                self.assertEqual(hrefs, [f"/protocols/{s}/#{i}" for i in ids], (s, k))
                self.assertEqual(row.count("data-record-id="), 1, (s, k))
                for i in ids:
                    self.assertRegex(page, r'<article\b[^>]*\bid="%s"' % re.escape(i), (s, k, i))
                self.assertEqual(H.unescape(re.sub(r"<[^>]+>", "", tag.group(1))), "Evidence: " + f["evidenceCaption"], (s, k))
                self.assertIn("min-height:24px", tag.group(1))
        for s in sorted(set(CARDS) - self.pages):
            page = _read(os.path.join(ROOT, "docs", "protocols", s, "index.html"), encoding="utf-8")
            self.assertNotRegex(page, r'<small class="ev"[^>]*>Evidence: <a ', s)


    def test_cards_draw_reviewed_chainsays_without_truncation(self):
        # SC87R4-01: an aligned_baseline card draws its reviewed chainSays (never "Matches the docs" over it), and no drawn line ends in "…"
        import render_x_cards_raster as RX
        feed = [i for i in j("api", "v1", "x-feed.json")["items"] if i["slug"] in self.pages]
        custom = 0
        for it in feed:
            cs = (it.get("chainSays") or "").strip()
            if it["kind"] == "aligned_baseline" and cs.lower() not in ("", "the same, so docs and chain match"):
                custom += 1
                self.assertEqual(RX.card_rows(it)[1][1], RX.cap(cs), it["feedId"])
        self.assertEqual(custom, 22)
        by = {i["slug"]: i for i in feed}
        self.assertIn("Aragon identity not resolved in this read", RX.card_rows(by["steakhouse-prime-usdc-base"])[1][1])
        self.assertIn("direct pause not verified", RX.card_rows(by["railgun"])[1][1])
        fonts = os.environ.get("PACTA_CARD_FONT_DIR", "/home/pacta-gemini/workspace/shared-specs/ibm-plex-ttf")
        if not os.path.exists(os.path.join(fonts, "IBMPlexSans-Regular.ttf")):
            self.skipTest("IBM Plex fonts not available for the drawn-line check")
        F = RX.Fonts(fonts)
        drawn = {it["slug"]: RX.drawn_lines(it, F) for it in feed}
        self.assertEqual([(s, lab) for s, rows in drawn.items() for lab, ls in rows if ls and ls[-1].endswith("…")], [])
        self.assertIn("direct pause not verified", " ".join(drawn["railgun"][1][1]))
        self.assertIn("Aragon identity not resolved in this read", " ".join(drawn["steakhouse-prime-usdc-base"][1][1]))


if __name__ == "__main__":
    unittest.main()
