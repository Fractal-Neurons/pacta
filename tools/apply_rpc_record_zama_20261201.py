#!/usr/bin/env python3
"""Write Zama's 1 December 2026 RPC-pinned record into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_record_zama_20261201.py            # write the record, its count and its sentence
    python3 tools/apply_rpc_record_zama_20261201.py --check    # exit 1 when rpc-pinned.json differs from what this script writes

Input: tools/staged/zama-rpc-reads-20261201.json (the Ethereum reads of the 1 December 2026 dual-RPC proof at finalized block
26,535,283 and three documentation lines quoted from same-day snapshots). Every address, count, block, hash and quote in the record
is read from that file; the prose around them is fixed here.

Zama's Sprint 33 record (zama-token-not-upgradeable-s33) is Base-EAS-attested and stays as attested in index.json. This record is
RPC-pinned and NOT EAS-attested (no sprint number, no summary document, no Base EAS UID). It belongs to an EAS-attested protocol,
so it is listed under rpc-pinned.json "records_in_attested_protocols", never under "entries" (the RPC-pinned protocols): no
EAS-attested record or protocol count and no RPC-pinned protocol count changes. Its documentation comparison is made
("documentation_comparison": "compared"), and its classification is parameter_delta: the governance page lists the operator
staking contracts as contracts that cannot be upgraded; all 18 are upgradeable proxies owned by the Protocol DAO."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
INDEX = os.path.join(ROOT, "docs", "api", "v1", "index.json")
STAGED = os.path.join(HERE, "staged", "zama-rpc-reads-20261201.json")
KEY = "records_in_attested_protocols"
RID = "zama-operator-staking-upgradeable-rpc-20261201"
ATTESTED_RID = "zama-token-not-upgradeable-s33"
ZERO32 = "0x" + "00" * 32
IMPL_SLOT = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc"   # EIP-1967 implementation slot
SECTION_NOTE = ("RPC-pinned records of protocols that also have Base-EAS-attested Sprint records in /api/v1/index.json. Like every record "
                "in this file they are NOT EAS-attested (no sprint number, no summary document, no Base EAS UID) and are not counted in "
                "index.json or in any EAS-attested count; they are also not counted as RPC-pinned protocols. Unlike the entries above, "
                "each compares the documentation with the chain (documentation_comparison: compared).")


def _num(n):
    return f"{n:,}"


def compose(staged, attested):
    s = staged
    blk = s["block"]
    assert blk["chain"] == "ethereum" and isinstance(blk["number"], int) and blk["hash"].startswith("0x") and len(blk["hash"]) == 66
    ops, impls, listed = s["operator_staking"], s["implementations"], s["non_upgradeable_listed"]
    rows = s["operator_staking_page_rows"]
    assert [r["address"] for r in rows] == [o["address"] for o in ops]
    n = len(ops)
    # every operator staking contract: an ERC1967 proxy (implementation slot set, admin and beacon empty), same runtime size
    for o in ops:
        assert o["eip1967"]["impl"] != ZERO32 and o["eip1967"]["admin"] == ZERO32 and o["eip1967"]["beacon"] == ZERO32, o["address"]
        assert o["eip1967"]["impl"].lower().endswith(o["implementation"][2:].lower()), o["address"]
    sizes = sorted({o["code_bytes"] for o in ops})
    owners = sorted({o["owner"] for o in ops})
    assert len(sizes) == 1 and len(owners) == 1 and all(o["protocolStaking_owner"] == owners[0] for o in ops)
    owner = owners[0]
    by_impl = {}
    for o in ops:
        by_impl.setdefault(o["implementation"], []).append(o)
    assert {i["address"] for i in impls} == set(by_impl) and all(i["push4_upgradeToAndCall"] for i in impls)
    major = max(by_impl, key=lambda a: len(by_impl[a]))
    minor = [a for a in by_impl if a != major]
    assert len(minor) == 1 and len(by_impl[minor[0]]) == 1
    odd = by_impl[minor[0]][0]
    # the token and the two pausing contracts: no proxy slot, no upgrade selector
    assert [x["name"] for x in listed] == ["ZAMA token", "PauserSet", "PauserSetWrapper"]
    for x in listed:
        assert x["eip1967_all_empty"] and not x["push4_upgradeTo"] and not x["push4_upgradeToAndCall"], x["address"]
    token, pausers = listed[0], listed[1:]
    assert token["address"] == attested["target_contract"]
    gov, stake, addr = s["docs"]
    assert gov["url"].endswith("/governance/governance.md") and stake["url"].endswith("/staking.md") and addr["url"].endswith("/mainnet/ethereum.md")
    assert owner in addr["text"] and addr["text"].startswith("| Protocol DAO ")
    addr_q = addr["text"][:addr["text"].index("`]") + 2]                     # the table cell up to the address, as Sprint 33 quoted the token row
    sprint33_line = attested["documented_reference"].split("' (", 1)[0].lstrip("'")
    assert sprint33_line.startswith("**Some contracts cannot be upgraded**") and gov["text"].startswith(sprint33_line)
    first = ops[0]
    target_label = f"OperatorStaking {first['name']}"
    read_day = "1 December 2026"
    assert s["read_at_utc"].startswith("2026-12-01") and blk["timestamp_utc"].startswith("2026-12-01")
    onchain = (f"All {n} OperatorStaking contracts the addresses page lists are upgradeable ERC1967 proxies owned by the Protocol DAO. "
               f"Read on {read_day} at finalized Ethereum block {_num(blk['number'])} (two RPC providers, identical responses): each is a "
               f"{sizes[0]}-byte proxy (EIP-1967 implementation slot set, admin and beacon slots empty); {len(by_impl[major])} point to "
               f"implementation {major} and 1 ({odd['name']} {odd['address']}) to {minor[0]}; both implementations hold "
               f"upgradeToAndCall(address,bytes), and owner() of every one is the Protocol DAO {owner}, the same as their ProtocolStaking "
               f"contracts' owner(). The ZAMA token {token['address']} and the "
               f"two contracts the addresses page lists under Pausing, {pausers[0]['address']} and {pausers[1]['address']}, have all three "
               f"EIP-1967 slots empty and no upgradeTo(address) or upgradeToAndCall(address,bytes) selector. The operator staking "
               f"contracts are upgradeable by their owner, as the staking page states; the governance page lists them as contracts that "
               f"cannot be upgraded.")
    documented = (f"'{gov['text']}' (docs.zama.org/protocol/protocol-apps/governance/governance.md, read on {read_day}; at Sprint 33 "
                  f"the line read '{sprint33_line}'); '{stake['text']}' (docs.zama.org/protocol/protocol-apps/staking.md); "
                  f"'{addr_q}' (docs.zama.org/protocol/protocol-apps/addresses/mainnet/ethereum.md, which lists the {n} contracts "
                  f"under Operator staking)")
    return {
        "base_eas_uid": None,
        "block_hash": blk["hash"],
        "block_number": blk["number"],
        "block_time_utc": blk["timestamp_utc"],
        "bytecode_bytes": sizes[0],
        "bytecode_keccak256": first["code_keccak"],
        "caip2": "eip155:1",
        "call_args": [],
        "call_signature": None,
        "category": attested["category"],
        "chain": "ethereum",
        "chain_id": 1,
        "chain_label": "Ethereum",
        "check_type": "eth_getStorageAt",
        "classification": "parameter_delta",
        "controller_address": owner,
        "controller_kind": None,
        "docs_url": gov["url"],
        "documentation_comparison": "compared",
        "documented_delay_seconds": None,
        "documented_reference": documented,
        "eip1967_admin": None,
        "eip1967_implementation": first["implementation"],
        "extra_calls": [{"to": first["address"], "signature": "owner()(address)"}],
        "family": "zama",
        "governance_url": None,
        "id": RID,
        "is_eip1967_proxy": True,
        "observed_delay_seconds": None,
        "onchain_observed": onchain,
        "paired_contract": None,
        "paired_label": None,
        "protocol": attested["protocol"],
        "provenance": "rpc_pinned",
        "read_at_utc": s["read_at_utc"],
        "repro_calldata": None,
        "rpc_env_var": "$ETH_RPC_URL",
        "safe_quorum": None,
        "selector_or_slot": IMPL_SLOT,
        "slug": "zama",
        "summary_short": f"Governance page: staking contracts not upgradeable; chain: {n} UUPS proxies",
        "surface": (f"OperatorStaking contracts: {n} ERC1967 UUPS proxies owned by Protocol DAO versus governance page non-upgradeable "
                    f"line; ZAMA token and two pausing contracts have no proxy or upgrade function"),
        "target_contract": first["address"],
        "target_label": target_label,
        "upstream_controller": None,
        "upstream_kind": None,
        "verification": (f"Read once on {read_day} on two independent public RPC providers at the same finalized block ({s['method']}); "
                         f"not re-read by a second seat. Input SHA-256 {s['proof_sha256']}."),
    }


def render(pinned, idx, staged):
    attested = next(e for e in idx["entries"] if e["id"] == ATTESTED_RID)
    rec = compose(staged, attested)
    out = dict(pinned)
    # the section may hold other records of EAS-attested protocols (tools/apply_rpc_reread_20261202.py): they are kept as they are
    keep = [e for e in ((pinned.get(KEY) or {}).get("entries") or []) if e["id"] != RID]
    sec = {"description": SECTION_NOTE, "entries": sorted(keep + [rec], key=lambda e: e["id"])}
    # the section sits right after "entries"; the summary counts it on its own key (computed, never typed)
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
        print("rpc-pinned.json carries Zama's 1 December 2026 record" if ok else "rpc-pinned.json differs from the staged record")
        return 0 if ok else 1
    if json.dumps(pinned, indent=2, ensure_ascii=False) + "\n" != raw:
        raise SystemExit("rpc-pinned.json is not in the canonical indent-2 form; refusing to reformat it")
    open(PINNED, "w", encoding="utf-8").write(text)
    print("rpc-pinned.json:", "unchanged" if text == raw else f"wrote {RID} under {KEY}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
