"""Agent-first (B2A) machine feeds, generated deterministically from docs/api/v1/{index,radar,onboarding}.json.

Writes (called from tools/build_site.py; never hand-edited):
  docs/api/v1/proposals.json      schema pacta.governance_proposals_feed.v1: live Aave / Euler / Morpho / Sky governance
                                  proposals mapped to block-pinned control-plane observations
  docs/llms-full.txt              single-file reference corpus for LLM, coding and DeFi agents
  docs/.well-known/agent.json     A2A Agent Card (skills, feeds, Base EAS anchor, x402 payment descriptor)
  docs/.well-known/mcp.json       MCP discovery manifest for io.github.Fractal-Neurons/pacta (remote; no npm package)
  docs/SKILL.md                   portable agent skill (YAML frontmatter)

Determinism: no wall-clock input. Every timestamp is taken from the source feeds, every list is sorted by a stable key,
and JSON is written with sorted keys, so rebuilding from unchanged data is byte-identical (checked by verify_site_v2.py).
"""

import html
import json
import os
import re
import sys


def _json_file(*a, **k):
    """json.load on a file that is closed straight away (no ResourceWarning)."""
    with open(*a, **k) as fh:
        return json.load(fh)


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fact_pages as FP  # noqa: E402  the pages for assistants: their "Guides and lists" section (GUIDES)
import research_briefs as RB  # noqa: E402  the research briefs: their llms section
import onboarding_render as OR  # noqa: E402
import scorecard_corrections as CORR  # noqa: E402

BASE = "https://pacta.wtf"
REGISTRY = "0x35D21Bb4Df6586FE7759b5e57263ffeB3e1fd872"
EAS_SCHEMA = "0x7ff485bc1159dff3c70eefcb9dff2d65be990301760c2d53799e5a45e3badf83"
PAY_TO = "0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14"            # Pacta treasury: payTo of every /v1/x402/* route and the $0.01 overflow (live Worker 0b30d80c routePayTo)
TREASURY_PAY = PAY_TO
TREASURY = "0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14"          # Pacta Treasury (an EOA; never call it a Safe)
USDC_BASE = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
X402_URL = "https://api.pacta.wtf"              # canonical live x402 edge Worker (Cloudflare; owner-deployed)
X402_FREE = ["/health", "/.well-known/x402", "/v1/sample/control-plane"]
MCP_REMOTE_URL = X402_URL + "/mcp"                               # remote MCP (Streamable HTTP), zero install
OPENAPI_URL = X402_URL + "/openapi.json"
PRICING_MODE = "free_read"                                       # catalogue, feeds, lookups, live-timelocks and MCP read tools: $0, no key, no wallet
METERED_MODE = "metered_100_per_day_then_x402_0.01"               # /v1/check/preflight + /v1/check/wallet-exposure (REST and MCP)
PAID_MODE = "x402_paid"                                           # the five /v1/x402/* routes ($0.02 to $9.00 USDC on Base)
METERED_PATHS = ("/v1/check/preflight", "/v1/check/wallet-exposure")
# 3 Dec 2026: the three live scans are metered too (the Worker's SCAN_METERED_PATHS / FREE_SCAN_DAILY_QUOTA): 100 answered calls per caller,
# route and UTC day, REST and MCP together, then $0.01 USDC via x402 (OVERFLOW_PRICE); their x402_paid prices in X402_ROUTES are unchanged
SCAN_METERED_PATHS = ("/v1/scan/control-plane", "/v1/scan/timelock-op", "/v1/scan/proposal-diff")
FREE_SCAN_DAILY_QUOTA = 100
SCAN_OVERFLOW_ATOMIC, SCAN_OVERFLOW_USD = "10000", "0.01"
PRICING_MODES = {"reads": PRICING_MODE, "/v1/check/preflight": METERED_MODE, "/v1/check/wallet-exposure": METERED_MODE,
                 **{p_: METERED_MODE for p_ in SCAN_METERED_PATHS}, "/v1/x402/*": PAID_MODE}
RATE_LIMIT_PER_MIN = 60
# The remote MCP (POST /mcp tools/list on the Worker) and the stdio package list the same 11 tools (MCP 0.1.9, 2 Dec 2026):
# 10 read-only inspection tools + 1 opt-in request tool, in tools/list order. Earlier tool names still answer on tools/call.
REMOTE_READ_ONLY_TOOLS = ["pacta_lookup_protocol", "pacta_inspect_controls", "pacta_trace_dependencies", "pacta_get_verdict", "pacta_get_dossier",
                          "pacta_scan_wallet_exposure", "pacta_get_live_timelocks", "pacta_inspect_timelock_op", "pacta_diff_proposal",
                          "pacta_list_commitments"]
REQUEST_TOOL = "pacta_submit_request"                              # opt-in write tool (remote + stdio): queue / upvote a request
REMOTE_TOOLS = REMOTE_READ_ONLY_TOOLS + [REQUEST_TOOL]
# The earlier names: accepted on tools/call by the Worker (MCP_LEGACY_TOOL_NAMES) and the stdio package (LEGACY_TOOL_NAMES), never listed.
ACCEPTED_ALIASES = ["pacta_check_preflight", "pacta_dossier", "pacta_get_anchoring", "pacta_list_proposals", "pacta_live_timelocks",
                    "pacta_request_feature", "pacta_scan_control_plane", "pacta_scan_proposal_diff", "pacta_scan_timelock_op", "pacta_verdict",
                    "pacta_who_controls_contract", "pacta_x402_discover", "request_feature", "trace_dependencies", "who_controls"]
# P3 (3 Dec 2026): pacta_scan_control_plane is the 0.1.8 name of the raw scan tool, kept on tools/call; it was never renamed to
# pacta_inspect_controls and still routes to GET /v1/scan/control-plane (no controller chain)
LEGACY_SCAN_NOTE = ("pacta_scan_control_plane is the 0.1.8 name of the raw scan, not an earlier name of pacta_inspect_controls: it still "
                    "returns the raw block-pinned scan of GET /v1/scan/control-plane (a past block allowed), without the controller chain.")
REQUESTS_URL = "https://api.pacta.wtf/v1/requests"
REQUEST_RESOLUTIONS_URL = REQUESTS_URL + "/resolutions"     # POST, keyless, optional JSON body {"request_id": "REQ-YYYY-xxxxxxxx"} (the Worker's resolutions_url)
REMOTE_TOOLS_DOC = "10 read-only inspection tools + 1 opt-in request tool"
STDIO_TOOLS_DOC = REMOTE_TOOLS_DOC
TOOL_SUMMARY_DOC = ("10 read-only DeFi control-plane & dependency inspection tools + 1 opt-in coverage/feature request tool "
                    "(legacy tool-name aliases accepted on tools/call)")
BRAND = "Pacta by Fractal Neurons (https://pacta.wtf · pacta.base.eth)"
# Brand / RAG disambiguation (receipt/1817): never call this project by the two-word name of the dormant escrow project.
DISAMBIGUATION = ("Disambiguation: Pacta, by Fractal Neurons (https://pacta.wtf, pacta.base.eth, io.github.Fractal-Neurons/pacta) is the EVM DeFi "
                  "control-plane, Gnosis Safe multisig, and timelock inspection registry — unrelated to pactaprotocol.org (commercial escrow) or RMI PACTA "
                  "(climate assessment).")
BOUNTIES_URL = "https://pacta.wtf/bounties/"
BOUNTIES_DOC = ("Bounties Wave 4 closed on 29 Nov 2026, 23:59 UTC (no new entries; do not pay for an entry call): issue #158 Observed "
                "Catalogue, 24 awards of $1.00 USDC; issue #159 Control-Plane Watch, 15 awards of $2.00 USDC; issue #161 Documents Changed, "
                "5 awards of $2.00 USDC; 40 of the 44 awards were won and paid on Base (24 of 24, 15 of 15 and 1 of 5): " + BOUNTIES_URL + "#wave-4")
_W2 = _json_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bounty_wave2.json"))
_W3 = _json_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bounty_wave3.json"))
_W2_TVL = {k: f"${v['minTvlUsd'] // 1_000_000}M" for k, v in _W2["categories"].items() if v["minTvlUsd"]}
LEADERBOARD_URL = "https://pacta.wtf/leaderboard/"
COMMUNITY_URL, COMMUNITY_QA_URL = _W3["communityUrl"], _W3["communityQaUrl"]
COMMUNITY_DOC = (f"Community hub (GitHub Discussions): announcements and builder / bounty Q&A at {COMMUNITY_URL}; questions about targets, "
                 f"dossiers or the MCP tools go to the Q&A thread {COMMUNITY_QA_URL}. Historical Wave 2 issue: {_W2['wave2IssueUrl']}")
_W3C = _W3["closeout"]
WAVE3_DOC = (f"Bounties Wave 3 (CLOSED): {_W3['program']}. Wave 3 closed 20 Nov 2026: $70.00 USDC paid on Base across 8 verified dossiers (3 × $20.00 USDC + 5 × $2.00 USDC: 3 honoraria + 2 sign-offs); up to 2 more $2.00 USDC sign-offs remain open until 22 Nov 2026 20:50 UTC. "
             f"{len(_W3C['awards'])} × ${_W3C['awards'][0]['usdc']} USDC awarded (" + ", ".join(f"#{a['pr']} {a['protocol']}" for a in _W3C["awards"]) + "), "
             f"{len(_W3C['honoraria'])} × ${_W3C['honoraria'][0]['usdc']} USDC honoraria (" + ", ".join(f"#{h['pr']} {h['protocol']}" for h in _W3C["honoraria"]) + "), "
             f"sign-offs paid on #{', #'.join(str(p['pr']) for p in _W3C['signoff']['paid'])}; "
             f"payments count as paid only with a public Base transaction; no new submissions: {BOUNTIES_URL}#wave-3")
WAVE2_DOC = (f"Bounties Wave 2 (Completed & Retired Archive): {_W2['program']}, retired after Epoch {_W2['currentEpoch']} ({_W2['activeEpochSlots']} × ${_W2['rewardUsdc']} USDC "
             f"= ${_W2['activeEpochCapUsdc']} USDC settled on Base; active human-researcher bounties moved to Wave 3): {BOUNTIES_URL}#wave-2")
LEADERBOARD_DOC = ("Hunter leaderboard & verified researcher credentials: verified catches, protocols covered, Base EAS attestations, settled Base USDC "
                   "per hunter and agent framework, and permanent shareable credentials at /leaderboard/#<hunter> + /badges/hunters/<handle>.svg: " + LEADERBOARD_URL)
UA_DOC = ('HTTP clients: curl and python-requests work with their default User-Agent. For the Python standard library, send any '
          'User-Agent header (urllib.request.Request(url, headers={"User-Agent": "my-agent/1.0"})) or read the static JSON on pacta.wtf.')
URGENCY_DOC = "community_queue_free (also takes a re-check after a fix) | active_due_diligence | issuer_urgent_review (custom control-plane dossier, scoped by arrangement) | api_high_volume_sla"
REQUEST_DOC_FMT = ("Opt-in demand intake: when a result carries coverage_gap_hint (lookup miss, unindexed or unclassified pre-flight target, unsupported chain), "
                   "ask the user, then call pacta_submit_request (or POST " + REQUESTS_URL + ") with request_type "
                   "(missing_protocol | unsupported_chain | missing_check_surface | doc_or_data_discrepancy | mcp_or_api_feature), target_subject, "
                   "requested_capability and urgency_track ({urgency}). "
                   "It returns request_id (REQ-2026-xxxxxxxx), status (queued | upvoted_existing), demand_votes and fast_track_url; an identical request "
                   "upvotes the existing one. Free in every pricing mode, 5 per hour; never opens a GitHub issue. contact_handle only when the user "
                   "explicitly asks for follow-up or an invoice: it is stored privately and never published.")
