"""Offline test of docs/api/v1/request-resolutions.json (0 network calls): valid JSON, schema pacta.request_resolutions.v2, exactly
the allowed keys, and nothing that identifies a caller: no "@" (e-mail or handle), no IPv4 address, no caller software string, no
time promise. 1 Dec 2026 rulings: each status is a code plus the label /request/ prints (dated by the checked day), no sliding
"now", no "staged"; the /request/ page prints every item in its "Reports from outside" table (section "Resolved Reports & Record
Closures") and says the queue is unscheduled. 2 Dec 2026 (v2): the keys checked_date / finding replace verified_date / verified_finding,
the Seamless status code is checked_unresolved_canonical_docs, and no key or value carries the word "verified". 3 Dec 2026: the third
report from outside (REQ-2026-600f33ba, 3F, submitted 2 Dec 2026, checked 3 Dec 2026, record updated) is appended. 4 Dec 2026: the
fourth and fifth (REQ-2026-4f0c1346 and REQ-2026-2623f12b, 3F's REPAYER Safe, both submitted and checked 4 Dec 2026, record updated; the
second was sent 1 second after the first) are appended. 6 Dec 2026: the sixth and seventh, both submitted 5 Dec 2026 and checked
6 Dec 2026, are appended: REQ-2026-bcab1290 (Concrete, checked_retained_unresolved: still Unresolved, single-key full control or a drain
not established) and REQ-2026-f85f766a (Lagoon, checked_already_recorded: the RPC-pinned Delta record of 4 Dec 2026 already holds it).
Lagoon's finding cites its record's block hash, which the page prints in the same rr-addr span as an address. Also 6 Dec 2026: the
table prints the newest report first (the latest submitted day on top, then the latest checked day, then the later JSON entry); the
JSON keeps its order. 7 Dec 2026: the eighth and ninth, both submitted 1 Dec 2026 and checked 7 Dec 2026, are appended:
REQ-2026-1912b1db (Hakka Finance) and REQ-2026-d0e12473 (Odyssey Finance), both checked_already_recorded (Pacta did not see them until
7 December 2026; Pacta's own re-read of 2 December 2026 had already moved both protocols from Unresolved to Delta on 4 December 2026,
09:02 UTC); and the tenth, REQ-2026-7b41114e (Concrete, submitted and checked 7 Dec 2026, checked_retained_unresolved: the 24h factory
timelock is active; an instant upgrade or a drain is not established), a follow-up to REQ-2026-bcab1290. 9 Dec 2026: the eleventh,
REQ-2026-401647eb (StableHodl, submitted and checked 9 Dec 2026, checked_record_updated: StableHodl stays Observed; its RPC-pinned
record is read again at finalized Ethereum block 26,590,521, and an off-chain MPC signing arrangement cannot be shown on chain), is
appended.

    python3 -m pytest tools/test_request_resolutions.py   (or: python3 tools/test_request_resolutions.py)
"""
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "..", "docs", "api", "v1", "request-resolutions.json")
TOP = {"schema", "updated_at", "note", "items"}
ITEM = ["request_id", "submitted_date", "checked_date", "protocol_slug", "protocol_name", "protocol_path", "chain", "request_type",
        "submitted_claim_summary", "finding", "status", "status_label", "action_taken"]
STATUS = {"REQ-2026-d4da343e": ("checked_record_updated", "Checked 1 Dec 2026, record updated"),
          "REQ-2026-41721446": ("checked_unresolved_canonical_docs", "Checked 1 Dec 2026, unresolved (canonical docs not established)"),
          "REQ-2026-600f33ba": ("checked_record_updated", "Checked 3 Dec 2026, record updated"),
          "REQ-2026-4f0c1346": ("checked_record_updated", "Checked 4 Dec 2026, record updated"),
          "REQ-2026-2623f12b": ("checked_record_updated", "Checked 4 Dec 2026, record updated"),
          "REQ-2026-bcab1290": ("checked_retained_unresolved", "Checked 6 Dec 2026, unresolved (single-key full control or drain not established)"),
          "REQ-2026-f85f766a": ("checked_already_recorded", "Checked 6 Dec 2026, already recorded as Delta (4 Dec 2026)"),
          "REQ-2026-1912b1db": ("checked_already_recorded", "Checked 7 Dec 2026, already recorded as Delta (4 Dec 2026)"),
          "REQ-2026-d0e12473": ("checked_already_recorded", "Checked 7 Dec 2026, already recorded as Delta (4 Dec 2026)"),
          "REQ-2026-7b41114e": ("checked_retained_unresolved",
                                "Checked 7 Dec 2026, unresolved (24h factory timelock active; instant upgrade or drain not established)"),
          "REQ-2026-401647eb": ("checked_record_updated",
                                "Checked 9 Dec 2026, Observed (record updated; off-chain MPC unverifiable on chain)")}
DATES = {"REQ-2026-d4da343e": ("2026-11-30", "2026-12-01"), "REQ-2026-41721446": ("2026-11-30", "2026-12-01"),
         "REQ-2026-600f33ba": ("2026-12-02", "2026-12-03"), "REQ-2026-4f0c1346": ("2026-12-04", "2026-12-04"),
         "REQ-2026-2623f12b": ("2026-12-04", "2026-12-04"), "REQ-2026-bcab1290": ("2026-12-05", "2026-12-06"),
         "REQ-2026-f85f766a": ("2026-12-05", "2026-12-06"),
         # 7 Dec 2026: the two reports of 1 December 2026 are answered on the day Pacta first saw them, 7 December 2026
         "REQ-2026-1912b1db": ("2026-12-01", "2026-12-07"), "REQ-2026-d0e12473": ("2026-12-01", "2026-12-07"),
         "REQ-2026-7b41114e": ("2026-12-07", "2026-12-07"), "REQ-2026-401647eb": ("2026-12-09", "2026-12-09")}
