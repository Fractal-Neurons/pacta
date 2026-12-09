"""Offline test of the 2 December 2026 re-read and the status JSON (0 network calls).

1. Supersession: the four superseded Base-EAS-attested records stay in /api/v1/index.json and on their pages, labelled with the record
   that supersedes them; no status, count, finding or badge comes from them.
2. The four moved protocols: Chainlink CCIP Aligned (RPC-pinned, badge "Aligned · RPC-Pinned"), Polygon Bridge Delta on the 4-of-12 read,
   Inverse Finance Delta on its Sprint 30 record, Ethena still Delta on the one-day timelock.
3. /protocols/<slug>.json for every published protocol, /protocols/index.json and /request/resolutions.json: exact keys, neutral words,
   every value equal to the page's status header.
4. The 21 November 2026 rule: no key and no status word "verified" (or "unverified") in the new JSON, the status header or the /request/
   section ("verifier" in a contract or record name is another word).
5. The count key: Delta protocols against their open Delta records, recounted here from the published files.
3 Dec 2026: 3F's second RPC-pinned record (REQ-2026-600f33ba) moves 3F from Observed to Delta: one more Delta protocol with one open
Delta record, one Observed and one RPC-observed badge fewer, one more report from outside.
4 Dec 2026: the 34 further compared RPC-pinned records move 33 more protocols from Observed: 5 to Delta (one open Delta record each) and 28
to Aligned (badge "Aligned · RPC-Pinned").
4 Dec 2026 (DEC04A): the 19 reviewed RPC-pinned records of 18 EAS-attested protocols supersede nine more attested records (eight still
Delta or re-read, Tori's closed in the docs): nine more Delta protocols with one open Delta record each, the Changed-recently, Docs-updated
and six Unresolved protocols move, and records_in_attested_protocols grows from 4 to 23.
4 Dec 2026 (DEC04B): Lagoon's RPC-pinned record of 4 December 2026 supersedes its Sprint 29 record (still Delta): Lagoon moves from
Unresolved to Delta with one open Delta record (records_in_attested_protocols 24); 3F's REPAYER Safe record gives 3F a second open Delta
record; two more reports from outside (REQ-2026-4f0c1346, REQ-2026-2623f12b).
7 Dec 2026: three more reports from outside (REQ-2026-1912b1db, REQ-2026-d0e12473, REQ-2026-7b41114e) join before the closure row; no
status or count moves.

    python3 tools/test_reread_json_20261202.py
"""
import glob
import html
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
DOCS = os.path.join(ROOT, "docs")
BASE_URL = "https://pacta.wtf"


def j(*p):
    with open(os.path.join(DOCS, *p), encoding="utf-8") as f:
        return json.load(f)


def read(*p):
    with open(os.path.join(DOCS, *p), encoding="utf-8") as f:
        return f.read()


