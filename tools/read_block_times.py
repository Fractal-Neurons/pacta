"""read_block_times.py [site root] [out json]: the UTC timestamp of every published record's pinned block (Base-EAS-attested records in
docs/api/v1/index.json, RPC-pinned records in docs/api/v1/rpc-pinned.json), for the status header of /protocols/<slug>/ and the readDate
of /protocols/<slug>.json (tools/build_site.py block_time). Default output: tools/staged/block-times.json; run it after a Sprint or an
RPC-pinned record adds a block (the site build fails on a record whose block is missing).

Reads eth_getBlockByNumber(<pin>, false) for every distinct (chain, block) on two public RPC providers per chain (read-only; nothing is
sent but the block number). Each answer's hash must equal the record's block_hash, and both providers'
timestamps must be equal. Where the Sprint summary document states the pin's timestamp, it must equal the chain's. Written: one row
per pin with both providers' hash and timestamp, and whether the summary states it."""
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
S = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "staged", "block-times.json")
PROVIDERS = {"ethereum": ["https://ethereum-rpc.publicnode.com", "https://rpc.mevblocker.io"],
             "base": ["https://mainnet.base.org", "https://base-rpc.publicnode.com"]}
LABEL = {"ethereum": "Ethereum Mainnet pin", "base": "Base Mainnet pin"}


def rpc(url, calls):
    body = json.dumps([{"jsonrpc": "2.0", "id": i, "method": "eth_getBlockByNumber", "params": [hex(b), False]}
                       for i, b in enumerate(calls)]).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json", "User-Agent": "block-time-reader/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                out = json.loads(r.read())
            return {x["id"]: x.get("result") for x in out}
        except Exception as ex:   # noqa: BLE001  (retry twice, then fail)
            if attempt == 2:
                raise
            time.sleep(2)


idx = json.load(open(f"{S}/docs/api/v1/index.json", encoding="utf-8"))
pin = json.load(open(f"{S}/docs/api/v1/rpc-pinned.json", encoding="utf-8"))
pins = {}
for e in idx["entries"]:
    k = (e.get("chain") or "ethereum", int(e["block_number"]))
    p = pins.setdefault(k, {"hash": e["block_hash"], "docs": set(), "sprints": set(), "kinds": set()})
    assert p["hash"] == e["block_hash"], k
    p["docs"].add(e["summary_doc"])
    p["sprints"].add(e["sprint"])
    p["kinds"].add("base_eas_attested")
for e in pin["entries"] + (pin.get("records_in_attested_protocols") or {}).get("entries", []):
    k = (e["chain"], int(e["block_number"]))
    p = pins.setdefault(k, {"hash": e["block_hash"], "docs": set(), "sprints": set(), "kinds": set()})
    assert p["hash"] == e["block_hash"], k
    p["kinds"].add("rpc_pinned")
rows = []
for chain in ("ethereum", "base"):
    ks = sorted(b for c, b in pins if c == chain)
    answers = []
    for url in PROVIDERS[chain]:
        res = {}
        for i in range(0, len(ks), 20):
            part = ks[i:i + 20]
            got = rpc(url, part)
            res.update({part[j]: got[j] for j in range(len(part))})
        answers.append(res)
    for b in ks:
        p = pins[(chain, b)]
        a1, a2 = answers[0][b], answers[1][b]
        assert a1 and a2 and a1["hash"] == a2["hash"] == p["hash"] and a1["timestamp"] == a2["timestamp"], (chain, b)
        ts = int(a1["timestamp"], 16)
        utc = dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        stated = None
        for d in sorted(p["docs"]):
            m = re.search(r"\*\*" + LABEL[chain] + r"\*\*: `(\d+)`[^\n]*?timestamp `(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) UTC`",
                          open(f"{S}/{d}", encoding="utf-8").read())
            if m and int(m.group(1)) == b:
                stated = m.group(2).replace(" ", "T") + "Z"
        assert stated in (None, utc), (chain, b, stated, utc)
        rows.append({"chain": chain, "block_number": b, "block_hash": p["hash"], "timestamp": ts, "block_time_utc": utc,
                     "records": sorted(p["kinds"]), "sprints": sorted(p["sprints"]), "summary_states_time": stated is not None,
                     "providers": [{"url": u, "hash": ans[b]["hash"], "timestamp": ans[b]["timestamp"]} for u, ans in zip(PROVIDERS[chain], answers)]})
out = {"schema": "pacta.staged_block_times.v1",
       "description": ("The UTC timestamp of the pinned block of every published record (Base-EAS-attested Sprint records in docs/api/v1/index.json, RPC-pinned records in docs/api/v1/rpc-pinned.json), read on "
                       f"{dt.datetime.now(dt.timezone.utc):%-d %B %Y} with eth_getBlockByNumber on two public RPC providers per chain: "
                       "both answers carry the record's block hash and the same timestamp. Where a Sprint summary document states the "
                       "pin's timestamp, it equals the chain's (summary_states_time true). A block header is immutable; no state is read."),
       "read_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
       "pins": rows}
open(OUT, "w", encoding="utf-8").write(json.dumps(out, indent=1) + "\n")
print(len(rows), "pins;", sum(r["summary_states_time"] for r in rows), "stated in a summary and equal;", OUT)