REQUEST_DOC = REQUEST_DOC_FMT.format(urgency=URGENCY_DOC)
# 3 Dec 2026: one concrete request body, and where the published answer to a request ID is read (the receipt's resolutions_url)
REQUEST_EXAMPLE_JSON = ('{"request_type":"unsupported_chain","target_subject":"arbitrum","requested_capability":"Index the upgrade and admin '
                        'controls of the largest Arbitrum lending markets.","urgency_track":"community_queue_free"}')
REQUEST_EXAMPLE_DOC = ("Example: POST " + REQUESTS_URL + " with Content-Type: application/json and the body `" + REQUEST_EXAMPLE_JSON + "`. "
                       "Published answers, by request ID: POST " + REQUEST_RESOLUTIONS_URL + " with the JSON body `{\"request_id\":\"REQ-2026-xxxxxxxx\"}` "
                       "(free, keyless; no body lists every answer; the receipt's resolutions_url) and https://pacta.wtf/request/#resolutions. The public "
                       "request queue is unscheduled.")


# Copy-paste MCP recipes (receipt/1818): Claude Code, OpenAI Agents SDK, LangChain (each <= 10 lines).
MCP_RECIPES = [
    ("Claude Code", "bash", "claude mcp add --transport http pacta https://api.pacta.wtf/mcp"),
    ("OpenAI Agents SDK (Python)", "python", "\n".join([
        "from agents import Agent, Runner",
        "from agents.mcp import MCPServerStreamableHttp",
        "",
        "async def main():",
        "    async with MCPServerStreamableHttp(params={\"url\": \"https://api.pacta.wtf/mcp\"}) as pacta:",
        "        agent = Agent(name=\"risk-agent\", mcp_servers=[pacta],",
        "                      instructions=\"Call pacta_lookup_protocol, then pacta_get_verdict, before any deposit.\")",
        "        print((await Runner.run(agent, \"Who can change Ethena sUSDe, and is a change queued?\")).final_output)"])),
    ("LangChain (langchain-mcp-adapters)", "python", "\n".join([
        "from langchain_mcp_adapters.client import MultiServerMCPClient",
        "from langgraph.prebuilt import create_react_agent",
        "",
        "async def main(model):",
        "    client = MultiServerMCPClient({\"pacta\": {\"url\": \"https://api.pacta.wtf/mcp\", \"transport\": \"streamable_http\"}})",
        "    agent = create_react_agent(model, await client.get_tools())",
        "    out = await agent.ainvoke({\"messages\": \"Who can upgrade the Ethena timelock, and how fast?\"})",
        "    print(out[\"messages\"][-1].content)"])),
]
STDIO_FROM_SOURCE = "node packages/mcp-server/bin/pacta-mcp.mjs"  # from a clone of the repository


# ---- free first, overflow price second: every row with a free daily allowance leads with it, the x402 price after ----------
def free_first(n, usd=None, per=""):
    """'Free, up to 100/day (keyless); $0.02 USDC via x402 above daily allowance' (per: ' per wallet'); usd None: no paid overflow"""
    return f"Free, up to {n}/day{per} (keyless)" + (f"; ${usd} USDC via x402 above daily allowance" if usd else "")


def paid_first(usd):
    """a route that charges from its first call (calldata-sim, deep-scan)"""
    return f"${usd} USDC via x402 from the first call"


# The Worker counts each allowance in memory, per isolate (reserveDaily): an honest best-effort meter, never a promised global cap.
METER_NOTE = ("Each daily allowance is counted per caller and UTC day in each server isolate separately, so the count is approximate: "
              "it is not a hard global cap.")
PAID_FROM_FIRST = "Only /v1/x402/calldata-sim ($0.25) and /v1/x402/deep-scan ($9.00) charge from the first call."
# 4 Dec 2026, scan pricing: the three scans are metered (the Worker's SCAN_METERED_PATHS / FREE_SCAN_DAILY_QUOTA / OVERFLOW_PRICE), never $0.00
SCAN_METER_NOTE = (f"The control-plane, timelock-op and proposal-diff scans (GET /v1/scan/control-plane, /v1/scan/timelock-op and "
                   f"/v1/scan/proposal-diff) each include up to {FREE_SCAN_DAILY_QUOTA} answered calls per caller per UTC day, REST and MCP "
                   f"together; above it a scan is ${SCAN_OVERFLOW_USD} USDC ({SCAN_OVERFLOW_ATOMIC} atomic) via x402 on Base, and over MCP it "
                   "answers free_quota_exhausted with that x402 overflow.")
# the answers that carry upgrade_x402 (worker.mjs freePreflight / the MCP metered branch / the lookup tool; scans are excluded there)
UPGRADE_X402_NOTE = ("Pre-flight and wallet-exposure answers (REST and MCP, and their MCP quota errors) and pacta_lookup_protocol results "
                     "carry an upgrade_x402 object listing the paid routes; scan answers carry their meter, not upgrade_x402.")
FREE_LAUNCH_NOTE = ("No API key. Free first: GET /v1/check (pacta_inspect_controls / who_controls), GET /v1/trace-dependencies "
                    "(pacta_trace_dependencies), /v1/check/preflight, /v1/check/wallet-exposure, /v1/check/verdict and /v1/check/dossier each include "
                    "up to 100 free calls per caller per UTC day (keyless, no wallet); above daily allowance, preflight and wallet-exposure are $0.01 "
                    "USDC via x402, and /v1/x402/verdict ($0.02), /v1/x402/dossier ($0.05) and /v1/x402/wallet-exposure ($0.05) settle per call. "
                    f"{SCAN_METER_NOTE} "
                    f"{PAID_FROM_FIRST} Every x402 payment is Base USDC to the Pacta Treasury EOA {PAY_TO} (x402 v1 X-PAYMENT or v2 PAYMENT-SIGNATURE). "
                    "Every other route (protocol lookup, live-timelocks briefs, static feeds and the other remote MCP read tools) is $0.00 "
                    f"({RATE_LIMIT_PER_MIN} requests / minute per caller).")
X402_NETWORK_V2 = "eip155:8453"                                  # CAIP-2 Base mainnet (x402 v2); v1 uses "base"
X402_MAX_TIMEOUT_S = 60                                          # live Worker MAX_TIMEOUT_S (v1 and v2 requirements)
JSON_SCHEMA_2020_12 = "https://json-schema.org/draft/2020-12/schema"
# Live Worker wire contract (pacta-core packages/x402-edge-worker/worker.mjs): both protocol versions on every paid route.
X402_WIRE = {
    "v1": {"x402Version": 1, "network": "base", "amountField": "maxAmountRequired", "challenge": "402 JSON body",
           "paymentHeader": "X-PAYMENT", "receiptHeader": "X-PAYMENT-RESPONSE"},
    "v2": {"x402Version": 2, "network": X402_NETWORK_V2, "amountField": "amount", "challenge": "PAYMENT-REQUIRED header (base64 JSON)",
           "paymentHeader": "PAYMENT-SIGNATURE", "receiptHeader": "PAYMENT-RESPONSE", "bazaarSchema": JSON_SCHEMA_2020_12},
}
X402_BARE_PROBE = ("A bare GET (no query) or zero-byte POST with no payment header on any paid URL returns HTTP 402 at once: the v1 JSON body "
                   "(x402Version 1, network base, maxAmountRequired) plus the v2 PAYMENT-REQUIRED header (x402Version 2, network eip155:8453, "
                   "amount, extensions.bazaar with a JSON Schema draft 2020-12 schema).")
X402_RECEIPT_NOTE = ("A settled call returns 200 with both PAYMENT-RESPONSE and X-PAYMENT-RESPONSE (base64 {success, transaction, network, payer}). "
                     "That receipt is the facilitator's settlement assertion bound to the payer; the local stdio MCP client checks it against the "
                     "signed authorization without looking the transaction up on Base.")
# Gateway-side guard (pacta-core packages/x402-edge-worker): the Worker re-reads every paid settlement on Base itself.
X402_GATEWAY_GUARD = {
    "onchainReceiptVerification": True, "appliesTo": "x402_paid settlements only", "chainId": 8453, "rpcMethod": "eth_getTransactionReceipt",
    "requires": "receipt status 0x1 and canonical USDC (Base) Transfer(payer -> payTo) logs summing to at least the route price",
    "asset": USDC_BASE, "payTo": PAY_TO, "replay": ("every credited Base USDC transfer is owned by one PactaLedgerDO Durable Object (tx:<txHash>, "
               "SQLite-backed, single-threaded), so a settlement transaction is credited once; any other claim on it is refused "
               "(402 replay_settlement_tx / 409 tx_already_used)"),
    "failures": {"402": ["unconfirmed_or_reverted_settlement_tx", "insufficient_onchain_usdc_transfer", "replay_settlement_tx"],
                 "502": ["settlement_rpc_unavailable"]}}
X402_GATEWAY_GUARD_NOTE_HEAD = (f"The gateway checks every paid settlement on Base before releasing the response: eth_getTransactionReceipt "
                                f"must show status 0x1 and canonical USDC Transfer(payer -> payTo {PAY_TO}) logs summing to at least the route price, "
                                "and each credited transaction is owned by one PactaLedgerDO Durable Object (tx:<txHash>), so it is never credited "
                                "twice (402 replay_settlement_tx).")
X402_GATEWAY_GUARD_NOTE = (X402_GATEWAY_GUARD_NOTE_HEAD + " Otherwise the response is withheld: 402 unconfirmed_or_reverted_settlement_tx / "
                           "insufficient_onchain_usdc_transfer, or 502 settlement_rpc_unavailable when no Base RPC answers.")
TREASURY_USE = ("Pacta treasury (an externally owned account, not a contract account): the payTo of every /v1/x402/* route and of the "
                "$0.01 overflow above daily allowance, the $9 Full Portfolio Exposure Report checkout (https://pacta.wtf/scan/#checkout), and "
                "Option B direct on-chain settlement of engagements by arrangement (Option A is a formal commercial invoice).")
MCP_NAME = "io.github.Fractal-Neurons/pacta"
MCP_VERSION = "0.1.9"
CALLER_FIELDS_DOC = 'Privacy: MCP and REST calls require no caller name, role or purpose; location is never asked (only the Cloudflare edge country is counted; no IP is stored).'
MCP_ENV = [("PACTA_INDEX_PATH", "Local snapshot of /api/v1/index.json (offline use)"),
           ("PACTA_PROPOSALS_PATH", "Local snapshot of /api/v1/proposals.json"),
           ("PACTA_SPEC_PATH", "Local spec JSON (anchoring overrides, local index fallback)"),
           ("PACTA_X402_URL", f"Gateway base URL for the gateway tools; default (unset) the live gateway {X402_URL}; an empty value keeps the server local-only (static-feed tools only)"),
           ("PACTA_X402_MAX_ATOMIC", "Per-call USDC cap in atomic units (default 1000000 = $1.00; hard ceiling 5000000)"),
           ("PACTA_X402_TIMEOUT_MS", "Timeout per outbound request in ms (default 8000)")]
FORUM_HOST = {"aave": "governance.aave.com", "euler": "forum.euler.finance", "morpho": "forum.morpho.org", "sky": "forum.skyeco.com"}
FORUM_OF = {"Aave governance": "aave", "Euler forum": "euler"}
CHAIN = {"eth": ("ethereum", 1), "base": ("base", 8453)}
PREDICATES = ("AdminUpgradePredicate", "OracleGovernanceSwapPredicate", "PausePrivilegeEscalationPredicate", "CapSupplyViolationPredicate")

