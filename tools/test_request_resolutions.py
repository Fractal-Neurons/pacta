"""Offline test of docs/api/v1/request-resolutions.json (0 network calls): valid JSON, schema pacta.request_resolutions.v1, exactly
the allowed keys, and nothing that identifies a caller: no "@" (e-mail or handle), no IPv4 address, no caller software string, no
time promise.

    python3 -m pytest tools/test_request_resolutions.py   (or: python3 tools/test_request_resolutions.py)
"""
import json
import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, "..", "docs", "api", "v1", "request-resolutions.json")
TOP = {"schema", "updated_at", "note", "items"}
ITEM = ["request_id", "submitted_date", "verified_date", "protocol_slug", "protocol_name", "protocol_path", "chain", "request_type",
        "submitted_claim_summary", "verified_finding", "status", "action_taken"]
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
        self.assertEqual(self.d["schema"], "pacta.request_resolutions.v1")
        self.assertRegex(self.d["updated_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertEqual(len(self.d["items"]), 2)
        for it in self.d["items"]:
            self.assertEqual(list(it), ITEM, it.get("request_id"))
            self.assertRegex(it["request_id"], r"^REQ-\d{4}-[0-9a-f]{8}$")
            self.assertRegex(it["submitted_date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertRegex(it["verified_date"], r"^\d{4}-\d{2}-\d{2}$")
            self.assertEqual(it["protocol_path"], f'/protocols/{it["protocol_slug"]}/')
            self.assertEqual(it["request_type"], "doc_or_data_discrepancy")
            self.assertEqual(it["status"], "verified_updated_in_staged_release")
            for k in ITEM:
                self.assertIsInstance(it[k], str, k)
                self.assertTrue(it[k].strip(), k)

    def test_the_two_requests(self):
        self.assertEqual([(i["request_id"], i["protocol_slug"]) for i in self.d["items"]],
                         [("REQ-2026-d4da343e", "zama"), ("REQ-2026-41721446", "seamless-protocol-base")])

    def test_nothing_that_identifies_a_caller(self):
        for s in strings(self.d):
            self.assertNotIn("@", s)
            self.assertIsNone(IPV4.search(s), s)
            for bad in ("caller_agent", "user_agent", "user-agent", "Mozilla/", "curl/", "python-requests", "email", "contact", "wallet_address"):
                self.assertNotIn(bad.lower(), s.lower(), (bad, s[:80]))

    def test_no_time_promise(self):
        for s in strings(self.d):
            self.assertIsNone(re.search(r"<\s*\d+\s*h\b|\b\d+\s*hours?\b|\bSLA\b|turnaround|within \d+", s, re.I), s)

    def test_every_protocol_path_is_a_published_page(self):
        root = os.path.join(HERE, "..", "docs")
        for it in self.d["items"]:
            self.assertTrue(os.path.isfile(os.path.join(root, it["protocol_path"].strip("/"), "index.html")), it["protocol_path"])


if __name__ == "__main__":
    unittest.main()
