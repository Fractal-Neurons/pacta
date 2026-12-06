"""The multisig-quorums snapshot: data/snapshots/multisig-quorums.json (schema pacta.multisig_quorums_snapshot.v1).

6 Dec 2026: every protocol /control/multisig/ lists (fact_pages.lists() "control/multisig/" rows: a determined fewest-signers
minimum), organised by protocol, in one dated static file. The file sits outside docs/ (a static fetch from pacta.wtf is not
counted): scripts/sync-multisig-quorums-snapshot.py in pacta-core embeds it in the x402 edge Worker, which answers it from memory on
GET https://api.pacta.wtf/v1/snapshots/multisig-quorums.

Every value is copied from what the build already holds: the page's rows and counts (fact_pages.lists(), protocol_facts()), the
scorecard statuses, the block times of the pinned data (fact_pages.block_times()), and the sampled multisig and single-key
controllers of the pinned files only (tools/graph_controller_facts.json, the current records including docs/api/v1/rpc-pinned.json,
tools/controller_chains_20261202.json). No clock, no network, no live read. snapshotDate is the UTC day of the newest block the
snapshot prints (fewestSigners, controllers[] and documentation.comparisonBlockNumber; snapshot_day()), never before the page's
"Newest reading" (the newest block among the rows); version is "<snapshotDate>.1".

A record's own words are copied only when they carry none of the words TERMS names (rating, price and schedule words; "Safe", the
multisig contract, is allowed): documentedSummary / observedSummary are null for a row the pages withhold (fact_pages.cmp_facts()
"withheld") or whose quoted words carry such a word, and fewestSigners.surface is null when its record surface title does. The ids
and blocks stay, so the record still names them. build_site.build_all() writes the file after wave(); verify_site_v2.py and
tools/test_multisig_quorums_snapshot.py check it.

    python3 tools/build_multisig_quorums_snapshot.py --check   # rebuild in memory; exit 1 when the file differs
    python3 tools/build_multisig_quorums_snapshot.py           # rebuild and write
"""
import collections
import json
import os
import re
import sys

SCHEMA = "pacta.multisig_quorums_snapshot.v1"
ANSWER_SCHEMA = "pacta.multisig_quorums_snapshot_answer.v1"
PATH = "/v1/snapshots/multisig-quorums"
REL = ("data", "snapshots", "multisig-quorums.json")
# words a snapshot never carries (case-insensitive): rating words, schedule promises and a dollar sign; "Safe" with a capital S is the
# multisig contract's name, and safe_multisig / multisig_safe are kinds (a word joined by "_" is not matched)
TERMS = re.compile(r"\b(?:nightly|every night|calendar|first tuesday|scheduled|unscheduled|sends written notice|safe|unsafe|verified|"
                   r"trusted|secure|risky)\b|\$", re.I)
STATE = {"agree": "agree", "listed": "differ", "stricter": "chain_stricter", "uncompared": "uncompared", "nd": "not_determined"}
SAFE_KIND, KEY_KIND = "safe_multisig", "single_key"
_QUORUM = re.compile(r"^([1-9][0-9]*)(?:-of-| of )([1-9][0-9]*)$")
_ADDR = re.compile(r"^0x[0-9a-f]{40}$")


def terms(text):
    """The words of TERMS in text ("Safe" with a capital S is not one)."""
    return [m.group(0) for m in TERMS.finditer(text or "") if m.group(0) != "Safe"]


# identifiers, not words: a record id or slug ("abracadabra-spell-safe-threshold-s30" names the Safe it read) and the URLs built from them
ID_KEYS = ("slug", "recordId", "comparisonRecordId", "recordUrl", "recordJsonUrl", "canonicalUrl", "methodologyUrl", "disclosureUrl")
_ID = re.compile(r"^(?:https://[a-z0-9.]+(?:/[a-z0-9-]+)*(?:/|\.json)?|[a-z0-9]+(?:-[a-z0-9]+)*)$")


def prose(doc):
    """(where, text) for every string of the document that is read as words: every key and value but an identifier (ID_KEYS,
    in the identifier shape)."""
    return [(w, t) for w, t in strings(doc) if not (w.rsplit(".", 1)[-1] in ID_KEYS and _ID.match(t))]


