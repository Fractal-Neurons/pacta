---
name: pacta-protocol-commitments
description: Inspect block-pinned EVM DeFi contract control planes, Gnosis Safe multisig quorums, timelock delays, multi-hop collateral/oracle dependencies, and governance proposals on Ethereum and Base via Pacta's 100/day free keyless MCP & REST gateway, static JSON feeds, and Base USDC x402 routes.
version: "0.1.9"
homepage: https://pacta.wtf/
---

# Pacta by Fractal Neurons — Agent Skill (`io.github.Fractal-Neurons/pacta`)

Disambiguation: Pacta, by Fractal Neurons (`https://pacta.wtf`, `pacta.base.eth`, `io.github.Fractal-Neurons/pacta`) is the EVM DeFi control-plane, Gnosis Safe multisig, timelock, and dependency inspection registry — unrelated to `pactaprotocol.org` (commercial escrow) or RMI PACTA (climate assessment).

## Scope & Feeds (Zero Key, Zero Account)
- Coverage: 324 DeFi protocols on Ethereum Mainnet and Base Mainnet (189 Base-EAS-attested with documentation comparisons + 135 RPC-observed) and 18 governance & timelock briefs.
- Static machine-readable JSON feeds (`$0.00`, CDN-served, no rate key):
  - `https://pacta.wtf/api/v1/index.json`: block-pinned control-plane check records (`aligned_baseline`, `parameter_delta`, `protective_delta`) and Base EAS batch attestation UIDs.
  - `https://pacta.wtf/api/v1/rpc-pinned.json`: 171 RPC-pinned control-plane records on Ethereum and Base (`documentation_comparison`: 135 `"not_assessed"`, 36 `"compared"` with the protocol's documentation).
  - `https://pacta.wtf/api/v1/protocols.json` & `https://pacta.wtf/api/v1/scorecards.json`: protocol-level rollups (`Aligned`, `Delta`, `Protective`, `Unresolved`, `Observed`).
  - `https://pacta.wtf/protocols/<slug>.json`: per-protocol static JSON record for direct single-slug agent fetches without downloading the full index.
  - `https://pacta.wtf/api/v1/lookup.json`: name, token symbol, slug, and `0x` address lookup catalog (`324` protocols + `18` briefs).
  - `https://pacta.wtf/api/v1/proposals.json`: live Aave, Euler, Morpho, and Sky governance proposals mapped to pinned control-plane observations.
  - `https://pacta.wtf/api/v1/onboarding.json`: block-pinned collateral onboarding diligence briefs.
  - `https://pacta.wtf/api/v1/radar.json`: queued `TimelockController` operations and execution ETAs.
  - `https://pacta.wtf/request/resolutions.json` (`https://pacta.wtf/api/v1/request-resolutions.json`): machine-readable log of resolved external coverage and re-check requests.
  - `https://pacta.wtf/llms-full.txt`: single-file plain-text reference corpus.
  - `https://pacta.wtf/.well-known/agent.json`: A2A Agent Card.
  - `https://pacta.wtf/.well-known/mcp.json`: MCP discovery manifest.
- Bounties: active verification waves, open slots, and current submission rules are published at https://pacta.wtf/bounties/

## Check On-Chain Yourself
Every record carries its target contract, call signature, arguments, block number, and canonical block hash:

```bash
cast call <target> "<signature>" <args> --block <N> --rpc-url "$ETH_RPC_URL"
cast block <N> --field hash --rpc-url "$ETH_RPC_URL"   # must equal the recorded block hash
```

Use EIP-1898 `{"blockHash": "<hash>", "requireCanonical": true}` when calling `eth_call` directly.

## MCP Server (`io.github.Fractal-Neurons/pacta`)
registry_remote: io.github.Fractal-Neurons/pacta is published in the official MCP Registry as a remote Streamable HTTP server (no install): https://api.pacta.wtf/mcp. Local stdio server: git clone https://github.com/Fractal-Neurons/pacta.git, then node packages/mcp-server/bin/pacta-mcp.mjs.

11 core tools (`10` read-only inspection tools + `1` opt-in request tool; legacy tool names remain accepted as aliases on `tools/call`):
- `pacta_lookup_protocol` (free, `$0.00`, 0 RPC): resolve a protocol or token name, symbol, slug, or `0x` address to Pacta's block-pinned record and `{chain, address}` inputs.
- `pacta_inspect_controls` (free: 100 calls/day keyless; `GET /v1/check`; aliases `who_controls`, `pacta_who_controls_contract`): raw block-pinned proxy, owner, Gnosis Safe multisig signers & Safe threshold, timelock delay, mint/pause selectors, and Foundry `cast` commands across 2 independent RPCs (no opinion or score).
- `pacta_trace_dependencies` (free: 100 calls/day keyless; `GET /v1/trace-dependencies`; alias `trace_dependencies`): multi-hop dependency graph (`depth 1..3`) of collateral tokens, minters, price oracles, and bridge verifiers.
- `pacta_get_verdict` (free: 100 calls/day keyless, then `$0.02` Base USDC via x402; aliases `pacta_verdict`, `pacta_check_preflight`): deterministic pre-execution control-plane verdict, `0-100` `riskScore`, `A-F` grade, capability flags, and controller summary at one pinned block.
- `pacta_get_dossier` (free: 100 calls/day keyless, then `$0.05` Base USDC via x402; alias `pacta_dossier`): protocol-wide Gnosis Safe signers & Safe threshold, cross-protocol Safe signer overlap, documented-vs-observed `Aligned`/`Delta` comparison, and Base EAS attestation UIDs.
- `pacta_scan_wallet_exposure` (free: 100 calls/day keyless, then `$0.01` on `/v1/check/wallet-exposure` or `$0.05` on `/v1/x402/wallet-exposure`): read-only Multicall3 + Gnosis Safe account portfolio scan across 324 Ethereum & Base DeFi protocols (0 wallet-address logging).
- `pacta_get_live_timelocks` (free, `$0.00`; alias `pacta_live_timelocks`): queued and ready operations across tracked `TimelockController` contracts with live ETAs.
- `pacta_inspect_timelock_op` (free: 100 calls/day keyless, then `$0.01` Base USDC via x402; alias `pacta_scan_timelock_op`): pinned-block OpenZeppelin `TimelockController` state (`pending`, `ready`, `done`) and minimum delay for `{timelock, opId}`.
- `pacta_diff_proposal` (free: 100 calls/day keyless, then `$0.01` Base USDC via x402; alias `pacta_scan_proposal_diff`): re-run a tracked Aave, Euler, Morpho, or Sky governance proposal's pinned chain reads live and return diffs.
- `pacta_list_commitments` (free, `$0.00`, static feed): filter `/api/v1/index.json` records and Base EAS batch attestation UIDs offline (`pacta_list_proposals`, `pacta_get_anchoring`, and `pacta_x402_discover` also remain callable on `tools/call`).
- `pacta_submit_request` (free, 5/hour, opt-in write tool; alias `request_feature`): ask the user first, then queue or upvote a missing protocol, chain, check surface, discrepancy, or MCP/API feature (`POST /v1/requests`; never opens a public GitHub issue; never send secrets, personal data, or IP literals).

Environment (local stdio server only; all optional, none secret):
- `PACTA_X402_URL`: gateway base URL (default `https://api.pacta.wtf`; empty `""` keeps the stdio server local-only).
- `PACTA_X402_MAX_ATOMIC`: per-call Base USDC ceiling in atomic units (default `1000000` = `$1.00`; hard ceiling `5000000`).
- `PACTA_X402_TIMEOUT_MS`: outbound HTTP timeout in milliseconds (default `8000`).
- `PACTA_INDEX_PATH`: local file path override for `/api/v1/index.json`.
- `PACTA_PROPOSALS_PATH`: local file path override for `/api/v1/proposals.json`.
- `PACTA_SPEC_PATH`: local spec JSON override for offline anchoring metadata.

## x402 & Free Daily Tier (`https://api.pacta.wtf`)
- Live gateway: `https://api.pacta.wtf` (discovery `https://api.pacta.wtf/.well-known/x402`; OpenAPI 3.1 `https://api.pacta.wtf/openapi.json`; free `/health`, `/v1/sample/control-plane`, `/v1/sample/preflight`).
- Privacy: MCP and REST calls require no API key, no account, and no caller identity metadata; location is never requested (only the aggregate Cloudflare edge country is counted; no IP is stored).
- Free keyless daily tier (per caller per UTC day, `X-Meter-Limit` / `X-Meter-Remaining` / `X-Meter-Reset` headers): `GET /v1/check`, `GET /v1/trace-dependencies`, `/v1/check/preflight`, `/v1/check/wallet-exposure`, `/v1/check/verdict`, `/v1/check/dossier`, `/v1/scan/control-plane`, `/v1/scan/timelock-op`, and `/v1/scan/proposal-diff` each include up to 100 free calls/day (no key, no wallet). Only `/v1/x402/calldata-sim` (`$0.25`) and `/v1/x402/deep-scan` (`$9.00`) charge from the first call.
- The local stdio MCP server enables gateway tools by default (`PACTA_X402_URL=https://api.pacta.wtf`); set `PACTA_X402_URL=""` for offline static feeds only.
- Base (`8453`), scheme `exact`, Base USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`, `maxTimeoutSeconds` `60`. Pacta Treasury `0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14` is an EOA (externally owned account): the `payTo` of every `/v1/x402/*` route and `$0.01` overflow. Never sign for any other `payTo`.
- Gateway routes (`GET` query or `POST` JSON body; default stdio client cap `$1.00`):
  - `https://api.pacta.wtf/v1/check/preflight` (Free, up to 100/day keyless; `$0.01` USDC via x402 above daily allowance: `10000` atomic USDC): `?chain=ethereum|base&address=0x…`
  - `https://api.pacta.wtf/v1/check/wallet-exposure` (Free, up to 100/day keyless; `$0.01` USDC via x402 above daily allowance: `10000` atomic USDC): `?address=0x…&chain=ethereum|base|all`
  - `https://api.pacta.wtf/v1/x402/verdict` (`$0.02` = `20000` atomic USDC; free keyless door `GET /v1/check/verdict`, 100/day)
  - `https://api.pacta.wtf/v1/x402/dossier` (`$0.05` = `50000` atomic USDC; free keyless door `GET /v1/check/dossier`, 100/day)
  - `https://api.pacta.wtf/v1/x402/wallet-exposure` (`$0.05` = `50000` atomic USDC; free keyless door `POST /v1/check/wallet-exposure`, 100/day)
  - `https://api.pacta.wtf/v1/x402/calldata-sim` (`$0.25` = `250000` atomic USDC from first call)
  - `https://api.pacta.wtf/v1/x402/deep-scan` (`$9.00` = `9000000` atomic USDC from first call)
  - `https://api.pacta.wtf/v1/scan/control-plane` (tool `pacta_scan_control_plane`), `/v1/scan/timelock-op`, `/v1/scan/proposal-diff` (Free, up to 100/day keyless per route, REST and MCP together; `$0.01` USDC via x402 above daily allowance: `10000` atomic USDC)
  - `https://api.pacta.wtf/v1/briefs/live-timelocks` (`$0.00` free, 60 req/min)
- `x402Versions: [1, 2]`, `networks: ["base", "eip155:8453"]`:
  - x402 v1: `402` JSON body (`x402Version: 1`, `network: "base"`, `maxAmountRequired`), pay with `X-PAYMENT`, receipt `X-PAYMENT-RESPONSE`.
  - x402 v2: `PAYMENT-REQUIRED` header (base64 JSON, `x402Version: 2`, `network: "eip155:8453"`, `amount`, `extensions.bazaar`), pay with `PAYMENT-SIGNATURE`, receipt `PAYMENT-RESPONSE`.
- MCP tools accept optional `xPaymentHeader` (v1) or `paymentSignatureHeader` (v2) when paying above quota; the local stdio client checks the facilitator receipt header against the signed authorization without looking the transaction up on Base, while the live gateway enforces `eth_getTransactionReceipt` (`status 0x1` + canonical Base USDC `Transfer`) before returning paid data.

## Anchoring (Base Mainnet, Chain ID 8453)
- `PactaCommitmentRegistry` `0x35D21Bb4Df6586FE7759b5e57263ffeB3e1fd872`; EAS schema `0x7ff485bc1159dff3c70eefcb9dff2d65be990301760c2d53799e5a45e3badf83`; attester `pacta.base.eth` `0xcA4E2ff22B69A7284210c47BdeE21Aac1269da09`. Per-batch attestation UIDs are in `/api/v1/index.json`.

## Sentinel
`PactaSentinelTripwire.sol`: an ownerless, immutable contract granted Morpho Vault V2 `isSentinel`. Vault owners register rules (predicate module + config, cap id, adapter, liquidity reader). `trigger(ruleId)` is permissionless and re-checks the broken invariant on-chain in the same transaction, sets the absolute cap to 0, deallocates `min(allocation, liquid assets)`, and `sweepRemaining(ruleId)` drains the rest as liquidity returns. Zero custody. Status: built and tested (Foundry, 107 tests incl. invariants and fork tests); not audited, not deployed.

## Rules
- Report observed values with their block; do not infer exploitability from a parameter delta.
- Pacta reads governance forums and never posts on them: there is no live forum posting.
- Exploit-sensitive findings go to Immunefi or Cantina, never to public channels.
