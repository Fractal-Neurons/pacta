<img src="https://pacta.wtf/logo.svg" alt="Pacta" width="48" height="48" align="left">

# Pacta MCP server (`io.github.Fractal-Neurons/pacta`)
<br clear="left">

Block-pinned on-chain control-plane and dependency facts for AI agents operating on Ethereum and Base. Check who can upgrade, pause, mint, or change a smart contract (EIP-1967/beacon/UUPS proxy, owner, Gnosis Safe multisig signers & Safe threshold, TimelockController delay), trace what a vault or lending market depends on (collateral tokens, minters, price oracles, bridge verifiers), and monitor queued timelock operations. Every answer cites the contract address and canonical block hash. No API key, no account.

Zero-dependency Node.js MCP stdio server (`v0.1.9`) and Streamable HTTP client surface for [Pacta, by Fractal Neurons](https://pacta.wtf/) (`pacta.base.eth`), covering **324 DeFi protocols on Ethereum & Base** (`189` Base-EAS-attested with documentation comparisons + `135` RPC-observed) and `18` governance & timelock briefs. Live gateway tools default to `https://api.pacta.wtf` (`PACTA_X402_URL=""` keeps the stdio server local-only on static feeds).

Both the hosted Streamable HTTP endpoint (`https://api.pacta.wtf/mcp`) and this local stdio server advertise the same **11 core DeFi tools** (`10` read-only inspection tools + `1` opt-in coverage/feature request tool) using consistent `pacta_<verb>_<noun>` naming, while retaining **all legacy tool names** (`who_controls`, `trace_dependencies`, `pacta_who_controls_contract`, `pacta_check_preflight`, `pacta_verdict`, `pacta_dossier`, `pacta_scan_control_plane`, `pacta_live_timelocks`, `pacta_scan_timelock_op`, `pacta_scan_proposal_diff`, `pacta_list_proposals`, `pacta_get_anchoring`, `pacta_x402_discover`, `request_feature`) as backward-compatible aliases in `tools/call`. Every inspection tool carries `readOnlyHint: true`, `destructiveHint: false`, `openWorldHint: false`, and `_meta` (`resultType`, `ttlMs`, `cacheScope`).

This package is stdio-only and never opens a listening socket. Nothing is published on npm: run it from a clone (`git clone https://github.com/Fractal-Neurons/pacta.git`, then `node packages/mcp-server/bin/pacta-mcp.mjs`), or connect with zero install to `https://api.pacta.wtf/mcp`, which is registered in the official MCP Registry as `io.github.Fractal-Neurons/pacta` (Streamable HTTP, published from `server.remote.json`).

## Fastest: Hosted Remote MCP (Zero Install)

```bash
claude mcp add --transport http pacta https://api.pacta.wtf/mcp
```

```json
{ "mcpServers": { "pacta": { "url": "https://api.pacta.wtf/mcp" } } }
```

Or query REST / static JSON feeds directly:
- Live single-contract check (`100/day` free keyless): `curl -s "https://api.pacta.wtf/v1/check?chain=ethereum&address=0x…"`
- Multi-hop dependency trace (`100/day` free keyless): `curl -s "https://api.pacta.wtf/v1/trace-dependencies?chain=ethereum&address=0x…&depth=2"`
- Static per-protocol JSON (`$0.00`, CDN): `https://pacta.wtf/protocols/<slug>.json` (full rollups at `https://pacta.wtf/api/v1/protocols.json` & `https://pacta.wtf/api/v1/scorecards.json`)
- Static resolved-requests feed (`$0.00`, CDN): `https://pacta.wtf/request/resolutions.json` (`https://pacta.wtf/api/v1/request-resolutions.json`)
- OpenAPI 3.1 specification: `https://api.pacta.wtf/openapi.json`

## Usage (Local Stdio Clone)

```bash
git clone https://github.com/Fractal-Neurons/pacta.git
```

```json
{
  "mcpServers": {
    "pacta": {
      "command": "node",
      "args": ["/path/to/pacta/packages/mcp-server/bin/pacta-mcp.mjs"],
      "env": { "PACTA_X402_URL": "https://api.pacta.wtf" }
    }
  }
}
```

## Core Tools (`tools/list` — 11 Tools)

1. **`pacta_lookup_protocol`** (`readOnlyHint: true`, `$0.00` free, 0 RPC): Resolve a DeFi protocol or token name, symbol, slug, or `0x` address (`Aave`, `Ethena`, `USDe`, `Moonwell`, …) to Pacta's block-pinned record (`324` protocols + `18` briefs) and `{chain, address}` inputs. Call first when you only have a name or symbol; skip if you already have `{chain, address}`.
2. **`pacta_inspect_controls`** (`readOnlyHint: true`, `100/day` free keyless; `GET /v1/check`; aliases `who_controls`, `pacta_who_controls_contract`): Raw block-pinned chain facts for `{chain, address}` confirmed across two independent RPC providers — EIP-1967/beacon/UUPS proxy & implementation, owner/admin, Gnosis Safe multisig signers & Safe threshold, `TimelockController` delay, mint/pause selectors, and Foundry `cast` reproduction commands. Never guesses or assigns a score.
3. **`pacta_trace_dependencies`** (`readOnlyHint: true`, `100/day` free keyless; `GET /v1/trace-dependencies`; alias `trace_dependencies`): Multi-hop dependency graph (`depth 1..3`) of an Ethereum or Base vault, lending market, or token — collateral tokens, minters, price oracles, and bridge verifiers, each link citing its contract and pinned block.
4. **`pacta_get_verdict`** (`readOnlyHint: true`, `100/day` free keyless, then `$0.02` Base USDC via x402; aliases `pacta_verdict`, `pacta_check_preflight`): Deterministic pre-execution control-plane verdict (`TIMELOCK_PROTECTED`, `MULTISIG_NO_TIMELOCK`, `ZERO_DELAY_TIMELOCK_RISK`, `INSTANT_EOA_ADMIN_RISK`, `IMMUTABLE_NO_ADMIN`, `NO_CONTROLLER_FOUND`), `0-100` `riskScore`, `A-F` grade, capability flags, and controller summary at one pinned block.
5. **`pacta_get_dossier`** (`readOnlyHint: true`, `100/day` free keyless, then `$0.05` Base USDC via x402; alias `pacta_dossier`): Machine-readable protocol dossier (`slug` or `{chain, address}`) — Gnosis Safe signers & Safe threshold, Safe signers shared across indexed protocols at the same block, documented-vs-observed `Aligned`/`Delta` breakdown, and Base EAS attestation UIDs.
6. **`pacta_scan_wallet_exposure`** (`readOnlyHint: true`, `100/day` free keyless, then `$0.01` on `/v1/check/wallet-exposure` or `$0.05` on `/v1/x402/wallet-exposure`): Read-only Multicall3 `balanceOf` + Gnosis Safe account custody scan across `324` indexed Ethereum & Base protocols, returning portfolio `riskScore`, shortest timelock exit window vs Safe threshold signing latency, and `Delta` warnings (`0` wallet-address logging).
7. **`pacta_get_live_timelocks`** (`readOnlyHint: true`, `$0.00` free; alias `pacta_live_timelocks`): Queued and ready governance operations across tracked `TimelockController` contracts with live execution ETAs.
8. **`pacta_inspect_timelock_op`** (`readOnlyHint: true`, `100/day` free keyless, then `$0.01` Base USDC via x402; alias `pacta_scan_timelock_op`): Block-pinned OpenZeppelin `TimelockController` operation state (`pending`, `ready`, `done`) and minimum delay for `{timelock, opId}`.
9. **`pacta_diff_proposal`** (`readOnlyHint: true`, `100/day` free keyless, then `$0.01` Base USDC via x402; alias `pacta_scan_proposal_diff`): Re-run live chain reads for a tracked Aave, Euler, Morpho, or Sky governance forum proposal (`proposals.json`) and return pinned-vs-live diffs.
10. **`pacta_list_commitments`** (`readOnlyHint: true`, `$0.00` free static feed): Filter `/api/v1/index.json` block-pinned control-plane records and Base EAS batch attestation UIDs offline (`protocol`, `classification`, `sprint`, `limit`). Static helper aliases `pacta_list_proposals`, `pacta_get_anchoring`, and `pacta_x402_discover` also remain callable in `tools/call`.
11. **`pacta_submit_request`** (`readOnlyHint: false`, `$0.00` free, 5/hour; alias `request_feature`): Opt-in request intake (`POST /v1/requests`) — ask the user first before queuing or upvoting a missing protocol, chain, check surface, documentation/data discrepancy, or MCP/API feature. Never opens a public GitHub issue; refuses secret-shaped tokens, emails, and IP literals locally before network send (`contact_handle` only when explicitly requested by the user).

## Privacy & x402 Payment Guardrails

- **Zero key, zero caller survey:** No API key, account, or caller metadata field is requested or listed in any `inputSchema`. Location is never asked (the hosted Worker counts only the aggregate Cloudflare edge country and stores no IP addresses).
- **Optional x402 payment headers (`tools/call`):** Free calls within the `100/day` keyless allowance need no wallet or payment arguments. Above quota (or on `/v1/x402/*` paid routes), gateway tools accept `xPaymentHeader` (`x402Version: 1`, `X-PAYMENT` on `base`) or `paymentSignatureHeader` (`x402Version: 2`, `PAYMENT-SIGNATURE` on `eip155:8453`).
- **Strict client challenge & receipt pins (`src/x402.mjs`):**
  - Network Base (`8453`), asset Base USDC `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913`, EIP-712 domain `USD Coin` / `2`.
  - Allowlisted `payTo` EOAs only: `0xcA4E2ff22B69A7284210c47BdeE21Aac1269da09` (`pacta.base.eth` attester EOA) and `0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14` (Pacta Treasury EOA, an externally owned account). Any other `payTo`, asset, origin, or amount over `PACTA_X402_MAX_ATOMIC` fails closed with `rejected_challenge`.

## Environment Variables

| Variable | Default | Meaning |
| --- | --- | --- |
| `PACTA_X402_URL` | `https://api.pacta.wtf` | Gateway base URL for live tools (`""` keeps the stdio server local-only on static feeds). |
| `PACTA_X402_MAX_ATOMIC` | `1000000` (`$1.00`) | Per-call Base USDC cap in 6-decimal atomic units (hard ceiling `5000000` = `$5.00`). |
| `PACTA_X402_TIMEOUT_MS` | `8000` | Outbound HTTP timeout in milliseconds. |
| `PACTA_INDEX_PATH` | unset | Local snapshot path override for `/api/v1/index.json`. |
| `PACTA_PROPOSALS_PATH` | unset | Local snapshot path override for `/api/v1/proposals.json`. |
| `PACTA_SPEC_PATH` | unset | Local spec JSON override for offline anchoring metadata. |

## Contact & Source
- Repository: `https://github.com/Fractal-Neurons/pacta` (MIT) · Website: `https://pacta.wtf/` · Contact: `pacta@dri.network`
