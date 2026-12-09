#!/usr/bin/env python3
"""test_wallet_gap_provenance.py - a wallet gap states the evidence of the finding it shows (1 Dec 2026).

An RPC-pinned record of an EAS-attested protocol (rpc-pinned.json records_in_attested_protocols) is not EAS-attested. The wallet catalog
(/api/v1/wallet-tokens.json) carries that finding's record id, basis and own block (gapEvidence; the finding itself is flagged
provenance rpc_pinned), and keeps the attested matched record's own block and Base EAS UID apart from it, so the /scan/ gap never
shows the token's receipt as proof of the Delta. An attested lead finding gets no gapEvidence (the gap keeps the protocol's block and
UID). Checked here:
  - an INVENTED fixture (one protocol: an attested matched token record + a distinct, unattested RPC-pinned Delta at a later block,
    and the control with an attested Delta) through the build functions;
  - the built catalog and data/wallet-multicall-catalog.json for Zama and Polygon Bridge, the two such protocols (Polygon Bridge's
    lead finding is RPC-pinned since the re-read of 2 December 2026: the 4-of-12 mapping Safe record supersedes the attested 4-of-13
    one, and its attested matched record keeps its own block and UID);
  - the /request/ resolutions wrap each long address (and only addresses) inside its cell and never hide overflow;
  - a Sprint apply (apply_sprint28_attestation.publish_pinned, which Sprints 29-37 import) keeps the records_in_attested_protocols
    section and its summary count, on a temporary copy of rpc-pinned.json (the old behaviour fails build_site.load_pinned).
The rendered gap is checked by tools/app_harness.js walletRpcGapScenario (verify_site_v2.py). Offline; nothing in the repository is
written.

    python3 tools/test_wallet_gap_provenance.py
"""
import copy
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import build_site as BS  # noqa: E402

DOCS = os.path.join(ROOT, "docs")
UID_TOKEN = "0x" + "a1" * 32           # invented
UID_OTHER = "0x" + "b2" * 32           # invented
ZAMA_RPC, ZAMA_TOKEN = "zama-operator-staking-upgradeable-rpc-20261201", "zama-token-not-upgradeable-s33"
ZAMA_UID = "0x897aa17688d627e9d4fdd7a49c8f4c3a9d4b1943e24e03d7c744563895d9d03c"
POLY_RPC, POLY_ATT = "polygon-bridge-mapping-safe-4of12-rpc-20261202", "polygon-bridge-safe-threshold-s26"
POLY_UID = "0x6692c36731ecd514fb7a92fe3de0a6770b67f68f55eece26faa669c2c84b3a08"


def j(*p):
    with open(os.path.join(DOCS, *p), encoding="utf-8") as fh:
        return json.load(fh)


def fixture(lead):
    """An invented protocol: the attested token record at block 30,000,100 and the Delta, RPC-pinned at 30,000,200 (lead "rpc") or
    attested under a second UID (lead "attested")."""
    idx = {"entries": [{"id": "fixture-token-aligned", "chain": "ethereum", "block_number": 30000100, "base_eas_uid": UID_TOKEN}]}
    pinned = {BS.PINNED_IN_ATTESTED: {"entries": []}}
    delta = {"id": "fixture-staking-delta", "chain": "ethereum", "block_number": 30000200}
    if lead == "rpc":
        pinned[BS.PINNED_IN_ATTESTED]["entries"].append({**delta, "provenance": "rpc_pinned", "base_eas_uid": None})
    else:
        idx["entries"].append({**delta, "base_eas_uid": UID_OTHER})
    wd = {"changed": [{"parameter": "Fixture staking contracts", "observed": "upgradeable proxies", "documented": "cannot be upgraded",
                       "recordId": "fixture-staking-delta", "classification": "parameter_delta"}],
          "matched": [{"parameter": "Fixture token: not a proxy", "value": "matches the documentation", "recordId": "fixture-token-aligned"}]}
    return idx, pinned, wd


