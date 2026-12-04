#!/usr/bin/env python3
"""Write 34 reviewed RPC-pinned records that compare the documentation into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_records_compared_20261204.py            # write the records, their protocol rows, the counts and the sentences
    python3 tools/apply_rpc_records_compared_20261204.py --check    # exit 1 when rpc-pinned.json or block-times.json differs from what this writes

Input: tools/staged/rpc-compared-records-20261203.json, the 35 reviewed records (47 keys each, accepted 35 of 35 by an independent
review on 3 December 2026; verbatim but for the capture named by chain in each verification text; entries_sha256 pins them), and tools/staged/rpc-compared-block-reads-20261203.json (each
pinned block's eth_getBlockByNumber answer on two independent providers, cut from two-provider RPC captures).

Each record compares the documentation with the chain (documentation_comparison: compared) for a protocol that is RPC-pinned today (no
Base-EAS-attested Sprint record): 6 parameter_delta and 29 aligned_baseline records of 34 protocols. They are RPC-pinned and NOT
EAS-attested (provenance rpc_pinned, base_eas_uid null, no sprint number), written verbatim under rpc-pinned.json "entries" after their
protocol's earlier records, so the RPC-pinned protocol count (135) does not change; the record count does. One master record, 3F's
3f-pm-owner-steakhouse-safe-quorum-rpc-20261202, is already in entries (tools/apply_rpc_record_3f_20261203.py, from 3F's raw reads of
3 December 2026) and is kept as that script writes it; this script writes the other 34. Each new block joins tools/staged/block-times.json
with the hash and timestamp both providers returned."""
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from apply_rpc_record_3f_20261203 import compared_description  # noqa: E402  (the shared compared-records note)

PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
MASTER = os.path.join(HERE, "staged", "rpc-compared-records-20261203.json")
BLOCK_READS = os.path.join(HERE, "staged", "rpc-compared-block-reads-20261203.json")
BLOCK_TIMES = os.path.join(HERE, "staged", "block-times.json")
REVIEWED_SHA256 = "770284dd8b3b3131bc617d997e48f06f8049c067d93342d91ceaa12f10fae8c1"   # the reviewed file the entries are copied from
ENTRIES_SHA256 = "26ca0f9893880520b3a61332c7a338da9fd7987296f55be0d6b12e72084b9a8f"
KEPT = {"3f-pm-owner-steakhouse-safe-quorum-rpc-20261202"}      # already in entries, written by the 3F script
CLASSES = {"parameter_delta", "aligned_baseline"}
READ_DAY = "3 December 2026"


def _utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _blocks(reads):
    out = {}
    for b in reads["blocks"]:
        p0, p1 = b["providers"]
        assert p0["url"] != p1["url"] and (p0["hash"], p0["timestamp"]) == (p1["hash"], p1["timestamp"]), b
        assert int(p0["number"], 16) == int(p1["number"], 16) == b["block_number"], b
        out[(b["chain"], b["block_number"])] = b
    return out


def records(master, reads):
    """The master records this script writes, each checked against the block reads and the RPC-pinned record rules"""
    assert len(master["entries"]) == 35
    blocks = _blocks(reads)
    out = []
    for e in master["entries"]:
        assert len(e) == 47 and e["provenance"] == "rpc_pinned" and e["base_eas_uid"] is None, e["id"]
        assert e["documentation_comparison"] == "compared" and e["classification"] in CLASSES, e["id"]
        assert "sprint" not in e and e["id"].endswith(("-rpc-20261202", "-rpc-20261203")), e["id"]
        b = blocks[(e["chain"], e["block_number"])]
        ts = int(b["providers"][0]["timestamp"], 16)
        assert (e["block_hash"], e["block_time_utc"]) == (b["providers"][0]["hash"], _utc(ts)), e["id"]
        if e["id"] not in KEPT:
            out.append(e)
    assert len(out) == 34 and len({e["id"] for e in out}) == 34
    return out


def render(pinned, master, reads):
    new = records(master, reads)
    have = {e["id"] for e in pinned["entries"]}
    assert KEPT <= have, "3F's compared record must be written first (tools/apply_rpc_record_3f_20261203.py)"
    rows = {x["slug"]: x for x in pinned["protocols"]}
    es = [e for e in pinned["entries"] if e["id"] not in {r["id"] for r in new}]
    for r in new:
        mine = [i for i, e in enumerate(es) if e["slug"] == r["slug"]]
        assert mine and r["slug"] in rows, r["id"]                      # an RPC-pinned protocol with its control-plane record
        first = es[mine[0]]
        assert (first["protocol"], first["chain"], first["category"]) == (r["protocol"], r["chain"], r["category"]), r["id"]
        es.insert(mine[-1] + 1, r)                                     # a protocol's records stay together, its first record first
    out = dict(pinned)
    out["entries"] = es
    ids = {}
    for r in new:
        ids.setdefault(r["slug"], []).append(r["id"])
    out["protocols"] = [{**x, "record_ids": x["record_ids"] + [i for i in ids.get(x["slug"], []) if i not in x["record_ids"]]}
                        for x in pinned["protocols"]]
    assert sorted(r for x in out["protocols"] for r in x["record_ids"]) == sorted(e["id"] for e in es)
    # records counts every entry; protocols, ethereum and base count the protocol rows (unchanged)
    out["summary"] = {**pinned["summary"], "records": len(es)}
    assert out["summary"]["protocols"] == len(out["protocols"]) == len(pinned["protocols"])
    out["description"] = compared_description(pinned["description"], es)
    return out


