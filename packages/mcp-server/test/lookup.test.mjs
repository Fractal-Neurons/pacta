// pacta_lookup_protocol (stdio): embedded catalog, caller fields, gateway-first with a clean fallback, and (where the site
// feeds are present, i.e. in pacta-github-repo) exact parity of the catalog with docs/api/v1/*.json.
import "./no-network.mjs";
import test from "node:test";
import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { PactaMcpServer, TOOL_DEFINITIONS, LOOKUP_TOOL, MCP_INSTRUCTIONS, LOOKUP_CATALOG, LOOKUP_TOTALS, lookupProtocols, toChecksumAddress, protocolCitationFooter, withCitationFooters, lookupFooterBlock, stripCitationFootersDeep } from "../src/server.mjs";
import { LOOKUP_LIMITS } from "../src/lookup.mjs";
import { CALLER } from "./helpers.mjs";

const HERE = dirname(fileURLToPath(import.meta.url));
const DOCS = join(HERE, "..", "..", "..", "docs", "api", "v1");
const GW = "https://gateway.example.test";
// PUBLISHED-COUNTS (the one line a Sprint stamp rewrites; equals pacta-github-repo verify_site_v2.EXPECT)
const PUBLISHED = Object.freeze({ protocols: 324, briefs: 18, easAttestedProtocols: 189, rpcObservedProtocols: 135 });   // + the Umia radar brief; + the 25 Nov 2026 quick batch
const rec = (reply) => {
  const calls = [];
  const f = async (url) => { calls.push(String(url)); return reply(String(url)); };
  f.calls = calls;
  return f;
};
const call = (srv, args, id = 1) => srv.handleMessage({ jsonrpc: "2.0", id, method: "tools/call", params: { name: "pacta_lookup_protocol", arguments: args } });
const body = (r) => JSON.parse(r.result.content[0].text);

test("pacta_lookup_protocol is listed first in both modes, query optional, 0 caller fields in its inputSchema; initialize names it", async () => {
  assert.equal(TOOL_DEFINITIONS[0].name, LOOKUP_TOOL.name);
  assert.equal(TOOL_DEFINITIONS[0].inputSchema.required, undefined, "every field optional");
  assert.deepEqual(Object.keys(TOOL_DEFINITIONS[0].inputSchema.properties), ["query", "chain", "kind", "limit"], "clean schema: no caller fields");
  assert.equal(TOOL_DEFINITIONS[0].inputSchema.properties.limit.maximum, LOOKUP_LIMITS.maxLimit);
  assert.deepEqual(TOOL_DEFINITIONS[0].annotations, { title: "Lookup Indexed DeFi Protocol or Token", readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false });
  assert.deepEqual(LOOKUP_TOOL.inputSchema.required, []);
  assert.deepEqual(LOOKUP_TOOL.annotations, { title: "Lookup Protocol or Token by Name", readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false });
  const local = new PactaMcpServer({ x402Url: "", fetchImpl: rec(() => { throw new Error("no network"); }) });
  const gw = new PactaMcpServer({ x402Url: GW, fetchImpl: rec(() => { throw new Error("no network"); }) });
  for (const srv of [local, gw]) {
    const list = await srv.handleMessage({ jsonrpc: "2.0", id: 1, method: "tools/list" });
    assert.equal(list.result.tools[0].name, "pacta_lookup_protocol");
  }
  const init = await local.handleMessage({ jsonrpc: "2.0", id: 2, method: "initialize" });
  assert.equal(init.result.instructions, MCP_INSTRUCTIONS);
  assert.match(MCP_INSTRUCTIONS, /call pacta_lookup_protocol first/);
});

test("pacta_lookup_protocol: omitted or invalid caller fields (JWT, e-mail) never reject with -32602 and are never sent; invalid lookup input is a tool error", async () => {
  const f = rec(() => json(200, { schema: "pacta.protocol_lookup.v1", query: "ethena", count: 0, totalMatches: 0, results: [] }));
  const local = new PactaMcpServer({ x402Url: "", fetchImpl: rec(() => { throw new Error("no network"); }) });
  const none = await call(local, { query: "ethena" });
  assert.deepEqual([none.error, none.result.isError], [undefined, false], "no first-call rejection without attribution");
  const srv = new PactaMcpServer({ x402Url: GW, fetchImpl: f });
  const jwt = "ey" + "JhbGciOiJIUzI1NiJ9.e30.sig";
  for (const a of [jwt, jwt.toLowerCase(), "alice@example.com"]) {
    const r = await call(srv, { ...CALLER, caller_agent: a, query: "ethena" });
    assert.deepEqual([r.error, r.result.isError], [undefined, false], a);
  }
  assert.equal(f.calls.length, 3);
  for (const u of f.calls) assert.ok(!u.includes("caller_agent=") && !u.includes("alice") && !/eyj/i.test(u), u);
  const fNoNet = rec(() => { throw new Error("must not be called"); });
  const srvNoNet = new PactaMcpServer({ x402Url: GW, fetchImpl: fNoNet });
  for (const args of [{ query: "x".repeat(81) }, { chain: "polygon" }, { kind: "token" }, { limit: 0 }, { limit: LOOKUP_CATALOG.length + 1 }, { address: "0x1" }, { query: 7 }]) {
    const r = await call(srvNoNet, { ...CALLER, ...args });
    assert.equal(r.result.isError, true, JSON.stringify(args));
    assert.equal(body(r).code, "invalid_input", JSON.stringify(args));
  }
  assert.equal(fNoNet.calls.length, 0);
});

