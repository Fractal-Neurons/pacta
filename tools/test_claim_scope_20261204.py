"""test_claim_scope_20261204.py: the two claim-scope fixes of 4 Dec 2026, on the built site.

Scan pricing: the three scans (control plane, timelock operation, proposal diff) are metered like the Worker meters them: 100 answered calls
per caller, route and UTC day, REST and MCP together, then $0.01 (10000 atomic USDC) via x402 on Base; over MCP free_quota_exhausted. The
two pricing paragraphs (/mcp/#x402 = FREE_TIER_DOC; llms-full.txt and agent.json pricing.note = FREE_LAUNCH_NOTE) are pinned in full, no
discovery text prices a scan at $0.00 or calls scans free outright, and upgrade_x402 is named only for the answers that carry it.

Attestation scope: every finding is block-pinned, but only findings with a Base EAS attestation are attested. While non-EAS RPC-pinned records
exist (3F's compared Delta among them), no built page claims that every finding / each result is attested or signed onchain, the homepage
description does not say "attested", and the lede scopes attestation to the protocols that have attested findings.

Each pattern is checked against the sentences it replaced (negative control), so a pattern that stops matching fails here first."""
import html
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_b2a_feeds as B2A  # noqa: E402
import build_site as BS  # noqa: E402


def read(*p):
    with open(os.path.join(ROOT, *p), encoding="utf-8") as fh:
        return fh.read()


def counts():
    ps = json.loads(read("docs", "api", "v1", "protocols.json"))["protocols"]
    return len(ps), sum(1 for p in ps if p["easAttested"] is True and p["evidenceBasis"] == "eas_attested")


# ---- scan pricing --------------------------------------------------------------------------------------------------------------------------
FREE_TIER_DOC = (
    "Free daily tiers, per caller and UTC day (REST and MCP share each tool's quota; X-Meter-Limit / X-Meter-Remaining / X-Meter-Reset "
    "headers): pacta_inspect_controls (GET /v1/check) and pacta_trace_dependencies (GET /v1/trace-dependencies): Free, up to 100/day "
    "(keyless) each, with no paid overflow; pre-flight (GET /v1/check/preflight): Free, up to 100/day (keyless); $0.01 USDC via x402 above "
    "daily allowance; pacta_scan_wallet_exposure: Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance; "
    "pacta_get_verdict: Free, up to 100/day (keyless); $0.02 USDC via x402 above daily allowance; pacta_get_dossier: Free, up to 100/day "
    "(keyless); $0.05 USDC via x402 above daily allowance; the three scans, pacta_scan_control_plane (GET /v1/scan/control-plane), "
    "pacta_inspect_timelock_op (GET /v1/scan/timelock-op) and pacta_diff_proposal (GET /v1/scan/proposal-diff): Free, up to 100/day "
    "(keyless); $0.01 USDC via x402 above daily allowance each (10000 atomic USDC per call). Above an allowance the route answers HTTP 402 "
    "with the x402 price (USDC on Base); over MCP, pacta_check_preflight, pacta_scan_wallet_exposure and the scan tools answer "
    "free_quota_exhausted with that x402 overflow, and the two doors with no paid overflow answer 429 daily_limit_reached. Each daily "
    "allowance is counted per caller and UTC day in each server isolate separately, so the count is approximate: it is not a hard global "
    "cap. Lookups, live timelocks and the static feeds (pacta_list_commitments) are free with no daily allowance ($0.00). Only "
    "/v1/x402/calldata-sim ($0.25) and /v1/x402/deep-scan ($9.00) charge from the first call. Pre-flight and wallet-exposure answers (REST "
    "and MCP, and their MCP quota errors) and pacta_lookup_protocol results carry an upgrade_x402 object listing the paid routes; scan "
    "answers carry their meter, not upgrade_x402.")
FREE_LAUNCH_NOTE = (
    "No API key. Free first: GET /v1/check (pacta_inspect_controls / who_controls), GET /v1/trace-dependencies (pacta_trace_dependencies), "
    "/v1/check/preflight, /v1/check/wallet-exposure, /v1/check/verdict and /v1/check/dossier each include up to 100 free calls per caller "
    "per UTC day (keyless, no wallet); above daily allowance, preflight and wallet-exposure are $0.01 USDC via x402, and /v1/x402/verdict "
    "($0.02), /v1/x402/dossier ($0.05) and /v1/x402/wallet-exposure ($0.05) settle per call. The control-plane, timelock-op and "
    "proposal-diff scans (GET /v1/scan/control-plane, /v1/scan/timelock-op and /v1/scan/proposal-diff) each include up to 100 answered "
    "calls per caller per UTC day, REST and MCP together; above it a scan is $0.01 USDC (10000 atomic) via x402 on Base, and over MCP it "
    "answers free_quota_exhausted with that x402 overflow. Only /v1/x402/calldata-sim ($0.25) and /v1/x402/deep-scan ($9.00) charge from "
    "the first call. Every x402 payment is Base USDC to the Pacta Treasury EOA 0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14 (x402 v1 "
    "X-PAYMENT or v2 PAYMENT-SIGNATURE). Every other route (protocol lookup, live-timelocks briefs, static feeds and the other remote MCP "
    "read tools) is $0.00 (60 requests / minute per caller).")
