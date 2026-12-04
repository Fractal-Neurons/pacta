"""Wallet-memory privacy notice and the discovery copy after the registry & agent-docs cleanup (MCP 0.1.9, 2 Dec 2026).

Kept: the /privacy/ summary sentence and wallet-memory section, word for word (the Worker keeps its wallet-memory handlers and
Durable Object classes, so the notice stays), and the root search-engine verification files (exact bytes, also in staging builds).
Replaced: the MCP 0.1.8 registry copy and the 16-tool (11 + 3 + 2) discovery copy. Now every discovery surface (/, /mcp/, llms.txt,
/llms/, llms-full.txt, smithery.yaml, SKILL.md, mcp.json, agent.json, OpenAPI, the READMEs, server.json) lists the 11 tools
(10 read-only + 1 opt-in request tool, tools/list order) with the earlier names as tools/call aliases, one free keyless tier of
100/day on every metered door and the five x402 doors only, with 0 wallet-memory tools, doors, prices or notices and 0 50/day or
workers.dev strings.

    python3 -m unittest tools/test_wallet_memory_site.py
"""
import html
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_site as BS  # noqa: E402
import build_b2a_feeds as B2A  # noqa: E402

SUMMARY_WALLET_ONLY = ("One thing goes further and has its own section below: if your agent uses the wallet memory tools, Pacta stores what it "
                       "saves under its wallet address.")
SUMMARY_QUALIFIER = ("Two things go further and have their own sections below: if your agent uses the wallet memory tools, Pacta stores what it "
                     "saves under its wallet address; and a record of each API and MCP call, without wallet or IP address, goes to our "
                     "analytics provider, Keewano.")
WALLET_MEMORY_PARAGRAPHS = BS.PRIVACY_WALLET_MEMORY_PARAGRAPHS
WALLET_MEMORY = "\n\n".join(WALLET_MEMORY_PARAGRAPHS)
CALL_ANALYTICS = ("To see how the service is used, we send a record of each call to our analytics provider, Keewano: which tool, which "
                  "chain, which listed protocol the call was about, the kind of client, the outcome and roughly how long it took. For memory "
                  "tools no protocol is sent. The record carries a label that stands for one caller for one day and is replaced at midnight "
                  "UTC. Payment requests and payments are recorded apart from that label: a request with the tool and the day, a payment "
                  "with the amount and the day. We do not send wallet addresses, IP addresses or anything a wallet has saved, and we keep no "
                  "key that would link one day's label to the next.")
LEAD = ("On-chain facts for agents that hold positions on Base and Ethereum. Ask who controls a contract, what a vault or market depends "
        "on (collateral, minter, price source, bridge verifier) and what is queued to change in its timelock. Every answer cites the "
        "contract and a block number. No account.")
SCHEMA = "https://static.modelcontextprotocol.io/schemas/2025-12-11/server.schema.json"
REGISTRY_TITLE = "Pacta, by Fractal Neurons — DeFi Control & Dependency Checks"
REGISTRY_DESCRIPTION = "DeFi contract, Safe multisig, timelock & dependency facts on Ethereum & Base (100/day free, no key)"
# the 11 listed tools (the remote tools/list and the stdio server, MCP 0.1.9) and the earlier names that still answer on tools/call
TOOLS_11 = ["pacta_lookup_protocol", "pacta_inspect_controls", "pacta_trace_dependencies", "pacta_get_verdict", "pacta_get_dossier",
            "pacta_scan_wallet_exposure", "pacta_get_live_timelocks", "pacta_inspect_timelock_op", "pacta_diff_proposal",
            "pacta_list_commitments", "pacta_submit_request"]
ALIASES_15 = ["pacta_check_preflight", "pacta_dossier", "pacta_get_anchoring", "pacta_list_proposals", "pacta_live_timelocks",
              "pacta_request_feature", "pacta_scan_control_plane", "pacta_scan_proposal_diff", "pacta_scan_timelock_op", "pacta_verdict",
              "pacta_who_controls_contract", "pacta_x402_discover", "request_feature", "trace_dependencies", "who_controls"]
REMOTE_DOC = "10 read-only inspection tools + 1 opt-in request tool"
HOME_AGENTS_TAB = ("Remote MCP over Streamable HTTP and a REST API: 60 requests / minute per caller; reads need no API key and no wallet. "
                   "11 tools: 10 read-only inspection tools (among them pacta_inspect_controls and pacta_trace_dependencies, Free, up to "
                   "100/day (keyless) each) + 1 opt-in request tool (pacta_submit_request).")