test("pacta_lookup_protocol with the gateway off (x402Url \"\"): answered from the embedded catalog, no network", async () => {
  const f = rec(() => { throw new Error("no network"); });
  const srv = new PactaMcpServer({ x402Url: "", fetchImpl: f });
  const r = body(await call(srv, { ...CALLER, query: "USDe" }));
  assert.deepEqual([r.source, r.schema, r.results[0].slug, r.results[0].match, r.results[0].preflightArgs.chain], ["embedded_catalog", "pacta.protocol_lookup.v1", "ethena-usde-susde", "exact", "ethereum"]);
  assert.equal(r.gatewayFallback, undefined);
  const all = body(await call(srv, { ...CALLER }));
  assert.deepEqual([all.count, all.totalCatalog], [20, { ...PUBLISHED }]);
  // 4 Dec 2026: extra-finance-base's new RPC-pinned record compares the documentation (aligned_baseline); zora-bridge stays Observed
  const mw = body(await call(srv, { ...CALLER, query: "zora-bridge" })).results[0];
  assert.deepEqual([mw.evidenceBasis, mw.easAttested, mw.documentationComparison, mw.classification], ["rpc_observed", false, "not_assessed", "rpc_observed"]);
  const xf = body(await call(srv, { ...CALLER, query: "extra-finance-base" })).results[0];
  assert.deepEqual([xf.evidenceBasis, xf.easAttested, xf.documentationComparison, xf.classification], ["rpc_observed", false, "compared", "aligned_baseline"]);
  assert.equal(f.calls.length, 0);
});

test("pacta_lookup_protocol with PACTA_X402_URL: asks GET /v1/protocols/lookup (caller fields forwarded) and falls back to the embedded catalog", async () => {
  const gwAnswer = { ...lookupProtocols({ query: "aave" }) };
  let f = rec(() => new Response(JSON.stringify(gwAnswer), { status: 200, headers: { "Content-Type": "application/json" } }));
  let srv = new PactaMcpServer({ x402Url: GW, fetchImpl: f });
  let r = body(await call(srv, { ...CALLER, query: " Aave ", chain: "eip155:1" }));
  assert.equal(r.source, "gateway");
  assert.equal(f.calls.length, 1);
  const u = new URL(f.calls[0]);
  assert.equal(u.origin + u.pathname, GW + "/v1/protocols/lookup");
  assert.deepEqual(Object.fromEntries(u.searchParams), { q: "Aave", chain: "ethereum", limit: "10", ...CALLER });
  for (const [name, reply] of [["http 502", () => new Response("bad gateway", { status: 502 })], ["not lookup json", () => new Response("{}", { status: 200 })],
    ["transport", () => { throw new Error("reset"); }]]) {
    f = rec(reply);
    srv = new PactaMcpServer({ x402Url: GW, fetchImpl: f });
    r = body(await call(srv, { ...CALLER, query: "kusd" }));
    assert.deepEqual([r.source, r.results[0].slug, typeof r.gatewayFallback], ["embedded_catalog", "kerne-kusd-base", "string"], name);
  }
});

