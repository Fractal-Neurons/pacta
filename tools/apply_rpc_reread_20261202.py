#!/usr/bin/env python3
"""Write the three RPC-pinned records of the 2 December 2026 re-read into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_reread_20261202.py            # write the records, the section count and its sentence
    python3 tools/apply_rpc_reread_20261202.py --check    # exit 1 when rpc-pinned.json differs from what this script writes

Input: tools/staged/open-delta-reread-20261202.json (the documentation as served on 2 December 2026 and every eth_call of the chain
check at a finalized Ethereum block on two public RPC providers with identical answers, plus the receipts and logs of the block where
each state changed); the time of block 26,541,944, which that file does not keep, from tools/staged/block-times.json (its header read
on two public RPC providers with the same hash and timestamp). Every address, count, block, hash, time and quote in the records is read from that file and checked against the
raw answers; the prose around them is fixed here.

On 2 December 2026 the 47 open Delta records attested on Base EAS were read again. Four had moved since their published pins:
  - chainlink-ccip-timelock-proposers-s24: the 6-of-12 Safe no longer holds PROPOSER_ROLE or CANCELLER_ROLE on the RBACTimelock (the
    chain changed at block 26,508,507; Pacta had not notified Chainlink); the two remaining proposers are the ManyChainMultiSig
    contracts the documentation describes. New record: aligned_baseline.
  - polygon-bridge-mapping-safe-4of13-s30: the mapping Safe is 4-of-12 (an owner was removed at block 26,534,626); the documentation
    still lists a 4/8 Multisig. New record: parameter_delta.
  - ethena-minting-rlusd-usat-onboarding-ops: the two queued operations executed on 16 November 2026; the timelock's minimum delay is
    still one day against the documented seven days, on the page's new path. New record: parameter_delta.
  - inverse-finance-firm-policy-safe: superseded by the protocol's own attested record inverse-firm-policy-safe-3of6-s30 (no new
    record; tools/scorecard_corrections.json supersededRecords).
Each new record is RPC-pinned and NOT EAS-attested (no sprint number, no summary document, no Base EAS UID), names the attested record
it supersedes ("supersedes") and is listed under rpc-pinned.json "records_in_attested_protocols", never under "entries": no
EAS-attested record or protocol count and no RPC-pinned protocol count changes. The attested records stay in index.json as attested;
tools/scorecard_corrections.json supersededRecords marks them superseded, so no status is derived from them."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from onboarding_scan import keccak  # noqa: E402  (stdlib keccak-256, for EIP-55 address case)

PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
INDEX = os.path.join(ROOT, "docs", "api", "v1", "index.json")
STAGED = os.path.join(HERE, "staged", "open-delta-reread-20261202.json")
BLOCK_TIMES = os.path.join(HERE, "staged", "block-times.json")
KEY = "records_in_attested_protocols"
SECTION_NOTE = ("RPC-pinned records of protocols that also have Base-EAS-attested Sprint records in /api/v1/index.json. Like every record "
                "in this file they are NOT EAS-attested (no sprint number, no summary document, no Base EAS UID) and are not counted in "
                "index.json or in any EAS-attested count; they are also not counted as RPC-pinned protocols. Unlike the entries above, "
                "each compares the documentation with the chain (documentation_comparison: compared).")
PROPOSER = "0xb09aa5aeb3702cfd50b6b62bc4532604938f21248a27a1d5ca736082b6819cc1"    # keccak256("PROPOSER_ROLE")
CANCELLER = "0xfd643c72710c63c0180259aba6b2d05451e3591a24e58b62239378085726f783"   # keccak256("CANCELLER_ROLE")
ROLE_REVOKED = "0xf6391f5c32d9c69d2a47ea670b442974b53935d1edc7fd64eb21e047a839171b"
CALL_EXECUTED = "0xc2617efa69bab66782fa219543714338489c4e9e178271560a91b82c3f612b58"
REMOVED_OWNER = "0xf8d49fc529812e9a7c5c50e69c20f0dccc0db8fa95c98bc58cc9a4f1c1299eaf"
READ_DAY = "2 December 2026"
RECORDS = {   # new record id -> the attested record it supersedes
    "chainlink-ccip-timelock-proposers-rpc-20261202": "chainlink-ccip-timelock-proposers-s24",
    "polygon-bridge-mapping-safe-4of12-rpc-20261202": "polygon-bridge-mapping-safe-4of13-s30",
    "ethena-minting-ops-executed-rpc-20261202": "ethena-minting-rlusd-usat-onboarding-ops",
}


def eip55(a):
    a = a.lower().replace("0x", "")
    h = keccak(a.encode()).hex()
    return "0x" + "".join(c.upper() if c.isalpha() and int(h[i], 16) >= 8 else c for i, c in enumerate(a))


def word_addr(w):
    w = w[2:] if w.startswith("0x") else w
    assert len(w) == 64 and w[:24] == "0" * 24, w
    return eip55(w[24:])


def word_int(w):
    return int(w, 16)


def _num(n):
    return f"{n:,}"


def _utc(s):
    """'2026-11-27T19:01:35Z' -> '27 November 2026, 19:01:35 UTC'"""
    d, t = s.rstrip("Z").split("T")
    y, m, dd = d.split("-")
    month = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"][int(m) - 1]
    return f"{int(dd)} {month} {y}, {t} UTC"


def _short(h):
    return f"{h[:6]}…{h[-4:]}"


class Read:
    """One staged record: its documentation check and its eth_calls by label, each with both providers' identical answers."""

    def __init__(self, staged, rid):
        self.r = next(x for x in staged["records"] if x["recordId"] == rid)
        self.calls = {}
        for c in self.r["chain"]["calls"]:
            assert c["rpc1"] == c["rpc2"], (rid, c["label"])
            self.calls.setdefault(c["label"], c)
        self.block = self.r["chain"]["finalizedBlock"]
        b = staged["blocks"][str(self.block)]
        assert b["hash"] == self.r["chain"]["finalizedBlockHash"] and b["chain"] == "ethereum"
        self.block_hash, self.block_time = b["hash"], b["timestamp_utc"]
        if self.block_time is None:   # the follow-up read kept no block time: the pin's header read on two providers (read_block_times.py)
            t = next(x for x in json.load(open(BLOCK_TIMES, encoding="utf-8"))["pins"]
                     if (x["chain"], x["block_number"]) == ("ethereum", self.block))
            assert t["block_hash"] == self.block_hash and all(p_["hash"] == self.block_hash for p_ in t["providers"])
            self.block_time = t["block_time_utc"]
        self.read_at = b.get("read_at_utc") or self.r["doc"]["fetchedAtUtc"][:19] + "Z"
        assert self.r["doc"]["httpStatus"] == 200 and self.read_at.startswith("2026-12-02")

    def call(self, label, to=None, data=None):
        c = self.calls[label]
        tgt, blk = (c["params"][0], c["params"][1]) if len(c["params"]) == 2 else (None, c["params"][0])
        assert int(blk, 16) == self.block, (label, blk)
        if to is not None:
            assert tgt["to"].lower() == to.lower(), (label, tgt)
        if data is not None:
            assert tgt["data"].lower() == data.lower(), (label, tgt)
        return c["rpc1"]