# 7 Dec 2026: words that would promise a later act, and words that would make a report the cause of a change Pacta's own re-read made
PROMISE = re.compile(r"\b(?:will|shall|going to|plans?|planned|intends?|next|upcoming|schedul\w*|notif\w*|reach(?:es|ed)? out|"
                     r"follow(?:s|ed)? up|soon|later)\b", re.I)
CAUSE = re.compile(r"\b(?:because of|prompted|in response to|after (?:this|the) report|led to|thanks to|following (?:this|the) report)\b", re.I)
REQUEST_PAGE = os.path.join(HERE, "..", "docs", "request", "index.html")


def addr_spans(text):
    """the page prints each 0x address of a resolution inside <span class="rr-addr"> (it may wrap at any character); 6 Dec 2026: and
    each 32-byte 0x hash (a block hash)"""
    return re.sub(r"(?<![0-9A-Za-z])(0x(?:[0-9a-fA-F]{64}|[0-9a-fA-F]{40}))(?![0-9A-Za-z])", r'<span class="rr-addr">\1</span>', text)


IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")


def strings(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from strings(v)
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)
    elif isinstance(x, str):
        yield x


class RequestResolutions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(PATH, encoding="utf-8") as f:
            cls.raw = f.read()
        cls.d = json.loads(cls.raw)

    def test_schema_and_keys(self):
        self.assertEqual(set(self.d), TOP)
        self.assertEqual(self.d["schema"], "pacta.request_resolutions.v2")
        self.assertRegex(self.d["updated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(len(self.d["items"]), 11)
        for it in self.d["items"]:
            self.assertEqual(list(it), ITEM, it.get("request_id"))
            self.assertRegex(it["request_id"], r"^REQ-\d{4}-[0-9a-f]{8}$")
            self.assertRegex(it["submitted_date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertRegex(it["checked_date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(it["protocol_path"], f'/protocols/{it["protocol_slug"]}/')
            self.assertEqual(it["request_type"], "doc_or_data_discrepancy")
            self.assertEqual((it["status"], it["status_label"]), STATUS[it["request_id"]])
            self.assertEqual((it["submitted_date"], it["checked_date"]), DATES[it["request_id"]])
            for k in ITEM:
                self.assertIsInstance(it[k], str, k)
                self.assertTrue(it[k].strip(), k)

    def test_the_ten_requests(self):
        self.assertEqual([(i["request_id"], i["protocol_slug"]) for i in self.d["items"]],
                         [("REQ-2026-d4da343e", "zama"), ("REQ-2026-41721446", "seamless-protocol-base"), ("REQ-2026-600f33ba", "3f"),
                          ("REQ-2026-4f0c1346", "3f"), ("REQ-2026-2623f12b", "3f"), ("REQ-2026-bcab1290", "concrete"),
                          ("REQ-2026-f85f766a", "lagoon"), ("REQ-2026-1912b1db", "hakka-finance"), ("REQ-2026-d0e12473", "odyssey-finance"),
                          ("REQ-2026-7b41114e", "concrete"), ("REQ-2026-401647eb", "stablehodl")])

    def test_the_repayer_reports_point_at_the_record(self):
        # 4 Dec 2026: both REPAYER Safe reports cite the same RPC-pinned record (Ethereum block 26,558,245); the second names the first
        a, b = (next(i for i in self.d["items"] if i["request_id"] == r) for r in ("REQ-2026-4f0c1346", "REQ-2026-2623f12b"))
        for it in (a, b):
            self.assertIn("26,558,245", it["action_taken"], it["request_id"])
        self.assertTrue(b["action_taken"].startswith("Resolved with REQ-2026-4f0c1346, sent 1 second earlier about the same Safe"))
        self.assertEqual(a["finding"], b["finding"])
        self.assertIn("Eleven reports came in from outside: two on 30 November 2026, two on 1 December 2026, one on 2 December 2026, ",
                      self.d["note"])
        self.assertIn(", two on 5 December 2026, one on 7 December 2026 and one on 9 December 2026.", self.d["note"])

    def test_nothing_that_identifies_a_caller(self):
        for s in strings(self.d):
            self.assertNotIn("@", s)
            self.assertIsNone(IPV4.search(s), s)
            for bad in ("caller_agent", "user_agent", "user-agent", "Mozilla/", "curl/", "python-requests", "email", "contact", "wallet_address"):
                self.assertNotIn(bad.lower(), s.lower(), (bad, s[:80]))

    def test_no_time_promise(self):
        for s in strings(self.d):
            self.assertIsNone(re.search(r"<\s*\d+\s*h\b|\b\d+\s*hours?\b|\bSLA\b|turnaround|within \d+", s, re.I), s)

    def test_no_verified_word(self):
        # 2 Dec 2026 guardrail: no key and no value says "verified" (checked / established / not established instead)
        for s in strings(self.d):
            self.assertIsNone(re.search(r"verified", s, re.I), s[:120])

    def test_every_protocol_path_is_a_published_page(self):
        root = os.path.join(HERE, "..", "docs")
        for it in self.d["items"]:
            self.assertTrue(os.path.isfile(os.path.join(root, it["protocol_path"].strip("/"), "index.html")), it["protocol_path"])

    def test_dated_wording(self):
        # dated wording: no sliding "now" (a page can change again) and nothing that turns false at release ("staged")
        for s in strings(self.d):
            self.assertIsNone(re.search(r"\bnow\b", s, re.I), s[:120])
            self.assertNotIn("staged", s.lower(), s[:120])
        for it in self.d["items"]:
            d = it["checked_date"]
            day = f'{int(d[8:])} {["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][int(d[5:7]) - 1]} {d[:4]}'
            self.assertTrue(it["status_label"].startswith(f"Checked {day}, "), it["status_label"])

    def test_seamless_reason_and_zama_outcome(self):
        se = next(i for i in self.d["items"] if i["protocol_slug"] == "seamless-protocol-base")
        for part in ("redirects to x.com/SeamlessFi", "not linked from a live Seamless docs site as canonical", "will utilize",
                     "design specification", "is not established."):
            self.assertIn(part, se["finding"], part)
        self.assertIn("why neither document is established as canonical", se["action_taken"])
        za = next(i for i in self.d["items"] if i["protocol_slug"] == "zama")
        for part in ("from Aligned to Delta", "RPC-pinned record (not EAS-attested)", "26,535,283", "26,452,373", "is unchanged"):
            self.assertIn(part, za["action_taken"], part)

    def test_the_reports_of_5_december(self):
        # 6 Dec 2026: Concrete stays Unresolved (the shared 1-of-2 Safe re-read at two finalized blocks; single-key full control or a
        # drain not established); Lagoon's report is the difference its RPC-pinned Delta record of 4 Dec 2026 already holds
        import html
        co, la = (next(i for i in self.d["items"] if i["request_id"] == r) for r in ("REQ-2026-bcab1290", "REQ-2026-f85f766a"))
        for part in ("read on 5 December 2026", "docs.concrete.xyz/risks-and-safety/", "docs.concrete.xyz/Developers/architecture-core-concepts/",
                     "26,567,315", "42 of 46 calls returned identical results", "3 reverted on both", "1 reverted on one provider while the "
                     "other returned a transport error", "none returned differing results", "26,567,410 (10 of 10 calls identical)",
                     "0x8F5f1d40243b259cEB7aB44bA421Ff191bCD3381", "VERSION() is '1.4.1'; the code of its singleton was not read",
                     "getThreshold() = 1 with 2 owners", "0x2a07A21b75c38fB0506A3D4b14D0AfcC24bADA0c, an address with no code",
                     "off-chain multi-party (MPC) signer", "the 2-of-3 Safe 0x70EBF87bA7a1517c204979e51979cfbf693364F9",
                     "ALLOCATOR member 0 (of 4; the other three were not read) are 0xE83BF54F0Ebd70Caa64224Ecfd24A62d569BE13e",
                     "owner() is the 3-of-5 Safe 0xdc29BD10CB9000dffBb5aAcD30606c66f07c866C",
                     "they do not establish single-key full control of the vault or a path to drain its funds."):
            self.assertIn(part, co["finding"], part)
        for part in ("stays Unresolved at its pinned Ethereum block 26,425,374", "Sprint 20 attestation on Base EAS is unchanged"):
            self.assertIn(part, co["action_taken"], part)
        for s in (co["finding"], co["action_taken"]):          # no timelock or drain claim, and no "could not be" checked
            self.assertNotIn("imelock", s)
            self.assertNotIn("could not be", s)
        for part in ("one day (minimum) to 30 days (maximum)", "26,558,118",
                     "block hash 0x9b1dc2c0fadd50dd7192debc9e25793e207f902cf8f4f7c200b724a8cd669ba3", "two RPC providers with identical responses",
                     "UpgradeableBeacon 0x707D622cdA4b5459e7DcEe8Ba8E429F154f96A27", "0 seconds of on-chain delay",
                     "the 3-of-6 Safe 0x6D46e28aB34622d9A39d0F306a37a8dC270951aF, with an empty guard slot",
                     "1 enabled Safe module, 0x7a97544aab9a7a6aE6ad8023269a25a9250785A8, that is not resolved"):
            self.assertIn(part, la["finding"], part)
        self.assertIn("one day (minimum) to 30 days (maximum)", la["submitted_claim_summary"])
        for part in ("Lagoon has been Delta since 4 December 2026", "from Unresolved to Delta", "submitted on 5 December 2026",
                     "(58 Delta protocols, 63 open Delta records) are unchanged"):
            self.assertIn(part, la["action_taken"], part)
        for s in strings(la):
            self.assertIsNone(re.search(r"\b24\b", s), s[:80])   # the waiting period in days, never as 24 hours
        # the built feed: each report's protocol status, and the Concrete page no longer says its documents could not be checked
        with open(os.path.join(HERE, "..", "docs", "request", "resolutions.json"), encoding="utf-8") as f:
            res = {i.get("requestId"): i for i in json.load(f)["items"]}
        self.assertEqual((res["REQ-2026-bcab1290"]["protocolStatus"], res["REQ-2026-bcab1290"]["outcome"]), ("Unresolved", "checked_retained_unresolved"))
        self.assertEqual((res["REQ-2026-f85f766a"]["protocolStatus"], res["REQ-2026-f85f766a"]["outcome"]), ("Delta", "checked_already_recorded"))
        with open(os.path.join(HERE, "..", "docs", "protocols", "concrete", "index.html"), encoding="utf-8") as f:
            page = html.unescape(f.read())
        self.assertNotIn("could not be verified", page)
        for part in ("read on 5 December 2026", "a re-check on 6 December 2026 at finalized Ethereum blocks 26,567,315 and 26,567,410",
                     "Re-checked on 6 December 2026 at finalized Ethereum block 26,567,315"):
            self.assertIn(part, page, part)

    def test_the_reports_of_1_december_answered_7_december(self):
        # 7 Dec 2026: two reports of 1 December 2026 that Pacta did not see until 7 December 2026; each record had already moved from
        # Unresolved to Delta on 4 December 2026 (09:02 UTC) through Pacta's own re-read of 2 December 2026. Both dates are printed, the
        # answer row is dated 7 December 2026, and no word makes the report the cause of the change.
        with open(os.path.join(HERE, "..", "docs", "request", "resolutions.json"), encoding="utf-8") as f:
            res = {i.get("requestId"): i for i in json.load(f)["items"]}
        for rid, name in (("REQ-2026-1912b1db", "Hakka Finance"), ("REQ-2026-d0e12473", "Odyssey Finance")):
            it = next(i for i in self.d["items"] if i["request_id"] == rid)
            self.assertEqual((it["submitted_date"], it["checked_date"]), ("2026-12-01", "2026-12-07"), rid)
            self.assertTrue(it["action_taken"].startswith("Pacta did not see this report until 7 December 2026: the request queue stored it, "
                                                          "but the daily summary Pacta reviews did not list it. "), rid)
            for part in (f"By then {name} had already moved from Unresolved to Delta, on 4 December 2026 (09:02 UTC), through Pacta's own "
                         "re-read of 2 December 2026", "RPC-pinned record (not EAS-attested) at finalized Ethereum block 26,544,176",
                         "(58 Delta protocols, 63 open Delta records) are unchanged by this report."):
                self.assertIn(part, it["action_taken"], (rid, part))
            for part in ("Pacta's RPC-pinned record of 4 December 2026 already holds this difference", "read on 2 December 2026",
                         "26,544,176 (block hash 0x883306ccc921e635cb6aef1f5a76770ce5279216ddf2e8e6c43f4c12b37d9027",
                         "two RPC providers with identical responses", "getThreshold() = 2 of getOwners() = 4 owners"):
                self.assertIn(part, it["finding"], (rid, part))
            for k in ("submitted_claim_summary", "finding", "action_taken"):
                self.assertIsNone(PROMISE.search(it[k]), (rid, k))
                self.assertIsNone(CAUSE.search(it[k]), (rid, k))
            self.assertNotIn("2026-12-02", json.dumps(it))
            self.assertNotIn("2026-12-04", json.dumps(it))
            r = res[rid]
            self.assertEqual((r["submittedDate"], r["checkedDate"], r["outcome"], r["protocolStatus"]),
                             ("2026-12-01", "2026-12-07", "checked_already_recorded", "Delta"), rid)
        ha, od = (next(i for i in self.d["items"] if i["request_id"] == r) for r in ("REQ-2026-1912b1db", "REQ-2026-d0e12473"))
        for part in ("hakkafinance.gitbook.io/hakka-wiki/governance/multi-sig.md", "0xF2B8f214Dc81b849ed3BDCAEdA6c8c39625c500A",
                     "lists only 0x1D075f1F543bB09Df4530F44ed21CA50303A65B2, 0x784e010430a923Ce2a3Ff9846C4010694Bb7BEfb and "
                     "0xF9aCeFD1A4e4360eE3A534Cb3485Bce36F5F05A4", "the owner() of the HAKKA token 0x0E29e5AbbB5FD88e28b2d355774e73BD47dE3bcd",
                     "including 0x9033c3677E6C63FC252E9546AD5b5E7d66Fc0926"):
            self.assertIn(part, ha["finding"], part)
        for part in ("docs.odyssey.finance/architecture/protocol.md", "a secure multi-signature wallet (3/5).",
                     "PositionRegistry_ProxyAdmin 0x3F6da0A118B3A0ddfdbaB4690cC96b2cF73B488D", "all five fee-policy *_ProxyAdmin contracts",
                     "owner() = the Safe 0xd44A3e93A256c445F17a12f35A0ffEf975ec6817", "and no timelock",
                     "That reading covers the Ethereum contracts only: the Base contracts the report also names were not read in it."):
            self.assertIn(part, od["finding"], part)
        self.assertIn("finalized Ethereum block 26,544,176, which covers Ethereum only.", od["action_taken"])

    def test_the_follow_up_report_of_7_december(self):
        # 7 Dec 2026: REQ-2026-7b41114e (Concrete), a follow-up to REQ-2026-bcab1290: both sides at finalized Ethereum block 26,579,859;
        # Concrete stays Unresolved; the Concrete page records the clarification; no promise of a later act
        import html
        it = next(i for i in self.d["items"] if i["request_id"] == "REQ-2026-7b41114e")
        self.assertEqual((it["protocol_slug"], it["protocol_name"], it["chain"]), ("concrete", "Concrete", "ethereum"))
        for part in ("A follow-up to REQ-2026-bcab1290.", "1-of-2 management Safe 0x8F5f1d40243b259cEB7aB44bA421Ff191bCD3381",
                     "0x2a07A21b75c38fB0506A3D4b14D0AfcC24bADA0c alone signed 99 of 111 executed transactions", "VAULT_MANAGER",
                     "getFactoryManager()", "the 278,170 wstETH the report gives", "without ConcreteFactory's 3-of-5 owner() or a timelock."):
            self.assertIn(part, it["submitted_claim_summary"], part)
        for part in ("Re-read on 7 December 2026", "docs.concrete.xyz/risks-and-safety/", "'Separated roles. Vault operations are split across "
                     "distinct roles. No single key has full control or can drain a vault.'", "'Multi-signature custody. All vault wallets require "
                     "multiple approvals to move funds.", "docs.concrete.xyz/Developers/architecture-core-concepts/",
                     "'upgrades only succeed along migration paths the factory owner has explicitly enabled with setMigratable'",
                     "At finalized Ethereum block 26,579,859 (block hash 0x97f4e6e688a097c701a4fb87a0243c2a6295e15afeed015c7e480cc3c693fc63, read "
                     "on 7 December 2026 from two RPC providers: 118 of 120 paired calls returned identical values and 2 reverted on both "
                     "providers; none returned differing results)",
                     # (a) what the report has right
                     "What the report has right:", "ConcreteFactory 0x0265d73a8E61F698d8EB0dfeb91Ddce55516844C's implementation "
                     "0xf2f7e34f3e9b1f62b4754e5d926a432ead72c561", "approveImplementation(address), setMigratable(uint64,uint64) and "
                     "setMigratableByAddress(address,address) by onlyFactoryManager afterDelay", "the 3-of-5 Safe 0xdc29BD10CB9000dffBb5aAcD30606c66f07c866C",
                     "PROPOSER_ROLE", "read on 5 December 2026 and not read again", "The Safe's nonce() is 112. Of 105 saved execTransaction "
                     "calldata records reconstructed, 103 ECDSA signatures recover 0x2a07A21b75c38fB0506A3D4b14D0AfcC24bADA0c; two v=1 "
                     "approved-hash/sender-authorization entries encode 0x3cDeba5e793b4b1e3e204ADDC16057819249dda0 and "
                     "0xbc988b52b7d1af8294f20068836a05b3d0b1c530, which is not a current owner.", "Six additional entries described by the "
                     "producer as DelegationManager routes lack matching sealed transaction inputs/receipts, and one nonce is unattributed; "
                     "this is not a receipt-level execution census.",
                     # (b) what does not hold
                     "What does not hold: an instant (0-second) swap by this Safe alone",
                     "ConcreteFactory.getTimelock() returns the Timelock 0x4d575bf3d22c9cd34e4ac19084397d905741d195, active (isActive() = true)",
                     "ordinary TIER_2 delay of 86,400 seconds (24h)", "The Safe does not hold OVERRIDE_ROLE: the 0-second overrideTimelock sits on "
                     "the separate 2-of-3 Safe 0x4d6f1603753e05cfdec95f5b6ad25a032722f27e", "the 2-of-6 Safe 0x48372ad9a778016349173d5c2f5a6acc2a083aa9",
                     "can call setFactoryManager with no delay", "0x3cDeba5e793b4b1e3e204ADDC16057819249dda0 is an owner of both",
                     "from ctDeltaWeETH's version() 5, the legacy versions 1 to 6 are not migratable",
                     "(210402, 0x9B1B9d17Ba9E613c5500A9A5c87B422b14146F78; 610100, 0x1c77dE461D398e35d7D95883793b01302d203707) are enabled and not "
                     "blocked; the other possible ids were not enumerated.", "The asset is weETH, not wstETH: ctDeltaWeETH.asset() is "
                     "0xCd5fE23C85820F7B72D0926FC9b05b43E359b7ee (Wrapped eETH) and totalAssets() = 278,170.834213 weETH",
                     "the active strategy 0xc8ea269d4dba296f7fbba812905c1b2efe5dbe1c, with 0 weETH held directly by the vault or the strategy",
                     "one person's key or an off-chain multi-party (MPC) signer",
                     "they do not establish an instant swap, single-key full control of the vault or a path to drain its funds."):
            self.assertIn(part, it["finding"], part)
        for part in ("Concrete stays Unresolved at its pinned Ethereum block 26,425,374; its Sprint 20 attestation on Base EAS and the Delta count "
                     "key (58 Delta protocols, 63 open Delta records) are unchanged.", "'Separated roles' and 'Multi-signature custody'",
                     "do not say which role or Safe holds each factory function", "off-chain multi-party (MPC) signer",
                     "the active 24h TIER_2 timelock, which the 2-of-3 and 2-of-6 guardian Safes can cancel at 0 seconds, ordinarily gates any "
                     "newly registered implementation, unless that 2-of-3 Safe, the timelock admin, invokes its immediate override.", "Single-key full control of the vault or a path to drain its funds is not established.",
                     "this clarification of 7 December 2026 at finalized Ethereum block 26,579,859"):
            self.assertIn(part, it["action_taken"], part)
        for k in ("submitted_claim_summary", "finding", "action_taken"):
            self.assertIsNone(PROMISE.search(it[k]), k)
        with open(os.path.join(HERE, "..", "docs", "request", "resolutions.json"), encoding="utf-8") as f:
            r = next(i for i in json.load(f)["items"] if i.get("requestId") == "REQ-2026-7b41114e")
        self.assertEqual((r["kind"], r["protocol"], r["slug"], r["chain"], r["page"], r["submittedDate"], r["checkedDate"], r["outcome"],
                          r["outcomeLabel"], r["protocolStatus"]),
                         ("report_from_outside", "Concrete", "concrete", "ethereum", "https://pacta.wtf/protocols/concrete/", "2026-12-07",
                          "2026-12-07", "checked_retained_unresolved",
                          "Checked 7 Dec 2026, unresolved (24h factory timelock active; instant upgrade or drain not established)", "Unresolved"))
        # the Concrete page says no less than /request/: its scope (printed twice) and its on-chain observation carry the clarification,
        # its documented reference the re-read; each is appended after the text of 6 December 2026, which stays
        with open(os.path.join(HERE, "..", "docs", "protocols", "concrete", "index.html"), encoding="utf-8") as f:
            page = html.unescape(re.sub(r"<[^>]+>", "", f.read()))
        self.assertEqual(page.count("Clarified on 7 December 2026 at finalized Ethereum block 26,579,859"), 3)
        self.assertEqual(page.count("Re-read on 7 December 2026, the sentences quoted from docs.concrete.xyz/risks-and-safety/ are unchanged"), 1)
        for part in ("ConcreteFactory gates approveImplementation and setMigratable by onlyFactoryManager, the 1-of-2 Safe "
                     "0x8F5f1d40243b259cEB7aB44bA421Ff191bCD3381, rather than by its 3-of-5 owner()",
                     "the active Timelock 0x4d575bf3d22c9cd34e4ac19084397d905741d195 (TIER_2: 86,400 seconds, 24h)",
                     "the 0-second overrideTimelock sits on a separate 2-of-3 Safe, 0x4d6f1603753e05cfdec95f5b6ad25a032722f27e",
                     "the 2-of-6 Safe 0x48372ad9a778016349173d5c2f5a6acc2a083aa9", "single-key full control or a drain path stays not established",
                     "Re-checked on 6 December 2026 at finalized Ethereum block 26,567,315"):
            self.assertIn(part, page, part)
        with open(os.path.join(HERE, "scorecard_corrections.json"), encoding="utf-8") as f:
            co = json.load(f)["protocols"]["concrete"]
        ro = co["recordOverrides"]["concrete-vault-owner-safe-1of2-s20"]
        adds = [re.search(r" (?:Clarified|Re-read) on 7 December 2026.*", s, re.S).group(0)
                for s in (co["explanatorySentence"], ro["documented_reference"], ro["onchain_observed"])]
        for add in adds:
            self.assertIsNone(PROMISE.search(add), add[:80])
        # the inspector's "Safe quorum" row lists each N-of-M of the observation, and its threshold pairs read "N of M" too: the append
        # adds none, so both lists stay those of the text of 6 December 2026
        shapes = lambda t: list(dict.fromkeys(re.findall(r"\b\d+-of-\d+\b", t)))
        pairs = lambda t: list(dict.fromkeys(f"{k}-of-{n}" for k, n in re.findall(r"\b(\d{1,2})\s*-?\s*of\s*-?\s*(\d{1,2})\b", t, re.I)
                                             if int(k) <= int(n)))
        before = ro["onchain_observed"][:-len(adds[2])]
        self.assertEqual((shapes(ro["onchain_observed"]), pairs(ro["onchain_observed"])), (shapes(before), pairs(before)))
        # the census of the Safe's nonces says only what the saved calldata records show (two v=1 entries encode two addresses; six
        # further entries are only described as DelegationManager routes; one nonce is unattributed), and a newly registered
        # implementation waits 24 hours only ordinarily (the separate 2-of-3 timelock admin can invoke its immediate override): the
        # earlier wording is gone from every Concrete text, source and built, and each reworded passage stands where it should
        with open(REQUEST_PAGE, encoding="utf-8") as f:
            row = re.search(r'<tr data-rr="REQ-2026-7b41114e">(.*?)</tr>', f.read(), re.S).group(1)
        row = html.unescape(re.sub(r"<[^>]+>", "", row))
        texts = {"finding": it["finding"], "action_taken": it["action_taken"], "resolutions.json finding": r["finding"],
                 "resolutions.json resolution": r["resolution"], "/request/ row": row, "explanatorySentence": co["explanatorySentence"],
                 "documented_reference": ro["documented_reference"], "onchain_observed": ro["onchain_observed"], "Concrete page": page}
        earlier = re.compile(r"on-chain approvals|executions routed through|were not reconstructed|\bwaits out\b|count of all 112|"
                             r"(?<!ordinarily )gates any newly registered implementation")
        for k, t in texts.items():
            self.assertIsNone(earlier.search(t), k)
        census = ("nonce() is 112. Of 105 saved execTransaction calldata records reconstructed, 103 ECDSA signatures recover "
                  "0x2a07A21b75c38fB0506A3D4b14D0AfcC24bADA0c; two v=1 approved-hash/sender-authorization entries encode "
                  "0x3cDeba5e793b4b1e3e204ADDC16057819249dda0 and 0xbc988b52")
        rest = ("Six additional entries described by the producer as DelegationManager routes lack matching sealed transaction "
                "inputs/receipts, and one nonce is unattributed; this is not a receipt-level execution census.")
        for k in ("finding", "resolutions.json finding", "/request/ row", "onchain_observed", "Concrete page"):
            self.assertEqual((texts[k].count(census), texts[k].count(rest)), (1, 1), k)
        self.assertIn("0xbc988b52b7d1af8294f20068836a05b3d0b1c530, which is not a current owner. Six additional", it["finding"])
        self.assertIn("0xbc988b52\u2026c530 (not a current owner). Six additional", ro["onchain_observed"])
        ordinary = ("A newly registered implementation therefore ordinarily waits 24 hours unless the separate 2-of-3 timelock admin invokes "
                    "its immediate override; while it waits it is open to cancellation, and single-key full control or a drain path stays "
                    "not established.")
        self.assertTrue(co["explanatorySentence"].endswith(ordinary))
        self.assertEqual(page.count(ordinary), 2)                    # the scope is printed twice
        admin = ("ordinarily gates any newly registered implementation, unless that 2-of-3 Safe, the timelock admin, invokes its immediate "
                 "override.")
        for k in ("action_taken", "resolutions.json resolution", "/request/ row"):
            self.assertEqual(texts[k].count(admin), 1, k)
        # the built copies of the explanation and the observation carry no earlier sentence either
        for rel in (("api", "v1", "index.json"), ("api", "v1", "scorecards.json"), ("llms-full.txt",), ("scorecards", "index.html")):
            with open(os.path.join(HERE, "..", "docs", *rel), encoding="utf-8") as f:
                built = html.unescape(f.read())
            for old in ("2 are on-chain approvals (v = 1)", "6 executions routed through a DelegationManager contract",
                        "A newly registered implementation therefore waits out the 24h delay"):
                self.assertNotIn(old, built, (rel, old))

    def test_the_report_of_9_december(self):
        # 9 Dec 2026: REQ-2026-401647eb (StableHodl): its RPC-pinned record stablehodl-control-plane is read again at finalized Ethereum
        # block 26,590,521 (two RPC providers, 33 paired reads identical); StableHodl stays Observed, as chain state cannot show an
        # off-chain MPC signing arrangement; the Delta count key is unchanged; no promise of a later act, no cause, no allegation
        import html
        it = next(i for i in self.d["items"] if i["request_id"] == "REQ-2026-401647eb")
        self.assertEqual(self.d["items"][-1], it)
        self.assertEqual((it["protocol_slug"], it["protocol_name"], it["chain"]), ("stablehodl", "StableHodl", "ethereum"))
        for part in ("the Admin wallet 0x3669baBd47438aC32621cBD83f13E8d0c8052660", "the Master wallet 0x6a102C501a9eADe49e6224cec7834c89112CcEAD (2/3 signers)", "under the heading 'Multisig Wallets'",
                     "the Admin wallet holds ADMIN_ROLE on stake_pool 0x109D3042a3c682F94107b3818e93b3aDE2A47544."):
            self.assertIn(part, it["submitted_claim_summary"], part)
        for part in ("docs.stablehodl.com/team/key-addresses, read on 9 December 2026", "the Admin Wallet 0x3669baBd47438aC32621cBD83f13E8d0c8052660", "no signer threshold stated",
                     "the Master Wallet 0x6a102C501a9eADe49e6224cec7834c89112CcEAD ('2/3 signers.')", "off-chain Multi-Party Computation (MPC) wallets with multiple signatories",
                     "At finalized Ethereum block 26,590,521 (block hash 0x75723f02dd16777d1b3f860e57e0e68583841d938b10cceba06cd45d395117d5, "
                     "9 December 2026, 05:23:35 UTC; 33 paired reads on two RPC providers, all identical)",
                     "What the report has right: both wallets have no runtime code (eth_getCode = 0x), so no multisig contract, signer list "
                     "or threshold is on chain at either address", "the Admin wallet holds ADMIN_ROLE on stake_pool 0x109D3042a3c682F94107b3818e93b3aDE2A47544, a 170-byte EIP-1967 "
                     "proxy (implementation 0xc34DF695167aA2F9571976fFD5e3E0E95A53E470, admin slot zero) upgraded through UUPS upgradeToAndCall.",
                     "SUPER_ADMIN_ROLE (the role admin of ADMIN_ROLE) and MOD_ROLE, not DEFAULT_ADMIN_ROLE.",
                     "ADMIN_ROLE gates upgradeToAndCall(address,bytes), with no timelock, and emergencyWithdraw(address,address,uint256)",
                     "MOD_ROLE gates setMasterAddress(address) and setWhitelistToken(address,bool)",
                     "stake_pool's masterAddress() is the Master wallet, which holds none of the four roles.",
                     "What chain state does not show: whether an address with no code is one person's key or an off-chain multi-party (MPC) "
                     "signer, so the documented multi-signatory arrangement can be neither confirmed nor ruled out from the chain."):
            self.assertIn(part, it["finding"], part)
        for part in ("StableHodl stays Observed", "stablehodl-control-plane is read again at finalized Ethereum block 26,590,521",
                     "it does not compare the documentation with the chain", "chain state cannot show an off-chain MPC multi-signatory arrangement",
                     "The Delta count key (58 Delta protocols, 63 open Delta records) is unchanged."):
            self.assertIn(part, it["action_taken"], part)
        allege = re.compile(r"\b(?:misus\w*|abus\w*|malicious|rug\w*|scam\w*|fraud\w*|exploit\w*|compromis\w*|steal\w*|theft|drain\w*|"
                            r"unsafe|risky|insecure|dangerous|negligen\w*|deceptive|mislead\w*|false|lies|lied|guarantee\w*|promise\w*|"
                            r"rating|rated|score[sd]?|grade[sd]?)\b", re.I)
        for k in ("submitted_claim_summary", "finding", "action_taken", "status_label"):
            self.assertIsNone(PROMISE.search(it[k]), k)
            self.assertIsNone(CAUSE.search(it[k]), k)
            self.assertIsNone(allege.search(it[k]), k)
        with open(os.path.join(HERE, "..", "docs", "request", "resolutions.json"), encoding="utf-8") as f:
            r = next(i for i in json.load(f)["items"] if i.get("requestId") == "REQ-2026-401647eb")
        self.assertEqual((r["kind"], r["protocol"], r["slug"], r["chain"], r["page"], r["submittedDate"], r["checkedDate"], r["outcome"],
                          r["outcomeLabel"], r["protocolStatus"]),
                         ("report_from_outside", "StableHodl", "stablehodl", "ethereum", "https://pacta.wtf/protocols/stablehodl/", "2026-12-09",
                          "2026-12-09", "checked_record_updated",
                          "Checked 9 Dec 2026, Observed (record updated; off-chain MPC unverifiable on chain)", "Observed"))
        # StableHodl's page says no less than /request/: the record read again (its on-chain observation and documented reference)
        # and its controller text (the record's addresses of the two wallets are printed shortened there)
        with open(os.path.join(HERE, "..", "docs", "protocols", "stablehodl", "index.html"), encoding="utf-8") as f:
            page = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", f.read())))
        for part in ("read again on 9 December 2026 at finalized Ethereum block #26,590,521 (two RPC providers; all 33 paired reads identical)",
                     "170 bytes runtime code, an EIP-1967 proxy", "admin slot zero) upgraded through UUPS upgradeToAndCall",
                     "holds SUPER_ADMIN_ROLE (role admin of ADMIN_ROLE), ADMIN_ROLE (role admin of MOD_ROLE) and MOD_ROLE, not DEFAULT_ADMIN_ROLE.",
                     "stake_pool's masterAddress(), holds none of the four.",
                     "upgradeToAndCall(address,bytes) and emergencyWithdraw(address,address,uint256) require ADMIN_ROLE",
                     "one call from the Admin wallet upgrades stake_pool, with no queued step",
                     "setMasterAddress(address) and setWhitelistToken(address,bool) require MOD_ROLE",
                     "Both wallets have no runtime code (eth_getCode = 0x): no multisig contract, signer list or threshold is on chain at either "
                     "address.", "https://docs.stablehodl.com/team/key-addresses, read on 9 December 2026) lists under the heading 'Multisig "
                     "Wallets'", "('2/3 signers.')", "Multi-Party Computation (MPC) wallets", "0x3669baBd", "0x6a102C50", "0x109D3042a3c682F94107b3818e93b3aDE2A47544", "0xc34DF695167aA2F9571976fFD5e3E0E95A53E470"):
            self.assertIn(part, page, part)
        with open(os.path.join(HERE, "scorecard_corrections.json"), encoding="utf-8") as f:
            ct = json.load(f)["labelOverrides"]["controllerText"]["stablehodl-control-plane"]
        for part in ("read again at Ethereum block 26,590,521 (9 December 2026)", "holds SUPER_ADMIN_ROLE, ADMIN_ROLE and MOD_ROLE",
                     "ADMIN_ROLE gates upgradeToAndCall (one call from the Admin wallet, with no queued step) and emergencyWithdraw",
                     "MOD_ROLE gates setMasterAddress and setWhitelistToken", "holds none of them",
                     "the documentation lists both wallets under 'Multisig Wallets' and describes off-chain MPC wallets with multiple "
                     "signatories, which chain state cannot show"):
            self.assertIn(part, ct, part)
            self.assertIn(part, page, part)
        self.assertIsNone(allege.search(ct))
        # 9 Dec 2026, later: StableHodl's upgrade factor says what the record read again shows, the same on its page, in scorecards.json,
        # on /scorecards/ and in its X feed rosette; "not in the published records" is gone from it
        new = "Upgradeable; one Admin-wallet call (ADMIN_ROLE), no queued step at block 26,590,521 (off-chain MPC unverifiable on chain)"
        upgrade_div = re.compile(r'<div data-factor="upgrade" data-state="n">(?:(?!</div>).)*?data-record-id="stablehodl-control-plane"(?:(?!</div>).)*</div>',
                                 re.S)
        for rel in (("protocols", "stablehodl", "index.html"), ("scorecards", "index.html")):
            with open(os.path.join(HERE, "..", "docs", *rel), encoding="utf-8") as f:
                divs = upgrade_div.findall(f.read())
            self.assertEqual(len(divs), 1, rel)
            self.assertIn(" · " + new + "<small", divs[0], rel)
            self.assertNotIn("not in the published records", divs[0], rel)
        for rel in (("chains", "ethereum", "index.html"), ("kinds", "yield-strategies", "index.html")):
            with open(os.path.join(HERE, "..", "docs", *rel), encoding="utf-8") as f:
                h = f.read()
            row = h[h.index('<a href="../../protocols/stablehodl/">StableHodl</a>'):]
            row = row[:row.index("</tr>")]
            self.assertEqual(re.search(r'<td data-label="Upgradeability">(.*?)</td>', row).group(1), new, rel)
        with open(os.path.join(HERE, "..", "docs", "api", "v1", "scorecards.json"), encoding="utf-8") as f:
            up = next(x for x in next(c for c in json.load(f)["protocols"] if c["slug"] == "stablehodl")["factors"] if x["key"] == "upgrade")
        self.assertEqual((up["state"], up["value"], up["evidenceRecordId"]), ("n", new, "stablehodl-control-plane"))
        with open(os.path.join(HERE, "..", "docs", "api", "v1", "x-feed.json"), encoding="utf-8") as f:
            ro = next(r for r in next(i for i in json.load(f)["items"] if i["slug"] == "stablehodl")["rosette"] if r["key"] == "upgrade")
        self.assertEqual((ro["state"], ro["value"]), ("n", new))

    def test_request_page_table(self):
        import html
        with open(REQUEST_PAGE, encoding="utf-8") as f:
            page = f.read()
        self.assertEqual(page.count("<table class=\"tbl rr-tbl\" data-request-resolutions>"), 1)
        self.assertIn("The public request queue is unscheduled: requests are checked in no set order and no turnaround time is promised.", page)
        # newest first: the latest submitted day on top, then the latest checked day, then the later JSON entry (the JSON keeps its order)
        newest_first = sorted(enumerate(self.d["items"]), key=lambda x: (x[1]["submitted_date"], x[1]["checked_date"], x[0]), reverse=True)
        self.assertEqual([m for m in re.findall(r'<tr data-rr="([^"]+)">', page)], [it["request_id"] for _, it in newest_first])
        for it in self.d["items"]:
            row = re.search(r'<tr data-rr="' + re.escape(it["request_id"]) + r'">(.*?)</tr>', page, re.S)
            self.assertIsNotNone(row, it["request_id"])
            r = row.group(1)
            for want in (f'<code class="mono">{it["request_id"]}</code>', f'<a href="..{it["protocol_path"]}">{html.escape(it["protocol_name"])}</a>',
                         f'<time datetime="{it["submitted_date"]}">', f'<time datetime="{it["checked_date"]}">',
                         f'data-rr-status="{it["status"]}">{html.escape(it["status_label"])}</span>', addr_spans(html.escape(it["action_taken"])),
                         addr_spans(html.escape(it["finding"]))):
                self.assertIn(want, r, (it["request_id"], want[:60]))


    def test_request_page_confirmation_box_posts(self):
        # 9 Dec 2026: the Worker answers GET /v1/requests/resolutions with 405, so the box shown after a submission links only the
        # on-page table and shows the API call as text: POST <resolutions_url> with the JSON body (the script fills in the receipt's)
        with open(REQUEST_PAGE, encoding="utf-8") as f:
            page = f.read()
        b = page[page.index('id="req-done"'):]
        b = b[:b.index("</dl>")]
        self.assertIn('Read published answers by request ID at <a href="#resolutions">/request/#resolutions</a>. Through the API: '
                      '<code data-req-res>POST https://api.pacta.wtf/v1/requests/resolutions</code> with the JSON body '
                      '<code data-req-body>{"request_id":"&lt;id&gt;"}</code>.', b)
        self.assertEqual(re.findall(r'href="([^"]*)"', b), ["#resolutions", "#"])     # the on-page table, and the fast-track link the script fills
        self.assertNotIn("?request_id", page)
        with open(os.path.join(HERE, "..", "docs", "app.js"), encoding="utf-8") as f:
            js = f.read()
        self.assertIn(r'''ra.textContent = "POST " + ru; rb.textContent = '{"request_id":"' + rid + '"}';''', js)
        self.assertNotIn('?request_id=', js)
        for rel in (("llms.txt",), ("llms-full.txt",)):
            with open(os.path.join(HERE, "..", "docs", *rel), encoding="utf-8") as f:
                t = f.read()
            self.assertIn("Published answers, by request ID: POST https://api.pacta.wtf/v1/requests/resolutions with the JSON body "
                          '`{"request_id":"REQ-2026-xxxxxxxx"}` (free, keyless; no body lists every answer;', t, rel)
            self.assertNotIn("resolutions?request_id", t, rel)
        for rel in (("openapi.json",), ("api", "v1", "openapi.json")):
            with open(os.path.join(HERE, "..", "docs", *rel), encoding="utf-8") as f:
                o = json.load(f)
            self.assertEqual(list(o["paths"]["/v1/requests/resolutions"]), ["post"], rel)


if __name__ == "__main__":
    unittest.main()