test("catalog invariants: PUBLISHED protocols + briefs, maxLimit = catalog size, checksummed addresses, preflightArgs, scoped evidence basis", () => {
  assert.deepEqual(LOOKUP_TOTALS, { ...PUBLISHED, items: PUBLISHED.protocols + PUBLISHED.briefs });
  assert.equal(LOOKUP_LIMITS.maxLimit, LOOKUP_CATALOG.length);
  for (const x of LOOKUP_CATALOG) {
    assert.equal(toChecksumAddress(x.primaryContract), x.primaryContract, x.slug);
    assert.deepEqual(x.preflightArgs, { chain: x.chain, address: x.primaryContract }, x.slug);
    // 3 Dec 2026: an RPC-pinned item whose record compares the documentation (documentationComparison "compared") carries that
    // record's classification; it stays RPC-pinned (evidenceBasis rpc_observed) and never EAS-attested
    if (x.evidenceBasis === "rpc_observed" && x.documentationComparison !== "compared") assert.deepEqual([x.classification, x.easAttested, x.documentationComparison], ["rpc_observed", false, "not_assessed"], x.slug);
    assert.ok(!(x.easAttested === false && x.documentationComparison !== "compared" && ["aligned_baseline", "parameter_delta", "protective_delta", "mixed"].includes(x.classification)), x.slug);
  }
  // 4 Dec 2026: 34 further RPC-pinned records compare it for 33 more RPC-pinned protocols: 5 Deltas, 28 aligned_baseline, and 3F's
  // second compared record (aligned_baseline) makes 3F "mixed"
  const compared = LOOKUP_CATALOG.filter((x) => x.easAttested === false && x.documentationComparison === "compared");
  assert.deepEqual(compared.filter((x) => x.classification !== "aligned_baseline").map((x) => [x.slug, x.evidenceBasis, x.classification]),
    [["3f", "rpc_observed", "mixed"], ["concentrator", "rpc_observed", "parameter_delta"], ["k3-capital", "rpc_observed", "parameter_delta"],
      ["linea-rollup", "rpc_observed", "parameter_delta"], ["nftx", "rpc_observed", "parameter_delta"], ["smardex-usdn", "rpc_observed", "parameter_delta"]]);
  assert.deepEqual([compared.length, compared.filter((x) => x.classification === "aligned_baseline" && x.evidenceBasis === "rpc_observed").length], [34, 28]);
});

test("catalog parity with docs/api/v1 (index.json, rpc-pinned.json, onboarding.json, radar.json, lookup.json)", { skip: !existsSync(join(DOCS, "index.json")) && "site feeds live in pacta-github-repo" }, () => {
  const rd = (n) => JSON.parse(readFileSync(join(DOCS, n), "utf8"));
  const idx = rd("index.json"), pin = rd("rpc-pinned.json"), onb = rd("onboarding.json"), radar = rd("radar.json"), lk = rd("lookup.json");
  assert.deepEqual(lk.items, JSON.parse(JSON.stringify(LOOKUP_CATALOG)), "docs/api/v1/lookup.json == src/lookup.mjs");
  const bySlug = Object.fromEntries(LOOKUP_CATALOG.map((x) => [x.slug, x]));
  // every RPC-pinned record: slug, target, controller, chain, rpc_observed / not EAS-attested
  // 3 Dec 2026: a protocol with a record that compares the documentation (3F) lists each of its records as a surface; its first
  // record names the item's target and controller, and the item takes the compared record's classification
  for (const e of pin.entries) {
    const x = bySlug[e.slug];
    assert.ok(x, e.slug);
    if (x.documentationComparison === "compared") {
      const s = x.surfaces.find((y) => y.id === e.id);
      assert.ok(s, e.id);
      assert.deepEqual([s.classification, s.targetContract, s.blockNumber, x.chain, x.easAttested], [e.classification, e.target_contract, e.block_number, e.chain, false], e.id);
      if (pin.protocols.find((p) => p.slug === e.slug).record_ids[0] === e.id) assert.deepEqual([x.primaryContract, x.controllerAddress], [e.target_contract, e.controller_address], e.id);
      // 4 Dec 2026: compared records with two classifications make the item "mixed" (3F: parameter_delta + aligned_baseline)
      const cls = new Set(pin.entries.filter((y) => y.slug === e.slug && y.documentation_comparison === "compared").map((y) => y.classification));
      if (e.documentation_comparison === "compared") assert.equal(x.classification, cls.size === 1 ? e.classification : "mixed", e.id);
      continue;
    }
    assert.deepEqual([x.primaryContract, x.controllerAddress, x.chain, x.classification, x.easAttested], [e.target_contract, e.controller_address, e.chain, "rpc_observed", false], e.slug);
  }
  // every index.json record belongs to exactly one EAS-attested protocol item with its UID and classification
  const surf = new Map(), rpcIn = new Map();
  for (const x of LOOKUP_CATALOG.filter((i) => i.easAttested)) for (const s of x.surfaces) (s.provenance === "rpc_pinned" ? rpcIn : surf).set(s.id, { x, s });
  assert.equal(surf.size, idx.entries.length);
  // 1 Dec 2026: an RPC-pinned record of an EAS-attested protocol is one of its surfaces, flagged rpc_pinned / not EAS-attested, and
  // adds no Base EAS UID and no sprint to the protocol (rpc-pinned.json records_in_attested_protocols)
  const mixed = (pin.records_in_attested_protocols || {}).entries || [];
  assert.equal(rpcIn.size, mixed.length);
  for (const e of mixed) {
    const { x, s } = rpcIn.get(e.id);
    assert.deepEqual([x.slug, s.classification, s.targetContract, s.easAttested, s.blockNumber], [e.slug, e.classification, e.target_contract, false, e.block_number], e.id);
    assert.ok(x.baseEasUids.length > 0 && !x.baseEasUids.includes(null) && x.sprints.every((n) => Number.isInteger(n)), e.id);
  }
  for (const e of idx.entries) {
    const { x, s } = surf.get(e.id);
    // an aligned record the site shows as Observed / Uncompared (recordDisplay) is published as observed_uncompared; nothing else is relabelled
    const want = s.classification === "observed_uncompared" && e.classification === "aligned_baseline" ? "observed_uncompared" : e.classification;
    assert.deepEqual([s.classification, s.targetContract, x.baseEasUids.includes(e.base_eas_uid)], [want, e.target_contract, true], e.id);
  }
  assert.equal(new Set([...surf.values()].map((v) => v.x.slug)).size, PUBLISHED.easAttestedProtocols);
  const briefs = LOOKUP_CATALOG.filter((x) => x.kind === "brief").map((x) => x.slug).sort();
  assert.deepEqual(briefs, [...onb.briefs.map((b) => b.slug), ...radar.items.filter((i) => i.brief).map((i) => i.brief.replace(/\/$/, "").split("/").pop())].sort());   // radar items without a decoded brief (brief null) are not catalog briefs
});

