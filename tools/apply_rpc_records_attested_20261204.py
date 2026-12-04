#!/usr/bin/env python3
"""Write 19 reviewed RPC-pinned records of EAS-attested protocols into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_records_attested_20261204.py            # write the records, their count, the sentence and their block pins
    python3 tools/apply_rpc_records_attested_20261204.py --check    # exit 1 when rpc-pinned.json or block-times.json differs from what this writes

Input: tools/staged/rpc-attested-records-20261204.json, the 19 reviewed records (47 keys each, accepted 19 of 19 by an independent
review on 4 December 2026; verbatim; entries_sha256 pins them), and tools/staged/rpc-attested-block-reads-20261204.json (each pinned
block's eth_getBlockByNumber answer on two independent providers, cut from two-provider RPC captures).

Each record compares the documentation with the chain (documentation_comparison: compared) for one of 18 protocols that have
Base-EAS-attested Sprint records: 9 parameter_delta, 9 aligned_baseline and 1 protective_delta record, read at finalized Ethereum and
Base blocks on 2 December 2026. They are RPC-pinned and NOT EAS-attested (provenance rpc_pinned, base_eas_uid null, no sprint number),
so, like Zama's record of 1 December 2026 and the re-reads of 2 December 2026, they are listed under rpc-pinned.json
"records_in_attested_protocols", never under "entries": no EAS-attested record or protocol count and no RPC-pinned protocol or record
count changes; summary.records_in_attested_protocols counts the section. The attested Sprint records stay in index.json as attested.
Each new block joins tools/staged/block-times.json with the hash and timestamp both providers returned."""
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
INDEX = os.path.join(ROOT, "docs", "api", "v1", "index.json")
RECORDS = os.path.join(HERE, "staged", "rpc-attested-records-20261204.json")
BLOCK_READS = os.path.join(HERE, "staged", "rpc-attested-block-reads-20261204.json")
BLOCK_TIMES = os.path.join(HERE, "staged", "block-times.json")
KEY = "records_in_attested_protocols"
REVIEWED_SHA256 = "22fc4a7b6561fa2295b4d6e9f971513538b40852d0187b340e65fc6f84fed3c1"   # the reviewed file the entries are copied from
ENTRIES_SHA256 = "938a36ebd331"   # prefix; the full value is checked against the staged file's own entries_sha256
CLASSES = {"parameter_delta": 9, "aligned_baseline": 9, "protective_delta": 1}
READ_DAY = "2 December 2026"
FURTHER = " Further RPC-pinned records of EAS-attested protocols:"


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


def records(staged, reads, idx):
    """The staged records, each checked against the block reads, the RPC-pinned record rules and its protocol's attested records"""
    ents = staged["entries"]
    assert len(ents) == 19 and len({e["id"] for e in ents}) == 19
    blocks = _blocks(reads)
    attested = {e["protocol"] for e in idx["entries"]}                     # index.json names a record's protocol, not its slug
    seen = {c: 0 for c in CLASSES}
    for e in ents:
        assert len(e) == 47 and e["provenance"] == "rpc_pinned" and e["base_eas_uid"] is None, e["id"]
        assert e["documentation_comparison"] == "compared" and e["classification"] in CLASSES, e["id"]
        assert "sprint" not in e and e["id"].endswith("-rpc-20261202"), e["id"]
        assert e["protocol"] in attested, e["id"]                            # an EAS-attested protocol (Sprint records in index.json)
        b = blocks[(e["chain"], e["block_number"])]
        ts = int(b["providers"][0]["timestamp"], 16)
        assert (e["block_hash"], e["block_time_utc"]) == (b["providers"][0]["hash"], _utc(ts)), e["id"]
        seen[e["classification"]] += 1
    assert seen == CLASSES, seen
    return ents