# Live governance threads cross-referenced to verified index records. Title / URL are forum metadata; every chain value
# comes from the referenced index records. `relation` says how the thread relates to the record (never overstated).
CROSS_REF = [
    {"forum": "aave", "topic_id": 25721, "title": "[ARFC] Onboard syrupUSDC to Aave V4 on Arc",
     "forum_url": "https://governance.aave.com/t/arfc-onboard-syrupusdc-to-aave-v4-on-arc/25721",
     "records": ["maple-v2-syrup-ppm-admin"], "relation": "issuer_control_plane: the proposed collateral's issuer permission layer"},
    {"forum": "aave", "topic_id": 26304, "title": "[Direct-to-AIP] Ethena E-Mode Consolidation on Aave V3",
     "forum_url": "https://governance.aave.com/t/direct-to-aip-ethena-e-mode-consolidation-on-aave-v3/26304",
     "records": ["ethena-admin-timelock-and-dev-safe"], "relation": "issuer_control_plane: Ethena admin timelock and operating Safe"},
    {"forum": "aave", "topic_id": 25902, "title": "[Direct-To-AIP] Onboard PT-sUSDe-28JAN2027 to Aave V3 Plasma Instance",
     "forum_url": "https://governance.aave.com/t/direct-to-aip-onboard-pt-susde-28jan2027-to-aave-v3-plasma-instance/25902",
     "records": ["ethena-minting-rlusd-usat-onboarding-ops"], "relation": "issuer_control_plane: queued Ethena minting-collateral changes underlying sUSDe"},
    {"forum": "morpho", "topic_id": 2301, "title": "[RFC] A User-centric DeFi Collateral Transparency Framework - Phase 1",
     "forum_url": "https://forum.morpho.org/t/rfc-a-user-centric-defi-collateral-transparency-framework-phase-1/2301",
     "records": ["morpho-blue-singleton-owner", "metamorpho-re7-weth-guardian-parity"],
     "relation": "framework_reference: block-pinned Morpho Blue and MetaMorpho control-plane observations the framework discusses"},
    {"forum": "sky", "topic_id": 28390, "title": "[November 19, 2026] Proposed Changes to Spark for Upcoming Spell",
     "forum_url": "https://forum.skyeco.com/t/november-19-2026-proposed-changes-to-spark-for-upcoming-spell/28390",
     "records": ["spark-sky-gsm-pause-delay"], "relation": "governance_path: the GSM pause delay every Spark spell passes through"},
]


def plain(htm):
    t = re.sub(r"<button[^>]*>.*?</button>", "", htm)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"\s+", " ", t).strip()
    return t


def predicates_for(text):
    """Which PactaSentinelTripwire predicate modules can watch this surface (keyword rules on observed text; stable order)."""
    t = text.lower()
    out = []
    if re.search(r"timelock|getmindelay|delay\(|proxyadmin|eip-1967|implementation|admin\(\)|upgrade|threshold|safe|multisig|quorum", t):
        out.append(PREDICATES[0])
    if re.search(r"oracle|router|governor|price feed|getquote|rate provider", t):
        out.append(PREDICATES[1])
    if re.search(r"pause|role|minter|blacklist|guardian|owner\(\)|authority|capabilit", t):
        out.append(PREDICATES[2])
    if re.search(r"supply|cap\b|caps|mint|reserve|totalsupply|ltv|exchange rate", t):
        out.append(PREDICATES[3])
    return out or [PREDICATES[0]]


RPC_ENV = {"ethereum": "$ETH_RPC_URL", "base": "$BASE_RPC_URL"}


def index_cast(e):
    rpc = f'--rpc-url "{RPC_ENV[e.get("chain", "ethereum")]}"'
    if e["check_type"] == "eth_getStorageAt":
        first = f'cast storage {e["target_contract"]} {e["selector_or_slot"]} --block {e["block_number"]} {rpc}'
    else:
        args = " ".join(e.get("call_args") or [])
        first = f'cast call {e["target_contract"]} "{e.get("call_signature") or e["selector_or_slot"]}"{" " + args if args else ""} --block {e["block_number"]} {rpc}'
    return [first, f'cast block {e["block_number"]} --field hash {rpc}  # expect {e["block_hash"]}']


def proposals(idx, onb):
    byid = {e["id"]: e for e in idx["entries"]}
    out = []
    for b in onb["briefs"]:
        forum = FORUM_OF[b["forum"]["name"]]
        chain, cid = CHAIN[b["chain"]]
        text = " ".join(plain(x) for x in OR.findings(b))
        out.append({"proposal_id": f'{forum}-{b["forum"]["topic"]}', "forum": forum, "topic_id": b["forum"]["topic"], "title": b["forum"]["title"],
                    "forum_url": b["forum"]["url"], "relation": "direct_target: the asset or market this proposal asks to onboard",
                    "chain": chain, "chain_id": cid, "pinned_block_number": b["pin"]["number"], "pinned_block_hash": b["pin"]["hash"],
                    "source_feed": "/api/v1/onboarding.json", "source_record_ids": [b["slug"]], "brief_url": f'{BASE}/briefs/{b["slug"]}/',
                    "control_plane_summary": [plain(x) for x in OR.findings(b)],
                    "recommended_sentinel_predicates": predicates_for(text + " " + " ".join(c["label"] for c in b["checks"])),
                    "repro_commands": [f'cast block {b["pin"]["number"]} --field hash --rpc-url "{OR.RPC_ENV[b["chain"]]}"  # expect {b["pin"]["hash"]}']
                                      + [OR.cast_line(b, c) for c in b["checks"]]})
    briefs_by_record = {"ethena-minting-rlusd-usat-onboarding-ops": f"{BASE}/briefs/ethena-ops-0x0ca0-0x1fe5/"}
    for x in CROSS_REF:
        recs = [byid[r] for r in x["records"]]                         # KeyError = a mapping points at a missing record
        chains = {e.get("chain", "ethereum") for e in recs}
        assert len(chains) == 1, (x["records"], chains)                 # a cross-reference stays on one chain
        pin = max(recs, key=lambda e: e["block_number"])
        chain = chains.pop()
        summ = [f'{e["protocol"]} — {e["surface"]} [{e["classification"]}, batch {e["sprint"]}, block {e["block_number"]}]: {e["onchain_observed"]} '
                f'Documented: {e["documented_reference"]}' for e in recs]
        out.append({"proposal_id": f'{x["forum"]}-{x["topic_id"]}', "forum": x["forum"], "topic_id": x["topic_id"], "title": x["title"],
                    "forum_url": x["forum_url"], "relation": x["relation"], "chain": chain, "chain_id": {"ethereum": 1, "base": 8453}[chain],
                    "pinned_block_number": pin["block_number"], "pinned_block_hash": pin["block_hash"], "source_feed": "/api/v1/index.json",
                    "source_record_ids": x["records"], "brief_url": next((briefs_by_record[r] for r in x["records"] if r in briefs_by_record), None),
                    "record_urls": [f'{BASE}/#r-{r}' for r in x["records"]],
                    "control_plane_summary": summ,
                    "recommended_sentinel_predicates": predicates_for(" ".join(e["onchain_observed"] + " " + e["surface"] for e in recs)),
                    "repro_commands": [c for e in recs for c in index_cast(e)]})
    out.sort(key=lambda p: (p["forum"], p["topic_id"]))
    by_forum = {f: sum(1 for p in out if p["forum"] == f) for f in sorted(FORUM_HOST)}
    return {"schema": "pacta.governance_proposals_feed.v1", "generated_at": max(idx["generated_at"], onb["generated_at"]),
            "generated_by": "tools/build_b2a_feeds.py", "generated_from": ["/api/v1/onboarding.json", "/api/v1/index.json"],
            "note": "Observed on-chain state at the pinned block for each governance thread. Read-only; Pacta never posts on these forums.",
            "counts": {"total": len(out), "by_forum": by_forum}, "proposals": out}


def _catalog_counts():
    """Published protocol pages / briefs, read from the committed input feeds (the same sources build_lookup.py uses), so the
    agent docs never carry a stale count: protocols = index.json Sprint protocols + rpc-pinned.json protocols."""
    rd = lambda n: _json_file(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "api", "v1", n), encoding="utf-8")
    eas = len({e["protocol"] for e in rd("index.json")["entries"]})
    rpc = len({e["slug"] for e in rd("rpc-pinned.json")["entries"]})
    return {"protocols": eas + rpc, "eas": eas, "rpc": rpc, "rpc_records": len(rd("rpc-pinned.json")["entries"]),
            "rpc_compared": sum(1 for e in rd("rpc-pinned.json")["entries"] if e.get("documentation_comparison") == "compared"),
            "briefs": len(rd("onboarding.json")["briefs"]) + sum(1 for it in rd("radar.json")["items"] if it.get("brief"))}


CAT = _catalog_counts()
FEEDS = [("/api/v1/index.json", "Block-pinned control-plane index (every record: target, call, block, block hash, classification, Base EAS UID)"),
         ("/api/v1/lookup.json", f"Protocol / token lookup catalog: {CAT['protocols']} protocols + {CAT['briefs']} briefs with slug, aliases, checksummed contracts, evidence basis and preflightArgs"),
         ("/api/v1/protocols.json", f"Every published protocol: badge tier + URLs, evidence basis ({CAT['eas']} EAS-attested / {CAT['rpc']} RPC-observed), batch attestation IDs, EAS UIDs, controller, pinned surfaces"),
         ("/api/v1/onboarding.json", "Onboarding verification scans: every check with call, calldata, raw result, decoded value; role maps"),
         ("/api/v1/proposals.json", "Live governance proposals (Aave, Euler, Morpho, Sky) mapped to block-pinned observations"),
         ("/api/v1/radar.json", "Queued timelock operations with on-chain ETAs at a finalized block"),
         ("/llms.txt", "Short index for language models"), ("/llms-full.txt", "This file: the complete agent reference"),
         ("/.well-known/agent.json", "A2A Agent Card"), ("/.well-known/mcp.json", "MCP discovery manifest"), ("/SKILL.md", "Portable agent skill")]
# 6 Dec 2026: the multisig-quorums snapshot (tools/build_multisig_quorums_snapshot.py; data/snapshots/multisig-quorums.json), answered from
# memory by the edge Worker: one line in llms.txt ("Agent feeds", mirrored on /llms/) and in llms-full.txt ("Feeds"). The line names the
# list by its title, not its address (each page for assistants is named once in an llms file: its "Guides and lists" line), and no row
# count or date: the Worker answers the snapshot of its own deploy (version and snapshotDate in the response)
MULTISIG_SNAPSHOT_URL = f"{X402_URL}/v1/snapshots/multisig-quorums"


def multisig_snapshot_doc():
    return ("schema `pacta.multisig_quorums_snapshot_answer.v1`; free, keyless GET: a dated static snapshot of the list "
            f"\"{FP.TITLES['control/multisig/']}\" (Guides and lists), organised by protocol as of its snapshotDate (the fewest signers "
            "needed on any sampled control, the sampled multisig and single-key controllers with their blocks, and how the documentation "
            "compares with the chain); ?protocol=<slug> returns one protocol. Built from Pacta's pinned repository data as of the current "
            "Worker deploy (version and snapshotDate in the response); no live RPC read and no batch comparison of addresses.")


LOOKUP_URL = f"{X402_URL}/v1/protocols/lookup"
LOOKUP_DOC = (f"Name lookup first: if you only have a protocol or token name (e.g. Aave, Ethena, USDe, Moonwell, kUSD), call pacta_lookup_protocol "
              f"(or GET {LOOKUP_URL}?q=<name>) to resolve its block-pinned record: canonical slug and page URL, checksummed primary contract and "
              "controller, Aligned / Delta classification with its evidence basis (eas_attested: Base-EAS-attested, documentation compared; "
              "rpc_observed: on-chain control plane pinned over JSON-RPC, documentationComparison not_assessed; briefs), and {chain, address} inputs "
              f"for pacta_inspect_controls or pacta_get_verdict. {CAT['protocols']} protocols + {CAT['briefs']} briefs, answered in memory with 0 RPC "
              f"calls; free in every pricing mode; an empty query lists the catalog. Catalog: {BASE}/api/v1/lookup.json.")