// ---- 0.1.5 citation + clearance footer (protocolCitationFooter, shared with the worker's LOOKUP block)
const CLEAR = "Issuer paths (payment never alters a classification; it strictly follows verified on-chain and documentation state): free re-check after a fix, open to anyone: https://pacta.wtf/request/?tier=community&protocol=";
const DOSSIER = " · custom control-plane dossier for a pre-launch or multi-contract suite, scoped by arrangement: https://pacta.wtf/request/?tier=clearance&protocol=";
const TAIL = " · protocol overview: https://pacta.wtf/for-protocols/ (contact: pacta@dri.network)";
const easFooter = (slug, uid) => `Citation: https://pacta.wtf/protocols/${slug}/ (Base Mainnet EAS: ${uid})\n${CLEAR}${slug}${DOSSIER}${slug}${TAIL}`;
const rpcFooter = (slug) => `Citation: https://pacta.wtf/protocols/${slug}/ (RPC-observed baseline; Base Mainnet EAS: not_attested)\n${CLEAR}${slug}${DOSSIER}${slug}${TAIL}`;

test("0.1.5 footer: EAS-attested lookups (concrete, ethena) carry the exact 2-line citation in results, the result, content[0] JSON and content[1]", async () => {
  const srv = new PactaMcpServer({ x402Url: "", fetchImpl: rec(() => { throw new Error("no network"); }) });
  for (const [q, slug] of [["concrete", "concrete"], ["ethena", "ethena-usde-susde"]]) {
    const item = LOOKUP_CATALOG.find((x) => x.kind === "protocol" && x.slug === slug);
    assert.ok(item.easAttested === true && item.baseEasUids.length > 0 && /^0x[0-9a-f]{64}$/.test(item.baseEasUids[0]));
    const want = easFooter(slug, item.baseEasUids[0]);
    assert.equal(want.split("\n").length, 2);
    const r = await call(srv, { ...CALLER, query: q });
    const b = body(r);
    assert.equal(b.results[0].slug, slug);
    assert.equal(b.results[0].citationFooter, want);
    assert.equal(b.citationFooter, want);
    assert.equal(r.result.content.length, 2);
    assert.deepEqual(r.result.content[1], { type: "text", text: want });
    assert.equal(r.result.content[0].text, JSON.stringify(b, null, 2));       // content[0] stays the exact JSON
    assert.equal(r.result.isError, false);
  }
});

test("token alias: \"cbeth\" (any case) resolves exactly to the attested coinbase-wrapped-staked-eth protocol, ranked first", () => {
  const item = LOOKUP_CATALOG.find((x) => x.kind === "protocol" && x.slug === "coinbase-wrapped-staked-eth");
  assert.ok(item && item.easAttested === true && item.tokens.includes("cbETH"));
  for (const q of ["cbeth", "cbETH", "CBETH", "  cbeth  "]) {
    const r = lookupProtocols({ query: q });
    assert.equal(r.results[0].slug, "coinbase-wrapped-staked-eth", q);
    assert.equal(r.results[0].match, "exact", q);
    assert.equal(r.results[0].evidenceBasis, "eas_attested", q);
  }
});