class FixtureEvidence(unittest.TestCase):
    def test_rpc_pinned_lead_finding_keeps_its_own_evidence(self):
        idx, pinned, wd = fixture("rpc")
        ev = BS.wallet_record_evidence(idx, pinned)
        gev = BS.wallet_gap_evidence(wd, ev)
        self.assertEqual(gev, {"recordId": "fixture-staking-delta", "provenance": "rpc_pinned", "easAttested": False, "chain": "ethereum",
                               "blockNumber": 30000200, "baseEasUid": None,
                               "attestedRecord": {"recordId": "fixture-token-aligned", "chain": "ethereum", "blockNumber": 30000100,
                                                  "baseEasUid": UID_TOKEN}})
        out = BS.wallet_what_differs(wd, ev)
        self.assertEqual(out["changed"][0], {**wd["changed"][0], "provenance": "rpc_pinned", "easAttested": False, "chain": "ethereum",
                                             "blockNumber": 30000200})
        self.assertEqual(out["matched"], wd["matched"])          # the attested record is unchanged
        self.assertNotIn("provenance", wd["changed"][0])         # the lookup item is never modified in place

    def test_attested_lead_finding_gets_no_gap_evidence(self):
        idx, pinned, wd = fixture("attested")
        ev = BS.wallet_record_evidence(idx, pinned)
        self.assertIsNone(BS.wallet_gap_evidence(wd, ev))
        self.assertEqual(BS.wallet_what_differs(wd, ev), wd)

    def test_a_record_cannot_be_both(self):
        idx, pinned, _ = fixture("rpc")
        pinned[BS.PINNED_IN_ATTESTED]["entries"][0]["id"] = "fixture-token-aligned"
        with self.assertRaises(AssertionError):
            BS.wallet_record_evidence(idx, pinned)


class BuiltCatalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wt = j("api", "v1", "wallet-tokens.json")
        with open(os.path.join(ROOT, "data", "wallet-multicall-catalog.json"), encoding="utf-8") as fh:
            cls.cat = json.load(fh)
        cls.rec = {e["id"]: e for e in j("api", "v1", "rpc-pinned.json")[BS.PINNED_IN_ATTESTED]["entries"]}
        cls.idx = {e["id"]: e for e in j("api", "v1", "index.json")["entries"]}

    def test_zama_gap_evidence_is_the_rpc_record(self):
        z = self.wt["protocols"]["zama"]
        rpc, tok = self.rec[ZAMA_RPC], self.idx[ZAMA_TOKEN]
        self.assertEqual((rpc["block_number"], rpc["base_eas_uid"], tok["block_number"], tok["base_eas_uid"]), (26535283, None, 26452373, ZAMA_UID))
        self.assertEqual(z["gapEvidence"], {"recordId": ZAMA_RPC, "provenance": "rpc_pinned", "easAttested": False, "chain": "ethereum",
                                            "blockNumber": 26535283, "baseEasUid": None,
                                            "attestedRecord": {"recordId": ZAMA_TOKEN, "chain": "ethereum", "blockNumber": 26452373,
                                                               "baseEasUid": ZAMA_UID}})
        c0 = z["whatDiffers"]["changed"][0]
        self.assertEqual((c0["recordId"], c0["provenance"], c0["easAttested"], c0["blockNumber"]), (ZAMA_RPC, "rpc_pinned", False, 26535283))
        self.assertEqual([m["recordId"] for m in z["whatDiffers"]["matched"]], [ZAMA_TOKEN])
        self.assertNotIn("provenance", z["whatDiffers"]["matched"][0])
        # the token's UID: the protocol's attestation list and the matched record only, never the Delta's evidence
        self.assertEqual(z["baseEasUids"], [ZAMA_UID])
        self.assertNotIn(ZAMA_UID, json.dumps({k: v for k, v in z["gapEvidence"].items() if k != "attestedRecord"}))

    def test_only_rpc_pinned_lead_findings_carry_gap_evidence(self):
        with_ev = sorted(s for s, p in self.wt["protocols"].items() if "gapEvidence" in p)
        rpc_lead = sorted(s for s, p in self.wt["protocols"].items()
                          if (((p.get("whatDiffers") or {}).get("changed") or [{}])[0].get("recordId")) in self.rec)
        # 4 Dec 2026 (DEC04A): the nine Deltas and ether.fi's Protective whose card leads with an RPC-pinned record of 4 December 2026
        # DEC04B: and lagoon, whose card leads with its RPC-pinned record of 4 December 2026 (Delta)
        lead = ["ether-fi-core-eeth-weeth", "euler-v2-evk", "hakka-finance", "infinifi", "ipor-fusion", "lagoon", "polygon-bridge",
                "taiko-bridge", "whales-market", "yearn-v3", "yo-protocol", "zama"]
        self.assertEqual(with_ev, lead)
        self.assertEqual(rpc_lead, lead)
        flagged = sorted(c["recordId"] for p in self.wt["protocols"].values() for k in ("changed", "matched", "uncompared")
                         for c in (p.get("whatDiffers") or {}).get(k) or [] if c.get("provenance") == "rpc_pinned")
        self.assertEqual(flagged, sorted(r for r in self.rec if any(r == c.get("recordId") for p in self.wt["protocols"].values()
                                                                  for k in ("changed", "matched", "uncompared")
                                                                  for c in (p.get("whatDiffers") or {}).get(k) or [])))

    def test_polygon_gap_evidence_is_the_rpc_record(self):
        p = self.wt["protocols"]["polygon-bridge"]
        rpc, att = self.rec[POLY_RPC], self.idx[POLY_ATT]
        self.assertEqual((rpc["block_number"], rpc["base_eas_uid"], att["block_number"], att["base_eas_uid"]), (26541848, None, 26438867, POLY_UID))
        self.assertEqual(p["gapEvidence"], {"recordId": POLY_RPC, "provenance": "rpc_pinned", "easAttested": False, "chain": "ethereum",
                                            "blockNumber": 26541848, "baseEasUid": None,
                                            "attestedRecord": {"recordId": POLY_ATT, "chain": "ethereum", "blockNumber": 26438867,
                                                               "baseEasUid": POLY_UID}})
        c0 = p["whatDiffers"]["changed"][0]
        self.assertEqual((c0["recordId"], c0["provenance"], c0["easAttested"], c0["blockNumber"]), (POLY_RPC, "rpc_pinned", False, 26541848))
        self.assertNotIn(POLY_UID, json.dumps({k: v for k, v in p["gapEvidence"].items() if k != "attestedRecord"}))
        # the superseded attested 4-of-13 record is no finding of the wallet catalog
        self.assertNotIn("polygon-bridge-mapping-safe-4of13-s30", json.dumps(p))

    def test_multicall_catalog_row_keeps_the_two_records_apart(self):
        rows = [r for ch in ("ethereum", "base") for r in self.cat[ch] if r["slug"] == "zama"]
        self.assertEqual(len(rows), 1)
        r = rows[0]
        # the row's own fields describe its contract (the ZAMA token) and its attested record; the Delta's evidence is gapEvidence
        self.assertEqual((r["address"], r["grade"], r["easAttested"], r["pinnedBlock"], r["baseEasUids"]),
                         ("0xA12CC123ba206d4031D1c7f6223D1C2Ec249f4f3", "DELTA", True, 26452373, [ZAMA_UID]))
        self.assertEqual(r["gapEvidence"], self.wt["protocols"]["zama"]["gapEvidence"])
        poly = [x for ch in ("ethereum", "base") for x in self.cat[ch] if x["slug"] == "polygon-bridge"]
        self.assertEqual(len(poly), 4)
        for x in poly:
            self.assertEqual(x["grade"], "DELTA")
            self.assertEqual(x["gapEvidence"], self.wt["protocols"]["polygon-bridge"]["gapEvidence"])
        # 4 Dec 2026 (DEC04A): + the rows of the ten protocols whose wallet gap now leads with a record of 4 December 2026 (46 rows)
        ev_slugs = sorted(s for s, p in self.wt["protocols"].items() if "gapEvidence" in p)
        self.assertEqual(sorted({x["slug"] for ch in ("ethereum", "base") for x in self.cat[ch] if "gapEvidence" in x}), ev_slugs)
        self.assertEqual(sum("gapEvidence" in x for ch in ("ethereum", "base") for x in self.cat[ch]), 55)   # DEC04B: + Lagoon's 4 rows
        for ch in ("ethereum", "base"):
            for x in self.cat[ch]:
                if x["slug"] in ev_slugs:
                    self.assertEqual(x.get("gapEvidence"), self.wt["protocols"][x["slug"]]["gapEvidence"], x["address"])