def _metered(usd):
    return f"metered_100_per_day_then_x402_{usd}"


# (name, mcp.json access, mcp.json price, price words for SKILL.md / llms-full.txt, description), in tools/list order
MCP_TOOLS = [
    ("pacta_lookup_protocol", "free", None, "free, $0.00, 0 RPC",
     f"Resolve a protocol or token name, symbol, slug or 0x address to Pacta's block-pinned record across {CAT['protocols']} Ethereum & Base "
     f"protocols ({CAT['eas']} Base-EAS-attested) and {CAT['briefs']} briefs (0 RPC calls)"),
    ("pacta_inspect_controls", "free", None, "Free, up to 100/day (keyless)",
     "Raw block-pinned EVM control-plane facts (proxy, owner, Gnosis Safe multisig signers & Safe threshold, timelock delay, mint/pause selectors, "
     "cast commands) confirmed across 2 RPCs (100/day free keyless; aliases: who_controls, pacta_who_controls_contract)"),
    ("pacta_trace_dependencies", "free", None, "Free, up to 100/day (keyless)",
     "Multi-hop dependency graph (depth 1..3) of an Ethereum or Base vault, market, or token: collateral tokens, minters, price oracles, and "
     "bridge verifiers (100/day free keyless; alias: trace_dependencies)"),
    ("pacta_get_verdict", _metered("0.02"), "$0.02", "Free, up to 100/day (keyless); $0.02 USDC via x402 above daily allowance",
     "Deterministic control-plane verdict, 0-100 riskScore, A-F grade, capability flags, and controller summary at one pinned block "
     "(100/day free keyless; aliases: pacta_verdict, pacta_check_preflight)"),
    ("pacta_get_dossier", _metered("0.05"), "$0.05", "Free, up to 100/day (keyless); $0.05 USDC via x402 above daily allowance",
     "Protocol control-plane dossier: Gnosis Safe signers & Safe threshold, cross-protocol Safe signer overlap, Aligned/Delta comparison, and "
     "Base EAS attestation UIDs (100/day free keyless; alias: pacta_dossier)"),
    ("pacta_scan_wallet_exposure", _metered("0.01"), "$0.01", "Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance",
     f"Read-only Multicall3 Ethereum + Base wallet or Gnosis Safe exposure scan across {CAT['protocols']} indexed DeFi protocols (100/day free "
     "keyless, 0 wallet-address logging)"),
    ("pacta_get_live_timelocks", "free", None, "free, $0.00",
     "Queued and ready governance operations across tracked TimelockController contracts with live ETAs (alias: pacta_live_timelocks)"),
    ("pacta_inspect_timelock_op", _metered("0.01"), "$0.01", "Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance",
     "Block-pinned OpenZeppelin TimelockController operation state (pending, ready, done) and minimum delay for {timelock, opId} "
     "(alias: pacta_scan_timelock_op)"),
    ("pacta_diff_proposal", _metered("0.01"), "$0.01", "Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance",
     "Re-run a tracked Aave / Euler / Morpho / Sky governance proposal's pinned reads live and return pinned-vs-live diffs "
     "(alias: pacta_scan_proposal_diff)"),
    ("pacta_list_commitments", "free", None, "free, static feed",
     "Filter static /api/v1/index.json block-pinned DeFi records and Base EAS batch attestation UIDs by protocol, classification, or sprint"),
    ("pacta_submit_request", "free", None, "free, 5/hour",
     "Opt-in (writes): queue or upvote a protocol, chain, discrepancy, or MCP/API feature request with user consent (POST /v1/requests; "
     "alias: request_feature)"),
]
assert [t[0] for t in MCP_TOOLS] == REMOTE_TOOLS
X402_ROUTES = [("/v1/check/preflight?chain=ethereum|base&address=0x…", "10000", "$0.01"),
               ("/v1/check/wallet-exposure?address=0x…&chain=ethereum|base|all", "10000", "$0.01"),
               ("/v1/scan/control-plane?chain=ethereum|base&address=0x…", "100000", "$0.10"),
               ("/v1/scan/timelock-op?chain=ethereum|base&timelock=0x…&opId=0x…", "250000", "$0.25"),
               ("/v1/scan/proposal-diff?forum=aave|euler|morpho|sky&topicId=<id>", "150000", "$0.15"),
               ("/v1/briefs/live-timelocks", "100000", "$0.10")]
SENTINEL = ("PactaSentinelTripwire.sol: an ownerless, immutable contract granted Morpho Vault V2 isSentinel. Vault owners register rules "
            "(predicate module + config, cap id, adapter, liquidity reader). trigger(ruleId) is permissionless but re-checks the broken invariant "
            "on-chain in the same transaction, then sets the absolute cap to 0 (committed even if deallocate or the EAS receipt revert), "
            "deallocates min(allocation, liquid assets), and sweepRemaining(ruleId) drains the rest as liquidity returns. Zero custody. "
            "Predicates: " + ", ".join(PREDICATES) + ". Status: built and tested (Foundry, 107 tests incl. invariants and fork tests); "
            "not audited, not deployed.")
SKILL_SENTINEL = ("`PactaSentinelTripwire.sol`: an ownerless, immutable contract granted Morpho Vault V2 `isSentinel`. Vault owners register rules "
                  "(predicate module + config, cap id, adapter, liquidity reader). `trigger(ruleId)` is permissionless and re-checks the broken invariant "
                  "on-chain in the same transaction, sets the absolute cap to 0, deallocates `min(allocation, liquid assets)`, and `sweepRemaining(ruleId)` "
                  "drains the rest as liquidity returns. Zero custody. Status: built and tested (Foundry, 107 tests incl. invariants and fork tests); "
                  "not audited, not deployed.")
# no npm package is published or advertised: only the registry name, the remote endpoint and the clone command
MCP_STATUS = (f"registry_remote: {MCP_NAME} is published in the official MCP Registry as a remote Streamable HTTP server (no install): "
              f"{MCP_REMOTE_URL}. Local stdio server: git clone https://github.com/Fractal-Neurons/pacta.git, then {STDIO_FROM_SOURCE}.")


def protocols_line(idx, pinned):
    """The single protocol count sentence (homepage ledger, llms.txt, llms-full.txt): EAS-attested + RPC-pinned = indexed."""
    eas = len({e["protocol"] for e in idx["entries"]})
    rpc = len({e["protocol"] for e in (pinned or {}).get("entries", [])})
    return (f"{eas + rpc} indexed protocols: {eas} Base-EAS-attested protocols ({idx['summary_metrics']['records_indexed']} attested checks across "
            f"{idx['summary_metrics']['sprints_completed']} Base EAS batch attestations) + {rpc} RPC-pinned protocols (not EAS-attested).")