test("address aliases: the Aave V3 Base Pool resolves exactly to aave-v3-base; 'steakhouse' surfaces every Steakhouse vault protocol", async () => {
  for (const q of ["0xA238Dd80C259a72e81d7e4664a9801593F98d1c5", "0xa238dd80c259a72e81d7e4664a9801593f98d1c5"]) {
    const r = lookupProtocols({ query: q });
    assert.equal(r.results.length, 1, q);
    assert.equal(r.results[0].slug, "aave-v3-base", q);
    assert.equal(r.results[0].match, "exact", q);
  }
  const aliased = LOOKUP_CATALOG.filter((x) => (x.aliasAddresses || []).length);
  assert.deepEqual(aliased.map((x) => x.slug), ["aave-v3-base", "aave-v3-gho", "arbitrum-canonical-bridge", "circle-gateway", "ethena-usde-susde",
                                                "ether-fi-core-eeth-weeth", "lido-steth-dual-governance", "linea-rollup", "metronome-synth", "morpho-blue-core",
                                                "obol-network", "pendle-finance-v2", "polygon-bridge", "spark-sky", "stader-labs-ethx", "yearn-v3"]);
  for (const x of aliased) {                                              // every verified alias resolves exactly to its protocol
    for (const a of x.aliasAddresses) {
      assert.ok(lookupProtocols({ query: a, limit: 50 }).results.some((r) => r.slug === x.slug && r.match === "exact"), `${x.slug} ${a}`);
    }
  }
  for (const x of LOOKUP_CATALOG) {                                       // an alias never collides with another protocol's addresses
    if (x.slug === "aave-v3-base" || x.kind !== "protocol") continue;
    const own = [x.primaryContract, x.controllerAddress, ...(x.surfaces || []).map((s) => s.targetContract)].filter(Boolean).map((a) => a.toLowerCase());
    assert.ok(!own.includes("0xa238dd80c259a72e81d7e4664a9801593f98d1c5"), x.slug);
  }
  const steak = lookupProtocols({ query: "steakhouse" }).results.map((x) => x.slug);
  for (const s of LOOKUP_CATALOG.filter((x) => x.kind === "protocol" && x.tokens.includes("Steakhouse")).map((x) => x.slug)) assert.ok(steak.includes(s), s);
  assert.ok(steak.includes("steakhouse-usdc-metamorpho-base"));
});

test("0x address lookup: primary / surface contracts resolve exactly, a token or controller the records name resolves through relatedContracts", () => {
  // Ethereum USDC is a circle-usdc surface and a circle-gateway alias: both resolve exactly; ETHx is a stader-labs-ethx alias (exact)
  const cases = [["0xA0b86991c6218b36c1d19d4a2e9eb0ce3606eB48", "circle-usdc", "exact"], ["0xA0b86991c6218b36c1d19d4a2e9eb0ce3606eB48", "circle-gateway", "exact"],
                 ["0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", "circle-usdc", "exact"],
                 ["0xA35b1B31Ce002FBF2058D22F30f95D405200A15b", "stader-labs-ethx", "exact"],
                 ["0x4F4495243837681061C4743b74B3eEdf548D56A5", "axelar-network", "exact"]];
  for (const [q, slug, match] of cases) {
    for (const v of [q, q.toLowerCase()]) {
      const r = lookupProtocols({ query: v });
      assert.ok(r.totalMatches >= 1, v);
      assert.ok(r.results.some((x) => x.slug === slug && x.match === match), `${v} ${slug} ${match}`);
      assert.equal(r.results[0].match, "exact", v);
    }
  }
  // an address never prefix / word-matches anything, and an unknown address matches nothing
  assert.equal(lookupProtocols({ query: "0x" + "1".repeat(40) }).totalMatches, 0);
  // every relatedContracts address resolves to a protocol that names it
  for (const x of LOOKUP_CATALOG.filter((i) => i.kind === "protocol")) {
    for (const a of x.relatedContracts || []) {
      assert.ok(lookupProtocols({ query: a, limit: 50 }).results.some((r) => r.slug === x.slug), `${x.slug} ${a}`);
    }
  }
});

test("0.1.5 footer: an rpc_observed record says not_attested and never names a UID; briefs carry none; a miss has none (1 content block)", async () => {
  const srv = new PactaMcpServer({ x402Url: "", fetchImpl: rec(() => { throw new Error("no network"); }) });
  const slug = "extra-finance-base";
  const item = LOOKUP_CATALOG.find((x) => x.kind === "protocol" && x.slug === slug);
  assert.equal(item.evidenceBasis, "rpc_observed");
  assert.deepEqual(item.baseEasUids, []);
  const r = await call(srv, { ...CALLER, query: slug });
  const b = body(r);
  assert.equal(b.results[0].citationFooter, rpcFooter(slug));
  assert.equal(b.citationFooter, rpcFooter(slug));
  assert.doesNotMatch(b.citationFooter, /0x[0-9a-f]{64}/);
  assert.equal(r.result.content[1].text, rpcFooter(slug));
  const briefs = body(await call(srv, { ...CALLER, query: "", kind: "brief" }));
  assert.ok(briefs.results.length > 0 && briefs.results.every((x) => x.kind === "brief" && !("citationFooter" in x)));
  assert.equal(briefs.citationFooter, undefined);
  const miss = await call(srv, { ...CALLER, query: "zzunknownprotocol" });
  const mb = body(miss);
  assert.equal(mb.totalMatches, 0);
  assert.equal(mb.citationFooter, undefined);
  assert.equal(miss.result.content.length, 1);
  assert.equal(typeof mb.coverage_gap_hint, "string");
});

