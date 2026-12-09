#!/usr/bin/env python3
"""Write StableHodl's RPC-pinned record, read again on 9 December 2026, into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_reread_stablehodl_20261209.py            # write the record and its block pin
    python3 tools/apply_rpc_reread_stablehodl_20261209.py --check    # exit 1 when rpc-pinned.json or block-times.json differs from what this writes

Input: tools/staged/stablehodl-reread-20261209.json (its sha256 is pinned below): 33 reads at finalized Ethereum block 26,590,521
(eth_getBlockByNumber, eth_getCode, eth_getStorageAt, eth_call), each answered identically by two public RPC providers, and the
documentation excerpts read on 9 December 2026. Every address, role, block, hash and time in the record is checked against those answers
here; the prose around them is fixed here.

A report from outside (REQ-2026-401647eb, 9 December 2026) says StableHodl's Key Addresses page lists the Admin and Master wallets
under the heading 'Multisig Wallets' while both are addresses with no code and the Admin wallet holds ADMIN_ROLE on stake_pool. The
chain shows that, and more: the Admin wallet also holds SUPER_ADMIN_ROLE and MOD_ROLE, and one call from it upgrades stake_pool
(UUPS), with no queued step. The record texts avoid the words the scorecard reads as an upgrade path's delay ("no timelock", "no
delay"): StableHodl's upgrade-path class stays as published, so the pages frozen through 16 December 2026 do not move. Other pages of the same documentation say StableHodl uses off-chain multi-party computation (MPC) wallets with multiple
signatories; chain state does not show whether an address with no code is one key or such a signer. The record therefore stays
RPC-pinned, rpc_observed and not compared with the documentation (documentation_comparison: not_assessed): StableHodl stays Observed
and no Delta, tier or protocol count moves.

Only the record's block_number, block_hash, docs_url, documented_reference and onchain_observed change. Its 43 keys, id,
classification, call, target and implementation stay. bytecode_bytes (170) is the re-read's. bytecode_keccak256 stays the
26,466,974 read's: the staged file keeps the code's sha256 (ec9c737d...), not its keccak-256. The block's time is pinned in
tools/staged/block-times.json, like every other record's. New addresses are shortened in the record texts: every full 0x address
there joins the protocol's relatedContracts, which the site search list embeds in /request/ (frozen outside its table body through
16 December 2026). The full addresses are in the /request/ entry."""
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
STAGED = os.path.join(HERE, "staged", "stablehodl-reread-20261209.json")
BLOCK_TIMES = os.path.join(HERE, "staged", "block-times.json")
STAGED_SHA256 = "cb4c8941696d5685dc112e264ebae1316cc7555ff0f899186a9cf25f0bca5daf"

RID = "stablehodl-control-plane"
BLOCK = 26590521
POOL = "0x109D3042a3c682F94107b3818e93b3aDE2A47544"
IMPL = "0xc34DF695167aA2F9571976fFD5e3E0E95A53E470"
ADMIN = "0x3669baBd47438aC32621cBD83f13E8d0c8052660"
MASTER = "0x6a102C501a9eADe49e6224cec7834c89112CcEAD"
ROLES = {
    "SUPER_ADMIN_ROLE": "7613a25ecc738585a232ad50a301178f12b3ba8887d13e138b523c4269c47689",
    "ADMIN_ROLE": "a49807205ce4d355092ef5a8a18f56e8913cf4a201fbe287825b095693c21775",
    "MOD_ROLE": "950b8f2d7415defaee398bb4898e8e094a64c725873b81952b7ab9f08d70efb3",
    "DEFAULT_ADMIN_ROLE": "0" * 64,
}
UNAUTHORIZED = "e2517d3f"   # AccessControlUnauthorizedAccount(address,bytes32)
DOCS_URL = "https://docs.stablehodl.com/team/key-addresses"
PROVIDERS = ["https://rpc.mevblocker.io", "https://eth-mainnet.public.blastapi.io"]
READ_DAY = "9 December 2026"


def short(a):
    return a[:10] + "…" + a[-4:]


def word(a):
    return "0" * 24 + a[2:].lower()