def render(pinned, staged, reads, idx):
    new = records(staged, reads, idx)
    ids = {r["id"] for r in new}
    assert not ids & {e["id"] for e in pinned["entries"]}
    sec0 = pinned.get(KEY) or {}
    keep = [e for e in (sec0.get("entries") or []) if e["id"] not in ids]
    assert keep, "the section's earlier records (Zama, the re-reads of 2 December 2026) are written first"
    sec = {"description": sec0["description"], "entries": sorted(keep + new, key=lambda e: e["id"])}
    out = {k: v for k, v in pinned.items() if k != KEY}
    out[KEY] = sec
    # the summary counts the section on its own key (computed, never typed); entries, protocols and chains do not move
    out["summary"] = {**{k: v for k, v in pinned["summary"].items() if k != KEY}, KEY: len(sec["entries"])}
    base = pinned["description"].split(FURTHER, 1)[0]
    names = sorted({e["protocol"] for e in sec["entries"]})
    out["description"] = (base + f"{FURTHER} {len(sec['entries'])} ({', '.join(names)}), listed under {KEY}; not EAS-attested and "
                          "not counted above.")
    return out


def block_times(bt, reads, staged):
    """block-times.json with every record's block pinned once (idempotent); an existing pin must carry the same hash"""
    blocks = _blocks(reads)
    used = sorted({(e["chain"], e["block_number"]) for e in staged["entries"]}, key=lambda k: (0 if k[0] == "ethereum" else 1, k[1]))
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
        note = (f" The pins of {where} (19 RPC-pinned records of EAS-attested protocols that compare the documentation) were read on "
                f"{READ_DAY} the same way.")
        if note not in out["description"]:
            out["description"] += note
    out["pins"].sort(key=lambda x: (0 if x["chain"] == "ethereum" else 1, x["block_number"]))
    return out


def main(argv):
    staged = json.load(open(RECORDS, encoding="utf-8"))
    canon = json.dumps(staged["entries"], sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    assert hashlib.sha256(canon).hexdigest() == staged["entries_sha256"] and staged["entries_sha256"].startswith(ENTRIES_SHA256), \
        "the staged records are not the reviewed ones"
    assert staged["reviewed_source_sha256"] == REVIEWED_SHA256
    reads = json.load(open(BLOCK_READS, encoding="utf-8"))
    assert reads["inputs_sha256"]["reviewed_source"] == REVIEWED_SHA256
    idx = json.load(open(INDEX, encoding="utf-8"))
    raw = open(PINNED, encoding="utf-8").read()
    raw_bt = open(BLOCK_TIMES, encoding="utf-8").read()
    pinned = json.loads(raw)
    text = json.dumps(render(pinned, staged, reads, idx), indent=2, ensure_ascii=False) + "\n"
    bt0 = json.loads(raw_bt)
    if "--check" in argv:
        text_bt = json.dumps(block_times(bt0, reads, staged), indent=1, ensure_ascii=False) + "\n"
        bad = [n for n, a, b in (("rpc-pinned.json", text, raw), ("block-times.json", text_bt, raw_bt)) if a != b]
        print("rpc-pinned.json carries the 19 records of EAS-attested protocols; block-times.json their blocks" if not bad
              else ", ".join(bad) + " differ(s) from the staged records")
        return 1 if bad else 0
    if json.dumps(pinned, indent=2, ensure_ascii=False) + "\n" != raw:
        raise SystemExit("rpc-pinned.json is not in the canonical indent-2 form; refusing to reformat it")
    if json.dumps(bt0, indent=1, ensure_ascii=False) + "\n" != raw_bt:
        raise SystemExit("block-times.json is not in the canonical indent-1 form; refusing to reformat it")
    text_bt = json.dumps(block_times(bt0, reads, staged), indent=1, ensure_ascii=False) + "\n"
    open(PINNED, "w", encoding="utf-8").write(text)
    open(BLOCK_TIMES, "w", encoding="utf-8").write(text_bt)
    print("rpc-pinned.json:", "unchanged" if text == raw else f"wrote the 19 records under {KEY}",
          "; block-times.json:", "unchanged" if text_bt == raw_bt else "pinned their new blocks")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