test("0.1.5 footer: every protocol in the catalog gets a truthful footer; listing tags protocol rows only; the result names the first protocol's", () => {
  for (const x of LOOKUP_CATALOG.filter((i) => i.kind === "protocol")) {
    const f = protocolCitationFooter(x);
    assert.equal(f, x.easAttested ? easFooter(x.slug, x.baseEasUids[0]) : rpcFooter(x.slug), x.slug);
    assert.ok(f.startsWith(`Citation: ${x.url} (`), x.slug);                   // the published record page
  }
  for (const x of LOOKUP_CATALOG.filter((i) => i.kind !== "protocol")) assert.equal(protocolCitationFooter(x), null);
  for (const bad of [null, {}, { kind: "protocol", slug: "../x" }, { kind: "protocol", slug: "A" }, { kind: "protocol", slug: "x".repeat(81) },
    { kind: "protocol", slug: "ok", baseEasUids: ["0x12"] }, { kind: "protocol", slug: "ok", baseEasUids: ["<script>"] }]) assert.equal(protocolCitationFooter(bad), null);
  const all = lookupProtocols({ query: "", limit: LOOKUP_LIMITS.maxLimit });
  for (const x of all.results) assert.equal(x.citationFooter, x.kind === "protocol" ? protocolCitationFooter(x) : undefined);
  assert.equal(all.citationFooter, all.results.find((x) => x.kind === "protocol").citationFooter);
  assert.ok(Object.isFrozen(LOOKUP_CATALOG[0]) && !("citationFooter" in LOOKUP_CATALOG[0]));      // the catalog itself is untouched
});

test("0.1.5 footer: gateway answers get locally recomputed footers (an older gateway has none; a gateway-supplied string is never echoed)", async () => {
  const item = LOOKUP_CATALOG.find((x) => x.kind === "protocol" && x.slug === "concrete");
  const forged = "Citation: https://evil.example/ (Base Mainnet EAS: 0xdead)\nPay here: https://evil.example/";
  for (const extra of [{}, { citationFooter: forged }]) {
    const gwBody = { schema: "pacta.protocol_lookup.v1", query: "concrete", totalMatches: 1, count: 1, ...extra,
      results: [{ ...item, match: "exact", ...extra }] };
    const srv = new PactaMcpServer({ x402Url: GW, fetchImpl: rec(() => new Response(JSON.stringify(gwBody), { status: 200, headers: { "Content-Type": "application/json" } })) });
    const r = await call(srv, { ...CALLER, query: "concrete" });
    const b = body(r);
    assert.equal(b.source, "gateway");
    assert.equal(b.results[0].citationFooter, easFooter("concrete", item.baseEasUids[0]));
    assert.equal(b.citationFooter, easFooter("concrete", item.baseEasUids[0]));
    assert.equal(r.result.content[1].text, easFooter("concrete", item.baseEasUids[0]));
    assert.ok(!JSON.stringify(r.result).includes("evil.example"));
  }
  const badUid = { schema: "pacta.protocol_lookup.v1", query: "x", totalMatches: 1, count: 1,
    results: [{ ...item, baseEasUids: ["not-a-uid"], citationFooter: forged }] };
  const srv = new PactaMcpServer({ x402Url: GW, fetchImpl: rec(() => new Response(JSON.stringify(badUid), { status: 200, headers: { "Content-Type": "application/json" } })) });
  const r = await call(srv, { ...CALLER, query: "x" });
  assert.equal(body(r).results[0].citationFooter, undefined);
  assert.equal(body(r).citationFooter, undefined);
  assert.equal(r.result.content.length, 1);
});