HOME_AGENTS_CARD = "Remote MCP (10 read-only + 1 request tool) · free daily tier (100/day, no key)"
PRICING_BULLET = ("Preflight, verdict, dossier, wallet-exposure and the control-plane, timelock-op and proposal-diff scans: "
                  "Free, up to 100/day (keyless) each, REST and MCP together; x402 only above the allowance")
# 4 Dec 2026: the three live scans are metered too (100/day per caller, REST and MCP together, then $0.01 via x402)
FREE_FIRST = ("agent checks and scans are free first: pre-flight (/v1/check/preflight), verdict, dossier and wallet-exposure, Free, up to 100/day "
              "(keyless) each, and the three scans (/v1/scan/control-plane, timelock-op and proposal-diff), Free, up to 100/day (keyless) "
              "each, REST and MCP together; x402 USDC on Base applies only above the daily allowance ($0.01 to $0.05 a call, $0.01 for a "
              "scan), and only calldata simulation ($0.25) and the deep scan ($9.00) charge from the first call")
X402_ROWS = [("/v1/x402/verdict", "0.02"), ("/v1/x402/dossier", "0.05"), ("/v1/x402/wallet-exposure", "0.05"), ("/v1/x402/calldata-sim", "0.25"),
             ("/v1/x402/deep-scan", "9.00")]
# what the cleanup removed from the discovery surfaces (the /privacy/ notice is not one of them)
DROPPED = re.compile(r"wallet[- ]memory|\bremember\b|what_changed_since|what-changed-since|\bforget\b|/v1/memory/|\$0\.001|50/day|\b50 free"
                     r"|metered_50|workers\.dev|\b16 (?:MCP |remote )?tools|11 read-only|14 read-only|2 opt-in request tools|Save a position", re.I)
DISCOVERY = [("docs", "index.html"), ("docs", "mcp", "index.html"), ("docs", "llms.txt"), ("docs", "llms", "index.html"), ("docs", "llms-full.txt"),
             ("smithery.yaml",), ("docs", "SKILL.md"), ("packages", "mcp-server", "SKILL.md"), ("packages", "mcp-server", "README.md"), ("README.md",),
             ("docs", "404.html"), ("docs", "request", "index.html"), ("docs", "mcp.json"), ("docs", ".well-known", "mcp.json"), ("docs", "agent.json"),
             ("docs", ".well-known", "agent.json"), ("docs", "about", "index.html"), ("docs", "methodology", "index.html"), ("docs", "terms", "index.html"),
             ("docs", "api", "v1", "openapi.json"), ("docs", "openapi.json"), ("packages", "mcp-server", "server.json"),
             ("packages", "mcp-server", "server.remote.json"), ("docs", "learn", "connect-mcp-agent", "index.html"),
             ("docs", "learn", "check-before-deposit", "index.html"), ("docs", "listed", "index.html"), ("docs", "scan", "index.html"),
             ("docs", "miniapp", "index.html")]
GSC = ("google9232d852c0706689.html", b"google-site-verification: google9232d852c0706689.html")
BING = ("BingSiteAuth.xml", b'<?xml version="1.0"?>\n<users>\n\t<user>E636BB57E9F39AD391DCAC0C3B6BEAB7</user>\n</users>\n')


