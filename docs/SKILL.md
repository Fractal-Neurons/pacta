---
name: pacta-protocol-commitments
description: Run Pacta's free pre-execution check on any Ethereum or Base contract before an agent approves, deposits into or calls it (who can upgrade, pause or blacklist it, how fast), query the free block-pinned DeFi control-plane feeds, verify any value on an archive node, and map live Aave / Euler / Morpho / Sky governance proposals to on-chain state.
version: "0.1.5"
homepage: https://pacta.wtf/
---

# Pacta by Fractal Neurons: protocol commitments skill

Disambiguation: Pacta, by Fractal Neurons (https://pacta.wtf, pacta.base.eth, io.github.Fractal-Neurons/pacta) is the EVM DeFi control-plane, Safe multisig, and timelock verification registry — unrelated to pactaprotocol.org (commercial escrow) or RMI PACTA (climate assessment).

Use this skill when a task involves DeFi collateral risk, governance or upgrade authority, timelocks, Safe quorums or roles,
or a live collateral onboarding proposal. Pacta publishes 309 attested checks across 37 Base EAS batch attestations and
10 governance proposals mapped to on-chain state. Every inspection tool is read-only and free within its daily tier; the three wallet-memory tools
(`remember`, `what_changed_since`, `forget`) save, diff and erase only under the caller's own wallet; two opt-in tools write:
`pacta_submit_request` queues a coverage / feature request with the user's consent, and `request_feature` sends a free-text feature request.

## Pre-execution API (free daily tier, no API key; deep routes paid in Base USDC)
- Remote MCP, zero install: `https://api.pacta.wtf/mcp` (Streamable HTTP). Claude Code: `claude mcp add --transport http pacta https://api.pacta.wtf/mcp`.
  Tools (11 read-only inspection tools + 3 wallet-memory tools + 2 opt-in request tools): `pacta_lookup_protocol`, `who_controls`, `pacta_check_preflight`, `pacta_scan_wallet_exposure`, `pacta_scan_control_plane`, `pacta_scan_timelock_op`, `pacta_scan_proposal_diff`, `pacta_get_live_timelocks`, `pacta_verdict`, `pacta_dossier`, `trace_dependencies`, `remember`, `what_changed_since`, `forget`, `pacta_submit_request`, `request_feature`.
- Name lookup first: if you only have a protocol or token name (e.g. Aave, Ethena, USDe, Moonwell, kUSD), call pacta_lookup_protocol (or GET https://api.pacta.wtf/v1/protocols/lookup?q=<name>) to resolve its verified record: canonical slug and page URL, checksummed primary contract and controller, classification with its evidence basis (eas_attested: Base-EAS-attested, documentation compared; rpc_observed: on-chain control plane pinned over JSON-RPC, documentationComparison not_assessed; briefs), and preflightArgs {chain, address} for pacta_check_preflight. 324 protocols + 18 briefs, answered in memory with no RPC; free in every pricing mode; an empty query lists the catalog. Catalog: https://pacta.wtf/api/v1/lookup.json.
- Opt-in demand intake: when a result carries coverage_gap_hint (lookup miss, unindexed or unclassified pre-flight target, unsupported chain), ask the user, then call pacta_submit_request (or POST https://api.pacta.wtf/v1/requests) with request_type (missing_protocol | unsupported_chain | missing_check_surface | doc_or_data_discrepancy | mcp_or_api_feature), target_subject, requested_capability and urgency_track (community_queue_free (also takes a re-check after a fix) | active_due_diligence | issuer_24h_clearance_5k (custom control-plane dossier, scoped by arrangement) | api_high_volume_sla). It returns request_id (REQ-2026-xxxxxxxx), status (queued | upvoted_existing), demand_votes and fast_track_url; an identical request upvotes the existing one. Free in every pricing mode, 5 per hour; never opens a GitHub issue. contact_handle only when the user explicitly asks for follow-up or an invoice: it is stored privately and never published.
- Bounties Wave 4 (OPEN through Sunday 29 November 2026, 23:59 UTC): issue #158 Observed Catalogue, 24 awards of $1.00 USDC; issue #159 Control-Plane Watch, 15 awards of $2.00 USDC; issue #161 Documents Changed, 5 awards of $2.00 USDC; each paid on Base within 48 hours of the merged, checked entry. Paid-call rule: every entry needs one settled x402 call on https://api.pacta.wtf ($0.02 POST /v1/x402/verdict for #158 and #159, $0.05 POST /v1/x402/dossier for #161; helper tools/pacta_x402_call.py) and its Base USDC payment_tx_hash; the call fee is never returned: https://pacta.wtf/bounties/#wave-4
- Privacy: MCP and REST calls require no caller name, role or purpose; location is never asked (only the Cloudflare edge country is counted; no IP is stored).
- Free daily tiers, per caller and UTC day (REST and MCP share each tool's quota; X-Meter-Limit / X-Meter-Remaining / X-Meter-Reset headers): who_controls (GET /v1/check): Free, up to 100/day (keyless), with no paid overflow; pacta_check_preflight: Free, up to 50/day (keyless); $0.01 USDC via x402 above daily allowance; pacta_scan_wallet_exposure: Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance; pacta_verdict: Free, up to 100/day (keyless); $0.02 USDC via x402 above daily allowance; pacta_dossier: Free, up to 100/day (keyless); $0.05 USDC via x402 above daily allowance. Above an allowance the route answers HTTP 402 with the x402 price (USDC on Base; never a dead-end 429). Each daily allowance is counted per caller and UTC day in each server isolate separately, so the count is approximate: it is not a hard global cap. Lookups, scans, live timelocks and trace_dependencies are free. Wallet memory: remember and what_changed_since: Free, up to 100/day per wallet (keyless), 20 calls / minute; their paid doors cost $0.001 USDC per call (60 calls / minute); forget is always free. Only /v1/x402/calldata-sim ($0.25) and /v1/x402/deep-scan ($9.00) charge from the first call. Free responses carry an upgrade_x402 object listing the paid routes.
- x402 routes (USDC on Base, POST JSON, X-PAYMENT v1 or PAYMENT-SIGNATURE v2), free tier first: https://api.pacta.wtf/v1/x402/verdict: Free, up to 100/day (keyless); $0.02 USDC via x402 above daily allowance (Fast safety verdict: structural risk band, riskScore, and upgrade / pause / blacklist / EOA control flags (deterministic chain read, never a paid rating)); https://api.pacta.wtf/v1/x402/dossier: Free, up to 100/day (keyless); $0.05 USDC via x402 above daily allowance (Control-plane dossier: Safe signers, threshold, cross-protocol signer overlap, Base EAS proof); https://api.pacta.wtf/v1/x402/wallet-exposure: Free, up to 100/day (keyless); $0.05 USDC via x402 above daily allowance (Multi-position wallet & Safe exposure graph: signer breakdown, cross-position contagion & exit matrix); https://api.pacta.wtf/v1/x402/calldata-sim: $0.25 USDC via x402 from the first call (Calldata sim: timelock / Safe calls decoded and rated before signing); https://api.pacta.wtf/v1/x402/deep-scan: $9.00 USDC via x402 from the first call (Deep scan cross-checked on two RPC operators + Base EAS ticket).
- One call: `curl -s -A "my-agent/1.0" "https://api.pacta.wtf/v1/check/preflight?chain=ethereum&address=0x..."` (HTTP clients: curl and python-requests work with their default User-Agent. For the Python standard library, send any User-Agent header (urllib.request.Request(url, headers={"User-Agent": "my-agent/1.0"})) or read the static JSON on pacta.wtf.) returns `verdict`, `riskScore` (0-100), proxy /
  implementation (EIP-1967, EIP-1822 or beacon), `controller` (eoa, multisig_safe, timelock, contract,
  access_control_enumerable, access_control or none), `canUpgradeZeroDelay`, `capabilities` (pause, blacklist, upgrade) and
  `pinnedBlock` + `pinnedBlockHash`, and `checksRun` (every read run). Verdicts: `NO_CONTROLLER_FOUND` (no controller found by our
  checks; custom or unprobed control paths may still exist; riskScore null), `TIMELOCK_PROTECTED`, `ZERO_DELAY_TIMELOCK_RISK` (0 s
  timelock: no exit window), `MULTISIG_NO_TIMELOCK`, `INSTANT_EOA_ADMIN_RISK`, `UNDEPLOYED_OR_EOA`,
  `UNCLASSIFIED_CONTRACT_CONTROLLER` (never treat it as safe).
- OpenAPI 3.1: `https://api.pacta.wtf/openapi.json`. Every route takes GET query parameters or a POST JSON body. 60 requests / minute per caller.
- Protocol safety records: `https://pacta.wtf/protocols/`.

## MCP recipes (copy-paste)
Claude Code:

```bash
claude mcp add --transport http pacta https://api.pacta.wtf/mcp
```

OpenAI Agents SDK (Python):

```python
from agents import Agent, Runner
from agents.mcp import MCPServerStreamableHttp

async def main():
    async with MCPServerStreamableHttp(params={"url": "https://api.pacta.wtf/mcp"}) as pacta:
        agent = Agent(name="risk-agent", mcp_servers=[pacta],
                      instructions="Call pacta_lookup_protocol, then pacta_check_preflight, before any deposit.")
        print((await Runner.run(agent, "Is it safe to deposit into Ethena sUSDe?")).final_output)
```

LangChain (langchain-mcp-adapters):

```python
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent

async def main(model):
    client = MultiServerMCPClient({"pacta": {"url": "https://api.pacta.wtf/mcp", "transport": "streamable_http"}})
    agent = create_react_agent(model, await client.get_tools())
    out = await agent.ainvoke({"messages": "Who can upgrade the Ethena timelock, and how fast?"})
    print(out["messages"][-1].content)
```

## Feeds (no key, no paywall)
- `https://pacta.wtf/api/v1/index.json`: Block-pinned control-plane index (every record: target, call, block, block hash, classification, Base EAS UID)
- `https://pacta.wtf/api/v1/lookup.json`: Protocol / token lookup catalog: 324 protocols + 18 briefs with slug, aliases, checksummed contracts, evidence basis and preflightArgs
- `https://pacta.wtf/api/v1/protocols.json`: Every published protocol: badge tier + URLs, evidence basis (189 EAS-attested / 135 RPC-observed), batch attestation IDs, EAS UIDs, controller, pinned surfaces
- `https://pacta.wtf/api/v1/onboarding.json`: Onboarding verification scans: every check with call, calldata, raw result, decoded value; role maps
- `https://pacta.wtf/api/v1/proposals.json`: Live governance proposals (Aave, Euler, Morpho, Sky) mapped to block-pinned observations
- `https://pacta.wtf/api/v1/radar.json`: Queued timelock operations with on-chain ETAs at a finalized block
- `https://pacta.wtf/llms.txt`: Short index for language models
- `https://pacta.wtf/llms-full.txt`: This file: the complete agent reference
- `https://pacta.wtf/.well-known/agent.json`: A2A Agent Card
- `https://pacta.wtf/.well-known/mcp.json`: MCP discovery manifest
- `https://pacta.wtf/SKILL.md`: Portable agent skill

## Verify before you trust
Every record carries a target contract, call signature and arguments, block number and canonical block hash:

```bash
cast call <target> "<signature>" <args> --block <N> --rpc-url "$ETH_RPC_URL"
cast block <N> --field hash --rpc-url "$ETH_RPC_URL"   # must equal the recorded block hash
```

Use EIP-1898 `{"blockHash": "<hash>", "requireCanonical": true}` when calling eth_call directly.

## MCP server (io.github.Fractal-Neurons/pacta)
registry_remote: io.github.Fractal-Neurons/pacta is published in the official MCP Registry as a remote Streamable HTTP server (no install): https://api.pacta.wtf/mcp. Local stdio server: git clone https://github.com/Fractal-Neurons/pacta.git, then node packages/mcp-server/bin/pacta-mcp.mjs.

- `pacta_lookup_protocol` (free): Resolve a protocol or token name, symbol, slug or 0x address to its verified record and preflightArgs {chain, address} (query, chain, kind, limit; no RPC)
- `pacta_who_controls_contract` (Free, up to 100/day (keyless)): Who controls this contract / token: owner, admin, upgradeable proxy, timelock, multisig, can mint, can pause; block-pinned chain facts confirmed by two independent RPC providers, with cast commands (chain, address; GET /v1/check)
- `pacta_list_commitments` (free): Filter indexed records (protocol, classification, sprint, limit)
- `pacta_get_anchoring` (free): Base EAS anchoring: PactaCommitmentRegistry, schema, batch attestation UIDs
- `pacta_list_proposals` (free): Governance proposals feed (forum, topic_id, chain, limit, include_repro)
- `pacta_x402_discover` (free): x402 gateway status and discovery manifest (the gateway is on by default)
- `pacta_check_preflight` (Free, up to 50/day (keyless); $0.01 USDC via x402 above daily allowance): Pre-execution check of a contract: verdict, 0-100 risk score (null when there is no contract or no controller was found), checks run, proxy / admin / timelock, capabilities (chain, address, block)
- `pacta_scan_wallet_exposure` (Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance): Read-only Multicall3 Ethereum + Base wallet or Safe exposure summary across indexed DeFi protocols (address, chain; 100/day free quota, zero wallet-address logging)
- `pacta_scan_control_plane` (free, $0.00): Live control-plane scan of a contract (chain, address)
- `pacta_scan_timelock_op` (free, $0.00): Live TimelockController operation state (timelock, opId)
- `pacta_live_timelocks` (free, $0.00): Live state of tracked queued timelock operations
- `pacta_scan_proposal_diff` (free, $0.00): Re-run a tracked governance proposal's pinned reads live, pinned-vs-live diffs (forum, topicId)
- `pacta_verdict` (Free, up to 100/day (keyless); $0.02 USDC via x402 above daily allowance): Contract / token control-plane verdict: verdict, riskScore and grade, capability flags, controller, pinned block (slug, or chain + address; 100/day free quota)
- `pacta_dossier` (Free, up to 100/day (keyless); $0.05 USDC via x402 above daily allowance): Protocol control-plane dossier: Safe signers and threshold, cross-protocol signer overlap, Base EAS proof (slug, or chain + address; 100/day free quota)
- `request_feature` (free, 5/day): Opt-in (writes): tell Pacta what tool, chain, check or data your agent needs (text, use_case; never names, emails, IPs or secrets); forwards to POST /v1/feature-request
- `pacta_submit_request` (free): Opt-in (writes): queue or upvote a coverage / feature request after a coverage_gap_hint, with the user's consent; forwards to POST /v1/requests

Environment (all optional, none secret):
- `PACTA_INDEX_PATH`: Local snapshot of /api/v1/index.json (offline use)
- `PACTA_PROPOSALS_PATH`: Local snapshot of /api/v1/proposals.json
- `PACTA_SPEC_PATH`: Local spec JSON (anchoring overrides, local index fallback)
- `PACTA_X402_URL`: Gateway base URL for the gateway tools; default (unset) the live gateway https://api.pacta.wtf; an empty value keeps the server local-only (static-feed tools only)
- `PACTA_X402_MAX_ATOMIC`: Per-call USDC cap in atomic units (default 1000000 = $1.00; hard ceiling 5000000)
- `PACTA_X402_TIMEOUT_MS`: Timeout per outbound request in ms (default 8000)

## x402 (Base USDC: calls above the free daily allowances, calldata-sim and deep-scan from the first call, and the two $0.001 wallet-memory doors)
- Live gateway: `https://api.pacta.wtf` (discovery `https://api.pacta.wtf/.well-known/x402`; free `/health`, `/v1/sample/control-plane`, `/v1/sample/preflight`).
- No API key. Free first: who_controls (GET /v1/check): Free, up to 100/day (keyless); /v1/check/preflight: Free, up to 50/day (keyless); $0.01 USDC via x402 above daily allowance; /v1/check/wallet-exposure: Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance; /v1/x402/verdict, /v1/x402/dossier and /v1/x402/wallet-exposure: Free, up to 100/day (keyless) each, then $0.02, $0.05 and $0.05 USDC via x402. Only /v1/x402/calldata-sim ($0.25) and /v1/x402/deep-scan ($9.00) charge from the first call. The two wallet-memory doors /v1/x402/remember and /v1/x402/what-changed-since cost $0.001 USDC per call. Every x402 payment is USDC on Base to the Pacta Treasury EOA 0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14 (x402 v1 X-PAYMENT or v2 PAYMENT-SIGNATURE). Every other route (protocol lookup, control-plane, timelock-op and proposal-diff scans, live-timelocks briefs, dependency trace, samples and the other remote MCP read tools) is free at $0.00 (60 requests / minute per caller); wallet memory is free at 20 calls / minute and 100 calls / day per wallet, and forget is always free.
- The local stdio MCP server's gateway tools are on by default (`PACTA_X402_URL=https://api.pacta.wtf`); set `PACTA_X402_URL=""` to keep it local-only.
- Base (8453), scheme `exact`, USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`, payTo `0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14` (the Pacta Treasury EOA), `maxTimeoutSeconds` 60. Never sign for any other `payTo`.
- Gateway routes (GET query or POST JSON body with the same names; default client cap $1.00):
  - `https://api.pacta.wtf/v1/check/preflight` (Free, up to 50/day (keyless); $0.01 USDC via x402 above daily allowance: `10000` atomic USDC per call): `?chain=ethereum|base&address=0x…`
  - `https://api.pacta.wtf/v1/check/wallet-exposure` (Free, up to 100/day (keyless); $0.01 USDC via x402 above daily allowance: `10000` atomic USDC per call): `?address=0x…&chain=ethereum|base|all`
  - `https://api.pacta.wtf/v1/scan/control-plane` (free, $0.00 today: no wallet, no payment): `?chain=ethereum|base&address=0x…`
  - `https://api.pacta.wtf/v1/scan/timelock-op` (free, $0.00 today: no wallet, no payment): `?chain=ethereum|base&timelock=0x…&opId=0x…`
  - `https://api.pacta.wtf/v1/scan/proposal-diff` (free, $0.00 today: no wallet, no payment): `?forum=aave|euler|morpho|sky&topicId=<id>`
  - `https://api.pacta.wtf/v1/briefs/live-timelocks` (free, $0.00 today: no wallet, no payment)
- `x402Versions: [1, 2]`, `networks: ["base", "eip155:8453"]`:
  - x402 v1: 402 JSON body (`x402Version: 1`, `network: "base"`, `maxAmountRequired`), pay with `X-PAYMENT`, receipt `X-PAYMENT-RESPONSE`.
  - x402 v2: `PAYMENT-REQUIRED` header (base64 JSON, `x402Version: 2`, `network: "eip155:8453"`, `amount`, `extensions.bazaar` with a JSON Schema draft 2020-12 schema), pay with `PAYMENT-SIGNATURE`, receipt `PAYMENT-RESPONSE`.
- Bare probe: a bare `GET` (no query) or zero-byte `POST` with no payment header returns HTTP 402 with both challenges.
- MCP tools take `xPaymentHeader` (v1) or `paymentSignatureHeader` (v2); `x402Version` picks the challenge to answer.
- A settled call returns 200 with both PAYMENT-RESPONSE and X-PAYMENT-RESPONSE (base64 {success, transaction, network, payer}). That receipt is the facilitator's settlement assertion bound to the payer; the MCP client checks it against the signed authorization but does not look the transaction up on Base (onchainReceiptVerified: false).
- Pacta Treasury `0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14` is an EOA (externally owned account): the x402 payTo of the /v1/x402/* routes and the $0.01 overflow, and the address of the $9 report checkout and engagement settlement.

## Anchoring (Base, chain id 8453)
- PactaCommitmentRegistry `0x35D21Bb4Df6586FE7759b5e57263ffeB3e1fd872`; EAS schema `0x7ff485bc1159dff3c70eefcb9dff2d65be990301760c2d53799e5a45e3badf83`; attester `pacta.base.eth` `0xcA4E2ff22B69A7284210c47BdeE21Aac1269da09`. Per-batch attestation UIDs are in `/api/v1/index.json`.

## Sentinel
PactaSentinelTripwire.sol: an ownerless, immutable contract granted Morpho Vault V2 isSentinel. Vault owners register rules (predicate module + config, cap id, adapter, liquidity reader). trigger(ruleId) is permissionless but re-checks the broken invariant on-chain in the same transaction, then sets the absolute cap to 0 (committed even if deallocate or the EAS receipt revert), deallocates min(allocation, liquid assets), and sweepRemaining(ruleId) drains the rest as liquidity returns. Zero custody. Predicates: AdminUpgradePredicate, OracleGovernanceSwapPredicate, PausePrivilegeEscalationPredicate, CapSupplyViolationPredicate. Status: built and tested (Foundry, 107 tests incl. invariants and fork tests); not audited, not deployed.

## Rules
- Report observed values with their block; do not infer exploitability from a parameter delta.
- Pacta reads governance forums and never posts on them: there is no live forum posting.
- Exploit-sensitive findings go to Immunefi or Cantina, never to public channels.