def _receipt(staged, tx):
    r = next(x for x in staged["transitions"]["receipts"] if x["tx_hash"] == tx)
    assert r["status"] == "0x1" and r["agree_2of2"]
    return r


def ccip(staged, att):
    rd = Read(staged, "chainlink-ccip-timelock-proposers-s24")
    tl = att["target_contract"]
    n = word_int(rd.call("ccip_proposer_count", tl, "0xca15c873" + PROPOSER[2:]))
    m0 = word_addr(rd.call("ccip_proposer_member_0", tl))
    m1 = word_addr(rd.call("ccip_proposer_member_1", tl))
    assert n == 2 and {m0, m1} == {"0xE53289F32c8E690b7173aA33affE9B6B0CB0012F", "0xD9757aA52907798d1aF2FDa7A6C0cC733E5aCf7e"}
    # both were proposers at Sprint 24, named there as ManyChainMultiSig contracts (the first is the MCMS the documentation links)
    assert m0 in att["onchain_observed"] and m1 in att["onchain_observed"] and att["onchain_observed"].count("ManyChainMultiSig") == 2
    safe = "0xD6597750bf74DCAEC57e0F9aD2ec998D837005bf"
    assert safe in att["onchain_observed"] and "6-of-12" in att["onchain_observed"]
    assert word_int(rd.call("ccip_hasRole_mcms1", tl, "0x91d14854" + PROPOSER[2:] + "0" * 24 + m0[2:].lower())) == 1
    assert word_int(rd.call("ccip_hasRole_mcms2", tl, "0x91d14854" + PROPOSER[2:] + "0" * 24 + m1[2:].lower())) == 1
    assert word_int(rd.call("ccip_hasRole_safe_6of12", tl, "0x91d14854" + PROPOSER[2:] + "0" * 24 + safe[2:].lower())) == 0
    assert word_int(rd.call("ccip_canceller_safe_6of12", tl, "0x91d14854" + CANCELLER[2:] + "0" * 24 + safe[2:].lower())) == 0
    thr = word_int(rd.call("ccip_safe_threshold", safe, "0xe75235b8"))
    owners_hex = rd.call("ccip_safe_owners", safe, "0xa0e67e2b")[2:]
    n_owners = int(owners_hex[64:128], 16)
    assert (thr, n_owners) == (6, 12)
    for lbl in ("mcms1_getOpCount", "mcms2_getOpCount"):
        assert word_int(rd.call(lbl)) > 0
    for lbl in ("mcms1_getConfig", "mcms2_getConfig"):
        assert len(rd.call(lbl)) > 2 + 64 * 4
    # the transition: one transaction in which the RBACTimelock executed an operation on itself (two CallExecuted) revoking both roles
    blk = staged["transitions"]["blocks"]["ccip_proposer_3_to_2_block"]
    logs = staged["transitions"]["logs"]["ccip_logs"]
    txs = {l["transactionHash"] for l in logs}
    assert len(txs) == 1 and all(int(l["blockNumber"], 16) == blk and l["address"] == tl.lower() for l in logs)
    tx = txs.pop()
    rev = [l for l in logs if l["topics"][0] == ROLE_REVOKED]
    exe = [l for l in logs if l["topics"][0] == CALL_EXECUTED]
    assert sorted(l["topics"][1] for l in rev) == sorted([PROPOSER, CANCELLER])
    assert all(word_addr(l["topics"][2]) == safe and word_addr(l["topics"][3]).lower() == tl.lower() for l in rev)
    assert len(exe) == 2 and len({l["topics"][1] for l in exe}) == 1 and all(word_addr(l["data"][2:66]).lower() == tl.lower() for l in exe)
    rc = _receipt(staged, tx)
    assert rc["block_number"] == blk
    quote = rd.r["doc"]["verbatimSnippet"]
    assert quote == "All proposals originate from a ManyChainMultiSig (MCMS), which requires multiple independent signers to sign off."
    assert quote in att["documented_reference"]
    url = rd.r["doc"]["finalUrl"]
    assert url == "https://docs.chain.link/ccip/evm/concepts/upgradability.md" and rd.r["doc"]["quoteStatus"] == "VERBATIM_MATCH_UNCHANGED"
    onchain = (f"RBACTimelock {tl}: getRoleMemberCount(PROPOSER_ROLE) = {n}: ManyChainMultiSig {m0} (the MCMS the docs link) and "
               f"ManyChainMultiSig {m1}; hasRole(PROPOSER_ROLE) and hasRole(CANCELLER_ROLE) of GnosisSafeProxy {safe} both read false. "
               f"Read on {READ_DAY} at finalized Ethereum block {_num(rd.block)} (two RPC providers, identical responses). The chain "
               f"changed at block {_num(blk)} ({_utc(rc['block_utc'])}; transaction {tx}): an operation the RBACTimelock executed on "
               f"itself revoked PROPOSER_ROLE and CANCELLER_ROLE from that Safe, which still reads {thr} of {n_owners} owners. At Sprint 24's "
               f"pin #{_num(int(att['block_number']))} the Safe was a third proposer and a canceller (record {att['id']}). Pacta had not "
               f"notified Chainlink of that record (unnotified by Pacta). Both remaining proposers answer getOpCount() and getConfig(), "
               f"the ManyChainMultiSig read functions.")
    documented = f"'{quote}' (docs.chain.link/ccip/evm/concepts/upgradability.md, read on {READ_DAY})"
    rec = _base(att, rd)
    rec.update({
        "classification": "aligned_baseline",
        "call_args": [PROPOSER], "call_signature": "getRoleMemberCount(bytes32)", "check_type": "eth_call",
        "docs_url": url, "documented_reference": documented, "onchain_observed": onchain,
        "repro_calldata": "0xca15c873" + PROPOSER[2:], "selector_or_slot": "0xca15c873",
        "extra_calls": [{"to": tl, "signature": f"hasRole(bytes32,address)(bool) {PROPOSER} {safe}"},
                        {"to": tl, "signature": f"hasRole(bytes32,address)(bool) {CANCELLER} {safe}"}],
        "summary_short": "Timelock proposers are the 2 ManyChainMultiSigs; the 6-of-12 Safe's roles were revoked",
        "surface": (f"Timelock proposers: the 2 ManyChainMultiSigs only, as the docs describe (the 6-of-12 Safe's proposer and canceller "
                    f"roles revoked at block #{_num(blk)})"),
        "transition": {"block_number": blk, "block_hash": rc["block_hash"], "block_time_utc": rc["block_utc"], "transaction": tx,
                       "change": "PROPOSER_ROLE and CANCELLER_ROLE revoked from GnosisSafeProxy " + safe,
                       "notified_by_pacta": False},
    })
    return rec