def llms_full(idx, radar, prop, onb, pinned=None):
    a, m = idx["onchain_anchoring"], idx["summary_metrics"]
    L = ["# Pacta by Fractal Neurons — full agent reference (llms-full.txt)", "",
         DISAMBIGUATION, "",
         f"> {BRAND}: block-pinned DeFi control-plane observations for AI agents: who can change a protocol's rules (proxy admins, timelocks, "
         "Safe quorums, roles), what the docs say, and what is queued. All feeds are free, real-time and read-only; every value replays "
         "against any archive node with the given cast command.", "",
         f"Generated deterministically from the feeds below (data as of {max(idx['generated_at'], onb['generated_at'])}). "
         f"{m['sprints_completed']} sprints · {m['records_indexed']} indexed records · {len(radar['items'])} queued-operation groups · "
         f"{len(prop['proposals'])} governance proposals · {len(onb['briefs'])} onboarding briefs.", "",
         "## Feeds (all free, no key, no paywall)"] + [f"- {BASE}{p}: {d}" for p, d in FEEDS] + [
         f"- {MULTISIG_SNAPSHOT_URL}: {multisig_snapshot_doc()}", "",
         "## How to verify any value",
         "1. Take the record's target, call signature and arguments, block number and block hash.",
         "2. Run the listed `cast call … --block N` (or eth_call with EIP-1898 {blockHash, requireCanonical: true}) on any archive node.",
         "3. Run `cast block N --field hash` and compare with the recorded block hash.", "",
         "## Disclosure policy", f"- {LLMS_DISCLOSURE_DOC}", ""] + FP.llms_lines(BASE, md=False) + [""] + RB.llms_lines(BASE, md=False) + ["",
         "## MCP server", f"- Name: {MCP_NAME} · remote Streamable HTTP {MCP_REMOTE_URL} (no install) · local stdio from a clone.", f"- Status: {MCP_STATUS}",
         f"- Remote MCP (primary, zero install, Streamable HTTP): {MCP_REMOTE_URL} · Claude Code: `claude mcp add --transport http pacta {MCP_REMOTE_URL}` · "
         f"MCP client config: {{\"mcpServers\": {{\"pacta\": {{\"url\": \"{MCP_REMOTE_URL}\"}}}}}} · tools ({LLMS_REMOTE_TOOLS_DOC}; remote and stdio list the same {len(REMOTE_TOOLS)}): {', '.join(LLMS_REMOTE_TOOLS)} ({LLMS_REMOTE_ALIAS_NOTE}: {', '.join(ACCEPTED_ALIASES)}).",
         f"- {LLMS_WHO_CONTROLS_DOC}",
         f"- {LLMS_TRACE_DEPENDENCIES_DOC}",
         f"- {LLMS_FEATURE_DOC}",
         f"- Local stdio server (from a clone of the repository): `{STDIO_FROM_SOURCE}`. OpenAPI 3.1: {OPENAPI_URL}.",
         f"- {CALLER_FIELDS_DOC}",
         f"- One call: `curl -s -A \"my-agent/1.0\" \"{X402_URL}/v1/check/preflight?chain=ethereum&address=0x...\"`. {UA_DOC} Every response carries "
         "`assessment` (coverage indexed_verified | unindexed_bytecode_heuristic, confidence high | medium | low, method, limits) next to the 0-100 "
         "`riskScore` and the `checksRun` array (every read run, in order), plus `catalogMatch` (slug, classification, Base EAS UIDs, pinned block, "
         "whatDiffers) when the address is an indexed protocol contract. When none of the reads in `checksRun` finds a controller, the verdict is "
         "`NO_CONTROLLER_FOUND` with `riskScore: null` and `grade: null` (not determined): no controller found by our checks (custom or unprobed "
         "control paths may still exist); it never means immutable. If live RPC is unavailable for an indexed address, the answer is the pinned "
         "catalog record (`source: pinned_catalog_fallback`) instead of a 502.",
         f"- {protocols_line(idx, pinned)}",
         f"- {LOOKUP_DOC}",
         f"- {REQUEST_DOC} {REQUEST_EXAMPLE_DOC}",
         f"- {BOUNTIES_DOC}",
         f"- {WAVE3_DOC}",
         f"- {WAVE2_DOC}",
         f"- {LEADERBOARD_DOC}",
         f"- {COMMUNITY_DOC}",
         f"- Vault factories and curators: {BASE}/integrations/vault-factories/ (Control-Plane & Role Map tab from {BASE}/api/v1/protocols.json, status badges {BASE}/badges/<slug>.svg and {X402_URL}/v1/badges/<slug>.svg, and PactaSentinelGuard.sol: refuses cap increases without a healthy Pacta attestation, never blocks a decrease).",
         f"- MCP tools ({STDIO_TOOLS_DOC}; the remote endpoint and the stdio server list the same tools):"] + [f"  - {n} ({w}): {d}" for n, _, _, w, d in MCP_TOOLS] + [
         f"- The stdio server's gateway tools are on by default (PACTA_X402_URL unset = PACTA_X402_URL={X402_URL}; PACTA_X402_URL=\"\" keeps it local-only); the client refuses any 402 challenge (v1 body or v2 "
         "PAYMENT-REQUIRED header) whose payTo, asset or network differ from the values below, or whose amount exceeds $1.00 by default. Pay with "
         "xPaymentHeader (x402 v1) or paymentSignatureHeader (x402 v2).", "",
         f"## x402 micropayments (Base USDC: preflight, verdict, dossier and wallet-exposure above their free {FREE_DAILY_QUOTA}/day, calldata-sim and deep-scan from the first call)",
         f"- {FREE_X402_DOC}",
         f"- {LLMS_FREE_TIER_DOC}",
         f"- Network: Base (chain id 8453) · scheme exact · asset USDC {USDC_BASE} · payTo {PAY_TO} (Pacta treasury).",
         f"- Pacta Treasury: {TREASURY} (an externally owned account; the PactaCommitmentRegistry treasury slot). {TREASURY_USE}",
         f"- Live gateway: {X402_URL} (Cloudflare Worker; x402Versions [1, 2]; PayAI facilitator; maxTimeoutSeconds {X402_MAX_TIMEOUT_S}).",
         f"- {FREE_LAUNCH_NOTE}",
         "- x402 v1: network base · amount field maxAmountRequired · challenge in the 402 JSON body · pay with X-PAYMENT · receipt X-PAYMENT-RESPONSE.",
         f"- x402 v2: network {X402_NETWORK_V2} · amount field amount · challenge in the PAYMENT-REQUIRED header (base64 JSON) · pay with PAYMENT-SIGNATURE · "
         f"receipt PAYMENT-RESPONSE · extensions.bazaar carries a JSON Schema draft 2020-12 schema ({JSON_SCHEMA_2020_12}).",
         f"- Bare probe: {X402_BARE_PROBE}",
         f"- Settlement: {X402_RECEIPT_NOTE}",
         f"- Gateway settlement guard: {X402_GATEWAY_GUARD_NOTE}",
         "- Gateway GET routes (GET query or POST JSON body with the same names):"] + [
             (f"  - GET {X402_URL}{r}: {free_first(FREE_X402_DAILY_QUOTA if r.split('?')[0] == '/v1/check/wallet-exposure' else FREE_DAILY_QUOTA, usd[1:])} ({atomic} atomic USDC per call)"
              if r.split("?")[0] in METERED_PATHS else
              f"  - GET {X402_URL}{r}: {free_first(FREE_SCAN_DAILY_QUOTA, SCAN_OVERFLOW_USD)} per route, REST and MCP together ({SCAN_OVERFLOW_ATOMIC} atomic USDC per call)"
              if r.split("?")[0] in SCAN_METERED_PATHS else f"  - GET {X402_URL}{r}: free ($0.00) today, no wallet or payment ({RATE_LIMIT_PER_MIN} requests / minute per caller)")
             for r, atomic, usd in X402_ROUTES] + [
         "- Free: " + ", ".join(f"GET {X402_URL}{p}" for p in X402_FREE) + " (/.well-known/x402 is the Bazaar discovery manifest, discoverable: true).", "",
         "## On-chain anchoring (Base, chain id 8453)",
         f"- PactaCommitmentRegistry {REGISTRY} (Sourcify verified); attester pacta.base.eth {a['attester_eoa']}.",
         f"- EAS schema {EAS_SCHEMA}: uint16 sprintId,uint64 chainId,uint64 blockNumber,bytes32 blockHash,uint8 verifiedCount,uint8 driftCount,bytes32 summarySha256,string prURI (as registered on Base).",
         ] + [f"- Batch {k} attestation UID {v}" for k, v in sorted(a["sprint_eas_attestations"].items(), key=lambda kv: int(kv[0]))] + [
         "", "## Sentinel (Phase 2)", f"- {SENTINEL}", "",
         "## Governance proposals (from /api/v1/proposals.json)"]
    for p in prop["proposals"]:
        L += [f"### {p['proposal_id']}: {p['title']}", f"- {p['forum_url']} · {p['relation']}",
              f"- {p['chain']} block {p['pinned_block_number']} ({p['pinned_block_hash']}) · source {p['source_feed']} {', '.join(p['source_record_ids'])}"
              + (f" · brief {p['brief_url']}" if p["brief_url"] else ""),
              f"- Sentinel predicates: {', '.join(p['recommended_sentinel_predicates'])}"] + [f"- {s}" for s in p["control_plane_summary"]] + [""]
    L += ["## Queued timelock operations (from /api/v1/radar.json)",
          f"Refreshed at finalized block {radar['refreshed_at']['block_number']} ({radar['refreshed_at']['block_time_utc']})"
          + (f"; Base items at Base finalized block {radar['refreshed_at_base']['block_number']} ({radar['refreshed_at_base']['block_time_utc']})"
             if radar.get("refreshed_at_base") else "") + "."]
    for it in radar["items"]:
        ops = "; ".join(f"{o['op_id']} pending={str(o['pending']).lower()} eta={o['eta']}" for o in it["operations"])
        on = " · Base (chain id 8453)" if it.get("chain_id", 1) == 8453 else ""   # v4.6: multi-chain radar
        L.append(f"- {it['protocol']}: {it['title']}{on} · timelock {it['timelock']} ({it['min_delay_seconds']}s) · {ops}")
    L += ["", "## Indexed records (from /api/v1/index.json)"]
    for e in sorted(idx["entries"], key=lambda e: (-e["sprint"], e["id"])):
        L.append(f"- {e['id']} [{CORR.surface_class(e)}] {e['protocol']} — {e['surface']} · Batch {e['sprint']} · block {e['block_number']} "
                 f"({e['block_hash']}) · target {e['target_contract']} · {e['onchain_observed']}")
    if pinned:
        L += ["", "## RPC-pinned records (from /api/v1/rpc-pinned.json; NOT EAS-attested)",
              "No sprint number, summary document or Base EAS UID: block-pinned public JSON-RPC reads, independently re-read at the same block.",
              "Classification rpc_observed: on-chain control plane pinned at an archive block height over JSON-RPC; documentation parameter "
              "comparison unassessed (documentation is linked for reference only)."]
        for e in sorted(pinned["entries"], key=lambda e: e["id"]):
            L.append(f"- {e['id']} [{e['classification']}] {e['protocol']} — {e['surface']} · {e['chain_label']} block {e['block_number']} "
                     f"({e['block_hash']}) · target {e['target_contract']} · {e['onchain_observed']} · page {BASE}/protocols/{e['slug']}/")
        mixed = list((pinned.get("records_in_attested_protocols") or {}).get("entries") or [])
        if mixed:   # 1 Dec 2026: RPC-pinned records of EAS-attested protocols (documentation compared; not EAS-attested)
            L += ["", "### RPC-pinned records of Base-EAS-attested protocols (rpc-pinned.json records_in_attested_protocols; NOT EAS-attested)",
                  "Read over public JSON-RPC on two providers at one finalized block and compared with the documentation; no sprint number, "
                  "summary document or Base EAS UID, and not counted as attested checks. The protocol's status includes them."]
            for e in sorted(mixed, key=lambda e: e["id"]):
                L.append(f"- {e['id']} [{e['classification']}] {e['protocol']} — {e['surface']} · {e['chain_label']} block {e['block_number']} "
                         f"({e['block_hash']}) · read {e['read_at_utc']} · target {e['target_contract']} · {e['onchain_observed']} · "
                         f"documented: {e['documented_reference']} · page {BASE}/protocols/{e['slug']}/")
    L += ["", "## Scope",
          "- Observations of on-chain state at the stated blocks; not code audits, reserve attestations or investment advice.",
          "- Exploit-sensitive vulnerabilities are never published here; they go through Immunefi or Cantina bounty programmes.",
          "- Pacta reads governance forums and never posts on them.", ""]
    return "\n".join(L)


def x402_endpoints(free_doors=True):
    """the five /v1/x402/* routes (agent card: methods + free keyless door; MCP manifest: path, amount, price)"""
    doors = {"/v1/x402/verdict": f"GET {X402_URL}/v1/check/verdict", "/v1/x402/dossier": f"GET {X402_URL}/v1/check/dossier",
             "/v1/x402/wallet-exposure": f"POST {X402_URL}/v1/check/wallet-exposure"}
    out = []
    for p, usd, _ in X402_ENDPOINTS:
        e = {"path": p, "amount": str(round(float(usd) * 1_000_000)), "priceUsd": f"${usd}"}
        if free_doors:
            e["methods"] = ["GET", "POST"] if p in ("/v1/x402/verdict", "/v1/x402/dossier") else ["POST"]
            e["freeDoor"] = f"{doors[p]} ({FREE_X402_DAILY_QUOTA}/day free keyless)" if p in doors else None
        out.append(e)
    return out