class RequestEvidenceWrap(unittest.TestCase):
    def test_addresses_wrap_and_nothing_hides_overflow(self):
        css = BS.REQ_RES_CSS
        # only an address may wrap at any character: a paragraph-wide rule would also split ordinary words once a desktop column
        # shrinks to its min-content width
        self.assertIn("table.rr-tbl .rr-addr{overflow-wrap:anywhere}", css)
        # 3 Dec 2026: ... and the receipt's resolutions link, whose text is one URL with no space (it must wrap on a 390 px phone)
        self.assertIn("#req-done [data-req-res]{overflow-wrap:anywhere}", css)
        # 9 Dec 2026: the receipt shows the POST call and its JSON body as text; the body has no space either
        self.assertIn("#req-done [data-req-body]{overflow-wrap:anywhere}", css)
        self.assertEqual(len(re.findall(r"overflow-wrap|word-break", css)), 3)
        # below 900 px the rows stack (the six columns need about 810 px with the evidence open), so no width between the phone and
        # the desktop layout scrolls the table sideways; the two queries meet with no gap
        self.assertEqual(re.findall(r"@media \((m(?:in|ax)-width:\d+px)\)", css), ["min-width:900px", "max-width:899px"])
        # the one rule that hides overflow is the visually hidden header row of the phone layout (pre-existing); no cell, evidence
        # paragraph or wrapper clips its text
        hiding = [m.group(1).strip() for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css) if "overflow:hidden" in m.group(2).replace(" ", "")]
        self.assertEqual(hiding, ["table.rr-tbl thead"])
        with open(os.path.join(DOCS, "request", "index.html"), encoding="utf-8") as fh:
            page = fh.read()
        self.assertEqual(page.count(css), 1)
        addr = re.compile(r"0x[0-9a-fA-F]{40}")
        # 6 Dec 2026: an address (20 bytes) or a block hash (32 bytes), each whole
        value = re.compile(r"(?<![0-9A-Za-z])0x(?:[0-9a-fA-F]{64}|[0-9a-fA-F]{40})(?![0-9A-Za-z])")
        with open(os.path.join(DOCS, "api", "v1", "request-resolutions.json"), encoding="utf-8") as fh:
            items = json.load(fh)["items"]
        # 6 Dec 2026: the table prints the newest report first (submitted day, then checked day, then the later JSON entry)
        rows = [it for _, it in sorted(enumerate(items), key=lambda x: (x[1]["submitted_date"], x[1]["checked_date"], x[0]), reverse=True)]
        want = [a for it in rows for k in ("action_taken", "finding") for a in value.findall(it[k])]
        # 3 Dec 2026: + the two Safes of REQ-2026-600f33ba's finding (3F); 4 Dec 2026: + the 12 addresses of each REPAYER Safe finding;
        # 6 Dec 2026: + the 8 addresses of Concrete's finding, and the 4 addresses and the one block hash of Lagoon's; 7 Dec 2026: + the 6
        # addresses and one block hash of Hakka Finance's, the 4 and one of Odyssey Finance's, and the 20 and one of Concrete's follow-up;
        # 9 Dec 2026: + the 4 addresses and one block hash of StableHodl's finding
        self.assertEqual((sum(len(a) == 42 for a in want), sum(len(a) == 66 for a in want)), (80, 5))
        sec = page[page.index('id="resolutions"'):page.index("</section>", page.index('id="resolutions"'))]
        # every address (and block hash) of the resolutions is printed once, inside its own span, in the table's order
        self.assertEqual(re.findall(r'<span class="rr-addr">(0x[0-9a-fA-F]{64}|0x[0-9a-fA-F]{40})</span>', sec), want)
        self.assertEqual(addr.findall(re.sub(r'<span class="rr-addr">0x(?:[0-9a-fA-F]{64}|[0-9a-fA-F]{40})</span>', "", sec)), [])
        # the span adds no character: without its tags each text is the escaped JSON text
        for it in items:
            for k in ("action_taken", "finding"):
                out = BS.rr_text(it[k])
                self.assertEqual(out.replace('<span class="rr-addr">', "").replace("</span>", ""), BS.E(it[k]))
                self.assertIn(out, sec)