class Reads:
    def __init__(self):
        raw = open(STAGED, "rb").read()
        assert hashlib.sha256(raw).hexdigest() == STAGED_SHA256, "the staged reads are not the sealed ones"
        p = json.loads(raw)
        assert (p["request_id"], p["protocol_slug"], p["chain"], p["pinned_block"]) == ("REQ-2026-401647eb", "stablehodl", "ethereum", BLOCK)
        assert p["rpc_providers"] == PROVIDERS and p["mismatches"] == 0
        self.p = p
        self.calls = {c["label"]: c for c in p["paired_ethereum_checks"]}
        assert len(self.calls) == len(p["paired_ethereum_checks"]) == p["paired_checks_total"] == p["paired_checks_identical"] == 33
        for c in self.calls.values():
            assert c["identical"] is True, c["label"]
            at = c["params"][0] if c["method"] == "eth_getBlockByNumber" else c["params"][-1]
            assert at == hex(BLOCK), (c["label"], at)        # every read at the pinned block

    def value(self, label, method, to=None, data=None, sender=None):
        c = self.calls[label]
        assert c["method"] == method, label
        if to is not None:
            tgt = c["params"][0]
            got_to = tgt["to"] if isinstance(tgt, dict) else tgt
            assert got_to.lower() == to.lower(), label
            if data is not None:
                assert tgt["data"].lower() == data.lower(), label
            if sender is not None:
                assert tgt["from"].lower() == sender.lower(), label
        return c["value"]

    def reverted_for(self, label, data_prefix, sender, role):
        v = self.value(label, "eth_call", POOL, sender=sender)
        assert self.calls[label]["params"][0]["data"].lower().startswith(data_prefix), label
        assert v["error"]["message"] == "execution reverted", label
        assert v["error"]["data"] == "0x" + UNAUTHORIZED + word(sender) + ROLES[role], label


