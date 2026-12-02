#!/usr/bin/env python3
"""The indexed controller chains of the 36 deposit-program protocols (2 Dec 2026): docs/api/v1/controller-chains.json, the controllerChain
key of their /protocols/<slug>.json and the CONTROLLER_CHAINS block of packages/mcp-server/src/lookup.mjs, against
tools/controller_chains_20261202.json; plus the derivation rules on small synthetic chains. Offline; reads the built docs/."""
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DOCS = os.path.join(ROOT, "docs")
sys.path.insert(0, HERE)
import controller_chains as CC  # noqa: E402
from onboarding_scan import eip55  # noqa: E402

SLUGS = ["morpho-blue-core", "aave-v3-base", "aave-v3-gho", "spark-sky", "spark-usdc-vault-base", "compound-v3-base", "compound-v3-comet",
         "euler-v2-evk", "fluid-instadapp", "yearn-v3", "ipor-fusion", "harvest-finance", "superform-v2-base", "makina", "moonwell-lending-base",
         "aerodrome-finance-base", "aerodrome-slipstream-base", "balancer-v2-vault-timelock", "aura", "curve-dex-ethereum", "curve-finance-crvusd",
         "convex-finance", "f-x-protocol-v2", "lido-steth-dual-governance", "uniswap-governance-timelock", "uniswap-v4", "pendle-finance-v2",
         "gearbox-v3-v3-1", "ethena-usde-susde", "ethena-usdtb", "dolomite", "symbiotic-core", "frax-ether-sfrxeth", "frax-usd-frxusd",
         "stader-labs-ethx", "swell-sweth-rsweth"]
# the forms of a preparation file's references and names, never in the published feed: file#anchor references, the word "raw" or
# "source", team or batch numbers, call-id and camelCase key names of a preparation file, upper-case file stems
INTERNAL = re.compile(r"(?i:\.json#|\braw\b|\bsource\b|\bTeam ?\d|\bopen-\d|_by_call_id)|\b[a-z]+Key\b|\b[A-Z]{3,}-[A-Z]{3,}\b")


def j(*p):
    with open(os.path.join(DOCS, *p), encoding="utf-8") as f:
        return json.load(f)


def L(contract, power, holder, kind, chain="ethereum", block=1, **kw):
    d = {"chain": chain, "contract": contract, "contractLabel": "c", "power": power, "powerText": "p", "holder": holder, "holderLabel": "h",
         "holderKind": kind, "threshold": kw.pop("threshold", None), "signers": kw.pop("signers", None), "delaySeconds": kw.pop("delay", None),
         "block": block, "basis": "rpc_view_two_providers"}
    d.update(kw)
    return d


A = ["0x" + f"{i:040x}" for i in range(1, 12)]


