#!/usr/bin/env python3
"""Write Lagoon's and 3F's RPC-pinned records of 4 December 2026 into docs/api/v1/rpc-pinned.json (idempotent).

    python3 tools/apply_rpc_records_lagoon_3f_20261204.py            # write the records, their rows, the counts, the sentences and block pins
    python3 tools/apply_rpc_records_lagoon_3f_20261204.py --check    # exit 1 when rpc-pinned.json or block-times.json differs from what this writes

Input: tools/staged/rpc-records-lagoon-3f-20261204.json, the 2 reviewed records (47 keys each; verbatim; entries_sha256 pins them), and
tools/staged/rpc-records-lagoon-3f-block-reads-20261204.json (each pinned block's eth_getBlockByNumber answer on two independent
providers, cut from two-provider Ethereum RPC captures).

Both records compare the documentation with the chain (documentation_comparison: compared, classification parameter_delta) and were
read at finalized Ethereum blocks on 4 December 2026. They are RPC-pinned and NOT EAS-attested (provenance rpc_pinned, base_eas_uid null,
no sprint number):
- Lagoon's (lagoon-vault-beacon-upgrade-delay-rpc-20261204) re-reads the surface of its Sprint 29 record against the documentation of
  the day. Lagoon has Base-EAS-attested Sprint records, so, like the records of 2 December 2026, it is listed under rpc-pinned.json
  "records_in_attested_protocols" (summary.records_in_attested_protocols counts the section); no EAS-attested or RPC-pinned protocol
  count moves.
- 3F's (3f-repayer-safe-owner-set-rpc-20261204) reads the REPAYER Safe's owner set. 3F is an RPC-pinned protocol, so, like its record of
  3 December 2026 (tools/apply_rpc_record_3f_20261203.py), it is listed under "entries" with 3F's earlier records and in 3F's protocol
  row's record_ids: the record count moves (one more), the RPC-pinned protocol count (135) does not.
Each new block joins tools/staged/block-times.json with the hash and timestamp both providers returned."""
import datetime
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from apply_rpc_record_3f_20261203 import compared_description  # noqa: E402  (the compared-records note, shared fixed point)

PINNED = os.path.join(ROOT, "docs", "api", "v1", "rpc-pinned.json")
INDEX = os.path.join(ROOT, "docs", "api", "v1", "index.json")
RECORDS = os.path.join(HERE, "staged", "rpc-records-lagoon-3f-20261204.json")
BLOCK_READS = os.path.join(HERE, "staged", "rpc-records-lagoon-3f-block-reads-20261204.json")
BLOCK_TIMES = os.path.join(HERE, "staged", "block-times.json")
KEY = "records_in_attested_protocols"
REVIEWED_SHA256 = "209da64bc3cd6a103045be51cf7d167a84e1e8df9417300b57ec7fa7732cab7a"   # the reviewed file the entries are copied from
ENTRIES_SHA256 = "d6e232769bca"   # prefix; the full value is checked against the staged file's own entries_sha256
ATTESTED_RID = "lagoon-vault-beacon-upgrade-delay-rpc-20261204"
PINNED_RID = "3f-repayer-safe-owner-set-rpc-20261204"
PINNED_SLUG = "3f"
AFTER_RID = "3f-pm-owner-steakhouse-safe-quorum-rpc-20261202"
READ_DAY = "4 December 2026"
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


def records(staged, reads, idx, pinned):
    """(Lagoon's record, 3F's record), each checked against the block reads, the RPC-pinned record rules and where it is listed"""
    ents = staged["entries"]
    assert [e["id"] for e in ents] == [ATTESTED_RID, PINNED_RID]
    blocks = _blocks(reads)
    for e in ents:
        assert len(e) == 47 and e["provenance"] == "rpc_pinned" and e["base_eas_uid"] is None, e["id"]
        assert e["documentation_comparison"] == "compared" and e["classification"] == "parameter_delta", e["id"]
        assert "sprint" not in e and e["id"].endswith("-rpc-20261204") and e["chain"] == "ethereum", e["id"]
        b = blocks[(e["chain"], e["block_number"])]
        ts = int(b["providers"][0]["timestamp"], 16)
        assert (e["block_hash"], e["block_time_utc"]) == (b["providers"][0]["hash"], _utc(ts)), e["id"]
    att, rpc = ents
    assert att["protocol"] in {e["protocol"] for e in idx["entries"]}               # an EAS-attested protocol (Sprint records in index.json)
    row = next(x for x in pinned["protocols"] if x["slug"] == PINNED_SLUG)             # an RPC-pinned protocol (a protocol row here)
    assert rpc["slug"] == PINNED_SLUG and rpc["protocol"] == row["name"] and rpc["category"] == row["category"], rpc["id"]
    assert rpc["protocol"] not in {e["protocol"] for e in idx["entries"]}
    return att, rpc