def block_times(bt, reads, master):
    """block-times.json with every master record's block pinned once (idempotent); an existing pin must carry the same hash"""
    blocks = _blocks(reads)
    used = sorted({(e["chain"], e["block_number"]) for e in master["entries"]}, key=lambda k: (0 if k[0] == "ethereum" else 1, k[1]))
    out = dict(bt, pins=[dict(x) for x in bt["pins"]])
    added = []
    for key in used:
        b = blocks[key]
        p = b["providers"]
        ts = int(p[0]["timestamp"], 16)
        pin = {"chain": b["chain"], "block_number": b["block_number"], "block_hash": p[0]["hash"], "timestamp": ts, "block_time_utc": _utc(ts),
               "records": ["rpc_pinned"], "sprints": [], "summary_states_time": False,
               "providers": [{"url": x["url"], "hash": x["hash"], "timestamp": x["timestamp"]} for x in p]}
        have = [x for x in out["pins"] if (x["chain"], x["block_number"]) == key]
        if have:
            assert have[0]["block_hash"] == pin["block_hash"] and "rpc_pinned" in have[0]["records"], have[0]
        else:
            out["pins"].append(pin)
            added.append(key)
    new_keys = [k for k in used if k not in {(x["chain"], x["block_number"]) for x in bt["pins"]}] or added
    if new_keys:
        eth = [f"#{n:,}" for c, n in new_keys if c == "ethereum"]
        base = [f"#{n:,}" for c, n in new_keys if c == "base"]

        def _list(xs):
            return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
        where = " and ".join(x for x in (f"Ethereum {_list(eth)}" if eth else "", f"Base {_list(base)}" if base else "") if x)
        note = f" The pins of {where} (34 RPC-pinned records that compare the documentation) were read on {READ_DAY} the same way."
        if note not in out["description"]:
            out["description"] += note
    out["pins"].sort(key=lambda x: (0 if x["chain"] == "ethereum" else 1, x["block_number"]))
    return out


def main(argv):
    master = json.load(open(MASTER, encoding="utf-8"))
    canon = json.dumps(master["entries"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    assert hashlib.sha256(canon).hexdigest() == master["entries_sha256"] == ENTRIES_SHA256, "the staged records are not the reviewed ones"
    assert master["reviewed_source_sha256"] == REVIEWED_SHA256
    reads = json.load(open(BLOCK_READS, encoding="utf-8"))
    assert reads["inputs_sha256"]["reviewed_source"] == REVIEWED_SHA256
    raw = open(PINNED, encoding="utf-8").read()
    raw_bt = open(BLOCK_TIMES, encoding="utf-8").read()
    pinned = json.loads(raw)
    text = json.dumps(render(pinned, master, reads), indent=2, ensure_ascii=False) + "\n"
    bt0 = json.loads(raw_bt)
    if "--check" in argv:
        # the block-times note names the blocks this script added; on a re-run they are all present, so the note is kept as it is
        text_bt = json.dumps(block_times(bt0, reads, master), indent=1, ensure_ascii=False) + "\n"
        bad = [n for n, a, b in (("rpc-pinned.json", text, raw), ("block-times.json", text_bt, raw_bt)) if a != b]
        print("rpc-pinned.json carries the 34 compared records; block-times.json their blocks" if not bad
              else ", ".join(bad) + " differ(s) from the staged records")
        return 1 if bad else 0
    if json.dumps(pinned, indent=2, ensure_ascii=False) + "\n" != raw:
        raise SystemExit("rpc-pinned.json is not in the canonical indent-2 form; refusing to reformat it")
    if json.dumps(bt0, indent=1, ensure_ascii=False) + "\n" != raw_bt:
        raise SystemExit("block-times.json is not in the canonical indent-1 form; refusing to reformat it")
    text_bt = json.dumps(block_times(bt0, reads, master), indent=1, ensure_ascii=False) + "\n"
    open(PINNED, "w", encoding="utf-8").write(text)
    open(BLOCK_TIMES, "w", encoding="utf-8").write(text_bt)
    print("rpc-pinned.json:", "unchanged" if text == raw else "wrote the 34 compared records under entries",
          "; block-times.json:", "unchanged" if text_bt == raw_bt else "pinned their new blocks")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