def strings(v, where=""):
    """(where, text) for every string in a JSON value, keys included (where ends in "#key")."""
    if isinstance(v, str):
        yield where, v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield f"{where}.{k}#key", k                     # a key is always read as words
            yield from strings(x, f"{where}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from strings(x, f"{where}[{i}]")


def canonical_url(H):
    return H.B2A.X402_URL + PATH


def description(H, fewest_day):
    """fewest_day: the page's "Newest reading" (the newest fewest-signers block)."""
    return (f"A dated static snapshot of the rows of {H.BASE_URL}/control/multisig/ as of snapshotDate, organised by protocol: for "
            "each, the fewest signers needed on any sampled control (a single key counts as 1 of 1) with the record and block it was "
            "read in, the sampled multisig and single-key controllers from pinned block reads, and how the protocol's documentation "
            "compares with the chain. Built from Pacta's pinned repository data as of this Worker deploy (version and snapshotDate in "
            "the response); snapshotDate is the UTC day of the newest block read in this snapshot (the fewest-signers column on "
            f"/control/multisig/ has newest reading {fewest_day}). It holds no live RPC read and no on-demand batch comparison of "
            "addresses.")


def safe_kind(kind):
    """A Safe controller kind as the records write it: "multisig_safe", the older "safe", or a "Safe k-of-n (vX)" label."""
    return kind in ("multisig_safe", "safe") or (isinstance(kind, str) and kind.startswith("Safe "))


def quorum(q):
    """(threshold, owners) of a record's safe_quorum in any of its pinned shapes: "k-of-n", "k of n" or {"threshold": k,
    "owners": n}; None for anything else."""
    if isinstance(q, dict):
        k, n = q.get("threshold"), q.get("owners")
        return (k, n) if type(k) is int and type(n) is int and k >= 1 and n >= 1 else None
    m = _QUORUM.match(q) if isinstance(q, str) else None
    return (int(m.group(1)), int(m.group(2))) if m else None


def _lower(a):
    a = (a or "").lower()
    return a if _ADDR.match(a) else None


def controllers(H, es, links, cfc, pins):
    """The sampled multisig and single-key controllers of one protocol, from the pinned files only, sorted by (chain, target,
    controller). An edge target -> controller comes from: a current record's controller_address (its controller_kind) and
    upstream_controller (its upstream_kind), a Safe kind being any safe_kind(); a record with a safe_quorum and a target_contract but
    no controller_address or controller_kind (it read the Safe itself), as target -> target; the owner() a controller fact names for a
    sampled address; a controller-chain link (holderKind safe_multisig / single_key, same chain). A sampled address that is itself a
    multisig with no edge into it is listed once with itself as the target (the record read the multisig itself). The values of an
    edge: the controller facts when they hold the controller's threshold (threshold, owners count, owner addresses, the facts' pin
    block), else the controller-chain link (threshold, signers, block), else the record (safe_quorum of its controller in any
    quorum() shape, the record's block); a single key is 1 of 1 with no owner list. A record that read the edge's Safe at a later
    block than the facts' pin with another (threshold, owners) gives the edge its values (the newest such record; no owner list).
    An edge none of them sizes is left out."""
    def safe_fact(ch, a):
        f = cfc.get(f"{ch}:{a[2:]}")
        return f if f and f.get("safe_threshold") else None

    edges = {}                                                    # (chain, target, controller) -> (rank, values or None)

    def put(ch, tgt, ctl, val, rank):
        k = (ch, tgt, ctl)
        if k not in edges or edges[k][0] > rank:
            edges[k] = (rank, val)
    sampled, rec = set(), {}                                      # rec: (chain, target, controller) -> the newest record's values
    for e in es:
        ch, b = H.chain_of(e), int(e["block_number"])
        tgt, ctl, up = _lower(e.get("target_contract")), _lower(e.get("controller_address")), _lower(e.get("upstream_controller"))
        src = _lower((e.get("observed_delay_source") or {}).get("contract"))
        sampled |= {(ch, a) for a in (tgt, ctl, up, src) if a}
        kq = quorum(e.get("safe_quorum"))                         # safe_quorum is the record's controller's
        pairs = [(tgt, ctl, e.get("controller_kind"), True), (ctl, up, e.get("upstream_kind"), False)]
        if kq and not e.get("controller_address") and not e.get("controller_kind"):
            pairs.append((tgt, tgt, SAFE_KIND, True))             # the record read the Safe itself (its target)
        for frm, to, kind, own in pairs:
            if not frm or not to or not kind:
                continue
            if kind == SAFE_KIND or safe_kind(kind):
                val = (SAFE_KIND, kq[0], kq[1], b) if own and kq else None
                put(ch, frm, to, val, 3)
                if val and ((ch, frm, to) not in rec or rec[(ch, frm, to)][3] < b):
                    rec[(ch, frm, to)] = val
            elif kind == "eoa":
                put(ch, frm, to, (KEY_KIND, 1, 1, b), 3)
    for ch, a in sorted(sampled):
        f = cfc.get(f"{ch}:{a[2:]}") or {}
        o = _lower("0x" + f["owner_hex"]) if f.get("owner_hex") else None
        if o and safe_fact(ch, o):
            put(ch, a, o, None, 1)
    for ln in links:
        if ln.get("holderChain", ln["chain"]) != ln["chain"]:
            continue                                              # a holder on another chain: one chain per entry here
        tgt, ctl = _lower(ln.get("contract")), _lower(ln.get("holder"))
        if not tgt or not ctl:
            continue
        if ln.get("holderKind") == SAFE_KIND and ln.get("threshold") and ln.get("signers"):
            put(ln["chain"], tgt, ctl, (SAFE_KIND, int(ln["threshold"]), int(ln["signers"]), int(ln["block"])), 2)
        elif ln.get("holderKind") == KEY_KIND:
            put(ln["chain"], tgt, ctl, (KEY_KIND, 1, 1, int(ln["block"])), 2)
    reached = {(k[0], k[2]) for k in edges}
    for ch, a in sorted(sampled):
        if safe_fact(ch, a) and (ch, a) not in reached:
            put(ch, a, a, None, 1)
    out = []
    for (ch, tgt, ctl), (_, val) in sorted(edges.items()):
        f, owners = safe_fact(ch, ctl), None
        if f:
            pin = pins.get(f.get("pin") or ch) or {}
            fv = (SAFE_KIND, int(f["safe_threshold"]), int(f["safe_owners"]), pin.get("block_number"))
            r = rec.get((ch, tgt, ctl))
            if r and fv[3] is not None and r[3] > fv[3] and r[1:3] != fv[1:3]:
                val = r                                           # a newer record read another quorum: its values, no owner list
            else:
                owners = ["0x" + h.lower() for h in sorted(f.get("safe_owner_hex") or [])] or None
                val = fv
        if val is None or val[3] is None:
            continue
        kind, k, n, b = val
        assert 1 <= k <= n and (owners is None or len(owners) == n) and (kind == SAFE_KIND or (k, n, owners) == (1, 1, None)), (ch, ctl, val)
        out.append({"chain": ch, "targetContract": tgt, "controllerAddress": ctl, "controllerKind": kind, "observedThreshold": k,
                    "observedOwnersCount": n, "observedOwners": owners, "blockNumber": int(b)})
    return out


def block_days(times, cc):
    """{(chain, block): "YYYY-MM-DD"}: the UTC day of every block fact_pages.block_times() dates (times), and the controller-chains
    input's readDate for its view-read pins (cc["pins"]["viewReads"]: finalized blocks read that day); where both date a block they
    agree."""
    import fact_pages as FP
    days = {k: FP.day_of(t) for k, t in times.items()}
    for ch, bs in sorted(cc["pins"]["viewReads"].items()):
        if isinstance(bs, list):                                  # "description" is text
            for b in bs:
                assert days.setdefault((ch, int(b)), cc["readDate"]) == cc["readDate"], (ch, b, days[(ch, int(b))], cc["readDate"])
    return days


def snapshot_day(blocks, days):
    """snapshotDate: the UTC day of the newest of the (chain, block) pairs the snapshot prints (fewestSigners.blockNumber,
    controllers[].blockNumber, documentation.comparisonBlockNumber): the newest block of each chain, dated by days (block_days()),
    then the latest of those days. A newest block with no day in the pinned data stops the build."""
    top = {}
    for ch, b in blocks:
        top[ch] = max(int(b), top.get(ch, 0))
    missing = sorted(k for k in top.items() if k not in days)
    assert not missing, f"no block day in the pinned data for {missing}"
    return max(days[k] for k in top.items())


def snapshot(H, idx, radar, sp, wv):
    """The snapshot document (a dict, keys in the published order)."""
    import fact_pages as FP
    d = wv["L"]["control/multisig/"]
    rows, cards, num = d["rows"], H._CARDS, wv["nums"]["control/multisig/"]
    times = FP.block_times(H.ROOT, radar)
    fewest = FP.newest_day([(p["quorum"]["chain"], p["quorum"]["block"]) for p in rows], times)
    assert fewest == num["date"] and num["rows"] == len(rows), (fewest, num)   # the page's "Newest reading" and its row count
    cf = json.load(open(H.CONTROLLER_FACTS_SRC, encoding="utf-8"))
    cc = H.CC.load()
    links = collections.defaultdict(list)
    for e in cc["entries"]:
        links[e["slug"]] += e["links"]
    by_slug = {v["slug"]: v for v in sp.values()}
    protocols, blocks = [], []                                    # blocks: (chain, block) of every block printed
    for p in sorted(rows, key=lambda p: p["slug"]):
        q, docs, c = p["quorum"], p["docs"], p["cmp"]
        show = c is not None and not c["withheld"] and not terms(c["said"]) and not terms(c["seen"])
        ctls = controllers(H, H.CORR.current(by_slug[p["slug"]]["entries"]), links.get(p["slug"], []), cf["contracts"], cf["pins"])
        blocks += [(q["chain"], q["block"])] + [(x["chain"], x["blockNumber"]) for x in ctls] + ([(c["chain"], c["block"])] if c else [])
        protocols.append({
            "slug": p["slug"], "name": p["name"], "chains": p["chains"], "status": cards[p["slug"]]["grade"],
            "recordUrl": f"{H.BASE_URL}/protocols/{p['slug']}/", "recordJsonUrl": f"{H.BASE_URL}/protocols/{p['slug']}.json",
            "fewestSigners": {"threshold": q["k"], "ownersCount": q["n"], "canonical": q["canonical"], "text": q["text"], "chain": q["chain"],
                              "blockNumber": q["block"], "blockDateUtc": FP.day_of(times[(q["chain"], q["block"])]), "recordId": q["rid"],
                              "surface": q["surface"] if q["surface"] and not terms(q["surface"]) else None},
            "controllers": ctls,
            "documentation": {"comparisonState": STATE[docs["kind"]], "diffFlag": docs["kind"] == "listed",
                              "documentedSummary": c["said"] if show else None, "observedSummary": c["seen"] if show else None,
                              "comparisonRecordId": c["rid"] if c else None, "comparisonBlockNumber": c["block"] if c else None},
        })
    k = collections.Counter(p["docs"]["kind"] for p in rows)
    counts = {"indexedTotal": d["total"], "determinedMinimums": len(rows), "tokenGovernor": len(d["governor"]), "notDetermined": len(d["nd"]),
              "docsCompared": len(rows) - k["uncompared"], "docsDiffer": k["listed"], "docsStricterOnChain": k["stricter"],
              "docsAgree": k["agree"], "docsUncompared": k["uncompared"], "docsDiffNotDetermined": k["nd"]}
    assert counts["determinedMinimums"] + counts["tokenGovernor"] + counts["notDetermined"] == counts["indexedTotal"], counts
    assert counts["docsDiffer"] + counts["docsStricterOnChain"] + counts["docsAgree"] + counts["docsDiffNotDetermined"] == counts["docsCompared"], counts
    day = snapshot_day(blocks, block_days(times, cc))
    assert day >= fewest, (day, fewest)                           # never before the page's "Newest reading"
    doc = {"schema": SCHEMA, "version": f"{day}.1", "snapshotDate": day, "canonicalUrl": canonical_url(H),
           "methodologyUrl": f"{H.BASE_URL}/control/multisig/", "disclosureUrl": f"{H.BASE_URL}/disclosure/",
           "description": description(H, fewest), "counts": counts, "protocols": protocols}
    bad = [(w, t[:80], terms(t)) for w, t in prose(doc) if terms(t)]
    assert not bad, ("a rating, price or schedule word in the snapshot", bad[:5])
    return doc


def render(doc):
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def path_of(root):
    return os.path.join(root, *REL)


def write(root, doc):
    """Write the file (only when its bytes change); returns the text."""
    text = render(doc)
    p = path_of(root)
    old = open(p, encoding="utf-8").read() if os.path.exists(p) else None
    if old != text:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(text)
    return text


def main(argv):
    import build_site as BS
    idx, radar = BS.load()
    wv = BS.wave(idx, radar)
    text = render(snapshot(BS, idx, radar, BS.site_protocols(idx), wv))
    p = path_of(BS.ROOT)
    if "--check" in argv:
        ok = os.path.exists(p) and open(p, encoding="utf-8").read() == text
        print(f"{os.path.relpath(p, BS.ROOT)}: {'in step with the build' if ok else 'DIFFERS from the build'}")
        return 0 if ok else 1
    write(BS.ROOT, json.loads(text))
    print(f"{os.path.relpath(p, BS.ROOT)}: written ({len(text.encode())} bytes)")
    return 0


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main(sys.argv[1:]))