class Derive(unittest.TestCase):
    def test_multisig_behind_timelock_and_cancel_only(self):
        e = {"slug": "x", "links": [L(A[0], "owner()", A[1], "timelock", delay=172800), L(A[1], "PROPOSER_ROLE", A[2], "safe_multisig", threshold=3, signers=5),
                                    L(A[1], "CANCELLER_ROLE", A[3], "safe_multisig", threshold=2, signers=3), L(A[1], "DEFAULT_ADMIN_ROLE", A[1], "timelock")]}
        d = CC.derive(e)
        self.assertEqual((d["behindTimelock"], d["enumerationStatus"]), (True, "complete"))
        t = {x["address"]: x for x in d["terminalControllers"]}
        self.assertEqual(set(t), {A[2], A[3]})
        p = t[A[2]]["powers"][0]
        self.assertEqual((p["via"], p["path"], p["cancelOnly"], p["behindTimelock"], p["timelockDelaySeconds"]), ("PROPOSER_ROLE", [A[0], A[1], A[2]], False, True, 172800))
        self.assertEqual((t[A[3]]["powers"][0]["cancelOnly"], t[A[3]]["behindTimelock"]), (True, None))

    def test_a_direct_guardian_makes_it_false(self):
        e = {"slug": "x", "links": [L(A[0], "owner()", A[1], "timelock", delay=86400), L(A[1], "admin()", A[2], "governor_vote"),
                                    L(A[0], "pauseGuardian()", A[3], "single_key")]}
        d = CC.derive(e)
        self.assertEqual(d["behindTimelock"], False)
        self.assertEqual({x["address"]: x["behindTimelock"] for x in d["terminalControllers"]}, {A[2]: True, A[3]: False})

    def test_cross_chain_holder_and_open_end(self):
        e = {"slug": "x", "links": [L(A[0], "owner()", A[1], "timelock", chain="base", delay=86400),
                                    L(A[1], "MESSAGE_ORIGINATOR()", A[2], "governor_vote", chain="base", holderChain="ethereum")]}
        d = CC.derive(e)
        self.assertEqual((d["behindTimelock"], d["terminalControllers"][0]["chain"]), (True, "ethereum"))
        e2 = {"slug": "x", "links": [L(A[0], "owner()", A[1], "contract")]}
        d2 = CC.derive(e2)
        self.assertEqual((d2["enumerationStatus"], d2["behindTimelock"], d2["openEnds"]), ("contract_endpoint", None, [(A[1], "upstream_not_read")]))

    def test_open_items_set_the_status(self):
        base = [L(A[0], "owner()", A[1], "timelock", delay=86400), L(A[1], "PROPOSER_ROLE", A[2], "safe_multisig", threshold=2, signers=3)]
        scope = {"subject": "s", "kind": "scope_not_read", "detail": "d"}
        self.assertEqual([CC.derive({"slug": "x", "links": base, "openItems": [scope]})[k] for k in ("enumerationStatus", "behindTimelock")], ["complete", True])
        for kind, status in (("holder_not_read", "requires_event_log_replay"), ("holder_kind_not_read", "could_not_read"), ("upstream_not_read", "contract_endpoint")):
            d = CC.derive({"slug": "x", "links": base, "openItems": [scope, {"subject": "s", "kind": kind, "detail": "d"}]})
            self.assertEqual((d["enumerationStatus"], d["behindTimelock"]), (status, None), kind)
        d = CC.derive({"slug": "x", "links": base + [L(A[0], "pauser()", A[3], "single_key")], "openItems": [{"subject": "s", "kind": "upstream_not_read", "detail": "d"}]})
        self.assertEqual((d["enumerationStatus"], d["behindTimelock"]), ("contract_endpoint", False))

    def test_role_without_holder_and_renounced(self):
        e = {"slug": "x", "links": [L(A[0], "PAUSER_ROLE", None, "none"), L(A[0], "owner()", "0x000000000000000000000000000000000000dEaD", "renounced")]}
        d = CC.derive(e)
        self.assertEqual(([x["kind"] for x in d["terminalControllers"]], d["behindTimelock"], d["enumerationStatus"]), (["renounced"], None, "complete"))

    def test_converging_paths_one_through_a_timelock_one_without(self):
        # T -> timelock -> M -> Safe and T -> B -> C -> M -> Safe: the Safe acts on T through M without the delay
        T, TL, M, S, B, C = A[0], A[1], A[2], A[3], A[4], A[5]
        delayed = [L(T, "owner()", TL, "timelock", delay=172800), L(TL, "PROPOSER_ROLE", M, "contract"),
                   L(M, "owner()", S, "safe_multisig", threshold=3, signers=5)]
        bypass = [L(T, "admin()", B, "contract"), L(B, "owner()", C, "contract"), L(C, "owner()", M, "contract")]
        for links in (delayed + bypass, bypass + delayed, delayed[:1] + bypass + delayed[1:]):   # in any link order
            d = CC.derive({"slug": "x", "links": links})
            self.assertEqual((d["behindTimelock"], d["enumerationStatus"], d["openCycles"]), (False, "complete", []))
            (t,) = d["terminalControllers"]
            self.assertEqual((t["address"], t["behindTimelock"]), (S, False))
            self.assertEqual([(p["via"], p["on"], p["path"], p["cancelOnly"], p["behindTimelock"], p["timelockDelaySeconds"]) for p in t["powers"]],
                             [("owner()", M, [T, B, C, M, S], False, False, None)])
        # the delayed path alone stays true, the bypass alone stays false
        d = CC.derive({"slug": "x", "links": delayed})
        self.assertEqual((d["behindTimelock"], d["terminalControllers"][0]["powers"][0]["path"], d["terminalControllers"][0]["powers"][0]["timelockDelaySeconds"]),
                         (True, [T, TL, M, S], 172800))
        d = CC.derive({"slug": "x", "links": [bypass[0], bypass[1], bypass[2], delayed[2]]})
        self.assertEqual((d["behindTimelock"], d["terminalControllers"][0]["powers"][0]["path"]), (False, [T, B, C, M, S]))
        # a bypass that only cancels (CANCELLER_ROLE) leaves the non-cancel path through the timelock: still true
        cancel = [L(T, "CANCELLER_ROLE", B, "contract")] + bypass[1:]
        d = CC.derive({"slug": "x", "links": delayed + cancel})
        p = d["terminalControllers"][0]["powers"][0]
        self.assertEqual((d["behindTimelock"], p["path"], p["cancelOnly"], p["behindTimelock"], p["timelockDelaySeconds"]), (True, [T, TL, M, S], False, True, 172800))

    def test_mutual_cycle_without_a_terminal_is_not_complete(self):
        cycle = [L(A[0], "owner()", A[1], "contract"), L(A[1], "owner()", A[0], "contract")]
        d = CC.derive({"slug": "x", "links": cycle})
        self.assertEqual((d["enumerationStatus"], d["behindTimelock"], d["terminalControllers"], d["openCycles"], d["openEnds"]),
                         ("could_not_read", None, [], [A[0], A[1]], []))
        # a key on a contract of the cycle resolves it (every contract reaches the key); a cycle beside the root (A0 -> A1 <-> A2) that
        # reaches no terminal stays open, while the direct key proves a non-cancel power without a timelock (false)
        d = CC.derive({"slug": "x", "links": cycle + [L(A[0], "pauser()", A[3], "single_key")]})
        self.assertEqual((d["enumerationStatus"], d["behindTimelock"], d["openCycles"]), ("complete", False, []))
        d = CC.derive({"slug": "x", "links": [L(A[0], "pauser()", A[3], "single_key"), L(A[0], "owner()", A[1], "contract"),
                                              L(A[1], "owner()", A[2], "contract"), L(A[2], "owner()", A[1], "contract")]})
        self.assertEqual((d["enumerationStatus"], d["behindTimelock"], d["openCycles"]), ("could_not_read", False, [A[1], A[2]]))
        # a cycle through a timelock that also ends at a Safe is resolved: complete
        d = CC.derive({"slug": "x", "links": [L(A[0], "owner()", A[1], "timelock", delay=86400), L(A[1], "DEFAULT_ADMIN_ROLE", A[0], "contract"),
                                              L(A[1], "PROPOSER_ROLE", A[2], "safe_multisig", threshold=2, signers=3)]})
        self.assertEqual((d["enumerationStatus"], d["behindTimelock"], d["openCycles"]), ("complete", True, []))
        # the feed publishes an unresolved cycle only with an openItem that names one of its contracts
        src = {"readDate": "2026-12-02", "entries": [{"slug": "x", "name": "X", "chains": ["ethereum"], "links": cycle}]}
        with self.assertRaises(AssertionError):
            CC.entries(src)
        src["entries"][0]["openItems"] = [{"subject": f"who can act on {A[1]} outside the cycle", "kind": "power_not_named", "detail": "d"}]
        self.assertEqual(CC.entries(src)[0]["enumerationStatus"], "could_not_read")


