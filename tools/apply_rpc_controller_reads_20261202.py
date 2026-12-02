#!/usr/bin/env python3
"""Write the two RPC-pinned records re-read on 2 December 2026 with their controllers into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_controller_reads_20261202.py            # replace the two records in "entries" and add their block times
    python3 tools/apply_rpc_controller_reads_20261202.py --check    # exit 1 when rpc-pinned.json or block-times.json differs

Input: tools/staged/controller-reads-20261202.json (every eth_call, eth_getCode and eth_getStorageAt answer at a finalized block, identical
on two public RPC providers, and the two records as proposed). Each record keeps its id, its 43 keys and its classification
(rpc_observed; the documentation is not compared): no status moves, no record added or removed. The harvest Safe is a new
controller address, so the graph manifest gains one controller node and one governed_by_controller edge.
  - harvest-finance-control-plane: the FARM token's controller is governance() (owner() is not a getter of this token), a Gnosis Safe
    2-of-3, read at Ethereum #26,544,816.
  - spark-usdc-vault-base-control-plane: the vault's owner() Executor, its curator() Safe 2-of-2 and guardian() Safe 2-of-3, read at
    Base #65,261,872; the curator() and guardian() addresses, timelock() and the Executor's delay() are the answers at the earlier
    finalized block Base #65,236,929, and the record says so (observed_delay_seconds, a figure of the record's own block, stays null).
Every address, count, block, hash and delay is read from the staged answers and checked against the proposed record; a figure the
staged answers do not hold is not written (the proposed spark text's asset(), GUARDIAN_ROLE and "sole" clauses are left out)."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from onboarding_scan import eip55, keccak  # noqa: E402  (pure keccak / EIP-55 helpers)

PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
STAGED = os.path.join(HERE, "staged", "controller-reads-20261202.json")
BLOCK_TIMES = os.path.join(HERE, "staged", "block-times.json")
IDS = ("harvest-finance-control-plane", "spark-usdc-vault-base-control-plane")


def word(h, i=0):
    return h[2 + 64 * i:2 + 64 * (i + 1)]


def uint(h, i=0):
    return int(word(h, i), 16)


def addr(h, i=0):
    w = word(h, i)
    assert len(w) == 64 and w[:24] == "0" * 24, h
    return eip55("0x" + w[24:])


def addrs(h):
    assert uint(h, 0) == 32, h
    return [addr(h, 2 + i) for i in range(uint(h, 1))]


def n(x):
    return f"{x:,}"


def code_size(code, rec):
    """The runtime code's byte count, after checking its size and keccak256 equal the record's (the code did not change)."""
    raw = bytes.fromhex(code[2:])
    assert (len(raw), "0x" + keccak(raw).hex()) == (rec["bytecode_bytes"], rec["bytecode_keccak256"]), rec["id"]
    return len(raw)


class Reads:
    def __init__(self, st):
        self.st, self.r = st, st["reads"]

    def get(self, key, chain, block, to, call):
        x = self.r[key]
        assert (x["chain"], x["block"], x["to"].lower(), x["call"]) == (chain, block, to.lower(), call), (key, x)
        return x["result"]


def harvest(st, rd, old):
    b = st["blocks"]["ethereum"]
    farm = old["target_contract"]
    code = rd.get("harvest.code", "ethereum", b["number"], farm, "eth_getCode")
    assert uint(rd.get("harvest.impl_slot", "ethereum", b["number"], farm, "eth_getStorageAt(0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc)")) == 0
    assert uint(rd.get("harvest.admin_slot", "ethereum", b["number"], farm, "eth_getStorageAt(0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103)")) == 0
    safe = addr(rd.get("harvest.governance", "ethereum", b["number"], farm, "governance()"))
    th = uint(rd.get("harvest.safe_threshold", "ethereum", b["number"], safe, "getThreshold()"))
    ow = addrs(rd.get("harvest.safe_owners", "ethereum", b["number"], safe, "getOwners()"))
    size = code_size(code, old)
    rec = dict(old)
    rec.update({
        "block_number": b["number"], "block_hash": b["hash"], "call_signature": "governance()", "selector_or_slot": "0x5aa6e675",
        "repro_calldata": "0x5aa6e675", "controller_address": safe, "controller_kind": "multisig_safe", "safe_quorum": f"{th}-of-{len(ow)}",
        "extra_calls": [{"to": safe, "signature": "getThreshold()(uint256)"}, {"to": safe, "signature": "getOwners()(address[])"}],
        "onchain_observed": (f"FARM Reward Token ({farm}) read on Ethereum Mainnet at finalized block #{n(b['number'])} ({n(size)} bytes runtime "
                             f"code). EIP-1967 implementation and admin storage slots are both zero (non-EIP-1967 contract). governance() = "
                             f"Gnosis Safe {th}-of-{len(ow)} {safe} (getThreshold() = {th}, getOwners().length = {len(ow)}; gates "
                             f"addMinter/setStorage)."),
    })
    return rec


def spark(st, rd, old):
    b, e = st["blocks"]["base"], st["blocks"]["base_earlier"]
    vault = old["target_contract"]
    code = rd.get("spark_vault.code", "base", b["number"], vault, "eth_getCode")
    assert uint(rd.get("spark_vault.impl_slot", "base", b["number"], vault, "eth_getStorageAt(0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc)")) == 0
    assert uint(rd.get("spark_vault.admin_slot", "base", b["number"], vault, "eth_getStorageAt(0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103)")) == 0
    exe = addr(rd.get("spark_vault.owner", "base", b["number"], vault, "owner()"))
    assert addr(rd.get("spark_vault.owner_earlier", "base", e["number"], vault, "owner()")) == exe
    cur = addr(rd.get("spark_vault.curator", "base", e["number"], vault, "curator()"))
    grd = addr(rd.get("spark_vault.guardian", "base", e["number"], vault, "guardian()"))
    tl = uint(rd.get("spark_vault.timelock", "base", e["number"], vault, "timelock()"))
    delay = uint(rd.get("spark_executor.delay", "base", e["number"], exe, "delay()"))
    c_th = uint(rd.get("spark_vault.curator_threshold", "base", b["number"], cur, "getThreshold()"))
    c_ow = addrs(rd.get("spark_vault.curator_owners", "base", b["number"], cur, "getOwners()"))
    g_th = uint(rd.get("spark_vault.guardian_threshold", "base", b["number"], grd, "getThreshold()"))
    g_ow = addrs(rd.get("spark_vault.guardian_owners", "base", b["number"], grd, "getOwners()"))
    opr = eip55("0xfda082e00ef89185d9db7e5dcd8c5505070f5a3b")
    assert uint(rd.get("spark_executor.submission_role_receiver", "base", b["number"], exe, f"hasRole(SUBMISSION_ROLE, {opr})")) == 1
    assert uint(rd.get("spark_executor.default_admin_self", "base", b["number"], exe, f"hasRole(DEFAULT_ADMIN_ROLE, {exe})")) == 1
    sub = addr(rd.get("spark_receiver.l1_authority", "base", b["number"], opr, "l1Authority()"))
    size = code_size(code, old)
    rec = dict(old)
    rec.update({
        # the vault timelock() is read at the earlier block only: the record keeps observed_delay_seconds null (a field of the record's
        # own block) and states the delay with its block in onchain_observed
        "block_number": b["number"], "block_hash": b["hash"], "observed_delay_seconds": None, "safe_quorum": f"{c_th}-of-{len(c_ow)}",
        "paired_contract": cur, "paired_label": "Spark Base Vault Curator Gnosis Safe", "upstream_controller": opr, "upstream_kind": "contract_controller",
        "extra_calls": [{"to": cur, "signature": "getThreshold()(uint256)"}, {"to": grd, "signature": "getThreshold()(uint256)"},
                        {"to": opr, "signature": "l1Authority()(address)"}],
        "onchain_observed": (f"Spark MetaMorpho vault ({vault}) read on Base Mainnet at finalized block #{n(b['number'])} ({n(size)} bytes runtime "
                             f"code). EIP-1967 implementation and admin storage slots are both zero (non-EIP-1967 contract). owner() = Executor "
                             f"{exe} (it holds its own DEFAULT_ADMIN_ROLE; SUBMISSION_ROLE is held by the OptimismReceiver {opr}, whose "
                             f"l1Authority() is the Ethereum SubProxy {sub}). curator() = Gnosis Safe {c_th}-of-{len(c_ow)} {cur}; guardian() = "
                             f"Gnosis Safe {g_th}-of-{len(g_ow)} {grd}. Read at the earlier finalized block #{n(e['number'])}: the curator() and "
                             f"guardian() addresses, timelock() = {n(tl)} s ({tl // 86400} days) and the Executor's delay() = {delay}."),
    })
    return rec


def compose(st, pinned):
    rd = Reads(st)
    cur = {x["id"]: x for x in pinned["entries"]}
    out = {IDS[0]: harvest(st, rd, cur[IDS[0]]), IDS[1]: spark(st, rd, cur[IDS[1]])}
    prop = {x["id"]: x for x in st["proposedRecords"]}
    for i, rec in out.items():
        p, old = prop[i], cur[i]
        assert list(rec) == list(old) == list(p) and len(rec) == 43, i
        for k in rec:   # every structured field equals the proposal (addresses compared case-blind); only the prose is composed here
            if k == "onchain_observed":
                continue
            if (i, k) == (IDS[1], "observed_delay_seconds"):   # proposed 864,000 s: read at #65,236,929, not at the record's block
                assert rec[k] is None and p[k] == 864000, (rec[k], p[k])
                continue
            a, b_ = json.dumps(rec[k]).lower(), json.dumps(p[k]).lower()
            assert a == b_, (i, k, rec[k], p[k])
        assert (rec["classification"], rec["provenance"]) == (old["classification"], old["provenance"]), i
    return out


def block_time_pins(st):
    pins = []
    for key in ("ethereum", "base"):
        b = st["blocks"][key]
        pins.append({"chain": key, "block_number": b["number"], "block_hash": b["hash"], "timestamp": b["timestamp"], "block_time_utc": b["block_time_utc"],
                     "records": ["rpc_pinned"], "sprints": [], "summary_states_time": False,
                     "providers": [{"url": u, "hash": b["hash"], "timestamp": hex(b["timestamp"])} for u in b["providers"]]})
    return pins


def render(st):
    pinned = json.load(open(PINNED, encoding="utf-8"))
    recs = compose(st, pinned)
    pinned["entries"] = [recs.get(x["id"], x) for x in pinned["entries"]]
    bt = json.load(open(BLOCK_TIMES, encoding="utf-8"))
    have = {(p["chain"], p["block_number"]) for p in bt["pins"]}
    for p in block_time_pins(st):
        if (p["chain"], p["block_number"]) in have:
            q = next(x for x in bt["pins"] if (x["chain"], x["block_number"]) == (p["chain"], p["block_number"]))
            assert q["block_hash"] == p["block_hash"] and "rpc_pinned" in q["records"], q
        else:
            bt["pins"].append(p)
    bt["pins"].sort(key=lambda p: (0 if p["chain"] == "ethereum" else 1, p["block_number"]))
    return (json.dumps(pinned, indent=2, ensure_ascii=False) + "\n", json.dumps(bt, indent=1, ensure_ascii=False) + "\n")


def main(argv):
    st = json.load(open(STAGED, encoding="utf-8"))
    new_p, new_b = render(st)
    old_p, old_b = open(PINNED, encoding="utf-8").read(), open(BLOCK_TIMES, encoding="utf-8").read()
    if "--check" in argv:
        bad = [p for p, a, b in ((PINNED, old_p, new_p), (BLOCK_TIMES, old_b, new_b)) if a != b]
        print("in sync" if not bad else "DRIFT: " + ", ".join(os.path.relpath(p, ROOT) for p in bad))
        return 1 if bad else 0
    for p, a, b in ((PINNED, old_p, new_p), (BLOCK_TIMES, old_b, new_b)):
        if a != b:
            with open(p, "w", encoding="utf-8") as f:
                f.write(b)
    print("rpc-pinned.json: 2 records written (" + ", ".join(IDS) + "); block-times.json: 2 pins")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
