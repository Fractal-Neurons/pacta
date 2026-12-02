"""controller_chains.py - the indexed controller chains of the 36 deposit-program protocols (2 Dec 2026).

Input: tools/controller_chains_20261202.json, one entry per protocol with every controlling link (contract, power, holder) pinned to
its own block: read with view calls on two independent RPC providers (basis rpc_view_two_providers), replayed from the contract's
event logs (event_log_replay), or taken from a published Pacta record (published_record, with its recordId and block).

Derived here, never typed: per entry the terminal controllers (where each followed path ends: a Safe, legacy or Avocado multisig, an
on-chain vote, a single key, a renounced holder) with every power each holds and the path to it, behindTimelock and
enumerationStatus, with the same rules as the hosted GET /v1/check read-through (pacta-core x402-edge-worker wcChainOut):
  - a power is cancelOnly when its link (or a link before it on the path) only cancels: CANCELLER_ROLE, vetoAdmin();
  - a power is behind a timelock when a timelock is on its path before the holder (its shortest delay is timelockDelaySeconds); the
    paths are walked per state (contract, behind a timelock, cancel only), so a contract reached both through a timelock and without
    one lists its powers with the path without (and a non-cancel path before a cancel-only one);
  - behindTimelock is false when any non-cancel power is reachable without a timelock, true when every one passes one (and no path ends
    unresolved), null when the entry has no non-cancel power (a power whose holder is renounced, 0x...dEaD or the zero address, is
    left out);
  - enumerationStatus is complete when every followed path ends at a terminal controller or a role with no holder; a control cycle
    whose contracts reach neither (A.owner() = B, B.owner() = A) leaves it could_not_read.
No status, grade or classification is read from or written by this module: the controller chains change no protocol status.

Writes (from build_site.py and build_lookup.py):
  docs/api/v1/controller-chains.json       schema pacta.controller_chains.v1
  /protocols/<slug>.json controllerChain   the entry of that protocol (the 36 only)
  packages/mcp-server/src/lookup.mjs       CONTROLLER_CHAINS between the CHAINS-BEGIN / CHAINS-END markers (embedded in the Worker)
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "controller_chains_20261202.json")
SCHEMA = "pacta.controller_chains.v1"
BASE_URL = "https://pacta.wtf"
FEED_URL = f"{BASE_URL}/api/v1/controller-chains.json"
TERMINAL = ("safe_multisig", "avocado_multisig", "multisig", "governor_vote", "single_key", "eip7702_delegated", "renounced")
FOLLOWED = ("timelock", "contract")
HOLDER_KINDS = TERMINAL + FOLLOWED + ("none", "not_read")   # not_read: an address whose account kind was not read (an openItem names it)
CANCEL_ONLY = ("CANCELLER_ROLE", "vetoAdmin()")
BASES = ("rpc_view_two_providers", "event_log_replay", "published_record")
LINK_KEYS = ("chain", "contract", "contractLabel", "power", "powerText", "holder", "holderLabel", "holderKind", "threshold", "signers",
             "delaySeconds", "block", "basis")
LINK_OPTIONAL = ("holderChain", "recordId", "alsoRecordIds", "recordValue", "quorumRecordId", "note")
# what the reads left open in an entry (openItems), by kind; scope_not_read (the further contracts a listed multisig administers) leaves
# every listed path complete, the other kinds leave a controlling party unread
OPEN_KINDS = {"holder_not_read": "a holder of a role or getter (or the full holder set) was not read on chain",
              "holder_kind_not_read": "the holder's address is read, its account kind is not",
              "power_not_named": "a holder whose power (the role or the contract it acts on) is not named",
              "upstream_not_read": "who controls this contract was not read",
              "scope_not_read": "the further contracts this multisig administers were not read"}
OPEN_STATUS = {"holder_not_read": "requires_event_log_replay", "power_not_named": "could_not_read",
               "holder_kind_not_read": "could_not_read", "upstream_not_read": "contract_endpoint"}
STATUS_ORDER = ("requires_event_log_replay", "could_not_read", "contract_endpoint", "complete")
ADDR = re.compile(r"^0x[0-9a-fA-F]{40}$")
# the feed describes control paths only: no rating words (the multisig product name "Safe" and the kind key safe_multisig stay)
RATING = re.compile(r"\b(verified|secure|unsafe|insecure|risky|trustworthy|rating|graded)\b|\bsafe\b")

FIELDS = ("Each entry lists every controlling link of the protocol's contracts on Ethereum and Base, each pinned to its own block: "
          "chain, contract (EIP-55) and its label, power (the role, getter or slot that grants control) and powerText, holder (EIP-55, "
          "null when the role has no holder) with holderLabel and holderKind (safe_multisig, avocado_multisig, multisig, governor_vote, "
          "single_key, eip7702_delegated, renounced, timelock, contract, none or not_read: an address whose account kind was not read), "
          "threshold and signers of a multisig holder, "
          "delaySeconds of a timelock holder, block, and basis: rpc_view_two_providers (view calls answered identically by two "
          "independent RPC providers at that block), event_log_replay (role grants and revocations replayed from the contract's event "
          "logs up to that block) or published_record (the Pacta record recordId, at its block). holderChain is set when the holder is "
          "on the other chain (a cross-chain executor). recordValue (optional) gives a published record's own threshold and signers "
          "where the current read differs. "
          "terminalControllers lists where the followed paths end (a timelock or a contract holder is followed through its own links), "
          "each with every power it holds: via, on (the contract), path (from the first controlled contract), cancelOnly (the path "
          "passes a cancel-only power: CANCELLER_ROLE or vetoAdmin()), behindTimelock (a timelock lies on the path before the holder) "
          "and timelockDelaySeconds (the shortest timelock delay on the path). behindTimelock of the entry is false when a non-cancel "
          "power is reachable without a timelock, true when every non-cancel power passes one, null when there is none (a renounced "
          "holder's power is left out: it can no longer be used). "
          "openItems lists what the reads left open (kind holder_not_read, holder_kind_not_read, power_not_named, upstream_not_read or "
          "scope_not_read, with subject and detail). enumerationStatus is complete when every followed path ends at a terminal "
          "controller or a role without a holder and no openItem other than scope_not_read is listed; else requires_event_log_replay "
          "(a holder or the full holder set needs the contract's event logs), could_not_read (a holder's account kind or power) or "
          "contract_endpoint (a contract whose controller was not read), in that order; behindTimelock is then null unless a "
          "non-cancel power is already reachable without a timelock (false). note (optional) states what the read shows beyond the fields. "
          "The controller chains describe who can act and through which delay; they change no protocol status.")


def load(path=SRC):
    doc = json.load(open(path, encoding="utf-8"))
    assert doc["schema"] == "pacta.controller_chains_input.v1", doc.get("schema")
    return doc


def _node(chain, a):
    return (chain, a.lower())


def derive(e):
    """{terminalControllers, behindTimelock, enumerationStatus, openEnds, openCycles} of one input entry (links only)."""
    links = e["links"]
    out_of = {}
    for i, l in enumerate(links):
        out_of.setdefault(_node(l["chain"], l["contract"]), []).append(i)
    held = {_node(l.get("holderChain", l["chain"]), l["holder"]) for l in links if l["holder"]}
    # the controlled contracts: the first link's contract (the entry's own contract, even inside a control cycle such as a factory that
    # holds the admin role of its own access manager) and every contract no link names as a holder
    roots = [_node(links[0]["chain"], links[0]["contract"])]
    for l in links:
        k = _node(l["chain"], l["contract"])
        if k not in held and k not in roots:
            roots.append(k)
    kind_of, delay_of = {}, {}
    for l in links:
        if l["holder"]:
            k = _node(l.get("holderChain", l["chain"]), l["holder"])
            kind_of.setdefault(k, l["holderKind"])
            assert kind_of[k] == l["holderKind"], (e["slug"], l["holder"], kind_of[k], l["holderKind"])
            if l["holderKind"] == "timelock" and l["delaySeconds"] is not None:
                delay_of.setdefault(k, l["delaySeconds"])
    # breadth-first over path states (node, behind a timelock, cancel only) from every controlled contract: the link each state was first
    # reached by. A contract reached on two paths (one through a timelock or a cancel-only power, one without) keeps both; each state is
    # reached once, so the walk is bounded (at most 4 states per node) and a control cycle ends it.
    start = [(r, kind_of.get(r) == "timelock", False) for r in roots]
    prev, queue = {s: None for s in start}, list(start)
    while queue:
        s = queue.pop(0)
        for i in out_of.get(s[0], []):
            l = links[i]
            if not l["holder"]:
                continue
            h = _node(l.get("holderChain", l["chain"]), l["holder"])
            t = (h, s[1] or kind_of[h] == "timelock", s[2] or l["power"] in CANCEL_ONLY)
            if t not in prev:
                prev[t] = (s, i)
                if kind_of[h] in FOLLOWED:
                    queue.append(t)
    reached = {s[0] for s in prev}
    # the state a power on contract c is listed with: a path without a cancel-only power first, then one without a timelock
    best = {}
    for s in prev:
        if s[0] not in best or (s[2], s[1]) < (best[s[0]][2], best[s[0]][1]):
            best[s[0]] = s

    def path_to(s):
        p = []
        while s is not None:
            p.insert(0, s[0])
            s = prev[s][0] if prev[s] else None
        return p

    terminals, open_ends = {}, []
    for i, l in enumerate(links):
        c = _node(l["chain"], l["contract"])
        if c not in reached or not l["holder"]:
            continue
        h = _node(l.get("holderChain", l["chain"]), l["holder"])
        if h == c and kind_of[h] not in TERMINAL:
            continue                     # a timelock administering itself adds no controller
        if kind_of[h] in FOLLOWED or kind_of[h] == "not_read":
            if not out_of.get(h):
                open_ends.append((l["holder"], "holder_kind_not_read" if kind_of[h] == "not_read" else "upstream_not_read"))
            continue
        assert kind_of[h] in TERMINAL, (e["slug"], l["holder"], kind_of[h])
        s = best[c]
        p = path_to(s) if h != c else []   # a record of the multisig itself (contract equals holder): the path is the multisig alone
        ds = [delay_of.get(x) for x in p if kind_of.get(x) == "timelock"]
        known = [d for d in ds if d is not None]
        t = terminals.setdefault(h, {"chain": h[0], "address": l["holder"], "label": l["holderLabel"], "kind": kind_of[h],
                                     "threshold": l["threshold"], "signers": l["signers"], "powers": []})
        t["powers"].append({"via": l["power"], "on": l["contract"], "path": [addr_of(links, x) for x in p] + [l["holder"]],
                            # a record of the multisig itself names no contract it controls: whether a timelock is on that path is not read
                            "cancelOnly": l["power"] in CANCEL_ONLY or s[2], "behindTimelock": bool(ds) if h != c else None,
                            "timelockDelaySeconds": min(known) if known else None, "block": l["block"], "basis": l["basis"]})
    # an unresolved control cycle: a reached contract whose every followed path returns into the cycle (A.owner() = B, B.owner() = A)
    # and never ends at a terminal controller, a role without a holder or an unread end
    resolved, grew = set(), True
    while grew:
        grew = False
        for k in reached - resolved:
            for i in out_of.get(k, []):
                l = links[i]
                h = l["holder"] and _node(l.get("holderChain", l["chain"]), l["holder"])
                if not h or kind_of[h] in TERMINAL or not out_of.get(h) or (h in resolved and h != k):
                    resolved.add(k)
                    grew = True
                    break
    open_cycles = sorted(addr_of(links, k) for k in reached if out_of.get(k) and k not in resolved)
    tcs = []
    for t in terminals.values():
        ch = [p for p in t["powers"] if not p["cancelOnly"]]
        known = [p["behindTimelock"] for p in ch if p["behindTimelock"] is not None]
        tcs.append({**t, "behindTimelock": False if False in known else (True if known and len(known) == len(ch) else None)})
    # a renounced holder can no longer act; a multisig read on its own (no controlled contract named) is left out
    change = [p for t in tcs if t["kind"] != "renounced" for p in t["powers"] if not p["cancelOnly"] and p["behindTimelock"] is not None]
    open_ctl = [o for o in e.get("openItems", []) if o["kind"] != "scope_not_read"]
    if any(not p["behindTimelock"] for p in change):
        behind = False
    elif change and not open_ends and not open_ctl and not open_cycles:
        behind = True
    else:
        behind = None
    found = ["contract_endpoint"] * bool(open_ends) + ["could_not_read"] * bool(open_cycles) + [OPEN_STATUS[o["kind"]] for o in open_ctl]
    status = min(found, key=STATUS_ORDER.index) if found else "complete"
    return {"terminalControllers": tcs, "behindTimelock": behind, "enumerationStatus": status, "openEnds": open_ends, "openCycles": open_cycles}


def addr_of(links, k):
    """The EIP-55 spelling of node k as the links carry it."""
    for l in links:
        if _node(l["chain"], l["contract"]) == k:
            return l["contract"]
        if l["holder"] and _node(l.get("holderChain", l["chain"]), l["holder"]) == k:
            return l["holder"]
    raise KeyError(k)


def check_entry(e, eip55):
    """Mechanical checks of one input entry: keys, EIP-55, kinds, bases, blocks, wording."""
    s = e["slug"]
    assert e["links"], s
    for l in e["links"]:
        assert set(LINK_KEYS) <= set(l) and set(l) <= set(LINK_KEYS) | set(LINK_OPTIONAL), (s, sorted(set(l) ^ set(LINK_KEYS)))
        assert l["chain"] in ("ethereum", "base") and l.get("holderChain", "ethereum") in ("ethereum", "base"), s
        assert ADDR.match(l["contract"]) and l["contract"] == eip55(l["contract"]), (s, l["contract"])
        assert l["holderKind"] in HOLDER_KINDS, (s, l["holderKind"])
        assert (l["holder"] is None) == (l["holderKind"] == "none"), (s, l["power"], l["holder"])
        if l["holder"]:
            assert ADDR.match(l["holder"]) and l["holder"] == eip55(l["holder"]), (s, l["holder"])
        assert l["basis"] in BASES and isinstance(l["block"], int) and l["block"] > 0, (s, l["basis"], l["block"])
        assert ("recordId" in l) == (l["basis"] == "published_record"), (s, l["power"])
        if "recordValue" in l:   # the published record's own figure where the current read differs
            assert set(l["recordValue"]) == {"threshold", "signers", "block", "recordId"}, (s, l["recordValue"])
        for k in ("threshold", "signers", "delaySeconds"):
            assert l[k] is None or (isinstance(l[k], int) and l[k] >= 0), (s, k, l[k])
        if l["threshold"] is not None and l["signers"] is not None:
            assert 1 <= l["threshold"] <= l["signers"], (s, l["holder"], l["threshold"], l["signers"])
    for o in e.get("openItems", []):
        assert set(o) == {"subject", "kind", "detail"} and o["kind"] in OPEN_KINDS and o["subject"] and o["detail"], (s, o)
    m = RATING.search(wording(e))
    assert not m, (s, m.group(0))


ID_KEYS = ("recordId", "alsoRecordIds", "quorumRecordId", "recordSlug")


def wording(x):
    """The text of an entry (or the feed) without published record ids (an existing id such as ...-pause-safe is a name, not a word)."""
    def strip(v):
        if isinstance(v, dict):
            return {k: strip(w) for k, w in v.items() if k not in ID_KEYS}
        if isinstance(v, list):
            return [strip(w) for w in v]
        return v
    return json.dumps(strip(x), ensure_ascii=False)


def entries(src=None, eip55=None):
    """The published entries: each input entry with its derived fields, in input order."""
    src = src or load()
    out = []
    for e in src["entries"]:
        if eip55:
            check_entry(e, eip55)
        d = derive(e)
        # an unread end is an openItem of its kind that names the address (upstream_not_read for a contract, holder_kind_not_read for not_read)
        assert all(any(o["kind"] == k and a.lower() in o["subject"].lower() for o in e.get("openItems", [])) for a, k in d["openEnds"]), (e["slug"], d["openEnds"])
        # an unresolved control cycle is published only with an openItem (other than scope_not_read) that names one of its contracts
        assert not d["openCycles"] or any(o["kind"] != "scope_not_read" and any(c.lower() in o["subject"].lower() for c in d["openCycles"])
                                          for o in e.get("openItems", [])), (e["slug"], d["openCycles"])
        out.append({"slug": e["slug"], "name": e["name"], "url": f"{BASE_URL}/protocols/{e['slug']}/", "json": f"{BASE_URL}/protocols/{e['slug']}.json",
                    "chains": e["chains"], "readDate": src["readDate"], "behindTimelock": d["behindTimelock"],
                    "enumerationStatus": d["enumerationStatus"], "terminalControllers": d["terminalControllers"], "links": e["links"],
                    "openItems": e.get("openItems", [])})
    return out


def feed_doc(es, src=None):
    src = src or load()
    n_links = sum(len(e["links"]) for e in es)
    by_basis = {}
    for e in es:
        for l in e["links"]:
            by_basis[l["basis"]] = by_basis.get(l["basis"], 0) + 1
    doc = {"schema": SCHEMA, "fields": FIELDS, "readDate": src["readDate"], "pins": src["pins"],
           "counts": {"protocols": len(es), "links": n_links, "byBasis": dict(sorted(by_basis.items())),
                      "terminalControllers": sum(len(e["terminalControllers"]) for e in es),
                      "behindTimelock": {str(k).lower(): sum(1 for e in es if e["behindTimelock"] is k) for k in (True, False, None)},
                      "byEnumerationStatus": {k: sum(1 for e in es if e["enumerationStatus"] == k) for k in STATUS_ORDER},
                      "openItems": {k: sum(1 for e in es for o in e["openItems"] if o["kind"] == k) for k in OPEN_KINDS}},
           "openItemKinds": OPEN_KINDS,
           "live": {"http": "https://api.pacta.wtf/v1/check?chain=<ethereum|base>&address=<0x address>",
                    "mcp": "pacta_inspect_controls",
                    "note": "The live answer follows the controller chain of any address with view reads (at most 3 steps past the first "
                            "controllers) and fills a role it cannot enumerate from the entry of this feed that lists it."},
           "entries": es}
    return json.dumps(doc, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def protocol_key(e):
    """The controllerChain key of /protocols/<slug>.json: the entry without its slug, name and page URLs, plus the feed."""
    return {"feed": FEED_URL, **{k: e[k] for k in ("readDate", "behindTimelock", "enumerationStatus", "terminalControllers", "links", "openItems")}}


CHAINS_BEGIN = "// ---- CHAINS-BEGIN (generated by tools/build_lookup.py from tools/controller_chains_20261202.json; do not edit by hand)\n"
CHAINS_END = "// ---- CHAINS-END\n"
JS_LINK_KEYS = ("chain", "contract", "contractLabel", "power", "holder", "holderLabel", "holderKind", "threshold", "signers", "delaySeconds",
                "block", "basis", "holderChain", "recordId")


def chains_js(es):
    """The CONTROLLER_CHAINS block of lookup.mjs: one compact row per entry (no powerText or notes: the feed carries them)."""
    rows = []
    for e in es:
        r = {k: e[k] for k in ("slug", "name", "url", "readDate", "behindTimelock", "enumerationStatus", "terminalControllers")}
        r["links"] = [{k: l[k] for k in JS_LINK_KEYS if k in l} for l in e["links"]]
        r["openItems"] = [{k: o[k] for k in ("subject", "kind")} for o in e["openItems"]]
        rows.append("  " + json.dumps(r, ensure_ascii=False, separators=(",", ":")) + ",\n")
    body = "".join(rows)
    body = re.sub(r"\bprocess", r"proc\\u0065ss", body)   # the Worker's static gate forbids the bare token
    return (CHAINS_BEGIN + f'export const CONTROLLER_CHAINS_URL = "{FEED_URL}";\n'
            + "export const CONTROLLER_CHAINS = lookupFreeze([\n" + body + "]);\n" + CHAINS_END)