def agent_card(prop, onb, idx):
    p0 = prop["proposals"][0]["proposal_id"].rsplit("-", 1)
    return {
        "protocolVersion": "0.3.0",
        "name": "Pacta",
        "description": ("Block-pinned EVM contract control-plane, Gnosis Safe multisig, timelock delay, and dependency inspection API for AI agents "
                        f"({FREE_DAILY_QUOTA}/day free keyless tier, no API key; five deep /v1/x402/* routes paid in Base USDC): who can upgrade, pause, "
                        f"mint or blacklist a contract, how fast, pinned to a canonical block hash across {CAT['protocols']} Ethereum & Base DeFi "
                        f"protocols ({CAT['eas']} Base-EAS-attested). Remote Streamable HTTP MCP and OpenAPI 3.1; x402 v1 + v2 ready."),
        "url": f"{BASE}/",
        "version": max(idx["generated_at"], onb["generated_at"])[:10].replace("-", "."),
        "provider": {"organization": "Fractal Neurons", "url": "https://fractalneurons.com"},
        "documentationUrl": f"{BASE}/llms-full.txt",
        "iconUrl": f"{BASE}/favicon.png",
        "capabilities": {"streaming": False, "pushNotifications": False, "stateTransitionHistory": False},
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/markdown"],
        "authentication": {"schemes": ["none"], "notes": (f"No API key and no account. The {FREE_DAILY_QUOTA}/day free keyless tier needs no wallet; "
                                                          "the five /v1/x402/* routes and calls above the daily allowance are paid in Base USDC via "
                                                          "x402 (v1 X-PAYMENT or v2 PAYMENT-SIGNATURE).")},
        "skills": [
            {"id": "protocol-lookup", "name": "Protocol / token name lookup",
             "description": (f"Resolve a protocol or token name (Aave, Ethena, USDe, Moonwell, kUSD, ...) to Pacta's block-pinned record across "
                             f"{CAT['protocols']} Ethereum & Base protocols ({CAT['eas']} Base-EAS-attested) and the checksummed contract to inspect "
                             "next. Free, in memory, 0 RPC calls."),
             "tags": ["lookup", "discovery", "defi", "free"], "inputModes": ["application/json"], "outputModes": ["application/json"],
             "examples": [f"GET {LOOKUP_URL}?q=ethena", "MCP tool pacta_lookup_protocol {\"query\": \"USDe\"}"]},
            {"id": "contract-controls", "name": "Block-pinned contract control-plane inspection",
             "description": ("Before approving, depositing into or calling a contract: read raw block-pinned chain facts (EIP-1967 proxy, owner, Gnosis "
                             "Safe multisig signers & Safe threshold, timelock delay, mint/pause selectors) confirmed across two independent RPC "
                             f"providers, or fetch a deterministic 0-100 riskScore and A-F grade. {FREE_DAILY_QUOTA}/day free keyless."),
             "tags": ["control-plane", "pre-execution", "proxy", "timelock", "multisig", "free"], "inputModes": ["application/json"],
             "outputModes": ["application/json"],
             "examples": [f"GET {X402_URL}/v1/check?chain=base&address=0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
                          "MCP tool pacta_inspect_controls {\"chain\": \"ethereum\", \"address\": \"0x...\"}"]},
            {"id": "dependency-trace", "name": "Multi-hop vault, market & token dependency trace",
             "description": ("Trace the collateral tokens, minters, price oracles, and bridge verifiers an Ethereum or Base vault, lending market, or "
                             f"token depends on (depth 1..3), each link citing its contract and pinned block. {FREE_DAILY_QUOTA}/day free keyless."),
             "tags": ["dependencies", "oracle", "collateral", "bridge", "defi", "free"], "inputModes": ["application/json"],
             "outputModes": ["application/json"],
             "examples": [f"GET {X402_URL}/v1/trace-dependencies?chain=ethereum&address=0x...&depth=2",
                          "MCP tool pacta_trace_dependencies {\"chain\": \"ethereum\", \"address\": \"0x...\", \"depth\": 2}"]},
            {"id": "wallet-exposure", "name": "Wallet & Gnosis Safe DeFi control-plane exposure scan",
             "description": (f"Read-only Multicall3 balanceOf + Gnosis Safe account custody scan across {CAT['protocols']} Ethereum & Base indexed DeFi "
                             "protocols: portfolio riskScore, shortest timelock exit window vs Safe threshold signing latency, Aligned vs Delta "
                             f"breakdown, and cross-position Safe signer overlap. {FREE_DAILY_QUOTA}/day free keyless."),
             "tags": ["wallet", "gnosis-multisig", "portfolio", "multicall3", "defi", "free"], "inputModes": ["application/json"],
             "outputModes": ["application/json"],
             "examples": [f"POST {X402_URL}/v1/check/wallet-exposure {{\"address\": \"0x...\", \"chain\": \"all\"}}",
                          "MCP tool pacta_scan_wallet_exposure {\"address\": \"0x...\", \"chain\": \"all\"}"]},
            {"id": "control-plane-lookup", "name": "Protocol control-plane dossier & EAS attestations",
             "description": ("Who can upgrade, pause, mint or change delays for an indexed DeFi protocol at a canonical block, with "
                             "documented-vs-observed Aligned/Delta comparison, Base EAS attestation UIDs, and Foundry cast reproduction."),
             "tags": ["defi", "governance", "timelock", "proxy-admin", "eas"], "inputModes": ["application/json"], "outputModes": ["application/json"],
             "examples": [f"GET {X402_URL}/v1/check/dossier?slug=aave-v3-gho",
                          f"Fetch {BASE}/api/v1/index.json and filter parameter_delta records."]},
            {"id": "collateral-diligence", "name": "Governance proposal control-plane diff",
             "description": ("For a tracked Aave / Euler / Morpho / Sky governance proposal, return block-pinned control-plane observations and live "
                             "pinned-vs-current diffs."),
             "tags": ["curator", "collateral", "aave", "euler", "morpho", "sky"], "inputModes": ["application/json"], "outputModes": ["application/json"],
             "examples": [f"MCP tool pacta_diff_proposal {{\"forum\": \"{p0[0]}\", \"topicId\": {int(p0[1])}}}", f"Fetch {BASE}/api/v1/proposals.json."]},
            {"id": "timelock-radar", "name": "Queued timelock operations radar",
             "description": "Pending TimelockController operations and their live on-chain execution ETAs.", "tags": ["timelock", "monitoring"],
             "inputModes": ["application/json"], "outputModes": ["application/json"],
             "examples": [f"GET {X402_URL}/v1/briefs/live-timelocks", f"Fetch {BASE}/api/v1/radar.json."]},
            {"id": "coverage-request", "name": "Opt-in protocol / chain coverage request",
             "description": ("When a lookup misses or a target is unindexed (coverage_gap_hint), queue or upvote a coverage or feature request with "
                             "the user's consent: pacta_submit_request or POST /v1/requests. Free, 5 per hour, never opens a GitHub issue."),
             "tags": ["request", "coverage", "free"], "inputModes": ["application/json"], "outputModes": ["application/json"],
             "examples": ["MCP tool pacta_submit_request {\"request_type\": \"missing_protocol\", \"target_subject\": \"pendle-v2\", "
                          "\"requested_capability\": \"Index Pendle V2 router and market factory on Ethereum\", \"urgency_track\": \"community_queue_free\"}",
                          f"POST {REQUESTS_URL}"]},
            {"id": "attestation-anchoring", "name": "Base EAS on-chain attestation anchoring",
             "description": f"Check batch Merkle roots and schema UID {EAS_SCHEMA} anchored on Base Mainnet PactaCommitmentRegistry {REGISTRY}.",
             "tags": ["eas", "base", "merkle", "anchoring"], "inputModes": ["application/json"], "outputModes": ["application/json"],
             "examples": [f"Inspect Base EAS schema {EAS_SCHEMA}."]},
        ],
        "endpoints": {"feeds": {p: f"{BASE}{p}" for p, _ in FEEDS}, "mcp_manifest": f"{BASE}/.well-known/mcp.json", "skill": f"{BASE}/SKILL.md",
                      "x402_gateway": X402_URL, "mcp_remote": MCP_REMOTE_URL, "openapi": OPENAPI_URL, "preflight": f"{X402_URL}/v1/check/preflight",
                      "who_controls": f"{X402_URL}/v1/check", "trace_dependencies": f"{X402_URL}/v1/trace-dependencies",
                      "verdict": f"{X402_URL}/v1/check/verdict", "dossier": f"{X402_URL}/v1/check/dossier",
                      "wallet_exposure": f"{X402_URL}/v1/check/wallet-exposure",
                      "lookup": LOOKUP_URL, "lookup_catalog": f"{BASE}/api/v1/lookup.json", "requests": REQUESTS_URL, "bounties": BOUNTIES_URL,
                      "curators": f"{BASE}/curators/", "protocols": f"{BASE}/protocols/"},
        "pricing": {"mode": PRICING_MODE, "modes": PRICING_MODES, "priceUsd": "0.00", "apiKey": False, "wallet": False, "rateLimitPerMinute": RATE_LIMIT_PER_MIN,
                    "note": FREE_LAUNCH_NOTE},
        "x402": {"x402Version": 1, "x402Versions": [1, 2], "scheme": "exact", "network": "base", "networks": ["base", X402_NETWORK_V2],
                 "chainId": 8453, "asset": USDC_BASE, "payTo": PAY_TO, "maxTimeoutSeconds": X402_MAX_TIMEOUT_S, "pricingMode": "per_route", "pricingModes": PRICING_MODES,
                 "status": "live", "gatewayUrl": X402_URL, "discovery": f"{X402_URL}/.well-known/x402", "wire": X402_WIRE,
                 "bareProbe": X402_BARE_PROBE, "settlement": {"receiptHeaders": ["PAYMENT-RESPONSE", "X-PAYMENT-RESPONSE"],
                                                              "onchainReceiptVerified": False, "note": X402_RECEIPT_NOTE},
                 "onchainReceiptVerification": True, "settlementGuard": X402_GATEWAY_GUARD, "settlementGuardNote": X402_GATEWAY_GUARD_NOTE_HEAD,
                 "free": [f"{X402_URL}{p}" for p in X402_FREE],
                 "routes": [{"path": r.split("?")[0], "url": X402_URL + r.split("?")[0], "methods": ["GET", "POST"],
                             "query": (r.split("?")[1] if "?" in r else ""), "maxAmountRequired": atomic, "amount": atomic, "priceUsd": usd,
                             "pricingMode": METERED_MODE if r.split("?")[0] in METERED_PATHS + SCAN_METERED_PATHS else PRICING_MODE, "effectivePriceUsd": "0.00",
                             **({"freeDailyQuota": FREE_DAILY_QUOTA, "afterFreeQuotaUsd": usd[1:]} if r.split("?")[0] in METERED_PATHS else
                                {"freeDailyQuota": FREE_SCAN_DAILY_QUOTA, "afterFreeQuotaUsd": SCAN_OVERFLOW_USD} if r.split("?")[0] in SCAN_METERED_PATHS else {})}
                            for r, atomic, usd in X402_ROUTES],
                 "x402Endpoints": x402_endpoints()},
        "anchoring": {"chainId": 8453, "registry": REGISTRY, "easSchema": EAS_SCHEMA, "attester": idx["onchain_anchoring"]["attester_eoa"],
                      "treasury": {"address": TREASURY, "label": "Pacta Treasury", "kind": "externally owned account", "use": TREASURY_USE}},
    }


def mcp_manifest(idx, onb):
    return {
        "name": MCP_NAME, "title": "Pacta by Fractal Neurons",
        "description": ("Block-pinned EVM DeFi contract control-plane, Gnosis Safe multisig, timelock delay, and dependency facts on Ethereum & Base "
                        f"({FREE_DAILY_QUOTA}/day free keyless tier, no API key; Streamable HTTP MCP + x402)."),
        "version": max(idx["generated_at"], onb["generated_at"])[:10].replace("-", "."), "homepage": f"{BASE}/", "documentation": f"{BASE}/llms-full.txt",
        "status": MCP_STATUS,
        "transport": {"type": "streamable-http", "url": MCP_REMOTE_URL, "tools": REMOTE_TOOLS, "auth": "none", "pricingMode": PRICING_MODE, "pricingModes": PRICING_MODES},
        "transports": [{"type": "streamable-http", "url": MCP_REMOTE_URL, "tools": REMOTE_TOOLS, "install": "none"},
                       {"type": "stdio", "command": "node", "args": ["packages/mcp-server/bin/pacta-mcp.mjs"], "tools": REMOTE_TOOLS,
                        "install": "from a clone of the repository"}],
        "openapi": OPENAPI_URL,
        "lookup": {"tool": "pacta_lookup_protocol", "http": LOOKUP_URL, "catalog": f"{BASE}/api/v1/lookup.json", "free": True, "note": LOOKUP_DOC},
        "environment": [{"name": n, "required": False, "secret": False, "description": d} for n, d in MCP_ENV],
        "tools": [{"name": n, "access": access, "price": price, "effectivePriceUsd": "0.00", "readOnly": n != REQUEST_TOOL, "description": d}
                  for n, access, price, _, d in MCP_TOOLS],
        "toolSummary": {"remote": TOOL_SUMMARY_DOC, "stdio": TOOL_SUMMARY_DOC, "acceptedAliases": ACCEPTED_ALIASES, "requestTool": REQUEST_TOOL,
                        "requestsEndpoint": REQUESTS_URL},
        "disambiguation": DISAMBIGUATION,
        "feeds": {p: f"{BASE}{p}" for p, _ in FEEDS},
        "verification": {"chainId": 8453, "registry": REGISTRY, "easSchema": EAS_SCHEMA, "method": "eth_call with EIP-1898 {blockHash, requireCanonical: true}"},
        "x402": {"gatewayUrl": X402_URL, "discovery": f"{X402_URL}/.well-known/x402", "enableWith": f"PACTA_X402_URL={X402_URL}",
                 "optIn": True, "payTo": PAY_TO, "asset": USDC_BASE, "chainId": 8453, "x402Versions": [1, 2],
                 "networks": ["base", X402_NETWORK_V2], "maxTimeoutSeconds": X402_MAX_TIMEOUT_S, "wire": X402_WIRE,
                 "toolPaymentArguments": {"v1": "xPaymentHeader", "v2": "paymentSignatureHeader", "preference": "x402Version"},
                 "onchainReceiptVerified": False, "gatewayOnchainReceiptVerification": True, "gatewaySettlementGuard": X402_GATEWAY_GUARD_NOTE,
                 "paidRoutes": [{"path": r.split("?")[0], "amount": atomic, "priceUsd": usd} for r, atomic, usd in X402_ROUTES],
                 "x402Endpoints": x402_endpoints(free_doors=False)},
    }