def polygon(staged, att):
    rd = Read(staged, "polygon-bridge-mapping-safe-4of13-s30")
    safe = att["target_contract"]
    thr = word_int(rd.call("primary_call", safe, "0xe75235b8"))
    owners_hex = rd.call("safe_getOwners", safe, "0xa0e67e2b")[2:]
    n = int(owners_hex[64:128], 16)
    owners = [word_addr(owners_hex[128 + 64 * i:192 + 64 * i]) for i in range(n)]
    assert (thr, n) == (4, 12) and len(set(owners)) == 12
    assert "getThreshold() = 4 of 13 owners" in att["onchain_observed"]
    blk = staged["transitions"]["blocks"]["polygon_safe_13_to_12_block"]
    logs = staged["transitions"]["logs"]["polygon_logs"]
    rem = [l for l in logs if l["topics"][0] == REMOVED_OWNER]
    assert len(rem) == 1 and int(rem[0]["blockNumber"], 16) == blk and rem[0]["address"] == safe.lower()
    removed = word_addr(rem[0]["data"])
    assert removed not in owners
    tx = rem[0]["transactionHash"]
    rc = _receipt(staged, tx)
    assert rc["block_number"] == blk
    quote = rd.r["doc"]["verbatimSnippet"]
    assert quote == f"| Multisig Address | **$4/8$ Multisig** `{safe}` |" and rd.r["doc"]["quoteStatus"] == "VERBATIM_MATCH_UNCHANGED"
    shown = f"4/8 Multisig {safe}"          # the line as the page renders it (no table, bold or TeX markup), as Sprint 30 quoted it
    assert f"'{shown}'" in att["documented_reference"]
    onchain = (f"Polygon custom ChildERC20 mapping Safe {safe} (Ethereum): getThreshold() = {thr} of {n} owners; the multisig page "
               f"lists it as a 4/8 Multisig. Read on {READ_DAY} at finalized Ethereum block {_num(rd.block)} (two RPC providers, "
               f"identical responses). At Sprint 30's pin #{_num(int(att['block_number']))} it was 4 of 13 owners (record {att['id']}); a "
               f"RemovedOwner event at block {_num(blk)} ({_utc(rc['block_utc'])}; transaction {tx}) removed owner {removed}, leaving "
               f"{n}; the threshold stayed {thr}.")
    documented = f"'{shown}' (docs.polygon.technology/pos/reference/commit-chain-multisigs, read on {READ_DAY})"
    rec = _base(att, rd)
    rec.update({
        "classification": "parameter_delta",
        "call_args": [], "call_signature": "getThreshold()", "check_type": "eth_call",
        "docs_url": rd.r["doc"]["finalUrl"], "documented_reference": documented, "onchain_observed": onchain,
        "repro_calldata": "0xe75235b8", "selector_or_slot": "0xe75235b8",
        "extra_calls": [{"to": safe, "signature": "getOwners()(address[])"}],
        "safe_quorum": {"threshold": thr, "owners": n},
        "summary_short": f"Polygon's token-mapping Safe is 4-of-{n}; the docs list it as 4/8",
        "surface": f"Custom ChildERC20 mapping Safe: 4-of-{n} (docs: 4/8)",
        "transition": {"block_number": blk, "block_hash": rc["block_hash"], "block_time_utc": rc["block_utc"], "transaction": tx,
                       "change": f"owner {removed} removed (4 of 13 -> 4 of {n})", "notified_by_pacta": False},
    })
    return rec