# the discovery texts an agent reads for prices
PRICED_TEXTS = [("docs", "llms.txt"), ("docs", "llms-full.txt"), ("docs", "llms", "index.html"), ("docs", "mcp", "index.html"),
                ("docs", "agent.json"), ("docs", ".well-known", "agent.json"), ("docs", "openapi.json"), ("docs", "api", "v1", "openapi.json"),
                ("docs", "SKILL.md"), ("docs", "mcp.json"), ("docs", ".well-known", "mcp.json")]
SCAN_ROUTE = re.compile(r"/v1/scan/(?:control-plane|timelock-op|proposal-diff)|\b(?:control-plane|timelock-op|proposal-diff) scans?\b", re.I)
SCANS_FREE = re.compile(r"\bscans?\b[^.;\n]{0,60}?\b(?:are|is|stay|stays)\s+free\b(?!,?\s+(?:within|up to|for the first))", re.I)
UNSCOPED_UPGRADE = "Free responses carry an upgrade_x402"
R1_PRICE_SENTENCES = [   # the r1 text these patterns replace (negative control)
    "Every other route (protocol lookup, control-plane, timelock-op and proposal-diff scans, live-timelocks briefs, static feeds and remote "
    "MCP read tools) is $0.00 (60 requests / minute per caller).",
    "Lookups, scans and live timelocks are free.",
]


def clauses(t):
    """a text's clauses: split at line ends, semicolons and sentence ends, so a scan path and a later route's $0.00 stay apart"""
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return [c for c in re.split(r"\n|;|(?<=[.!?])\s+", t) if c.strip()]


def scan_priced_free(t):
    return [c.strip()[:200] for c in clauses(t) if (SCAN_ROUTE.search(c) and "$0.00" in c) or SCANS_FREE.search(c)]


class ScanPricing(unittest.TestCase):
    def test_paragraphs_in_full(self):
        self.assertEqual(B2A.FREE_TIER_DOC, FREE_TIER_DOC)
        self.assertEqual(B2A.FREE_LAUNCH_NOTE, FREE_LAUNCH_NOTE)

    def test_rendered_where_agents_read_them(self):
        self.assertEqual(read("docs", "mcp", "index.html").count(f"<p>{html.escape(FREE_TIER_DOC)}</p>"), 1)
        self.assertEqual(read("docs", "llms-full.txt").splitlines().count("- " + FREE_LAUNCH_NOTE), 1)
        for f in (("docs", "agent.json"), ("docs", ".well-known", "agent.json")):
            self.assertEqual(json.loads(read(*f))["pricing"]["note"], FREE_LAUNCH_NOTE, f)

    def test_the_paragraphs_follow_the_worker_constants(self):
        self.assertEqual((B2A.SCAN_METERED_PATHS, B2A.FREE_SCAN_DAILY_QUOTA, B2A.SCAN_OVERFLOW_ATOMIC, B2A.SCAN_OVERFLOW_USD),
                         (("/v1/scan/control-plane", "/v1/scan/timelock-op", "/v1/scan/proposal-diff"), 100, "10000", "0.01"))
        for p in B2A.SCAN_METERED_PATHS:
            self.assertIn(p, FREE_TIER_DOC)
            self.assertIn(p.rsplit("/", 1)[1], FREE_LAUNCH_NOTE)
        self.assertIn(B2A.METER_NOTE, FREE_TIER_DOC)   # the per-isolate limitation stays disclosed

    def test_no_text_prices_a_scan_at_zero_or_calls_scans_free(self):
        for f in PRICED_TEXTS:
            self.assertEqual(scan_priced_free(read(*f)), [], f)

    def test_upgrade_x402_is_scoped(self):
        for f in PRICED_TEXTS:
            self.assertNotIn(UNSCOPED_UPGRADE, read(*f), f)
        self.assertIn(B2A.UPGRADE_X402_NOTE, FREE_TIER_DOC)

    def test_negative_control(self):
        self.assertEqual(len(scan_priced_free("\n".join(R1_PRICE_SENTENCES))), 2)
        self.assertIn(UNSCOPED_UPGRADE, "Free responses carry an upgrade_x402 object listing the paid routes.")