class SprintApplyKeepsSection(unittest.TestCase):
    """publish_pinned on a temporary copy of rpc-pinned.json, with a staged bundle that re-pins every published record unchanged and
    adds none (no conversion): the records_in_attested_protocols section and its summary count stay."""

    def setUp(self):
        import apply_sprint28_attestation as A
        self.A = A
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = (A.PINNED, A.HERE)
        src = os.path.join(DOCS, "api", "v1", "rpc-pinned.json")
        with open(src, encoding="utf-8") as fh:
            self.before = json.load(fh)
        A.PINNED, A.HERE = os.path.join(self.tmp.name, "rpc-pinned.json"), self.tmp.name
        with open(A.PINNED, "w", encoding="utf-8") as fh:
            json.dump(self.before, fh)
        self.staged = {"rpc_pinned": {"pinned_heads": copy.deepcopy(self.before["pinned_heads"]), "repinned": copy.deepcopy(self.before["entries"]),
                                      "entries": []},
                       "converts_rpc_pinned": [], "pins": {"ethereum": {"timestamp": 1764592343}}}

    def tearDown(self):
        self.A.PINNED, self.A.HERE = self.saved
        self.tmp.cleanup()

    def test_section_and_count_survive(self):
        p = self.A.publish_pinned(self.staged)
        key = self.A.IN_ATTESTED
        self.assertEqual(p[key], self.before[key])
        self.assertEqual(p["summary"][key], len(self.before[key]["entries"]))
        self.assertEqual({k: v for k, v in p["summary"].items() if k != key}, {k: v for k, v in self.before["summary"].items() if k != key})
        BS.load_pinned(self.A.PINNED)                            # the build accepts the written file

    def test_old_summary_rewrite_is_rejected_by_the_build(self):
        bad = copy.deepcopy(self.before)
        bad["summary"].pop(self.A.IN_ATTESTED)                   # what publish_pinned wrote before (summary rebuilt without the count)
        path = os.path.join(self.tmp.name, "old.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(bad, fh)
        with self.assertRaises(AssertionError):
            BS.load_pinned(path)

    def test_a_converted_protocol_cannot_hold_such_a_record(self):
        slug = self.before[self.A.IN_ATTESTED]["entries"][0]["slug"]
        self.staged["converts_rpc_pinned"] = {slug: {}}
        with self.assertRaises(SystemExit):
            self.A.publish_pinned(self.staged)


if __name__ == "__main__":
    unittest.main(verbosity=2)