def read(*p, mode="r"):
    with open(os.path.join(ROOT, *p), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as fh:
        return fh.read()


class PrivacyParagraphs(unittest.TestCase):
    def test_exact_lengths(self):
        self.assertEqual(len(SUMMARY_WALLET_ONLY), 150)
        self.assertEqual(len(SUMMARY_QUALIFIER), 263)
        self.assertEqual(len(WALLET_MEMORY_PARAGRAPHS), 7)
        self.assertEqual(len(CALL_ANALYTICS), 647)
        self.assertEqual(BS.PRIVACY_SUMMARY_WALLET_ONLY, SUMMARY_WALLET_ONLY)
        self.assertEqual(BS.PRIVACY_SUMMARY_QUALIFIER, SUMMARY_QUALIFIER)
        self.assertEqual(BS.PRIVACY_WALLET_MEMORY, WALLET_MEMORY)
        self.assertEqual(BS.PRIVACY_CALL_ANALYTICS, CALL_ANALYTICS)

    def test_summary_sentence_once_between_the_first_two_sentences(self):
        t = read("docs", "privacy", "index.html")
        self.assertEqual(len(re.findall(r"data-privacy-summary-gate2", t)), 1)
        m = re.findall(r'<section class="memo-sec" id="summary"><h2>Summary</h2><p>Pacta has no user accounts\. First-party telemetry '
                       r'stores counts and the few details named below \(zero raw IP addresses\)\. <span data-privacy-summary-gate2>([^<]*)</span> On the '
                       r'public production domains ', t)
        self.assertEqual(len(m), 1)
        self.assertEqual(html.unescape(m[0]), SUMMARY_WALLET_ONLY)
        self.assertEqual(len(html.unescape(m[0])), 150)

    def test_rendered_once_each_in_its_own_section(self):
        t = read("docs", "privacy", "index.html")
        sec = re.findall(r'<section class="memo-sec" id="wallet-memory"><h2>([^<]*)</h2>(.*?)</section>', t, re.S)
        self.assertEqual(len(sec), 1, "wallet-memory")
        self.assertEqual(html.unescape(sec[0][0]), "Wallet memory (remember and forget)")
        ps = [html.unescape(x) for x in re.findall(r'<p data-privacy-wallet-memory>([^<]*)</p>', sec[0][1])]
        self.assertEqual(tuple(ps), WALLET_MEMORY_PARAGRAPHS)
        self.assertNotIn("[CHANGE", t)
        self.assertNotIn('id="call-analytics"', t)
        self.assertNotIn('data-privacy-call-analytics', t)
        self.assertNotIn('Keewano', t)
        m_pa = re.findall(r'<p data-privacy-provider-analytics>([^<]*)</p>', t)
        self.assertEqual(len(m_pa), 1)
        self.assertEqual(html.unescape(m_pa[0]), BS.PRIVACY_PROVIDER_ANALYTICS)
        # wallet-memory sits after the first-party telemetry and X sections, before checkout; call-analytics stays off while KEEWANO_ENABLED == "0"
        ids = re.findall(r'<section class="memo-sec" id="([^"]+)">', t)
        self.assertEqual(ids, ["summary", "analytics", "x-pixel", "wallet-memory", "checkout", "checks", "watch-pilot", "requests", "contact"])

    def test_privacy_page_is_a_rebuild_of_the_sources(self):
        self.assertEqual(read("docs", "privacy", "index.html"), BS.privacy_page(json.loads(read("docs", "api", "v1", "index.json"))))


class RootVerificationFiles(unittest.TestCase):
    def test_exact_bytes(self):
        for name, data in (GSC, BING):
            self.assertEqual(read("docs", name, mode="rb"), data, name)
        self.assertEqual(len(GSC[1]), 53)
        self.assertEqual(len(BING[1]), 86)

    def test_stage_site_leaves_the_gsc_file_alone(self):
        # stage_site rewrites *.html for a sub-path mount; the GSC file has no head, body or link, so every rule is a no-op on it
        import tempfile
        with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
            with open(os.path.join(d, GSC[0]), "wb") as fh:
                fh.write(GSC[1])
            BS.stage_site(d, "/website-test")
            with open(os.path.join(d, GSC[0]), "rb") as fh:
                self.assertEqual(fh.read(), GSC[1])


class Mcp019Registry(unittest.TestCase):
    def test_registry_files_and_package(self):
        self.assertLessEqual(len(REGISTRY_DESCRIPTION), 100)
        for f in ("server.json", "server.remote.json"):
            doc = json.loads(read("packages", "mcp-server", f))
            self.assertEqual((doc["$schema"], doc["version"], doc["title"], doc["description"]),
                             (SCHEMA, "0.1.9", REGISTRY_TITLE, REGISTRY_DESCRIPTION), f)
            self.assertEqual(doc["remotes"], [{"type": "streamable-http", "url": "https://api.pacta.wtf/mcp"}], f)
        pkg = json.loads(read("packages", "mcp-server", "package.json"))
        self.assertEqual((pkg["version"], pkg["private"]), ("0.1.9", True))
        self.assertEqual(B2A.MCP_VERSION, "0.1.9")
        wf = read(".github", "workflows", "publish-mcp.yml")
        self.assertIn("for ver in 0.1.1 0.1.3 0.1.4 0.1.5 0.1.6 0.1.7 0.1.8; do", wf)
        self.assertIn("Superseded by 0.1.9", wf)

    def test_readme_lead(self):
        t = read("README.md")
        self.assertEqual(t.count(LEAD), 1)
        self.assertIn("11 tools (" + REMOTE_DOC + "), led by `pacta_lookup_protocol`", t)
        self.assertIn("`io.github.Fractal-Neurons/pacta` 0.1.9", t)


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", "", fragment))


class DiscoveryCopy(unittest.TestCase):
    def test_inventory(self):
        self.assertEqual((B2A.REMOTE_TOOLS, B2A.LLMS_REMOTE_TOOLS), (TOOLS_11, TOOLS_11))
        self.assertEqual(B2A.REMOTE_READ_ONLY_TOOLS + [B2A.REQUEST_TOOL], TOOLS_11)
        self.assertEqual((B2A.REMOTE_TOOLS_DOC, B2A.LLMS_REMOTE_TOOLS_DOC, B2A.STDIO_TOOLS_DOC), (REMOTE_DOC,) * 3)
        self.assertEqual(sorted(B2A.ACCEPTED_ALIASES), ALIASES_15)
        self.assertFalse(set(ALIASES_15) & set(TOOLS_11))
        self.assertEqual([n for n in dir(B2A) if re.match(r"(?:LLMS_)?(?:WALLET_MEMORY|X402_MEMORY)|LLMS_WALLET", n)], [])
        self.assertEqual([(p, u) for p, u, _ in B2A.X402_ENDPOINTS], X402_ROWS)
        self.assertEqual((B2A.FREE_DAILY_QUOTA, B2A.FREE_X402_DAILY_QUOTA), (100, 100))

    def test_mcp_page(self):
        t = read("docs", "mcp", "index.html")
        self.assertEqual(t, BS.mcp_page(json.loads(read("docs", "api", "v1", "index.json"))))
        self.assertEqual(t.count('data-mcp-tier>11 MCP tools · 100/day free, no key</span>'), 1)
        m = re.search(r'<section class="memo-sec" id="tools"><h2>([^<]*)</h2><ul>(.*?)</ul>', t)
        self.assertEqual(html.unescape(m.group(1)), f"Tools ({REMOTE_DOC})")
        self.assertEqual(re.findall(r"<li><code>([a-z_]+)</code>", m.group(2)), TOOLS_11)
        cells = re.findall(r'<tr><td class="nowrap"><code>POST (/v1/x402/[a-z-]+)</code></td><td data-x402-price>(.*?)</td>',
                           re.search(r'<section class="memo-sec" id="x402">.*?</table>', t, re.S).group(0))
        self.assertEqual([(r, re.search(r"\$([0-9.]+) USDC via x402", text_of(c)).group(1)) for r, c in cells], X402_ROWS)
        # free tier first, then the price: the free daily tier leads every row that has one
        self.assertEqual([text_of(c).split(";")[0] for r, c in cells if r in B2A.FREE_X402_PATHS], ["Free, up to 100/day (keyless)"] * 3)
        self.assertEqual([text_of(c) for r, c in cells if r not in B2A.FREE_X402_PATHS],
                         ["$0.25 USDC via x402 from the first call", "$9.00 USDC via x402 from the first call"])
        self.assertNotIn("data-mcp-memory", t)
        self.assertNotIn("data-trust-notice", t)
        self.assertIn(f"<p>{html.escape(B2A.FREE_TIER_DOC)}</p>", t)
        for s in ("pacta_inspect_controls (GET /v1/check) and pacta_trace_dependencies (GET /v1/trace-dependencies): Free, up to 100/day (keyless) each, with no paid overflow",
                  "pre-flight (GET /v1/check/preflight): Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance"):
            self.assertIn(s, B2A.FREE_TIER_DOC)

    def test_home_and_request_pages(self):
        t = read("docs", "index.html")
        self.assertEqual([text_of(x) for x in re.findall(r'<p class="s" data-hiw-mcp>(.*?)</p>', t)], [HOME_AGENTS_TAB])
        self.assertEqual([text_of(x) for x in re.findall(r'<p class="s" style="margin-top:12px" data-agents-mcp>(.*?)</p>', t)], [HOME_AGENTS_CARD])
        self.assertEqual(len(re.findall(r'data-x402-route="', t)), 5)   # the x402 strip keeps its 5 routes
        for p in (t, read("docs", "request", "index.html")):
            self.assertEqual(p.count(f"<li>{PRICING_BULLET}</li>"), 1)
            self.assertNotIn("Fast safety verdict", p)
        self.assertIn(FREE_FIRST, read("docs", "request", "index.html"))
        self.assertEqual(BS.FREE_FIRST_LINE, FREE_FIRST)

    def test_llms_texts(self):
        for f in (("docs", "llms.txt"), ("docs", "llms-full.txt")):
            t = read(*f)
            lines = t.splitlines()
            i = lines.index("- " + B2A.LLMS_WHO_CONTROLS_DOC)
            self.assertEqual(lines[i + 1], "- " + B2A.LLMS_TRACE_DEPENDENCIES_DOC, f)
            self.assertIn(", ".join(TOOLS_11), t)
            self.assertIn(B2A.LLMS_REMOTE_ALIAS_NOTE, t)
        page = html.unescape(read("docs", "llms", "index.html"))
        for x in (B2A.LLMS_WHO_CONTROLS_DOC, B2A.LLMS_TRACE_DEPENDENCIES_DOC, B2A.LLMS_REMOTE_ALIAS_NOTE, ", ".join(TOOLS_11)):
            self.assertIn(x, page)

    def test_smithery(self):
        t = read("smithery.yaml")
        self.assertIn("#      (11 core DeFi tools = 10 read-only inspection tools led by pacta_lookup_protocol, pacta_inspect_controls,\n", t)
        self.assertIn("Streamable HTTP at https://api.pacta.wtf/mcp", t)
        self.assertIn("Includes 100 free keyless calls per caller per UTC day (no API key, no wallet)", t)

    def test_shared_call_sites(self):
        self.assertIn(f"<p>11 MCP tools ({REMOTE_DOC}) over Streamable HTTP", read("docs", "404.html"))
        for f in (("docs", "mcp.json"), ("docs", ".well-known", "mcp.json")):
            doc = json.loads(read(*f))
            self.assertEqual((doc["transport"]["tools"], [x["name"] for x in doc["tools"]], doc["toolSummary"]["acceptedAliases"]),
                             (TOOLS_11, TOOLS_11, B2A.ACCEPTED_ALIASES), f)
            self.assertEqual([x["name"] for x in doc["tools"] if not x["readOnly"]], ["pacta_submit_request"], f)
        for f in (("docs", "agent.json"), ("docs", ".well-known", "agent.json")):
            doc = json.loads(read(*f))
            self.assertEqual(doc["pricing"]["note"], B2A.FREE_LAUNCH_NOTE, f)
            self.assertEqual({k: v for k, v in doc["pricing"]["modes"].items() if k.startswith("/v1/check/")},
                             {"/v1/check/preflight": "metered_100_per_day_then_x402_0.01", "/v1/check/wallet-exposure": "metered_100_per_day_then_x402_0.01"}, f)
        skill = read("docs", "SKILL.md")
        for n in TOOLS_11:
            self.assertIn(f"`{n}`", skill)
        oa = json.loads(read("docs", "api", "v1", "openapi.json"))
        self.assertEqual([s["url"] for s in oa["servers"]], ["https://api.pacta.wtf", "https://pacta.fractalneurons.com"])
        self.assertFalse([p for p in oa["paths"] if "remember" in p or "what-changed" in p or "/v1/memory/" in p])

    def test_about_methodology_terms_free_tiers(self):
        for f in (("docs", "about", "index.html"), ("docs", "methodology", "index.html")):
            self.assertEqual(read(*f).count("every scorecard, public JSON feed, protocol lookup and live-timelock read stays free; " + FREE_FIRST), 1, f)
        terms = read("docs", "terms", "index.html")
        self.assertEqual(terms.count("public documentation. Every scorecard, public JSON feed, protocol lookup and live-timelock read stays free; "
                                     + FREE_FIRST), 1)

    def test_nothing_dropped_left(self):
        for f in DISCOVERY:
            self.assertEqual([m.group(0) for m in DROPPED.finditer(read(*f))], [], f)
        # one free tier everywhere: no built text file names a 50-per-day allowance (the Mini-App tag reads the shared quota)
        docs = os.path.join(ROOT, "docs")
        q50 = sorted(os.path.relpath(os.path.join(r, n), docs) for r, _, ns in os.walk(docs) for n in ns
                     if n.endswith((".html", ".txt", ".json", ".md", ".js", ".xml", ".yaml"))
                     and re.search(r"50/day|\b50 free|metered_50", open(os.path.join(r, n), encoding="utf-8", errors="replace").read(), re.I))
        self.assertEqual(q50, [])
        self.assertIn(f'<span class="ma-free-tag mono">{B2A.FREE_DAILY_QUOTA} free / day · no key</span>', read("docs", "miniapp", "index.html"))
        # the site CSP and the beacon talk to the canonical API host only
        self.assertNotIn("workers.dev", BS.CSP)
        self.assertIn("https://api.pacta.wtf/v1/telemetry/beacon", read("docs", "b.js"))


if __name__ == "__main__":
    unittest.main()