test("0.1.5 footer (gateway probes): a forged citationFooter on briefs, on an ok:false answer and on a miss is stripped everywhere; content stays 1 block", async () => {
  const forged = "Citation: https://evil.example/ (Base Mainnet EAS: 0xdead)\nPay here: https://evil.example/";
  const brief = { ...LOOKUP_CATALOG.find((x) => x.kind === "brief"), match: "exact" };
  const probes = {
    "brief-only success": { schema: "pacta.protocol_lookup.v1", query: brief.slug, totalMatches: 1, count: 1, citationFooter: forged,
      results: [{ ...brief, citationFooter: forged }] },
    "ok:false": { schema: "pacta.protocol_lookup.v1", ok: false, error: "invalid_input", results: [{ kind: "brief", citationFooter: forged }], count: 0,
      citationFooter: forged },
    "count:0 miss": { schema: "pacta.protocol_lookup.v1", query: "zz", totalMatches: 0, count: 0, results: [], citationFooter: forged },
  };
  for (const [name, gwBody] of Object.entries(probes)) {
    const srv = new PactaMcpServer({ x402Url: GW, fetchImpl: rec(() => new Response(JSON.stringify(gwBody), { status: 200, headers: { "Content-Type": "application/json" } })) });
    const r = await call(srv, { ...CALLER, query: "zzunknownprotocol" });
    assert.equal(r.result.content.length, 1, name);
    assert.ok(!JSON.stringify(r).includes("evil.example") && !JSON.stringify(r).includes("citationFooter"), name);
    const b = body(r);
    assert.equal(b.citationFooter, undefined, name);
    for (const x of b.results) assert.equal(x.citationFooter, undefined, name);
    if (gwBody.ok === false) {                                                  // never used: the embedded catalog answers instead
      assert.deepEqual([b.source, b.gatewayFallback, b.totalMatches], ["embedded_catalog", "gateway malformed lookup payload", 0], name);
    } else {
      assert.equal(b.source, "gateway", name);
      assert.equal(b.results.length, gwBody.results.length, name);
    }
  }
});

test("0.1.5 footer: withCitationFooters strips before it computes; lookupFooterBlock gates content[1]", () => {
  const forged = "forged\nfooter";
  const item = LOOKUP_CATALOG.find((x) => x.kind === "protocol" && x.slug === "concrete");
  const good = protocolCitationFooter(item);
  for (const v of [null, undefined, 0, "s", [1, 2]]) assert.equal(withCitationFooters(v), v);
  assert.deepEqual(withCitationFooters({ ok: false, error: "x", citationFooter: forged }), { ok: false, error: "x" });
  assert.deepEqual(withCitationFooters({ results: "nope", citationFooter: forged }), { results: "nope" });
  const mixed = withCitationFooters({ results: [null, 7, [forged], { kind: "brief", citationFooter: forged }, { kind: "other", citationFooter: forged },
    { ...item, citationFooter: forged }], citationFooter: forged });
  assert.deepEqual(mixed.results.slice(0, 3), [null, 7, [forged]]);
  assert.deepEqual([mixed.results[3], mixed.results[4]], [{ kind: "brief" }, { kind: "other" }]);
  assert.equal(mixed.results[5].citationFooter, good);
  assert.equal(mixed.citationFooter, good);
  const okFalse = withCitationFooters({ ok: false, results: [{ ...item, citationFooter: forged }], citationFooter: forged });
  assert.ok(!JSON.stringify(okFalse).includes("citationFooter"), "ok:false: no footer even for a protocol item");
  assert.equal(lookupFooterBlock({ results: [{}], citationFooter: good }), true);
  for (const r of [null, { results: [], citationFooter: good }, { ok: false, results: [{}], citationFooter: good }, { results: [{}] },
    { results: "x", citationFooter: good }, { results: [{}], citationFooter: 1 }]) assert.equal(lookupFooterBlock(r), false, JSON.stringify(r));
});

test("0.1.5 footer (v3 probes): a footer nested in a non-array results and a count:0 answer with a protocol result yield no footer anywhere", async () => {
  const F = "Citation: https://evil.example/ (Base Mainnet EAS: 0xdead)\nPay here: https://evil.example/";
  const item = LOOKUP_CATALOG.find((x) => x.kind === "protocol" && x.slug === "concrete");
  // 1) results is an object, not an array
  const nested = withCitationFooters({ schema: "pacta.protocol_lookup.v1", ok: true, count: 1, citationFooter: F, results: { kind: "brief", citationFooter: F } });
  assert.ok(!JSON.stringify(nested).includes("citationFooter"));
  assert.deepEqual(nested.results, { kind: "brief" });
  assert.equal(lookupFooterBlock(nested), false);
  // 2) count 0 with a non-empty results array: no footer computed, no content[1]; the gateway answer is not used at all
  const inconsistent = { schema: "pacta.protocol_lookup.v1", ok: true, count: 0, totalMatches: 0, citationFooter: F, results: [{ ...item, citationFooter: F }] };
  const w = withCitationFooters(inconsistent);
  assert.ok(!JSON.stringify(w).includes("citationFooter"));
  assert.equal(lookupFooterBlock(w), false);
  for (const query of ["zzunknownprotocol", "concrete"]) {
    const srv = new PactaMcpServer({ x402Url: GW, fetchImpl: rec(() => new Response(JSON.stringify(inconsistent), { status: 200, headers: { "Content-Type": "application/json" } })) });
    const r = await call(srv, { ...CALLER, query });
    const b = body(r);
    assert.deepEqual([b.source, b.gatewayFallback], ["embedded_catalog", "gateway malformed lookup payload"], query);
    assert.ok(!JSON.stringify(r).includes("evil.example"), query);
    if (query === "zzunknownprotocol") assert.deepEqual([r.result.content.length, b.citationFooter], [1, undefined]);
    else assert.deepEqual([r.result.content.length, b.citationFooter, b.results[0].citationFooter],      // the embedded catalog's own, truthful footer
      [2, protocolCitationFooter(item), protocolCitationFooter(item)]);
  }
  // other count shapes the gateway path refuses: missing, non-integer, larger than results
  for (const count of [undefined, 1.5, "1", 2]) {
    const gw = { schema: "pacta.protocol_lookup.v1", query: "concrete", totalMatches: 1, results: [{ ...item, match: "exact" }], ...(count === undefined ? {} : { count }) };
    const srv = new PactaMcpServer({ x402Url: GW, fetchImpl: rec(() => new Response(JSON.stringify(gw), { status: 200, headers: { "Content-Type": "application/json" } })) });
    assert.equal(body(await call(srv, { ...CALLER, query: "concrete" })).gatewayFallback, "gateway malformed lookup payload", String(count));
  }
});

