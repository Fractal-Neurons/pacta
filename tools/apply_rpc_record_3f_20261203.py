#!/usr/bin/env python3
"""Write 3F's 3 December 2026 RPC-pinned record into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_record_3f_20261203.py            # write the record, its protocol row, the counts and the sentences
    python3 tools/apply_rpc_record_3f_20261203.py --check    # exit 1 when rpc-pinned.json or block-times.json differs from what this script writes

Input: tools/staged/3f-rpc-reads-20261203.json (eth_call answers of two public RPC providers at finalized Ethereum block
26,545,835, the same two Safe calls on two archive providers at block 26,545,384, the Safe's runtime bytecode hash and two lines of
docs.3f.xyz/llms-full.txt as served on 2 December 2026). Every address, count, block, hash and quote in the record is read from that
file and checked against the raw ABI words; the prose around them is fixed here.

3F is an RPC-pinned protocol (no Base-EAS-attested Sprint record). Its first record, 3f-control-plane (the ERC1967Factory, 20
November 2026), records the control plane only (documentation not assessed). This second record compares the documentation with the
chain (documentation_comparison: compared): the Signers table lists the STEAKHOUSE co-signer of the 3F_PM_OWNER Safe as a "Safe (2 of
7)"; on chain it is a 3-of-9 Safe. Classification parameter_delta. It is RPC-pinned and NOT EAS-attested (no sprint number, no
summary document, no Base EAS UID), listed under rpc-pinned.json "entries" beside 3F's first record: the RPC-pinned protocol count
(135) does not change, the record count does (one more). The record's block joins tools/staged/block-times.json (the block's hash and
timestamp as both providers returned them; one pin, as tools/apply_rpc_controller_reads_20261202.py adds its two)."""
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from onboarding_scan import keccak  # noqa: E402  (stdlib keccak-256, for EIP-55 address case)

PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
STAGED = os.path.join(HERE, "staged", "3f-rpc-reads-20261203.json")
BLOCK_TIMES = os.path.join(HERE, "staged", "block-times.json")
RID = "3f-pm-owner-steakhouse-safe-quorum-rpc-20261202"
FIRST_RID = "3f-control-plane"
SLUG = "3f"
GET_THRESHOLD, GET_OWNERS = "0xe75235b8", "0xa0e67e2b"
SAFE_141 = "0x41675C099F32341bf84BFc5382aF534df5C7461a"      # Safe v1.4.1 singleton (slot 0 of a Safe proxy)
ZERO32 = "0x" + "00" * 32
READ_DAY = "3 December 2026"
DOCS_DAY = "2-3 December 2026"
COMPARED_NOTE = " Entries that compare the documentation with the chain (documentation_comparison: compared):"
FURTHER_NOTE = " Further RPC-pinned records of EAS-attested protocols:"


def compared_description(description, entries):
    """The description with its compared-records note rebuilt from entries (shared with tools/apply_rpc_records_compared_20261204.py, so
    each script's output is the other's fixed point). The note sits before the "Further RPC-pinned records of EAS-attested protocols"
    sentence, which the Zama and re-read scripts (tools/apply_rpc_record_zama_20261201.py, tools/apply_rpc_reread_20261202.py) rebuild
    from the text before it: both keep it. One compared record is named in full; more are counted by classification, the
    parameter_delta ones named by protocol (each record is listed in its protocol row's record_ids)."""
    comp = [e for e in entries if e.get("documentation_comparison") == "compared"]
    assert all(e["documentation_comparison"] == "not_assessed" and e["classification"] == "rpc_observed" for e in entries if e not in comp)
    head, sep, tail = description.partition(FURTHER_NOTE)
    head, tail = head.split(COMPARED_NOTE, 1)[0], tail.split(COMPARED_NOTE, 1)[0]
    if len(comp) == 1:
        what = f" 1, {comp[0]['protocol']} ({comp[0]['id']}, {comp[0]['classification']})"
    else:
        protos = list(dict.fromkeys(e["protocol"] for e in comp))
        by = {c: [e for e in comp if e["classification"] == c] for c in ("parameter_delta", "protective_delta", "aligned_baseline")}
        assert sum(len(v) for v in by.values()) == len(comp), "a compared record with an unknown classification"
        deltas = list(dict.fromkeys(e["protocol"] for e in by["parameter_delta"]))
        parts = [f"{len(by['parameter_delta'])} parameter_delta ({', '.join(deltas)})"] if by["parameter_delta"] else []
        parts += [f"{len(by[c])} {c}" for c in ("protective_delta", "aligned_baseline") if by[c]]
        what = (f" {len(comp)} records of {len(protos)} protocols, {' and '.join(parts)}, each listed in its protocol row's "
                "record_ids")
    return (head + COMPARED_NOTE + what + "; like every record here they are not EAS-attested. Every other record in entries records "
            "the control plane only (documentation_comparison: not_assessed, classification rpc_observed)." + sep + tail)