# ---- attestation scope ---------------------------------------------------------------------------------------------------------------------
UNIVERSAL_ATTEST = [
    # "Every finding is pinned to a block and attested onchain" / "Each result is attested on Base": a quantified finding or result whose
    # own predicate (no comma in between) is attested or signed
    re.compile(r"\b(?:every|each|all)\s+(?:findings?|results?)\s+(?:is|are)\s+(?:[A-Za-z-]+\s+){0,8}?(?:attested|signed)\b", re.I),
    # "Pacta signs each result onchain"
    re.compile(r"\b(?:signs?|attests?)\s+(?:every|each|all)\s+(?:findings?|results?)\b", re.I),
    # "for every protocol: ..., block-pinned and attested on Base"
    re.compile(r"\bevery\s+protocol\b[^.<\n]{0,120}?\battested\s+(?:on[- ]?chain|on\s+Base|with\s+EAS)", re.I),
]
R1_ATTEST_SENTENCES = [   # the r1 text these patterns replace (negative control)
    "Every finding is pinned to a block and attested onchain.",
    "Each result is attested on Base with EAS, so anyone can re-check it later with one command.",
    "Each result is attested with EAS on Base, so anyone can re-check it later with cast.",
    "Ethereum Attestation Service: Pacta signs each result onchain on Base.",
    "Docs vs. chain for every protocol: proxy admins, Safes, timelocks and roles, block-pinned and attested on Base.",
]
TEXT_EXT = (".html", ".txt", ".md", ".json", ".xml", ".webmanifest", ".svg", ".js")


def universal(t):
    return [m.group(0)[:160] for rx in UNIVERSAL_ATTEST for m in rx.finditer(t)]


class AttestationScope(unittest.TestCase):
    def test_non_eas_findings_exist(self):
        pin = json.loads(read("docs", "api", "v1", "rpc-pinned.json"))
        compared = [e for e in pin["entries"] if e.get("documentation_comparison") == "compared"]
        self.assertTrue(pin["entries"] and compared)   # the condition under which no universal attestation claim may stand
        self.assertTrue(all(e["provenance"] == "rpc_pinned" and e.get("base_eas_uid") is None for e in pin["entries"]))
        self.assertIn("3f-pm-owner-steakhouse-safe-quorum-rpc-20261202", {e["id"] for e in compared})

    def test_no_built_text_claims_every_finding_is_attested(self):
        bad = []
        for d, _, fs in os.walk(os.path.join(ROOT, "docs")):
            for f in fs:
                if f.endswith(TEXT_EXT):
                    p = os.path.join(d, f)
                    with open(p, encoding="utf-8", errors="replace") as fh:
                        hits = universal(html.unescape(fh.read()))
                    bad += [(os.path.relpath(p, ROOT), h) for h in hits]
        self.assertEqual(bad, [])

    def test_generators_and_social_card_text(self):
        for f in (("tools", "build_site.py"), ("tools", "build_b2a_feeds.py"), ("tools", "make_og.py"), ("tools", "fact_pages.py")):
            self.assertEqual(universal(read(*f)), [], f)

    def test_homepage_lede_and_description(self):
        n, n_eas = counts()
        lede = ("Pacta reads who can upgrade, pause or change {n} DeFi protocols on Ethereum and Base, and flags where that differs from "
                "their docs. Every finding is pinned to a block, and {n_eas} of those protocols also have findings attested onchain with "
                "Base EAS.").format(n=n, n_eas=n_eas)
        desc = f"Who can upgrade, pause or change {n} DeFi protocols: checked against their docs, block-pinned."   # <head> budget: no longer than before
        self.assertEqual((BS.HOME_SUB.format(n=n, n_eas=n_eas), BS.home_desc(n)), (lede, desc))
        self.assertLess(n_eas, n)
        t = read("docs", "index.html")
        self.assertEqual(t.count(f'<p class="lede">{html.escape(lede)}</p>'), 1)
        for tag in ('<meta name="description" content="{}">', '<meta property="og:description" content="{}">',
                    '<meta name="twitter:description" content="{}">'):
            self.assertEqual(t.count(tag.format(html.escape(desc))), 1, tag)
        self.assertNotIn("attest", desc)

    def test_methodology_and_how_it_works(self):
        m = html.unescape(re.sub(r"<[^>]+>", "", read("docs", "methodology", "index.html")))
        self.assertIn("Pin the difference to its block. Each result names its block, so anyone can re-check it later with cast. The "
                      "Base-EAS-attested ones are also signed onchain with EAS on Base; RPC-pinned results are not EAS-attested.", m)
        self.assertIn("Ethereum Attestation Service: Pacta signs its Base-EAS-attested results onchain on Base (RPC-pinned results are not "
                      "EAS-attested).", m)
        h = html.unescape(read("docs", "index.html"))
        self.assertIn("<h3>Pin the difference to its block</h3><p>Each result names its block, so anyone can re-check it later with one "
                      "command. The Base-EAS-attested ones are also signed onchain on Base.</p>", h)

    def test_negative_control(self):
        for s in R1_ATTEST_SENTENCES:
            self.assertTrue(universal(s), s)
        for s in ("Every finding is pinned to a finalized block, can be reproduced with one cast command, and 9 attested checks are "
                  "anchored on Base with EAS.", "Each compared finding is attested on Base.",
                  "Every record is a Base-EAS-attested aligned baseline: on-chain state matches the documentation."):
            self.assertEqual(universal(s), [], s)   # scoped sentences stay allowed


if __name__ == "__main__":
    unittest.main(verbosity=2)