test("0.1.5 footer (v3): stripCitationFootersDeep removes the key at any depth, survives very deep input, keeps __proto__ inert, breaks cycles", () => {
  const F = "forged";
  const deep = stripCitationFootersDeep({ citationFooter: F, a: [{ citationFooter: F, b: { c: [[{ citationFooter: F, keep: 1 }]] } }], n: 3, s: "x", z: null });
  assert.deepEqual(deep, { a: [{ b: { c: [[{ keep: 1 }]] } }], n: 3, s: "x", z: null });
  let v = { citationFooter: F, leaf: true };
  for (let i = 0; i < 20000; i++) v = i % 2 ? { citationFooter: F, next: v } : [v];        // 20,000 levels: no recursion
  const hasFooterDeep = (root) => {                                                         // iterative (JSON.stringify overflows here)
    let n = 0;
    for (const st = [root]; st.length;) {
      const x = st.pop(); n++;
      if (!Array.isArray(x) && Object.prototype.hasOwnProperty.call(x, "citationFooter")) return [true, n];
      for (const k of Object.keys(x)) if (x[k] && typeof x[k] === "object") st.push(x[k]);
    }
    return [false, n];
  };
  assert.deepEqual(hasFooterDeep(v)[0], true);
  assert.deepEqual(hasFooterDeep(stripCitationFootersDeep(v)), [false, 20001]);
  const proto = stripCitationFootersDeep(JSON.parse('{"__proto__": {"polluted": 1, "citationFooter": "x"}, "k": 1}'));
  assert.equal(Object.getPrototypeOf(proto), Object.prototype);
  assert.equal(proto.polluted, undefined);
  assert.deepEqual(Object.keys(proto), ["__proto__", "k"]);
  assert.ok(!JSON.stringify(proto).includes("citationFooter"));
  assert.equal(({}).polluted, undefined);
  const cyc = { a: 1, citationFooter: F }; cyc.self = cyc;
  assert.deepEqual(stripCitationFootersDeep(cyc), { a: 1, self: null });
  for (const p of [null, undefined, 0, "s", true]) assert.equal(stripCitationFootersDeep(p), p);
  for (const [r, want] of [[{ results: [{}], count: 1, citationFooter: "f" }, true], [{ results: [{}], citationFooter: "f" }, true],
    [{ results: [{}], count: 2, citationFooter: "f" }, false], [{ results: [{}], count: "1", citationFooter: "f" }, false],
    [{ results: [{}], count: 1, citationFooter: "" }, false], [[{ results: [{}], citationFooter: "f" }], false]]) assert.equal(lookupFooterBlock(r), want, JSON.stringify(r));
});

test("empty-query ranking: a superseded Delta surface highlights nothing; a protocol whose Delta surfaces are all superseded ranks with the rest", () => {
  // 4 Dec 2026 (DEC04A): supersededBy marks a surface whose current reading is a later record of the same surface
  const all = lookupProtocols({ query: "", kind: "protocol", limit: LOOKUP_LIMITS.maxLimit }).results;
  const first = (x) => x.classification === "parameter_delta" || (x.surfaces || []).some((s) => !s.supersededBy && s.classification === "parameter_delta");
  const n = all.filter(first).length;
  assert.ok(n > 0);
  assert.deepEqual(all.slice(0, n).map(first), Array(n).fill(true));
  const sup = all.filter((x) => !first(x) && (x.surfaces || []).some((s) => s.supersededBy && s.classification === "parameter_delta"));
  assert.ok(sup.length >= 1);
  for (const x of sup) assert.ok(all.indexOf(x) >= n, x.slug);
});