def eip55(a):
    a = a.lower().replace("0x", "")
    h = keccak(a.encode()).hex()
    return "0x" + "".join(c.upper() if int(h[i], 16) >= 8 else c for i, c in enumerate(a))


def _num(n):
    return f"{n:,}"


def _uint(words):
    assert len(set(words)) == 1, words                  # both providers return the same word
    return int(words[0], 16)


def _addresses(words):
    assert len(set(words)) == 1, "providers disagree"
    w = words[0][2:]
    assert int(w[:64], 16) == 32
    n = int(w[64:128], 16)
    out = [eip55("0x" + w[128 + 64 * i + 24:128 + 64 * (i + 1)]) for i in range(n)]
    assert len(w) == 128 + 64 * n
    return out


def _cells(line):
    """A Markdown table row as its cell texts: links and backticks dropped, padding trimmed."""
    line = re.sub(r"\[`?(0x[0-9a-fA-F]{40})`?\]\([^)]*\)", r"\1", line)
    return [c.strip().replace("`", "") for c in line.strip().strip("|").split("|")]


def _quote(cells):
    return "| " + " | ".join(cells) + " |"


def compose(s):
    blk = s["block"]
    assert blk["chain"] == "ethereum" and isinstance(blk["number"], int) and re.fullmatch(r"0x[0-9a-f]{64}", blk["hash"])
    assert len(blk["providers"]) == 2 and all(p["hash"] == blk["hash"] and p["number"] == blk["number"] for p in blk["providers"])
    import datetime
    btime = datetime.datetime.fromtimestamp(blk["timestamp"], datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    st, pm = s["safes"]["steakhouse"], s["safes"]["pm_owner"]
    for x in (st, pm):
        assert x["code_bytes"] == 171 and len(set(x["code_sha256"])) == 1, x["address"]
        assert all(eip55("0x" + w[-40:]) == SAFE_141 for w in x["slot0"]), x["address"]           # a Safe v1.4.1 proxy
        assert all(set(v) == {ZERO32} for v in x["eip1967"].values()), x["address"]               # no EIP-1967 slot set
    st_thr, st_own = _uint(st["getThreshold"]), _addresses(st["getOwners"])
    pm_thr, pm_own = _uint(pm["getThreshold"]), _addresses(pm["getOwners"])
    assert (st_thr, len(st_own), pm_thr, len(pm_own)) == (3, 9, 2, 3)
    assert st["address"] in pm_own                       # STEAKHOUSE is a co-signer of 3F_PM_OWNER
    assert st["code_sha256"][0] == s["steakhouse_code_text_sha256"] and re.fullmatch(r"0x[0-9a-f]{64}", s["steakhouse_bytecode_keccak256"])
    h = s["historical"]
    assert h["address"] == st["address"] and int(h["block_hex"], 16) == h["block"] and h["block"] < blk["number"]
    assert len(h["providers"]) == 2 and all(_uint([p["getThreshold"]]) == st_thr and _addresses([p["getOwners"]]) == st_own
                                            for p in h["providers"])
    d = s["docs"]
    pm_cells, st_cells = _cells(d["lines"]["8918"]), _cells(d["lines"]["8946"])
    assert pm_cells == ["3F_PM_OWNER", pm["address"], "2 of 3", "3F_OWNER, ARAGON, STEAKHOUSE", "None"], pm_cells
    assert st_cells == ["STEAKHOUSE", st["address"], "Safe (2 of 7)", "3F_PM_OWNER"], st_cells
    docs_host = d["url"].split("://", 1)[1]
    assert s["read_at_utc"].startswith("2026-12-03") and btime.startswith("2026-12-02")
    providers = " and ".join(p["url"] for p in blk["providers"])
    archive = " and ".join(p["url"] for p in h["providers"])
    onchain = (f"Read on {READ_DAY} at finalized Ethereum block {_num(blk['number'])} (two independent RPC providers, identical responses) "
               f"and at historical block {_num(h['block'])} (two independent archive RPC providers, identical responses): 3F_PM_OWNER "
               f"{pm['address']} ({pm['code_bytes']} bytes, Gnosis Safe v1.4.1 singleton {SAFE_141}) returns getThreshold() = {pm_thr} with "
               f"{len(pm_own)} owners [{', '.join(pm_own)}] (a {pm_thr}-of-{len(pm_own)} Safe). On co-signer Gnosis Safe STEAKHOUSE {st['address']} ({st['code_bytes']} bytes, "
               f"singleton {SAFE_141}), getThreshold() ({GET_THRESHOLD}) returns {st_thr} (0x{st_thr:x}) and getOwners() ({GET_OWNERS}) "
               f"returns {len(st_own)} owners [{', '.join(st_own)}] — a {st_thr}-of-{len(st_own)} Gnosis Safe rather than the "
               f"published '{st_cells[2]}'.")
    documented = (f"'{_quote(pm_cells)}' ({docs_host} L8918) and '{_quote(st_cells)}' ({docs_host} L8946, read on {DOCS_DAY})")
    return {
        "base_eas_uid": None,
        "block_hash": blk["hash"],
        "block_number": blk["number"],
        "block_time_utc": btime,
        "bytecode_bytes": st["code_bytes"],
        "bytecode_keccak256": s["steakhouse_bytecode_keccak256"],
        "caip2": "eip155:1",
        "call_args": [],
        "call_signature": "getThreshold()",
        "category": None,                               # filled from 3F's first record
        "chain": "ethereum",
        "chain_id": 1,
        "chain_label": "Ethereum",
        "check_type": "eth_call",
        "classification": "parameter_delta",
        "controller_address": st["address"],
        "controller_kind": "multisig_safe",
        "docs_url": d["url"],
        "documentation_comparison": "compared",
        "documented_delay_seconds": 0,
        "documented_reference": documented,
        "eip1967_admin": None,
        "eip1967_implementation": None,
        "extra_calls": [{"signature": "getOwners()(address[])", "to": st["address"]},
                        {"signature": "getThreshold()(uint256)", "to": pm["address"]},
                        {"signature": "getOwners()(address[])", "to": pm["address"]}],
        "family": SLUG,
        "governance_url": "https://docs.3f.xyz/protocol/verification-council/",
        "id": RID,
        "is_eip1967_proxy": False,
        "observed_delay_seconds": 0,
        "onchain_observed": onchain,
        "paired_contract": pm["address"],
        "paired_label": f"3F_PM_OWNER ({pm_thr}-of-{len(pm_own)} Verification Council Safe)",
        "protocol": "3F",
        "provenance": "rpc_pinned",
        "read_at_utc": s["read_at_utc"],
        "repro_calldata": GET_THRESHOLD,
        "rpc_env_var": "$ETH_RPC_URL",
        "safe_quorum": f"{st_thr}-of-{len(st_own)}",
        "selector_or_slot": GET_THRESHOLD,
        "slug": SLUG,
        "summary_short": f"Docs list STEAKHOUSE co-signer Safe as 2-of-7; Ethereum Safe is {st_thr}-of-{len(st_own)}",
        "surface": (f"Gnosis Safe getThreshold() and getOwners() on 3F_PM_OWNER co-signer STEAKHOUSE {st['address']} versus published "
                    f"Signers table"),
        "target_contract": st["address"],
        "target_label": "STEAKHOUSE Co-Signer Gnosis Safe (on 3F_PM_OWNER)",
        "upstream_controller": None,
        "upstream_kind": None,
        "verification": (f"Read once on {READ_DAY} on two independent public RPC providers at the same finalized block {_num(blk['number'])} "
                         f"({blk['hash']}; {providers}) and on two independent archive RPC providers at block {_num(h['block'])} "
                         f"({archive}), with identical answers on every provider; not re-read by a second seat. Input SHA-256 "
                         f"{s['inputs_sha256']['rpc_reads']}."),
    }


def render(pinned, staged):
    rec = compose(staged)
    es = [e for e in pinned["entries"] if e["id"] != RID]
    i = next(k for k, e in enumerate(es) if e["id"] == FIRST_RID)
    first = es[i]
    assert first["slug"] == SLUG and first["protocol"] == rec["protocol"] and first["chain"] == rec["chain"]
    rec["category"] = first["category"]
    es.insert(i + 1, rec)                                # 3F's records stay together, its first record first
    out = dict(pinned)
    out["entries"] = es
    rows = []
    for x in pinned["protocols"]:
        if x["slug"] == SLUG and RID not in x["record_ids"]:   # appended once; a later 3F record keeps its place after it
            x = {**x, "record_ids": x["record_ids"] + [RID]}
        rows.append(x)
    out["protocols"] = rows
    assert {x["slug"] for x in rows} == {e["slug"] for e in es}
    assert sorted(r for x in rows for r in x["record_ids"]) == sorted(e["id"] for e in es)
    # records counts every entry; protocols, ethereum and base count the protocols (as the description's first sentence does)
    out["summary"] = {**pinned["summary"], "records": len(es)}
    by = {c: sum(x["chain"] == c for x in rows) for c in ("ethereum", "base")}
    assert out["summary"]["protocols"] == len(rows) and all(out["summary"][c] == by[c] for c in by)
    out["description"] = compared_description(pinned["description"], es)
    return out


def block_times(bt, staged, rec):
    """block-times.json with the record's block pinned once (idempotent): hash and timestamp as the staged read gives them for both
    providers; an existing pin for the block must carry the same hash"""
    b = staged["block"]
    assert len(b["providers"]) == 2 and all(p["hash"] == b["hash"] and p["number"] == b["number"] for p in b["providers"]), b["providers"]
    utc = datetime.datetime.fromtimestamp(b["timestamp"], datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert (rec["block_number"], rec["block_hash"], rec["block_time_utc"]) == (b["number"], b["hash"], utc), rec["id"]
    pin = {"chain": b["chain"], "block_number": b["number"], "block_hash": b["hash"], "timestamp": b["timestamp"], "block_time_utc": utc,
           "records": ["rpc_pinned"], "sprints": [], "summary_states_time": False,
           "providers": [{"url": p["url"], "hash": b["hash"], "timestamp": hex(b["timestamp"])} for p in b["providers"]]}
    out = dict(bt, pins=[dict(x) for x in bt["pins"]])
    note = f" The pin of Ethereum #{b['number']:,} (3F's second RPC-pinned record) was read on {READ_DAY} the same way."
    if note not in out["description"]:
        out["description"] += note
    have = [x for x in out["pins"] if (x["chain"], x["block_number"]) == (pin["chain"], pin["block_number"])]
    if have:
        assert have[0]["block_hash"] == pin["block_hash"] and "rpc_pinned" in have[0]["records"], have[0]
    else:
        out["pins"].append(pin)
    out["pins"].sort(key=lambda x: (0 if x["chain"] == "ethereum" else 1, x["block_number"]))
    return out


def main(argv):
    raw = open(PINNED, encoding="utf-8").read()
    raw_bt = open(BLOCK_TIMES, encoding="utf-8").read()
    pinned = json.loads(raw)
    staged = json.load(open(STAGED, encoding="utf-8"))
    new = render(pinned, staged)
    text = json.dumps(new, indent=2, ensure_ascii=False) + "\n"
    rec = next(e for e in new["entries"] if e["id"] == RID)
    text_bt = json.dumps(block_times(json.loads(raw_bt), staged, rec), indent=1, ensure_ascii=False) + "\n"
    if "--check" in argv:
        bad = [n for n, a, b in (("rpc-pinned.json", text, raw), ("block-times.json", text_bt, raw_bt)) if a != b]
        print("rpc-pinned.json carries 3F's 3 December 2026 record; block-times.json its block" if not bad
              else ", ".join(bad) + " differ(s) from the staged record")
        return 1 if bad else 0
    if json.dumps(pinned, indent=2, ensure_ascii=False) + "\n" != raw:
        raise SystemExit("rpc-pinned.json is not in the canonical indent-2 form; refusing to reformat it")
    if json.dumps(json.loads(raw_bt), indent=1, ensure_ascii=False) + "\n" != raw_bt:
        raise SystemExit("block-times.json is not in the canonical indent-1 form; refusing to reformat it")
    open(PINNED, "w", encoding="utf-8").write(text)
    open(BLOCK_TIMES, "w", encoding="utf-8").write(text_bt)
    print("rpc-pinned.json:", "unchanged" if text == raw else f"wrote {RID} under entries",
          "; block-times.json:", "unchanged" if text_bt == raw_bt else f"pinned Ethereum #{staged['block']['number']:,}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