def ethena(staged, att):
    rd = Read(staged, "ethena-minting-rlusd-usat-onboarding-ops")
    tl = att["target_contract"]
    delay = word_int(rd.call("ethena_min_delay", tl, "0xf27a0c92"))
    assert delay == att["observed_delay_seconds"] == 86400 and att["documented_delay_seconds"] == 604800
    ops = []
    for i, key in ((1, "ethena_op1_logs"), (2, "ethena_op2_logs")):
        pend = rd.call(f"ethena_op{i}_pending", tl)
        op = "0x" + rd.calls[f"ethena_op{i}_pending"]["params"][0]["data"][10:]
        assert word_int(pend) == 0 and word_int(rd.call(f"ethena_op{i}_ready", tl)) == 0 and word_int(rd.call(f"ethena_op{i}_done", tl)) == 1
        assert word_int(rd.call(f"ethena_op{i}_timestamp", tl)) == 1          # OpenZeppelin _DONE_TIMESTAMP
        assert op in att["onchain_observed"]
        logs = staged["transitions"]["logs"][key]
        assert len(logs) == 1 and logs[0]["topics"][0] == CALL_EXECUTED and logs[0]["topics"][1] == op and logs[0]["address"] == tl.lower()
        assert word_addr(logs[0]["data"][2:66]) == "0xe3490297a08d6fC8Da46Edb7B6142E4F461b62D3"      # EthenaMinting
        rc = _receipt(staged, logs[0]["transactionHash"])
        assert rc["block_number"] == int(logs[0]["blockNumber"], 16) == staged["transitions"]["blocks"][f"ethena_op{i}_executed_block"]
        ops.append((op, rc))
    assert [o for o, _ in ops] == ["0x1fe5e3e892708310bbfcf50efc03a1b8e21e0d0042035d7e8315e0cd5f26d85b",
                                   "0x0ca0fcc4856b87f3df9a74532bd60db58d1310c27c17e7d9bfa8a56846f57a90"]
    quote = rd.r["doc"]["verbatimSnippet"]
    assert "7 day time-locks" in quote and rd.r["doc"]["quoteStatus"] == "VERBATIM_MATCH_REDIRECTED"
    url, first = rd.r["doc"]["finalUrl"], rd.r["doc"]["url"]
    assert url == "https://docs.ethena.fi/technical-design/key-trust-assumptions.md" and first.endswith("/solution-design/key-trust-assumptions.md")
    (o1, r1), (o2, r2) = ops
    onchain = (f"EthenaTimelockController {tl}: getMinDelay() = {delay}s (1d). Operations {o1} and {o2}, pending at Sprint 14's pin "
               f"#{_num(int(att['block_number']))} (record {att['id']}), have executed: isOperationDone = true and isOperationPending = "
               f"false for both. Their CallExecuted events, each calling EthenaMinting 0xe3490297a08d6fC8Da46Edb7B6142E4F461b62D3, are at "
               f"block {_num(r1['block_number'])} ({_utc(r1['block_utc'])}; transaction {r1['tx_hash']}) and block "
               f"{_num(r2['block_number'])} ({_utc(r2['block_utc'])}; transaction {r2['tx_hash']}), after their ETAs of 14 November "
               f"2026. Read on {READ_DAY} at finalized Ethereum block {_num(rd.block)} (two RPC providers, identical responses).")
    documented = (f"'{quote}' (docs.ethena.fi/technical-design/key-trust-assumptions.md, read on {READ_DAY}; the earlier path "
                  f"/solution-design/key-trust-assumptions now leads there)")
    rec = _base(att, rd)
    rec.update({
        "classification": "parameter_delta",
        "call_args": [], "call_signature": "getMinDelay()", "check_type": "eth_call",
        "docs_url": url, "documented_reference": documented, "onchain_observed": onchain,
        "documented_delay_seconds": 604800, "observed_delay_seconds": delay,
        "observed_delay_source": {"contract": tl, "selector": "0xf27a0c92", "getter": "getMinDelay()"},
        "repro_calldata": "0xf27a0c92", "selector_or_slot": "0xf27a0c92",
        "extra_calls": [{"to": tl, "signature": f"isOperationDone(bytes32)(bool) {o1}"}, {"to": tl, "signature": f"isOperationDone(bytes32)(bool) {o2}"}],
        "summary_short": "Timelock minimum is 1 day; docs say 7 days; RLUSD and USAT onboarding executed",
        "surface": "EthenaTimelockController 1d delay — RLUSD & USAT collateral onboarding executed 16 Nov 2026 (docs: 7-day time-locks)",
        "transition": {"block_number": r1["block_number"], "block_hash": r1["block_hash"], "block_time_utc": r1["block_utc"],
                       "transaction": r1["tx_hash"], "change": f"operations {o1} and {o2} executed (second at block {r2['block_number']}, transaction {r2['tx_hash']})",
                       "notified_by_pacta": False},
    })
    return rec