class Feed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = CC.load()
        cls.feed = j("api", "v1", "controller-chains.json")
        cls.by = {e["slug"]: e for e in cls.feed["entries"]}
        cls.idx = j("api", "v1", "index.json")
        cls.pin = j("api", "v1", "rpc-pinned.json")
        cls.records = {e["id"]: e for e in cls.idx["entries"] + cls.pin["entries"] + cls.pin["records_in_attested_protocols"]["entries"]}

    def test_36_entries_in_order_each_derived(self):
        self.assertEqual(self.feed["schema"], "pacta.controller_chains.v1")
        self.assertEqual([e["slug"] for e in self.feed["entries"]], SLUGS)
        self.assertEqual(self.feed["entries"], CC.entries(self.src, eip55))
        self.assertEqual(self.feed["counts"]["protocols"], 36)
        self.assertEqual(sum(self.feed["counts"]["byEnumerationStatus"].values()), 36)
        for e in self.feed["entries"]:   # complete exactly when nothing but scope_not_read is open
            self.assertEqual(e["enumerationStatus"] == "complete", all(o["kind"] == "scope_not_read" for o in e["openItems"]), e["slug"])
        self.assertEqual(self.feed["counts"]["links"], sum(len(e["links"]) for e in self.feed["entries"]))

    def test_every_link_pinned_and_checksummed(self):
        for e in self.feed["entries"]:
            for l in e["links"]:
                CC.check_entry({"slug": e["slug"], "links": [l]}, eip55)
                if l["basis"] == "published_record":
                    r = self.records[l["recordId"]]
                    self.assertEqual((int(r["block_number"]), r.get("chain", "ethereum")), (l["block"], l["chain"]), (e["slug"], l["recordId"]))
            for t in e["terminalControllers"]:
                self.assertIn(t["kind"], CC.TERMINAL)
                self.assertTrue(t["powers"])
                for p in t["powers"]:
                    self.assertEqual(p["path"][-1], t["address"])

    def test_neutral_words_and_no_preparation_names(self):
        text, words = json.dumps(self.feed, ensure_ascii=False), CC.wording(self.feed)   # record ids are names (…-pause-safe), not words
        self.assertIsNone(CC.RATING.search(words), CC.RATING.search(words) and CC.RATING.search(words).group(0))
        self.assertIsNone(INTERNAL.search(text), INTERNAL.search(text) and INTERNAL.search(text).group(0))

    def test_spark_sky_carries_only_the_two_provider_figures(self):
        sky = json.dumps(self.by["spark-sky"])
        self.assertIn(eip55("0x929d9a1435662357f54adcf64dcee4d6b867a6f9"), sky)   # the Chief of the two-provider read, in its EIP-55 form
        self.assertNotIn("0x929d9A14efB3c4A4E9B011AcAb83c2b7bE225D07".lower(), sky.lower())
        delays = [l["delaySeconds"] for l in self.by["spark-sky"]["links"] if l["holderKind"] == "timelock"]
        self.assertIn(172800, delays)
        self.assertNotIn(108000, [l["delaySeconds"] for e in self.feed["entries"] for l in e["links"]])

    def test_protocol_json_key_and_lookup_block(self):
        for s in SLUGS:
            d = j("protocols", f"{s}.json")
            self.assertEqual(d["controllerChain"], CC.protocol_key(self.by[s]), s)
            self.assertEqual(d["sources"]["controllerChains"], CC.FEED_URL)
        others = [x["slug"] for x in j("protocols", "index.json")["items"] if x["slug"] not in self.by]
        self.assertEqual(len(others), 324 - 36)
        for s in others:
            self.assertNotIn("controllerChain", j("protocols", f"{s}.json"), s)
        mod = open(os.path.join(ROOT, "packages", "mcp-server", "src", "lookup.mjs"), encoding="utf-8").read()
        a, b = mod.index(CC.CHAINS_BEGIN), mod.index(CC.CHAINS_END) + len(CC.CHAINS_END)
        self.assertEqual(mod[a:b], CC.chains_js(self.feed["entries"]))
        self.assertLess(mod.index("// ---- LOOKUP-BEGIN"), a)
        self.assertLess(b, mod.index("// ---- LOOKUP-END"))

    def test_no_status_moves(self):
        """The chains are informational: the scorecard status words of the 36 equal those of their /protocols/<slug>.json, which the
        chains never feed (build_site.protocol_status_doc reads no controller-chain field)."""
        cards = {c["slug"]: c for c in j("api", "v1", "scorecards.json")["protocols"]}
        for s in SLUGS:
            self.assertEqual(j("protocols", f"{s}.json")["statusKey"], cards[s]["grade"], s)
        src = open(os.path.join(HERE, "build_site.py"), encoding="utf-8").read()
        body = src[src.index("def protocol_status_doc("):src.index("def protocol_status_index(")]
        self.assertNotIn("CC.", body)


if __name__ == "__main__":
    unittest.main()