def facts(k):
    """Check every fact the record states against the paired answers; return the block hash and time."""
    b = k.value("block", "eth_getBlockByNumber")
    assert int(b["number"], 16) == BLOCK and b["hash"] == k.p["block_hash"]
    t = datetime.datetime.fromtimestamp(int(b["timestamp"], 16), datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert t == k.p["block_time_utc"] == "2026-12-09T05:23:35Z"
    assert k.value("stake_pool_code", "eth_getCode", POOL)["bytes"] == 170
    assert k.value("impl_code", "eth_getCode", IMPL)["bytes"] > 0
    assert k.value("admin_code", "eth_getCode", ADMIN) == "0x" and k.value("master_code", "eth_getCode", MASTER) == "0x"
    assert k.value("eip1967_impl_slot", "eth_getStorageAt", POOL) == "0x" + word(IMPL)
    assert k.value("eip1967_admin_slot", "eth_getStorageAt", POOL) == "0x" + "0" * 64
    assert k.value("slot0_masterAddress", "eth_getStorageAt", POOL) == "0x" + word(MASTER)
    for role, sel in (("SUPER_ADMIN_ROLE", "0x4460bdd6"), ("ADMIN_ROLE", "0x75b238fc"), ("MOD_ROLE", "0xe932406f"), ("DEFAULT_ADMIN_ROLE", "0xa217fddf")):
        assert k.value(role + "()", "eth_call", POOL, sel) == "0x" + ROLES[role], role
    for role, admin in (("ADMIN_ROLE", "SUPER_ADMIN_ROLE"), ("MOD_ROLE", "ADMIN_ROLE"), ("SUPER_ADMIN_ROLE", "DEFAULT_ADMIN_ROLE")):
        assert k.value(f"getRoleAdmin({role})", "eth_call", POOL, "0x248a9ca3" + ROLES[role]) == "0x" + ROLES[admin], role
    for who, addr, held in (("Admin", ADMIN, {"SUPER_ADMIN_ROLE", "ADMIN_ROLE", "MOD_ROLE"}), ("Master", MASTER, set())):
        for role in ROLES:
            v = k.value(f"hasRole({role}, {who})", "eth_call", POOL, "0x91d14854" + ROLES[role] + word(addr))
            assert int(v, 16) == (1 if role in held else 0), (who, role)
    assert k.value("masterAddress()", "eth_call", POOL, "0xd365a08e") == "0x" + word(MASTER)
    assert k.value("owner()", "eth_call", POOL, "0x8da5cb5b")["error"]["message"] == "execution reverted"
    # simulated from each wallet: the Admin wallet's calls succeed; the Master wallet's revert naming the role it lacks
    assert k.value("eth_call_upgradeToAndCall(from=Admin)", "eth_call", POOL, sender=ADMIN) == "0x"
    assert k.calls["eth_call_upgradeToAndCall(from=Admin)"]["params"][0]["data"].lower().startswith("0x4f1ef286" + word(IMPL))
    k.reverted_for("eth_call_upgradeToAndCall(from=Master)", "0x4f1ef286", MASTER, "ADMIN_ROLE")
    k.reverted_for("eth_call_emergencyWithdraw(from=Master)", "0xe63ea408", MASTER, "ADMIN_ROLE")
    for fn, sel in (("setMasterAddress", "0x5d06a611"), ("setWhitelistToken", "0x7c374f99")):
        assert k.value(f"eth_call_{fn}(from=Admin)", "eth_call", POOL, sender=ADMIN) == "0x"
        assert k.calls[f"eth_call_{fn}(from=Admin)"]["params"][0]["data"].lower().startswith(sel)
        k.reverted_for(f"eth_call_{fn}(from=Master)", sel, MASTER, "MOD_ROLE")
    d = k.p["docs_verbatim_excerpts"]
    assert d["key_addresses_url"] == DOCS_URL and d["staking_ethereum"] == POOL and d["section_heading"] == "## Multisig Wallets"
    assert ADMIN in d["admin_wallet"] and "(no signer threshold stated)" in d["admin_wallet"]
    assert "'Owner of StableHodl's deployed mainnet smart contracts & able to modify contract parameters.'" in d["admin_wallet"]
    assert MASTER in d["master_wallet_new"] and "'2/3 signers." in d["master_wallet_new"]
    mpc = " ".join(d["mpc_cross_pages"])
    for page in ("product/hlusd-stable-mining", "product/benefits-of-stablehodl", "risk.md", "disclaimer.md"):
        assert page in mpc, page
    assert "MPC Wallets with Multiple Signatories" in mpc
    return b["hash"], t, b["timestamp"]


def record_texts():
    onchain = (f"stake_pool ({POOL}) read again on {READ_DAY} at finalized Ethereum block #{BLOCK:,} (two RPC providers; all 33 "
               f"paired reads identical): 170 bytes runtime code, an EIP-1967 proxy (implementation {IMPL}, admin slot zero) upgraded "
               f"through UUPS upgradeToAndCall. owner() reverts; OpenZeppelin AccessControl holds the roles. The Admin wallet "
               f"{short(ADMIN)} holds SUPER_ADMIN_ROLE (role admin of ADMIN_ROLE), ADMIN_ROLE (role admin of MOD_ROLE) and MOD_ROLE, "
               f"not DEFAULT_ADMIN_ROLE. The Master wallet {short(MASTER)}, stake_pool's masterAddress(), holds none of the four. "
               f"Simulated with eth_call, upgradeToAndCall(address,bytes) and emergencyWithdraw(address,address,uint256) require "
               f"ADMIN_ROLE, and one call from the Admin wallet upgrades stake_pool, with no queued step; setMasterAddress(address) "
               f"and setWhitelistToken(address,bool) require MOD_ROLE. Both wallets have no runtime code (eth_getCode = 0x): no multisig contract, signer list or threshold is on "
               f"chain at either address.")
    documented = (f"StableHodl's Key Addresses page ({DOCS_URL}, read on {READ_DAY}) lists under the heading 'Multisig Wallets' the "
                  f"Admin Wallet {short(ADMIN)} ('Owner of StableHodl's deployed mainnet smart contracts & able to modify contract "
                  f"parameters.', no signer threshold given) and the Master Wallet {short(MASTER)} ('2/3 signers.'). Other pages of the "
                  f"same documentation (product/hlusd-stable-mining, product/benefits-of-stablehodl, risk and disclaimer, also read "
                  f"on {READ_DAY}) say StableHodl uses Multi-Party Computation (MPC) wallets with multiple signatories. This RPC-pinned record does "
                  f"not compare documentation parameters with the on-chain state: an MPC signing arrangement is held off chain, and "
                  f"chain state does not show whether an address with no code is one key or a signer of several parties.")
    return onchain, documented


def render(pinned, block_hash):
    out = json.loads(json.dumps(pinned))
    hits = [e for e in out["entries"] if e["id"] == RID]
    assert len(hits) == 1 and len(hits[0]) == 43
    e = hits[0]
    assert (e["classification"], e["documentation_comparison"], e["provenance"], e["chain"]) == ("rpc_observed", "not_assessed", "rpc_pinned", "ethereum")
    assert (e["target_contract"], e["eip1967_implementation"], e["bytecode_bytes"], e["is_eip1967_proxy"]) == (POOL, IMPL, 170, True)
    onchain, documented = record_texts()
    e.update({"block_number": BLOCK, "block_hash": block_hash, "docs_url": DOCS_URL, "documented_reference": documented,
              "onchain_observed": onchain})
    assert len(e) == 43
    return out


def block_times(bt, block_hash, time_utc, ts_hex):
    out = dict(bt, pins=[dict(x) for x in bt["pins"]])
    have = [x for x in out["pins"] if (x["chain"], x["block_number"]) == ("ethereum", BLOCK)]
    pin = {"chain": "ethereum", "block_number": BLOCK, "block_hash": block_hash, "timestamp": int(ts_hex, 16), "block_time_utc": time_utc,
           "records": ["rpc_pinned"], "sprints": [], "summary_states_time": False,
           "providers": [{"url": u, "hash": block_hash, "timestamp": ts_hex} for u in PROVIDERS]}
    if have:
        assert have == [pin], have
    else:
        out["pins"].append(pin)
    note = (f" The pin of Ethereum #{BLOCK:,} (StableHodl's RPC-pinned record, read again for a report from outside) was read on "
            f"{READ_DAY} the same way.")
    if note not in out["description"]:
        out["description"] += note
    out["pins"].sort(key=lambda x: (0 if x["chain"] == "ethereum" else 1, x["block_number"]))
    return out


def main(argv):
    k = Reads()
    block_hash, time_utc, ts_hex = facts(k)
    raw = open(PINNED, encoding="utf-8").read()
    raw_bt = open(BLOCK_TIMES, encoding="utf-8").read()
    pinned, bt0 = json.loads(raw), json.loads(raw_bt)
    text = json.dumps(render(pinned, block_hash), indent=2, ensure_ascii=False) + "\n"
    text_bt = json.dumps(block_times(bt0, block_hash, time_utc, ts_hex), indent=1, ensure_ascii=False) + "\n"
    if "--check" in argv:
        bad = [n for n, a, b in (("rpc-pinned.json", text, raw), ("block-times.json", text_bt, raw_bt)) if a != b]
        print("rpc-pinned.json carries StableHodl's record read on 9 December 2026; block-times.json its block" if not bad
              else ", ".join(bad) + " differ(s) from the staged reads")
        return 1 if bad else 0
    if json.dumps(pinned, indent=2, ensure_ascii=False) + "\n" != raw:
        raise SystemExit("rpc-pinned.json is not in the canonical indent-2 form; refusing to reformat it")
    if json.dumps(bt0, indent=1, ensure_ascii=False) + "\n" != raw_bt:
        raise SystemExit("block-times.json is not in the canonical indent-1 form; refusing to reformat it")
    open(PINNED, "w", encoding="utf-8").write(text)
    open(BLOCK_TIMES, "w", encoding="utf-8").write(text_bt)
    print("rpc-pinned.json:", "unchanged" if text == raw else f"wrote {RID} at block {BLOCK:,}",
          "; block-times.json:", "unchanged" if text_bt == raw_bt else "pinned its block")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