def _base(att, rd):
    """The fields every new record shares, from its attested predecessor and the read."""
    return {
        "base_eas_uid": None, "block_hash": rd.block_hash, "block_number": rd.block, "block_time_utc": rd.block_time,
        "caip2": "eip155:1", "category": att["category"], "chain": "ethereum", "chain_id": 1, "chain_label": "Ethereum",
        "controller_address": None, "controller_kind": None, "documentation_comparison": "compared",
        "documented_delay_seconds": None, "eip1967_admin": None, "eip1967_implementation": None,
        "governance_url": None, "is_eip1967_proxy": False, "observed_delay_seconds": None, "observed_delay_source": None,
        "paired_contract": None, "paired_label": None, "protocol": att["protocol"], "provenance": "rpc_pinned", "read_at_utc": rd.read_at,
        "rpc_env_var": "$ETH_RPC_URL", "safe_quorum": None, "supersedes": att["id"],
        "target_contract": att["target_contract"], "target_label": att["target_label"],
        "upstream_controller": None, "upstream_kind": None,
        "verification": (f"Read once on {READ_DAY} on two independent public RPC providers at the same finalized block (identical answers on "
                         f"every call); the documentation was read the same day. Not re-read by a second seat."),
    }


def compose(staged, idx):
    att = {e["id"]: e for e in idx["entries"]}
    out = [ccip(staged, att["chainlink-ccip-timelock-proposers-s24"]), polygon(staged, att["polygon-bridge-mapping-safe-4of13-s30"]),
           ethena(staged, att["ethena-minting-rlusd-usat-onboarding-ops"])]
    for rid, rec in zip(RECORDS, out):
        rec["id"] = rid
        rec["family"] = None
        rec["slug"] = None
        assert rec["supersedes"] == RECORDS[rid]
    return out