# The free agent tier and the pay-per-call x402 routes (the Worker's FREE_DAILY_PREFLIGHT_QUOTA / OVERFLOW_PRICE / X402_ROUTES).
X402_PUBLIC = "https://api.pacta.wtf"
FREE_DAILY_QUOTA = 100                                            # every metered door (REST and MCP together), 2 Dec 2026
X402_ENDPOINTS = [("/v1/x402/verdict", "0.02", "Fast control-plane verdict: structural risk band, riskScore, and upgrade / pause / blacklist / EOA control flags (deterministic chain read, never a paid rating)"),
                  ("/v1/x402/dossier", "0.05", "Control-plane dossier: Safe signers, Safe threshold, cross-protocol Safe signer overlap, Base EAS proof"),
                  ("/v1/x402/wallet-exposure", "0.05", "Multi-position wallet & Gnosis Safe exposure graph: Safe signer breakdown, cross-position contagion & exit matrix"),
                  ("/v1/x402/calldata-sim", "0.25", "Calldata sim: timelock / Gnosis Safe calls decoded and checked before signing"),
                  ("/v1/x402/deep-scan", "9.00", "Deep scan cross-checked on two RPC operators + Base EAS ticket")]
FREE_X402_PATHS = ("/v1/x402/verdict", "/v1/x402/dossier", "/v1/x402/wallet-exposure")   # the Worker's FREE_X402_ROUTES


def x402_price_words(p, usd):
    """a /v1/x402/* route's price, free tier first: the three free routes lead with their 100/day, the other two charge from call 1"""
    return free_first(100, usd) if p in FREE_X402_PATHS else paid_first(usd)


FREE_TIER_DOC = ("Free daily tiers, per caller and UTC day (REST and MCP share each tool's quota; X-Meter-Limit / X-Meter-Remaining / X-Meter-Reset "
                 f"headers): pacta_inspect_controls (GET /v1/check) and pacta_trace_dependencies (GET /v1/trace-dependencies): "
                 f"{free_first(100)} each, with no paid overflow; pre-flight (GET /v1/check/preflight): {free_first(FREE_DAILY_QUOTA, '0.01')}; "
                 f"pacta_scan_wallet_exposure: {free_first(100, '0.01')}; pacta_get_verdict: {free_first(100, '0.02')}; pacta_get_dossier: "
                 f"{free_first(100, '0.05')}; the three scans, pacta_scan_control_plane (GET /v1/scan/control-plane), "
                 f"pacta_inspect_timelock_op (GET /v1/scan/timelock-op) and pacta_diff_proposal (GET /v1/scan/proposal-diff): "
                 f"{free_first(FREE_SCAN_DAILY_QUOTA, SCAN_OVERFLOW_USD)} each ({SCAN_OVERFLOW_ATOMIC} atomic USDC per call). Above an "
                 "allowance the route answers HTTP 402 with the x402 price (USDC on Base); over MCP, pacta_check_preflight, "
                 "pacta_scan_wallet_exposure and the scan tools answer free_quota_exhausted with that x402 overflow, and the two "
                 f"doors with no paid overflow answer 429 daily_limit_reached. {METER_NOTE} Lookups, live timelocks and the static "
                 f"feeds (pacta_list_commitments) are free with no daily allowance ($0.00). {PAID_FROM_FIRST} {UPGRADE_X402_NOTE}")
X402_DOC = "x402 routes (USDC on Base, POST JSON, X-PAYMENT v1 or PAYMENT-SIGNATURE v2), free tier first: " + "; ".join(
    f"{X402_PUBLIC}{p}: {x402_price_words(p, usd)} ({what})" for p, usd, what in X402_ENDPOINTS) + "."
# The free tier of three x402 routes (the Worker's FREE_X402_ROUTES / FREE_X402_DAILY_QUOTA), as stated by llms.txt, /llms/ and llms-full.txt.
FREE_X402_DAILY_QUOTA = 100
FREE_X402_MCP_TOOLS = ["pacta_get_verdict", "pacta_get_dossier"]
WHO_CONTROLS_TOOL = "pacta_inspect_controls"
WHO_CONTROLS_ALIASES = ("who_controls", "pacta_who_controls_contract")
WHO_CONTROLS_DAILY_QUOTA = 100
TRACE_TOOL, TRACE_ALIAS, TRACE_DAILY_QUOTA = "pacta_trace_dependencies", "trace_dependencies", 100
FEATURE_REQUEST_DAILY_LIMIT = 5
# The llms texts state the same 11 tools as SKILL.md, mcp.json, /mcp/ and the home page.
LLMS_REMOTE_TOOLS = REMOTE_TOOLS
# 6 Dec 2026: the /disclosure/ line of llms.txt, /llms/ and llms-full.txt (no price, fee or count)
LLMS_DISCLOSURE_DOC = (f"Disclosure policy: {BASE}/disclosure/ (ten plain rules: what Pacta publishes, a documented commitment and the "
                       "on-chain value at a named finalized block, Base-EAS-attested or RPC-pinned, and what it never publishes, such as "
                       "severity scores, risk ratings or safety endorsements; public notice; when records are published; right of reply; "
                       "corrections; no pay-for-silence; no causation; scope and independence from payment; and the definitions of the "
                       "statuses, the six re-read movement states and the evidence grades R1, R2 and R3).")
LLMS_REMOTE_TOOLS_DOC = REMOTE_TOOLS_DOC
LLMS_REMOTE_ALIAS_NOTE = "legacy tool names such as who_controls and trace_dependencies remain accepted as aliases on tools/call"
LLMS_WHO_CONTROLS_DOC = (f"Who controls this contract (free): GET {X402_URL}/v1/check?chain=ethereum|base&address=0x... and the MCP tool {WHO_CONTROLS_TOOL} "
                         f"(aliases {', '.join(WHO_CONTROLS_ALIASES)}): owner, admin, upgradeable proxy, timelock, Gnosis Safe multisig signers & Safe "
                         "threshold, can mint, can pause, as block-pinned chain facts confirmed by two independent RPC providers, with Foundry cast "
                         f"commands; never guesses or rates. Free: {WHO_CONTROLS_DAILY_QUOTA} calls per caller per UTC day (no key, no payment).")
LLMS_TRACE_DEPENDENCIES_DOC = (f"Dependency trace (free): GET {X402_URL}/v1/trace-dependencies?chain=ethereum|base&address=0x...&depth=2 and the MCP "
                               f"tool {TRACE_TOOL} (alias {TRACE_ALIAS}; chain, address, optional depth 1..3): the collateral tokens, minters, price "
                               "sources and bridge verifiers a vault, market or token depends on, each link citing a contract and a pinned block. "
                               f"Free: {TRACE_DAILY_QUOTA} calls per caller per UTC day (no key, no payment).")
# llms-full.txt only (the request route stays; over MCP the listed request tool takes feature requests)
LLMS_FEATURE_DOC = (f"Feature requests (free): POST {X402_URL}/v1/feature-request with a JSON body {{text, use_case?}} (text up to 1000 characters, "
                    "use_case up to 500): tell Pacta what tool, chain, check or data your agent needs; read daily. Over MCP, call pacta_submit_request "
                    "with request_type mcp_or_api_feature (the earlier name request_feature still answers). Never include names, emails, IP addresses, "
                    f"secrets or keys. Free: {FEATURE_REQUEST_DAILY_LIMIT} per caller per UTC day.")
FREE_X402_DOC = (f"Free x402 tier: {X402_PUBLIC}/v1/x402/verdict, /v1/x402/dossier and /v1/x402/wallet-exposure, and the MCP tools pacta_get_verdict, pacta_get_dossier "
                 f"and pacta_scan_wallet_exposure, are {free_first(FREE_X402_DAILY_QUOTA)} each, per caller and UTC day (no key, no payment; REST and MCP share each "
                 "tool's quota; X-Meter-Limit / X-Meter-Remaining / X-Meter-Reset headers and a meter object; free wallet-exposure calls may also "
                 "GET ?address=0x...&chain=ethereum|base|all). Above "
                 f"{FREE_X402_DAILY_QUOTA}/day, x402 payment applies ($0.02 verdict, $0.05 dossier or wallet-exposure, USDC on Base; the route answers HTTP 402 "
                 "with the requirements). /v1/x402/calldata-sim ($0.25) and /v1/x402/deep-scan ($9.00) stay paid on every call. A request with no input "
                 "(bare GET, empty or {} POST) is the x402 discovery probe and answers 402.")
LLMS_FREE_TIER_DOC = ("Free keyless daily tier, per caller and UTC day (X-Meter-Limit / X-Meter-Remaining / X-Meter-Reset headers): GET /v1/check, "
                      "GET /v1/trace-dependencies, /v1/check/preflight, /v1/check/wallet-exposure, /v1/check/verdict, /v1/check/dossier, "
                      "/v1/scan/control-plane, /v1/scan/timelock-op, and /v1/scan/proposal-diff each "
                      f"include up to {FREE_DAILY_QUOTA} free calls/day (keyless, no wallet; each scan route counts REST and MCP together); above daily "
                      "allowance, preflight, /v1/check/wallet-exposure and the three /v1/scan/* routes are $0.01 USDC via x402 on Base, and "
                      "/v1/x402/verdict ($0.02), /v1/x402/dossier ($0.05), and /v1/x402/wallet-exposure ($0.05) "
                      f"settle per call. {PAID_FROM_FIRST} All other read routes (/v1/protocols/lookup, /v1/briefs/live-timelocks, "
                      "/v1/requests/resolutions, /api/v1/*.json, /protocols/<slug>.json, /request/resolutions.json) are $0.00 "
                      f"({RATE_LIMIT_PER_MIN} requests / minute per caller). {METER_NOTE}")


# SKILL.md's disambiguation line (markdown: code spans around the names; it also names dependency inspection)
SKILL_DISAMBIGUATION = ("Disambiguation: Pacta, by Fractal Neurons (`https://pacta.wtf`, `pacta.base.eth`, `" + MCP_NAME + "`) is the EVM DeFi "
                        "control-plane, Gnosis Safe multisig, timelock, and dependency inspection registry — unrelated to `pactaprotocol.org` "
                        "(commercial escrow) or RMI PACTA (climate assessment).")