def render(pinned, staged, reads, idx):
    att, rpc = records(staged, reads, idx, pinned)
    # 3F's record: in entries right after 3F's record of 3 December 2026 (tools/apply_rpc_records_compared_20261204.py appends its 3F
    # record after 3F's last record, so each script's output is the other's fixed point), and last in its protocol row's record_ids
    es = [e for e in pinned["entries"] if e["id"] != rpc["id"]]
    es.insert(next(i for i, e in enumerate(es) if e["id"] == AFTER_RID) + 1, rpc)
    assert {i for i, e in enumerate(es) if e["slug"] == PINNED_SLUG} == set(range(es.index(rpc) - 2, es.index(rpc) + 2))  # 3F's 4 together
    rows = []
    for x in pinned["protocols"]:
        if x["slug"] == PINNED_SLUG and rpc["id"] not in x["record_ids"]:
            x = {**x, "record_ids": x["record_ids"] + [rpc["id"]]}
        rows.append(x)
    assert {x["slug"] for x in rows} == {e["slug"] for e in es}
    assert sorted(r for x in rows for r in x["record_ids"]) == sorted(e["id"] for e in es)
    # Lagoon's record: in records_in_attested_protocols, sorted by id as the section is
    sec0 = pinned[KEY]
    keep = [e for e in sec0["entries"] if e["id"] != att["id"]]
    assert keep and not {att["id"]} & {e["id"] for e in es}
    sec = {"description": sec0["description"], "entries": sorted(keep + [att], key=lambda e: e["id"])}
    out = {k: v for k, v in pinned.items() if k != KEY}
    out["protocols"], out["entries"], out[KEY] = rows, es, sec
    # records counts every entry, protocols / ethereum / base count the protocol rows (unchanged); the section counts on its own key
    summ = {**pinned["summary"], "records": len(es)}
    out["summary"] = {**{k: v for k, v in summ.items() if k != KEY}, KEY: len(sec["entries"])}
    by = {c: sum(x["chain"] == c for x in rows) for c in ("ethereum", "base")}
    assert out["summary"]["protocols"] == len(rows) and all(out["summary"][c] == by[c] for c in by)
    desc = compared_description(pinned["description"], es)
    base = desc.split(FURTHER, 1)[0]
    names = sorted({e["protocol"] for e in sec["entries"]})
    out["description"] = (base + f"{FURTHER} {len(sec['entries'])} ({', '.join(names)}), listed under {KEY}; not EAS-attested and "
                          "not counted above.")
    return out


def block_times(bt, reads, staged):
    """block-times.json with every record's block pinned once (idempotent); an existing pin must carry the same hash"""
    blocks = _blocks(reads)
    used = sorted({(e["chain"], e["block_number"]) for e in staged["entries"]}, key=lambda k: (0 if k[0] == "ethereum" else 1, k[1]))
    out = dict(bt, pins=[dict(x) for x in bt["pins"]])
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
    assert all(c == "ethereum" for c, _ in used)
    nums = [f"#{n:,}" for _, n in used]
    note = (f" The pins of Ethereum {' and '.join(nums)} (the RPC-pinned records of Lagoon and 3F that compare the documentation) were "
            f"read on {READ_DAY} the same way.")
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
    text_bt = json.dumps(block_times(bt0, reads, staged), indent=1, ensure_ascii=False) + "\n"
    if "--check" in argv:
        bad = [n for n, a, b in (("rpc-pinned.json", text, raw), ("block-times.json", text_bt, raw_bt)) if a != b]
        print("rpc-pinned.json carries Lagoon's and 3F's records of 4 December 2026; block-times.json their blocks" if not bad
              else ", ".join(bad) + " differ(s) from the staged records")
        return 1 if bad else 0
    if json.dumps(pinned, indent=2, ensure_ascii=False) + "\n" != raw:
        raise SystemExit("rpc-pinned.json is not in the canonical indent-2 form; refusing to reformat it")
    if json.dumps(bt0, indent=1, ensure_ascii=False) + "\n" != raw_bt:
        raise SystemExit("block-times.json is not in the canonical indent-1 form; refusing to reformat it")
    open(PINNED, "w", encoding="utf-8").write(text)
    open(BLOCK_TIMES, "w", encoding="utf-8").write(text_bt)
    print("rpc-pinned.json:", "unchanged" if text == raw else f"wrote {ATTESTED_RID} under {KEY} and {PINNED_RID} under entries",
          "; block-times.json:", "unchanged" if text_bt == raw_bt else "pinned their new blocks")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