def render(pinned, idx, staged):
    import build_site as BS            # the site's slug rule (lazy: build_site is heavy)
    recs = compose(staged, idx)
    for r in recs:
        r["slug"] = BS.protocol_slug(r["protocol"])
        r["family"] = {"chainlink-ccip": "chainlink", "polygon-bridge": "polygon", "ethena-usde-susde": "ethena"}[r["slug"]]
    recs = [dict(sorted(r.items())) for r in recs]
    out = dict(pinned)
    sec = dict(pinned.get(KEY) or {"description": SECTION_NOTE, "entries": []})
    keep = [e for e in sec["entries"] if e["id"] not in RECORDS]
    sec = {"description": SECTION_NOTE, "entries": sorted(keep + recs, key=lambda e: e["id"])}
    keys = [k for k in out if k != KEY]
    out = {k: out[k] for k in keys}
    out[KEY] = sec
    out["summary"] = {**{k: v for k, v in pinned["summary"].items() if k != KEY}, KEY: len(sec["entries"])}
    base = pinned["description"].split(" Further RPC-pinned records of EAS-attested protocols:", 1)[0]
    names = sorted({e["protocol"] for e in sec["entries"]})
    out["description"] = (base + f" Further RPC-pinned records of EAS-attested protocols: {len(sec['entries'])} "
                          f"({', '.join(names)}), listed under {KEY}; not EAS-attested and not counted above.")
    return out


def main(argv):
    raw = open(PINNED, encoding="utf-8").read()
    pinned = json.loads(raw)
    idx = json.load(open(INDEX, encoding="utf-8"))
    staged = json.load(open(STAGED, encoding="utf-8"))
    new = render(pinned, idx, staged)
    text = json.dumps(new, indent=2, ensure_ascii=False) + "\n"
    if "--check" in argv:
        ok = text == raw
        print("rpc-pinned.json carries the three records of 2 December 2026" if ok else "rpc-pinned.json differs from the staged records")
        return 0 if ok else 1
    if json.dumps(pinned, indent=2, ensure_ascii=False) + "\n" != raw:
        raise SystemExit("rpc-pinned.json is not in the canonical indent-2 form; refusing to reformat it")
    open(PINNED, "w", encoding="utf-8").write(text)
    print("rpc-pinned.json:", "unchanged" if text == raw else f"wrote {', '.join(RECORDS)} under {KEY}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
