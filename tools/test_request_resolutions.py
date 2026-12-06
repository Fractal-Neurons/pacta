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
JSON keeps its order.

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
          "REQ-2026-f85f766a": ("checked_already_recorded", "Checked 6 Dec 2026, already recorded as Delta (4 Dec 2026)")}
DATES = {"REQ-2026-d4da343e": ("2026-11-30", "2026-12-01"), "REQ-2026-41721446": ("2026-11-30", "2026-12-01"),
         "REQ-2026-600f33ba": ("2026-12-02", "2026-12-03"), "REQ-2026-4f0c1346": ("2026-12-04", "2026-12-04"),
         "REQ-2026-2623f12b": ("2026-12-04", "2026-12-04"), "REQ-2026-bcab1290": ("2026-12-05", "2026-12-06"),
         "REQ-2026-f85f766a": ("2026-12-05", "2026-12-06")}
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
        self.assertEqual(len(self.d["items"]), 7)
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

    def test_the_seven_requests(self):
        self.assertEqual([(i["request_id"], i["protocol_slug"]) for i in self.d["items"]],
                         [("REQ-2026-d4da343e", "zama"), ("REQ-2026-41721446", "seamless-protocol-base"), ("REQ-2026-600f33ba", "3f"),
                          ("REQ-2026-4f0c1346", "3f"), ("REQ-2026-2623f12b", "3f"), ("REQ-2026-bcab1290", "concrete"),
                          ("REQ-2026-f85f766a", "lagoon")])

    def test_the_repayer_reports_point_at_the_record(self):
        # 4 Dec 2026: both REPAYER Safe reports cite the same RPC-pinned record (Ethereum block 26,558,245); the second names the first
        a, b = (next(i for i in self.d["items"] if i["request_id"] == r) for r in ("REQ-2026-4f0c1346", "REQ-2026-2623f12b"))
        for it in (a, b):
            self.assertIn("26,558,245", it["action_taken"], it["request_id"])
        self.assertTrue(b["action_taken"].startswith("Resolved with REQ-2026-4f0c1346, sent 1 second earlier about the same Safe"))
        self.assertEqual(a["finding"], b["finding"])
        self.assertIn("Seven reports came in from outside", self.d["note"])
        self.assertIn("and two on 5 December 2026.", self.d["note"])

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


if __name__ == "__main__":
    unittest.main()