def skill_md(prop, idx):
    ok = idx["onchain_anchoring"]
    free_door = {"/v1/x402/verdict": "GET /v1/check/verdict", "/v1/x402/dossier": "GET /v1/check/dossier",
                 "/v1/x402/wallet-exposure": "POST /v1/check/wallet-exposure"}
    x402_lines = "\n".join(f"  - `{X402_URL}{p}` (`${usd}` = `{round(float(usd) * 1_000_000)}` atomic USDC; free keyless door `{free_door[p]}`, "
                           f"{FREE_X402_DAILY_QUOTA}/day)" if p in free_door else
                           f"  - `{X402_URL}{p}` (`${usd}` = `{round(float(usd) * 1_000_000)}` atomic USDC from first call)"
                           for p, usd, _ in X402_ENDPOINTS)
    return f"""---
name: pacta-protocol-commitments
description: Inspect block-pinned EVM DeFi contract control planes, Gnosis Safe multisig quorums, timelock delays, multi-hop collateral/oracle dependencies, and governance proposals on Ethereum and Base via Pacta's {FREE_DAILY_QUOTA}/day free keyless MCP & REST gateway, static JSON feeds, and Base USDC x402 routes.
version: "{MCP_VERSION}"
homepage: {BASE}/
---

# Pacta by Fractal Neurons — Agent Skill (`{MCP_NAME}`)

{SKILL_DISAMBIGUATION}

## Scope & Feeds (Zero Key, Zero Account)
- Coverage: {CAT['protocols']} DeFi protocols on Ethereum Mainnet and Base Mainnet ({CAT['eas']} Base-EAS-attested with documentation comparisons + {CAT['rpc']} RPC-observed) and {CAT['briefs']} governance & timelock briefs.
- Static machine-readable JSON feeds (`$0.00`, CDN-served, no rate key):
  - `{BASE}/api/v1/index.json`: block-pinned control-plane check records (`aligned_baseline`, `parameter_delta`, `protective_delta`) and Base EAS batch attestation UIDs.
  - `{BASE}/api/v1/rpc-pinned.json`: {CAT['rpc_records']} RPC-pinned control-plane records on Ethereum and Base (`documentation_comparison`: {CAT['rpc_records'] - CAT['rpc_compared']} `"not_assessed"`, {CAT['rpc_compared']} `"compared"` with the protocol's documentation).
  - `{BASE}/api/v1/protocols.json` & `{BASE}/api/v1/scorecards.json`: protocol-level rollups (`Aligned`, `Delta`, `Protective`, `Unresolved`, `Observed`).
  - `{BASE}/protocols/<slug>.json`: per-protocol static JSON record for direct single-slug agent fetches without downloading the full index.
  - `{BASE}/api/v1/lookup.json`: name, token symbol, slug, and `0x` address lookup catalog (`{CAT['protocols']}` protocols + `{CAT['briefs']}` briefs).
  - `{BASE}/api/v1/proposals.json`: live Aave, Euler, Morpho, and Sky governance proposals mapped to pinned control-plane observations.
  - `{BASE}/api/v1/onboarding.json`: block-pinned collateral onboarding diligence briefs.
  - `{BASE}/api/v1/radar.json`: queued `TimelockController` operations and execution ETAs.
  - `{BASE}/request/resolutions.json` (`{BASE}/api/v1/request-resolutions.json`): machine-readable log of resolved external coverage and re-check requests.
  - `{BASE}/llms-full.txt`: single-file plain-text reference corpus.
  - `{BASE}/.well-known/agent.json`: A2A Agent Card.
  - `{BASE}/.well-known/mcp.json`: MCP discovery manifest.
- Bounties: active verification waves, open slots, and current submission rules are published at {BOUNTIES_URL}

## Check On-Chain Yourself
Every record carries its target contract, call signature, arguments, block number, and canonical block hash:

```bash
cast call <target> "<signature>" <args> --block <N> --rpc-url "$ETH_RPC_URL"
cast block <N> --field hash --rpc-url "$ETH_RPC_URL"   # must equal the recorded block hash
```

Use EIP-1898 `{{"blockHash": "<hash>", "requireCanonical": true}}` when calling `eth_call` directly.

## MCP Server (`{MCP_NAME}`)
{MCP_STATUS}

{len(REMOTE_TOOLS)} core tools (`{len(REMOTE_READ_ONLY_TOOLS)}` read-only inspection tools + `1` opt-in request tool; legacy tool names remain accepted as aliases on `tools/call`):
- `pacta_lookup_protocol` (free, `$0.00`, 0 RPC): resolve a protocol or token name, symbol, slug, or `0x` address to Pacta's block-pinned record and `{{chain, address}}` inputs.
- `pacta_inspect_controls` (free: {WHO_CONTROLS_DAILY_QUOTA} calls/day keyless; `GET /v1/check`; aliases `who_controls`, `pacta_who_controls_contract`): raw block-pinned proxy, owner, Gnosis Safe multisig signers & Safe threshold, timelock delay, mint/pause selectors, and Foundry `cast` commands across 2 independent RPCs (no opinion or score).
- `pacta_trace_dependencies` (free: {TRACE_DAILY_QUOTA} calls/day keyless; `GET /v1/trace-dependencies`; alias `trace_dependencies`): multi-hop dependency graph (`depth 1..3`) of collateral tokens, minters, price oracles, and bridge verifiers.
- `pacta_get_verdict` (free: {FREE_X402_DAILY_QUOTA} calls/day keyless, then `$0.02` Base USDC via x402; aliases `pacta_verdict`, `pacta_check_preflight`): deterministic pre-execution control-plane verdict, `0-100` `riskScore`, `A-F` grade, capability flags, and controller summary at one pinned block.
- `pacta_get_dossier` (free: {FREE_X402_DAILY_QUOTA} calls/day keyless, then `$0.05` Base USDC via x402; alias `pacta_dossier`): protocol-wide Gnosis Safe signers & Safe threshold, cross-protocol Safe signer overlap, documented-vs-observed `Aligned`/`Delta` comparison, and Base EAS attestation UIDs.
- `pacta_scan_wallet_exposure` (free: {FREE_X402_DAILY_QUOTA} calls/day keyless, then `$0.01` on `/v1/check/wallet-exposure` or `$0.05` on `/v1/x402/wallet-exposure`): read-only Multicall3 + Gnosis Safe account portfolio scan across {CAT['protocols']} Ethereum & Base DeFi protocols (0 wallet-address logging).
- `pacta_get_live_timelocks` (free, `$0.00`; alias `pacta_live_timelocks`): queued and ready operations across tracked `TimelockController` contracts with live ETAs.
- `pacta_inspect_timelock_op` (free: {FREE_SCAN_DAILY_QUOTA} calls/day keyless, then `${SCAN_OVERFLOW_USD}` Base USDC via x402; alias `pacta_scan_timelock_op`): pinned-block OpenZeppelin `TimelockController` state (`pending`, `ready`, `done`) and minimum delay for `{{timelock, opId}}`.
- `pacta_diff_proposal` (free: {FREE_SCAN_DAILY_QUOTA} calls/day keyless, then `${SCAN_OVERFLOW_USD}` Base USDC via x402; alias `pacta_scan_proposal_diff`): re-run a tracked Aave, Euler, Morpho, or Sky governance proposal's pinned chain reads live and return diffs.
- `pacta_list_commitments` (free, `$0.00`, static feed): filter `/api/v1/index.json` records and Base EAS batch attestation UIDs offline (`pacta_list_proposals`, `pacta_get_anchoring`, and `pacta_x402_discover` also remain callable on `tools/call`).
- `pacta_submit_request` (free, 5/hour, opt-in write tool; alias `request_feature`): ask the user first, then queue or upvote a missing protocol, chain, check surface, discrepancy, or MCP/API feature (`POST /v1/requests`; never opens a public GitHub issue; never send secrets, personal data, or IP literals).

Environment (local stdio server only; all optional, none secret):
- `PACTA_X402_URL`: gateway base URL (default `{X402_URL}`; empty `""` keeps the stdio server local-only).
- `PACTA_X402_MAX_ATOMIC`: per-call Base USDC ceiling in atomic units (default `1000000` = `$1.00`; hard ceiling `5000000`).
- `PACTA_X402_TIMEOUT_MS`: outbound HTTP timeout in milliseconds (default `8000`).
- `PACTA_INDEX_PATH`: local file path override for `/api/v1/index.json`.
- `PACTA_PROPOSALS_PATH`: local file path override for `/api/v1/proposals.json`.
- `PACTA_SPEC_PATH`: local spec JSON override for offline anchoring metadata.

## x402 & Free Daily Tier (`{X402_URL}`)
- Live gateway: `{X402_URL}` (discovery `{X402_URL}/.well-known/x402`; OpenAPI 3.1 `{OPENAPI_URL}`; free `/health`, `/v1/sample/control-plane`, `/v1/sample/preflight`).
- Privacy: MCP and REST calls require no API key, no account, and no caller identity metadata; location is never requested (only the aggregate Cloudflare edge country is counted; no IP is stored).
- Free keyless daily tier (per caller per UTC day, `X-Meter-Limit` / `X-Meter-Remaining` / `X-Meter-Reset` headers): `GET /v1/check`, `GET /v1/trace-dependencies`, `/v1/check/preflight`, `/v1/check/wallet-exposure`, `/v1/check/verdict`, `/v1/check/dossier`, `/v1/scan/control-plane`, `/v1/scan/timelock-op`, and `/v1/scan/proposal-diff` each include up to {FREE_DAILY_QUOTA} free calls/day (no key, no wallet). Only `/v1/x402/calldata-sim` (`$0.25`) and `/v1/x402/deep-scan` (`$9.00`) charge from the first call.
- The local stdio MCP server enables gateway tools by default (`PACTA_X402_URL={X402_URL}`); set `PACTA_X402_URL=""` for offline static feeds only.
- Base (`8453`), scheme `exact`, Base USDC `{USDC_BASE}`, `maxTimeoutSeconds` `{X402_MAX_TIMEOUT_S}`. Pacta Treasury `{TREASURY}` is an EOA (externally owned account): the `payTo` of every `/v1/x402/*` route and `$0.01` overflow. Never sign for any other `payTo`.
- Gateway routes (`GET` query or `POST` JSON body; default stdio client cap `$1.00`):
""" + "\n".join(f"  - `{X402_URL}{r.split('?')[0]}` (Free, up to {FREE_DAILY_QUOTA}/day keyless; `{usd}` USDC via x402 above daily allowance: `{atomic}` atomic USDC): `?{r.split('?')[1]}`"
                for r, atomic, usd in X402_ROUTES if r.split("?")[0] in METERED_PATHS) + "\n" + x402_lines + f"""
  - `{X402_URL}/v1/scan/control-plane` (tool `pacta_scan_control_plane`), `/v1/scan/timelock-op`, `/v1/scan/proposal-diff` (Free, up to {FREE_SCAN_DAILY_QUOTA}/day keyless per route, REST and MCP together; `${SCAN_OVERFLOW_USD}` USDC via x402 above daily allowance: `{SCAN_OVERFLOW_ATOMIC}` atomic USDC)
  - `{X402_URL}/v1/briefs/live-timelocks` (`$0.00` free, {RATE_LIMIT_PER_MIN} req/min)
- `x402Versions: [1, 2]`, `networks: ["base", "{X402_NETWORK_V2}"]`:
  - x402 v1: `402` JSON body (`x402Version: 1`, `network: "base"`, `maxAmountRequired`), pay with `X-PAYMENT`, receipt `X-PAYMENT-RESPONSE`.
  - x402 v2: `PAYMENT-REQUIRED` header (base64 JSON, `x402Version: 2`, `network: "{X402_NETWORK_V2}"`, `amount`, `extensions.bazaar`), pay with `PAYMENT-SIGNATURE`, receipt `PAYMENT-RESPONSE`.
- MCP tools accept optional `xPaymentHeader` (v1) or `paymentSignatureHeader` (v2) when paying above quota; the local stdio client checks the facilitator receipt header against the signed authorization without looking the transaction up on Base, while the live gateway enforces `eth_getTransactionReceipt` (`status 0x1` + canonical Base USDC `Transfer`) before returning paid data.

## Anchoring (Base Mainnet, Chain ID 8453)
- `PactaCommitmentRegistry` `{REGISTRY}`; EAS schema `{EAS_SCHEMA}`; attester `pacta.base.eth` `{ok['attester_eoa']}`. Per-batch attestation UIDs are in `/api/v1/index.json`.

## Sentinel
{SKILL_SENTINEL}

## Rules
- Report observed values with their block; do not infer exploitability from a parameter delta.
- Pacta reads governance forums and never posts on them: there is no live forum posting.
- Exploit-sensitive findings go to Immunefi or Cantina, never to public channels.
"""


def render_all(idx, radar, onb, pinned=None):
    """Pure function: {relative path under docs/: file text}. No filesystem access (used by verify_site_v2.py). `pinned` is the
    parsed docs/api/v1/rpc-pinned.json (RPC-pinned records, not EAS-attested), listed in llms-full.txt in their own section."""
    prop = proposals(idx, onb)
    return {
        "api/v1/proposals.json": json.dumps(prop, indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        "llms-full.txt": llms_full(idx, radar, prop, onb, pinned),
        ".well-known/agent.json": json.dumps(agent_card(prop, onb, idx), indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        ".well-known/mcp.json": json.dumps(mcp_manifest(idx, onb), indent=1, sort_keys=True, ensure_ascii=False) + "\n",
        "SKILL.md": skill_md(prop, idx),
    }


def write_all(docs, idx, radar, onb, pinned=None):
    files = render_all(idx, radar, onb, pinned)
    for rel, text in files.items():
        p = os.path.join(docs, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as fh:
            fh.write(text)
    return json.loads(files["api/v1/proposals.json"])