def keys(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from keys(v)
    elif isinstance(x, list):
        for v in x:
            yield from keys(v)


SUPERSEDED = {"chainlink-ccip-timelock-proposers-s24": ("chainlink-ccip-timelock-proposers-rpc-20261202", "closed_on_chain", "Closed on chain"),
              "polygon-bridge-mapping-safe-4of13-s30": ("polygon-bridge-mapping-safe-4of12-rpc-20261202", "still_delta", "Superseded"),
              "ethena-minting-rlusd-usat-onboarding-ops": ("ethena-minting-ops-executed-rpc-20261202", "still_delta", "Superseded"),
              "inverse-finance-firm-policy-safe": ("inverse-firm-policy-safe-3of6-s30", "still_delta", "Superseded"),
              # 4 Dec 2026 (DEC04A): the nine attested records the reviewed RPC-pinned records of 4 December 2026 supersede
              "tori-trusd-timelock-admin-undocumented-timelock-s32": ("tori-trusd-24h-timelock-aligned-recheck-rpc-20261202", "closed_in_docs",
                                                                      "Closed in the docs"),
              "etherfi-core-timelock-op-0x244e": ("etherfi-core-op-0x244e-executed-10d-timelock-rpc-20261202", "still_delta", "Superseded"),
              "yearn-v3-ychad-safe-signers-s28": ("yearn-v3-ychad-6-of-9-recheck-past-72h-rpc-20261202", "still_delta", "Superseded"),
              "hakka-multisig-undocumented-signer-s34": ("hakka-multisig-2-of-4-live-docs-recheck-rpc-20261202", "still_delta", "Superseded"),
              "infinifi-pause-role-admin-minor-roles-s20": ("infinifi-pause-role-admin-minor-roles-live-docs-rpc-20261202", "still_delta",
                                                            "Superseded"),
              "odyssey-finance-governor-safe-2-of-4-vs-3-of-5-s37": ("odyssey-governor-safe-2-of-4-live-docs-rpc-20261202", "still_delta",
                                                                     "Superseded"),
              "taiko-dao-emergency-multisig-4-of-5-s34": ("taiko-dao-council-4-of-5-live-docs-rpc-20261202", "still_delta", "Superseded"),
              "whales-market-upgradeability-s28": ("whales-market-premarket-proxy-live-docs-rpc-20261202", "still_delta", "Superseded"),
              "yo-protocol-approval-registry-owner-admin-safe-s22": ("yo-protocol-approval-registry-untimed-safe-live-docs-rpc-20261202",
                                                                     "still_delta", "Superseded"),
              # 4 Dec 2026 (DEC04B): Lagoon's Sprint 29 record, re-read on 4 December 2026
              "lagoon-vault-beacon-upgrade-delay-s29": ("lagoon-vault-beacon-upgrade-delay-rpc-20261204", "still_delta", "Superseded")}
# 4 Dec 2026 (DEC04A): their reviewed records carry no "supersedes" key (the registry links them) and follow the protocol's attested records
DEC04A_SUP = set(list(SUPERSEDED)[4:])
STATUS_WORD = {"delta": "Delta", "aligned": "Aligned", "protective": "Protective", "observed": "Observed", "unresolved": "Unresolved",
               "recent_change": "Changed recently", "docs_updated": "Docs updated"}
TOP = ["schema", "fields", "protocol", "slug", "page", "status", "statusKey", "chain", "chains", "pinnedBlock", "blockHash", "readMethod",
       "readDate", "readTimeUtc", "readTimeBasis", "statusRecordId", "finding", "differences", "contracts", "counts", "findings", "sources"]
FINDING = {"recordId", "surface", "status", "classification", "current", "readMethod", "chain", "pinnedBlock", "blockHash", "readDate",
           "readTimeUtc", "readTimeBasis", "targetContract", "targetLabel", "page"}
PROTECT = ("dydx-v3", "gmx", "usd-ai", "optimism-bridge")   # open external pull requests: untouched


class Reread(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = j("api", "v1", "index.json")
        cls.pin = j("api", "v1", "rpc-pinned.json")
        cls.cards = {c["slug"]: c for c in j("api", "v1", "scorecards.json")["protocols"]}
        cls.records = {e["id"]: e for e in cls.idx["entries"] + cls.pin["entries"] + cls.pin["records_in_attested_protocols"]["entries"]}
        cls.docs = {os.path.basename(p)[:-5]: j("protocols", os.path.basename(p)) for p in glob.glob(os.path.join(DOCS, "protocols", "*.json"))
                    if os.path.basename(p) != "index.json"}
        cls.index = j("protocols", "index.json")
        cls.chains = {e["slug"]: e for e in j("api", "v1", "controller-chains.json")["entries"]}
        cls.res = j("request", "resolutions.json")
        with open(os.path.join(HERE, "scorecard_corrections.json"), encoding="utf-8") as f:
            cls.corr = json.load(f)

    # 1 ---------------------------------------------------------------------------------------------------------------------------
    def test_superseded_registry_index_and_records(self):
        reg = self.corr["supersededRecords"]["records"]
        self.assertEqual({k: (v["by"], v["reason"], v["label"]) for k, v in reg.items()}, SUPERSEDED)
        self.assertEqual(set(self.idx["superseded_records"]), set(SUPERSEDED))
        for rid, (by, reason, label) in SUPERSEDED.items():
            self.assertIn(rid, {e["id"] for e in self.idx["entries"]}, rid)          # the attested record stays attested in index.json
            self.assertIn(by, self.records, by)
            self.assertFalse(reg[rid]["notifiedByPacta"])
            if by.endswith(("-rpc-20261202", "-rpc-20261204")):
                n = self.records[by]
                if rid in DEC04A_SUP:
                    self.assertEqual((n["provenance"], n.get("supersedes", "-"), n["base_eas_uid"]), ("rpc_pinned", "-", None), by)
                else:
                    self.assertEqual((n["provenance"], n["supersedes"], n["base_eas_uid"]), ("rpc_pinned", rid, None), by)
                self.assertIn(by, {e["id"] for e in self.pin["records_in_attested_protocols"]["entries"]})
                self.assertNotIn(by, {e["id"] for e in self.pin["entries"]})
        self.assertEqual(self.pin["summary"]["records_in_attested_protocols"], 24)   # 4 Dec 2026 (DEC04A): + 19; DEC04B: + Lagoon's

    def test_superseded_records_are_labelled_on_their_pages(self):
        for rid, (by, _, label) in SUPERSEDED.items():
            slug = self.docs_slug(rid)
            page = read("protocols", slug, "index.html")
            art = re.search(r'<article class="memo-sec" id="%s" data-superseded>(.*?)</article>' % re.escape(rid), page, re.S)
            self.assertIsNotNone(art, rid)
            self.assertIn(f'<span class="badge plain" data-superseded-by="{by}">{label}</span>', art.group(1))
            self.assertIn(f'<dt>Superseded by</dt><dd><a href="#{by}">', art.group(1))
            self.assertIn("data-superseded-note", art.group(1))
            later = re.search(r'<article class="memo-sec" id="%s">(.*?)</article>' % re.escape(by), page, re.S)
            self.assertIn(f'<dt>Supersedes</dt><dd><a href="#{rid}">', later.group(1))
            # the later record directly follows the superseded one when it is an RPC-pinned record of the re-read
            if by.endswith(("-rpc-20261202", "-rpc-20261204")):
                ids = re.findall(r'<article class="memo-sec" id="([^"]+)"', page)
                if rid in DEC04A_SUP:   # after the protocol's attested records (sorted by id), so after the one it supersedes
                    self.assertGreater(ids.index(by), ids.index(rid), slug)
                else:
                    self.assertEqual(ids[ids.index(rid) + 1], by, slug)

    def docs_slug(self, rid):
        return next(s for s, d in self.docs.items() if any(f["recordId"] == rid for f in d["findings"]))

    # 2 ---------------------------------------------------------------------------------------------------------------------------
    def test_the_four_moved_protocols(self):
        c = self.cards
        self.assertEqual((c["chainlink-ccip"]["grade"], c["chainlink-ccip"]["deltas"]), ("aligned", 0))
        self.assertEqual(c["chainlink-ccip"]["evidence"]["recordId"], "chainlink-ccip-timelock-proposers-rpc-20261202")
        self.assertEqual(c["chainlink-ccip"]["evidence"].get("provenance"), "rpc_pinned")
        self.assertEqual((c["polygon-bridge"]["grade"], c["polygon-bridge"]["evidence"]["recordId"]),
                         ("delta", "polygon-bridge-mapping-safe-4of12-rpc-20261202"))
        self.assertEqual(c["polygon-bridge"]["finding"], "Custom ChildERC20 mapping Safe: 4-of-12 (docs: 4/8)")
        self.assertEqual((c["inverse-finance-firm"]["grade"], c["inverse-finance-firm"]["evidence"]["recordId"]),
                         ("delta", "inverse-firm-policy-safe-3of6-s30"))
        self.assertEqual(c["ethena-usde-susde"]["grade"], "delta")
        for s, c_ in c.items():   # no card cites a superseded record anywhere in its evidence
            self.assertNotIn(c_["evidence"]["recordId"], SUPERSEDED, s)
            for f in c_["factors"]:
                for rid in [f.get("evidenceRecordId")] + list(f.get("additionalEvidenceRecordIds") or []):
                    self.assertNotIn(rid, SUPERSEDED, (s, f["key"]))
                self.assertFalse(any((f.get("evidence") or "").startswith(r + ":") for r in SUPERSEDED), (s, f["key"]))
        chainlink = read("protocols", "chainlink-ccip", "index.html")
        self.assertIn('alt="Pacta Control Plane: Aligned · RPC-Pinned"', chainlink)
        self.assertNotIn("Aligned · Base EAS</b> shield", chainlink.split('id="embed-badge"')[0][-200:])
        self.assertIn("Aligned · RPC-Pinned", read("badges", "chainlink-ccip.svg"))
        lk = {i["slug"]: i for i in j("api", "v1", "lookup.json")["items"]}
        self.assertEqual(lk["chainlink-ccip"]["classification"], "aligned_baseline")
        sup = {s_["id"]: s_.get("supersededBy") for s_ in lk["chainlink-ccip"]["surfaces"]}
        self.assertEqual(sup["chainlink-ccip-timelock-proposers-s24"], "chainlink-ccip-timelock-proposers-rpc-20261202")
        prot = {p["slug"]: p for p in j("api", "v1", "protocols.json")["protocols"]}
        self.assertEqual(prot["chainlink-ccip"]["badge"]["tier"], "aligned_rpc_pinned")
        self.assertEqual(j("api", "v1", "protocols.json")["totals"]["badgeTiers"],
                         # 4 Dec 2026 (DEC04A): the 18 protocols of the 19 reviewed RPC-pinned records; DEC04B: lagoon Unresolved -> Delta
                         {"aligned": 116, "aligned_rpc_pinned": 37, "parameter_delta": 65, "rpc_observed": 101, "unresolved": 5})
        feed = {i["slug"]: i for i in j("api", "v1", "x-feed.json")["items"] if i["kind"] != "radar_timelock"}
        self.assertEqual((feed["chainlink-ccip"]["kind"], feed["chainlink-ccip"]["easUid"]), ("aligned_baseline", None))
        self.assertNotIn("attested on Base", feed["chainlink-ccip"]["mainPostText"])
        self.assertEqual(feed["polygon-bridge"]["chainSays"], "a 4-of-12 Safe")
        self.assertEqual(feed["inverse-finance-firm"]["chainSays"], "a 3-of-6 Policy Committee Safe")

    def test_open_external_pr_slugs_untouched(self):
        for s in PROTECT:
            self.assertFalse(any(self.records[r].get("slug") == s or self.docs_slug(r) == s for r in SUPERSEDED), s)
            self.assertNotIn(s, {e["slug"] for e in self.pin["records_in_attested_protocols"]["entries"]})

    # 3 ---------------------------------------------------------------------------------------------------------------------------
    def test_one_json_per_published_protocol(self):
        self.assertEqual(set(self.docs), set(self.cards))
        self.assertEqual(len(self.docs), 324)
        for s, d in self.docs.items():
            # the 36 protocols with an indexed controller chain (api/v1/controller-chains.json) carry it last, as controllerChain
            self.assertEqual(list(d), TOP + (["controllerChain"] if s in self.chains else []), s)
            self.assertEqual((d["schema"], d["slug"], d["page"]), ("pacta.protocol_status.v1", s, f"{BASE_URL}/protocols/{s}/"))
            self.assertEqual(d["status"], STATUS_WORD[self.cards[s]["grade"]], s)
            self.assertEqual(d["statusKey"], self.cards[s]["grade"], s)
            self.assertIn(d["readMethod"], ("Base-EAS-attested", "RPC-pinned"), s)
            self.assertRegex(d["readDate"], r"^\d{4}-\d\d-\d\d$")
            self.assertEqual(d["readDate"], d["readTimeUtc"][:10])
            r = self.records[d["statusRecordId"]]
            self.assertNotIn(r["id"], SUPERSEDED, s)
            self.assertEqual((d["chain"], d["pinnedBlock"], d["blockHash"]), (r.get("chain", "ethereum"), int(r["block_number"]), r["block_hash"]))
            self.assertEqual(d["readMethod"], "RPC-pinned" if r.get("provenance") == "rpc_pinned" else "Base-EAS-attested", s)
            ids = [f["recordId"] for f in d["findings"]]
            self.assertEqual(len(ids), len(set(ids)))
            for f in d["findings"]:
                self.assertTrue(FINDING <= set(f), (s, f["recordId"]))
                self.assertEqual(f["current"], f["recordId"] not in SUPERSEDED)
                self.assertEqual("supersededBy" in f, f["recordId"] in SUPERSEDED)
            self.assertEqual(d["counts"]["records"], len(ids))
            self.assertEqual(d["counts"]["supersededRecords"], sum(1 for i in ids if i in SUPERSEDED))
            # differences: a Delta or Protective protocol lists every differing parameter of its current records (never one of a
            # superseded record); every other status lists none (no gap is established)
            cur = {f["recordId"] for f in d["findings"] if f["current"]}
            if d["statusKey"] in ("delta", "protective"):
                self.assertTrue(d["differences"], s)
                for x in d["differences"]:
                    self.assertEqual(set(x), {"parameter", "onChain", "documented", "recordId", "classification", "structured"}, s)
                    self.assertIn(x["recordId"], cur, s)
                    self.assertIn(x["classification"], ("parameter_delta", "protective_delta"), s)
                if d["statusKey"] == "delta":
                    self.assertEqual(d["differences"][0]["classification"], "parameter_delta", s)
            else:
                self.assertEqual(d["differences"], [], s)
        self.assertEqual([x["recordId"] for x in self.docs["polygon-bridge"]["differences"]],
                         ["polygon-bridge-mapping-safe-4of12-rpc-20261202", "polygon-bridge-rootchainmanager-zero-delay-upgrade-s30"])
        self.assertEqual(self.docs["chainlink-ccip"]["status"], "Aligned")
        self.assertEqual((self.docs["chainlink-ccip"]["readMethod"], self.docs["chainlink-ccip"]["pinnedBlock"]), ("RPC-pinned", 26541944))
        self.assertEqual((self.docs["polygon-bridge"]["status"], self.docs["polygon-bridge"]["pinnedBlock"]), ("Delta", 26541848))

    def test_index_rows_equal_each_file(self):
        self.assertEqual(self.index["schema"], "pacta.protocol_status_index.v1")
        self.assertEqual(self.index["protocols"], 324)
        self.assertEqual([r["slug"] for r in self.index["items"]], [d["slug"] for d in sorted(self.docs.values(), key=lambda d: d["protocol"].lower())])
        for r in self.index["items"]:
            d = self.docs[r["slug"]]
            for k in ("protocol", "status", "statusKey", "chain", "pinnedBlock", "readMethod", "readDate", "page"):
                self.assertEqual(r[k], d[k], (r["slug"], k))
            self.assertEqual(r["json"], f'{BASE_URL}/protocols/{r["slug"]}.json')
        by = {}
        for d in self.docs.values():
            by[d["status"]] = by.get(d["status"], 0) + 1
        self.assertEqual(self.index["byStatus"], dict(sorted(by.items())))
        # 4 Dec 2026 (DEC04A): the 18 protocols of the 19 reviewed RPC-pinned records; DEC04B: lagoon Unresolved -> Delta
        self.assertEqual(self.index["byStatus"], {"Aligned": 153, "Delta": 58, "Observed": 101, "Protective": 7, "Unresolved": 5})

    def test_status_header_on_every_page_equals_its_json(self):
        for s, d in self.docs.items():
            page = read("protocols", s, "index.html")
            heads = re.findall(r'<dl class="status-head" id="status" data-status="([a-z_]+)" data-status-record="([^"]+)">(.*?)</dl>', page, re.S)
            self.assertEqual(len(heads), 1, s)
            g, rid, body = heads[0]
            self.assertEqual((g, rid), (d["statusKey"], d["statusRecordId"]), s)
            cells = dict(re.findall(r"<div><dt>([^<]+)</dt><dd>(.*?)</dd></div>", body))
            self.assertEqual(list(cells), ["Status", "Chain", "Block", "Read method", "Read date", "JSON"], s)
            self.assertEqual(html.unescape(re.sub(r"<[^>]+>", "", cells["Status"])), d["status"], s)
            self.assertEqual(cells["Block"], f'<span class="num">#{d["pinnedBlock"]:,}</span>', s)
            self.assertEqual(cells["Read method"], d["readMethod"], s)
            self.assertIn(f'<time datetime="{d["readDate"]}">', cells["Read date"])
            self.assertEqual(cells["JSON"], f'<a href="../{s}.json" data-protocol-json>/protocols/{s}.json</a>', s)
            self.assertLess(page.index('<dl class="status-head"'), page.index('<p class="lede">'), s)

    # 4 ---------------------------------------------------------------------------------------------------------------------------
    def test_no_verified_key_or_status_word(self):
        files = [os.path.join(DOCS, "protocols", f"{s}.json") for s in self.docs] + [
            os.path.join(DOCS, "protocols", "index.json"), os.path.join(DOCS, "request", "resolutions.json"),
            os.path.join(DOCS, "api", "v1", "request-resolutions.json")]
        for p in files:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            self.assertEqual([k for k in keys(d) if "verified" in k.lower()], [], p)
        for d in self.docs.values():   # generated words (status, method, labels) never say it; record names are kept verbatim
            for v in [d["status"], d["readMethod"]] + [f["status"] for f in d["findings"]] + [f["readMethod"] for f in d["findings"]]:
                self.assertNotIn("verified", v.lower())
        rr = read("api", "v1", "request-resolutions.json")
        self.assertNotIn("verified", rr.lower())
        res = json.dumps(self.res, ensure_ascii=False)
        self.assertNotIn("verified", res.lower())
        page = read("request", "index.html")
        sec = re.search(r'<section class="sec" id="resolutions">.*?</section>', page, re.S).group(0)
        self.assertNotIn("verified", sec.lower())
        self.assertIn("<h2>Resolved Reports &amp; Record Closures</h2>", sec)
        self.assertNotIn("verified-resolutions", page)
        for s in self.docs:
            head = re.search(r'<dl class="status-head".*?</dl>', read("protocols", s, "index.html"), re.S).group(0)
            self.assertNotIn("verified", head.lower(), s)

    # 5 ---------------------------------------------------------------------------------------------------------------------------
    def test_count_key_recounted(self):
        by_slug = {}
        for e in self.records.values():
            slug = e.get("slug") or next((s for s, d in self.docs.items() if d["protocol"] == e["protocol"]), None)
            by_slug.setdefault(slug, []).append(e)
        per = {s: sum(1 for e in by_slug[s] if e["classification"] == "parameter_delta" and e["id"] not in SUPERSEDED)
               for s, c in self.cards.items() if c["grade"] == "delta"}
        hist = {}
        for n in per.values():
            hist[str(n)] = hist.get(str(n), 0) + 1
        ck = self.index["deltaCountKey"]
        self.assertEqual((ck["deltaProtocols"], ck["openDeltaRecords"], ck["byOpenRecords"]), (len(per), sum(per.values()), dict(sorted(hist.items()))))
        # 4 Dec 2026 (DEC04A): nine more Delta protocols with one open Delta record each
        # DEC04B: lagoon joins with one open Delta record, 3F gains its REPAYER Safe record (two)
        self.assertEqual((ck["deltaProtocols"], ck["openDeltaRecords"], ck["byOpenRecords"]), (58, 63, {"1": 53, "2": 5}))
        self.assertEqual(ck["withMoreThanOne"], ["3F", "Ethena (USDe / sUSDe)", "f(x) Protocol v2", "Polygon Bridge", "Stake DAO"])
        self.assertEqual(self.res["deltaCountKey"], ck)
        self.assertIn(f'<p class="s" data-count-key>{html.escape(ck["sentence"])}</p>', read("request", "index.html"))
        self.assertEqual(sum(d["counts"]["openDeltaRecords"] for d in self.docs.values()), 63)

    def test_closure_row_and_resolutions_json(self):
        page = read("request", "index.html")
        row = re.search(r'<tr data-closure="chainlink-ccip-timelock-proposers-s24">(.*?)</tr>', page, re.S)
        self.assertIsNotNone(row)
        t = html.unescape(re.sub(r"<[^>]+>", "", row.group(1)))
        for part in ("Closed on chain", "26,508,507", "27 Nov 2026", "26,541,944", "RPC-pinned", "No request came in",
                     "Pacta had not notified Chainlink"):
            self.assertIn(part, t, part)
        self.assertEqual(page.count("data-closure="), 1)
        kinds = [(i["kind"], i.get("requestId") or i.get("recordId")) for i in self.res["items"]]
        self.assertEqual(kinds, [("report_from_outside", "REQ-2026-d4da343e"), ("report_from_outside", "REQ-2026-41721446"),
                                 ("report_from_outside", "REQ-2026-600f33ba"), ("report_from_outside", "REQ-2026-4f0c1346"),
                                 ("report_from_outside", "REQ-2026-2623f12b"), ("report_from_outside", "REQ-2026-bcab1290"),   # 6 Dec 2026: + two
                                 ("report_from_outside", "REQ-2026-f85f766a"),
                                 ("report_from_outside", "REQ-2026-1912b1db"), ("report_from_outside", "REQ-2026-d0e12473"),  # 7 Dec 2026: + three
                                 ("report_from_outside", "REQ-2026-7b41114e"), ("report_from_outside", "REQ-2026-401647eb"),   # 9 Dec 2026: + one
                                 ("record_closed_on_chain", "chainlink-ccip-timelock-proposers-s24")])
        co, la = self.res["items"][5:7]       # 6 Dec 2026: Concrete stays Unresolved; Lagoon was already a Delta (4 Dec 2026)
        self.assertEqual((co["slug"], co["submittedDate"], co["checkedDate"], co["outcome"], co["protocolStatus"]),
                         ("concrete", "2026-12-05", "2026-12-06", "checked_retained_unresolved", "Unresolved"))
        self.assertEqual((la["slug"], la["submittedDate"], la["checkedDate"], la["outcome"], la["protocolStatus"]),
                         ("lagoon", "2026-12-05", "2026-12-06", "checked_already_recorded", "Delta"))
        for rq in self.res["items"][3:5]:     # 4 Dec 2026: the REPAYER Safe reports (the second sent 1 second after the first)
            self.assertEqual((rq["slug"], rq["submittedDate"], rq["checkedDate"], rq["outcome"], rq["protocolStatus"]),
                             ("3f", "2026-12-04", "2026-12-04", "checked_record_updated", "Delta"))
        f3 = self.res["items"][2]
        self.assertEqual((f3["slug"], f3["submittedDate"], f3["checkedDate"], f3["outcome"], f3["protocolStatus"]),
                         ("3f", "2026-12-02", "2026-12-03", "checked_record_updated", "Delta"))
        cl = self.res["items"][11]                                  # 9 Dec 2026: after the eleven reports from outside
        self.assertEqual((cl["notifiedByPacta"], cl["requestReceived"], cl["changedAtBlock"], cl["pinnedBlock"], cl["readMethod"],
                          cl["protocolStatus"]), (False, False, 26508507, 26541944, "RPC-pinned", "Aligned"))
        self.assertEqual(self.res["schema"], "pacta.resolutions.v1")

    def test_block_times_cover_every_record(self):
        with open(os.path.join(HERE, "staged", "block-times.json"), encoding="utf-8") as f:
            bt = {(r["chain"], r["block_number"]): r for r in json.load(f)["pins"]}
        for e in self.records.values():
            r = bt[(e.get("chain", "ethereum"), int(e["block_number"]))]
            self.assertEqual(r["block_hash"], e["block_hash"], e["id"])
            self.assertEqual(len(r["providers"]), 2)
            self.assertTrue(all(p["hash"] == e["block_hash"] and p["timestamp"] == r["providers"][0]["timestamp"] for p in r["providers"]), e["id"])

    def test_no_staging_path_in_the_canonical_build(self):
        for p in [os.path.join(DOCS, "protocols", f"{s}.json") for s in self.docs] + [
                os.path.join(DOCS, "protocols", "index.json"), os.path.join(DOCS, "request", "resolutions.json"),
                os.path.join(DOCS, "request", "index.html")] + glob.glob(os.path.join(DOCS, "protocols", "*", "index.html")):
            with open(p, encoding="utf-8") as f:
                self.assertNotIn("/website-test", f.read(), p)


if __name__ == "__main__":
    unittest.main()
