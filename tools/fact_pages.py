"""Pages for assistants: lists by one checked fact, a page per chain, three use pages, /listed/, the pages by kind of protocol, and
the links block on every /protocols/<slug>/ page.

Every number on these pages is computed at build time from the published records (docs/api/v1/index.json and rpc-pinned.json),
through the five control facts build_site.scorecards() derives from them: the same facts each record page shows. A fact the
records do not decide ("n", not determined) keeps a protocol off a list, and the list says how many were left out for that
reason. check() fails the build when a count in a page's first lines is not the number of rows under it.

The pages:
  /control/timelock/       timelock floor: the shortest admin delay read on a protocol's sampled timelocked controls
  /control/multisig/       signer quorum: the lowest threshold of any multisig on any sampled control (a key with no code = 1 of 1)
  /docs-vs-chain/          the documentation comparison of the Base-EAS-attested records (where the two differ)
  /chains/ethereum/, /chains/base/   every protocol on the chain with the facts above
  /learn/who-can-upgrade/, /learn/check-before-deposit/, /learn/connect-mcp-agent/   routes, tool names, free limits and prices
                           from the site's own price and tool lists (tools/build_b2a_feeds.py, checked against docs/api/v1/
                           openapi.json at build time); every example answer generated from a record, with its block and date
  /listed/                 the listings Pacta is on (LISTINGS, as checked on 2 Dec 2026)
  /kinds/, /kinds/<kind>/  the hub and one page per kind of protocol (nine kinds, and /kinds/other/ for the six smaller ones), each
                           with the chain page's table and a Chain column; the kind of each record is read from the hand-made table
                           data/protocol-kinds.tsv (KINDS_PIN), never from a word rule
No list of protocols "with no upgrade path": no record field says a protocol has no proxy and no admin who can replace the code
(the upgrade fact only says a sampled contract is not a proxy), so that page is not built.

The pages carry no grade and no score. llms.txt and llms-full.txt list them all (LLMS_GUIDES); sitemap.xml lists them all, each
with its own change date; feed.xml lists none.
"""
import datetime as dt
import glob
import hashlib
import html
import json
import os
import re
import urllib.parse

import build_multisig_quorums_snapshot as MQ
import control_diff as CD
import scorecard as SC

DAY = 86400
CHAIN_PAGES = ("ethereum", "base")
LIST_PAGES = ("control/timelock/", "control/multisig/", "docs-vs-chain/")
LEARN = {"who-can-upgrade": "How to check who can upgrade a DeFi contract",
         "check-before-deposit": "Check a protocol before your agent deposits",
         "connect-mcp-agent": "Add Pacta to Claude, Cursor or your own agent: one line, the first call, what is free and what costs"}
PAGES = (["control/timelock/", "control/multisig/", "docs-vs-chain/"] + [f"chains/{c}/" for c in CHAIN_PAGES]
         + [f"learn/{k}/" for k in LEARN] + ["listed/"])
TITLES = {"control/timelock/": "Protocols behind a timelock, by length of delay",
          "control/multisig/": "Protocols by the fewest signers needed on any control",
          "docs-vs-chain/": "Protocols whose documents differ from the chain",
          "listed/": "Where Pacta is listed",
          **{f"chains/{c}/": f"Who controls DeFi protocols on {c.capitalize()}" for c in CHAIN_PAGES},
          **{f"learn/{k}/": t for k, t in LEARN.items()}}
# The meta description of the pages without a count in it; a list or chain page's own description leads with its count ("75 DeFi
# protocols ..."), so llms.txt and llms-full.txt name those pages with the line below it in GUIDES, which holds no figure.
DESC = {"learn/who-can-upgrade/": "Find the proxy, its admin, the timelock and its delay, and the multisig behind a DeFi contract, read from "
                                  "the chain at a named block. One call, free within a daily limit, no key.",
        "learn/check-before-deposit/": "Pre-deposit checks an agent can run before moving funds into a DeFi protocol: who can change the "
                                       "contract, what collateral and oracles it depends on, and what is queued in its timelock. Free "
                                       "within daily limits.",
        "learn/connect-mcp-agent/": "Connect an agent to Pacta's MCP server in one line, make a first call, and see what is free and "
                                    "what an agent pays for per call over x402.",
        "listed/": "The directories and registries that list Pacta's MCP server and paid API, with a link to each listing."}
# Where the pages are linked from, and how the files made for assistants name them: ONE list, in this order. It feeds the block on
# the home page and the "Guides and lists" column of every page's footer (build_site.home / footer), the how-to links on /mcp/
# (the three use pages) and the "Guides and lists" section of llms.txt and llms-full.txt. Each entry: (path, link label, the line
# llms.txt and llms-full.txt give the page). No line holds a figure, so none can go stale between builds. No link goes to /learn/
# itself (it has no page of its own); verify_site_v2.py checks both.
GUIDES = (
    ("learn/who-can-upgrade/", "Who can upgrade", DESC["learn/who-can-upgrade/"]),
    ("learn/check-before-deposit/", "Check before deposit", DESC["learn/check-before-deposit/"]),
    ("learn/connect-mcp-agent/", "Add Pacta to an agent", DESC["learn/connect-mcp-agent/"]),
    ("control/timelock/", "Timelock delays", "The DeFi protocols that put a delay between a decision to change a contract and its effect, "
                                             "shortest delay first, each read from the chain at a named block."),
    ("control/multisig/", "Fewest signers", "DeFi protocols by the fewest signers needed on any sampled control: the lowest multisig "
                                            "threshold found, a single key counting as 1 of 1, each read from the chain at a named block."),
    ("docs-vs-chain/", "Documents vs chain", "The DeFi protocols whose published documents say one thing about who controls the contracts "
                                             "while the chain shows another, each difference with its block."),
    ("chains/ethereum/", "On Ethereum", "Every DeFi protocol Pacta has checked on Ethereum: how each can be upgraded, the timelock delay "
                                        "and the fewest signers needed, read from the chain."),
    ("chains/base/", "On Base", "Every DeFi protocol Pacta has checked on Base: how each can be upgraded, the timelock delay and the "
                                "fewest signers needed, read from the chain."),
    ("listed/", "Where Pacta is listed", DESC["listed/"]))
GUIDE_USE = [g for g in GUIDES if g[0].startswith("learn/")]

# ---- pages by kind of protocol: /kinds/ (the hub) and one page per kind. The kind of each record comes from ONE hand-made table,
# data/protocol-kinds.tsv (four columns: slug, name, kind, second kind; LF, tab-separated), never from a word rule at build time.
# Each record has one first kind and at most one second kind, both from the closed list KINDS, and is listed on the page of each.
# The six smaller kinds share /kinds/other/, grouped by kind, each group with its anchor there. KINDS_PIN holds the day the table
# last changed with its SHA-256: a changed table fails the build until the pin is set again, and that day is part of each kind
# page's change date (the later of it and the page's newest reading).
KINDS_SRC = ("data", "protocol-kinds.tsv")
KINDS_PIN = ("2026-11-28", "2e36ad12c53e6ce38ba4ca2c99de3d9b6712e0d5d4cf78e32b7b8ca18eaac641")
KINDS_HEAD = ("slug", "name", "kind", "second kind")        # the header, exactly; the columns are read by position
KIND_OTHER = "other"
# (kind, its page under /kinds/, its anchor on /kinds/other/, its link label on the home page), in page order: the pages by how many
# records have the kind as their first kind, most first (then by name), the smaller kinds on one page, last, in the same order there.
# build() fails when the table's counts no longer give this order.
KINDS = (
    ("Yield strategies and products", "yield-strategies", None, "Yield strategies"),
    ("Bridges, rollups and cross-chain messaging", "bridges-rollups", None, "Bridges and rollups"),
    ("Staking, liquid staking and restaking", "staking", None, "Staking"),
    ("Stablecoins and synthetic dollars", "stablecoins", None, "Stablecoins"),
    ("Lending", "lending", None, "Lending"),
    ("Curated and managed vaults", "curated-vaults", None, "Curated vaults"),
    ("Exchanges", "exchanges", None, "Exchanges"),
    ("Derivatives and leverage", "derivatives", None, "Derivatives"),
    ("Real-world assets", "real-world-assets", None, "Real-world assets"),
    ("Infrastructure and other", KIND_OTHER, "infrastructure", None),
    ("Launchpads, funding and token locks", KIND_OTHER, "launchpads", None),
    ("NFT and social", KIND_OTHER, "nft-social", None),
    ("Prediction and betting", KIND_OTHER, "prediction", None),
    ("Cover and insurance", KIND_OTHER, "cover-insurance", None),
    ("Privacy", KIND_OTHER, "privacy", None),
)
KIND_OF = {k: (pg, a) for k, pg, a, _ in KINDS}
KIND_PAGES = list(dict.fromkeys(pg for _, pg, _, _ in KINDS))
KIND_RELS = ["kinds/"] + [f"kinds/{pg}/" for pg in KIND_PAGES]
KINDS_ON = {pg: [k for k, p_, _, _ in KINDS if p_ == pg] for pg in KIND_PAGES}
OTHER_LABEL = "Other kinds"
KIND_LABEL = {**{pg: lbl for _, pg, _, lbl in KINDS if lbl}, KIND_OTHER: OTHER_LABEL}
KIND_NOTE = "The kind is Pacta's own reading of what the protocol is, from its record. It is a label for finding, not a judgement."
NUM_WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
# a page title names the protocols; where the kind's name alone is not a plural thing, the title adds "protocols" to it ("Lending"
# has nothing for "them" to point at). The kind's name stays as it is everywhere else (first lines, links, notes, assistants' files).
KIND_TITLE = {"staking": "Staking, liquid staking and restaking protocols", "lending": "Lending protocols",
              "derivatives": "Derivatives and leverage protocols", "real-world-assets": "Real-world asset protocols"}
TITLES.update({"kinds/": "DeFi protocols by kind: who can change them, and how fast",
               **{f"kinds/{pg}/": f"{KIND_TITLE.get(pg, k)}: who can change them, and how fast" for k, pg, _, _ in KINDS if pg != KIND_OTHER},
               f"kinds/{KIND_OTHER}/": "Other kinds of protocol: who can change them, and how fast"})
_READ = "how each can be upgraded, the timelock delay and the fewest signers needed, read from the chain"
KIND_HUB = ("kinds/", "Protocols by kind",
            "The DeFi protocols Pacta has checked, one page per kind of protocol (lending, staking, bridges, stablecoins and more), "
            "each page with " + _READ.replace("each can", "every protocol on it can") + ". The kind is Pacta's own reading of each record.")
KIND_GUIDES = tuple((f"kinds/{pg}/", KIND_LABEL[pg],
                     f"Every DeFi protocol Pacta has checked whose kind is {KINDS_ON[pg][0]}: {_READ}." if pg != KIND_OTHER else
                     f"Every DeFi protocol Pacta has checked of the {NUM_WORDS[len(KINDS_ON[pg])]} smaller kinds, grouped by kind "
                     f"({'; '.join(KINDS_ON[pg])}): {_READ}.") for pg in KIND_PAGES)
# the footer column gets the hub after the chain pages; llms.txt and llms-full.txt get the hub and every kind page there
_AT = [g[0] for g in GUIDES].index("listed/")
FOOTER_GUIDES = GUIDES[:_AT] + (KIND_HUB,) + GUIDES[_AT:]
LLMS_GUIDES = GUIDES[:_AT] + (KIND_HUB,) + KIND_GUIDES + GUIDES[_AT:]


def kind_href(kind):
    """the page of a kind, relative to the site root: kinds/<page>/, or kinds/other/#<anchor> for a smaller kind"""
    pg, a = KIND_OF[kind]
    return f"kinds/{pg}/" + (f"#{a}" if a else "")


def guide_links(H, pre, guides=GUIDES):
    return [f'<a href="{pre}{rel}">{H.E(label)}</a>' for rel, label, _ in guides]


def home_guides(H, pre=""):
    """the block on the home page: the three use pages, then the lists and /listed/, then the hub and the kind pages"""
    lists = [g for g in GUIDES if g not in GUIDE_USE]
    kinds = [("kinds/", "All kinds", None)] + list(KIND_GUIDES)
    return ('<nav class="home-guides" aria-label="Guides and lists" data-home-guides>'
            f'<p class="s" style="margin-top:24px"><b>How to use Pacta:</b> {H.SEP.join(guide_links(H, pre, GUIDE_USE))}</p>'
            f'<p class="s" style="margin-top:8px"><b>Lists from the records:</b> {H.SEP.join(guide_links(H, pre, lists))}</p>'
            f'<p class="s" style="margin-top:8px"><b>Protocols by kind:</b> {H.SEP.join(guide_links(H, pre, kinds))}</p></nav>')


def mcp_guides(H, pre="../"):
    """the how-to links on /mcp/: the three use pages by their titles"""
    return ('<p data-mcp-guides>How-to pages: ' + H.SEP.join(f'<a href="{pre}{rel}">{H.E(TITLES[rel])}</a>' for rel, _, _ in GUIDE_USE)
            + '.</p>')


def llms_lines(base, md):
    """the "Guides and lists" section of llms.txt (md: markdown links) and llms-full.txt (plain addresses)"""
    return ["## Guides and lists"] + [f"- [{base}/{rel}]({base}/{rel}): {line}" if md else f"- {base}/{rel}: {line}" for rel, _, line in LLMS_GUIDES]


# the use pages' copy buttons: which page and which button, never what was copied (the counting is not switched on here)
COPY_MARKERS = ("who-can-upgrade:call", "who-can-upgrade:connect", "check-before-deposit:call", "connect-mcp-agent:claude-code",
                "connect-mcp-agent:cursor", "connect-mcp-agent:opencode")
assert sorted(g[0] for g in GUIDES) == sorted(PAGES) and len({g[1] for g in GUIDES}) == len(GUIDES)
assert sorted(g[0] for g in LLMS_GUIDES) == sorted(PAGES + KIND_RELS) and len({g[1] for g in LLMS_GUIDES}) == len(LLMS_GUIDES)
assert not [g for g in LLMS_GUIDES if re.search(r"\d", re.sub(r"\bx402\b|\b1 of 1\b", "", g[2]))], "a figure in an llms line"
assert len(KIND_OF) == len(KINDS) and all(re.fullmatch(r"[a-z-]+", pg) and (a is None) == (pg != KIND_OTHER) for _, pg, a, _ in KINDS)
BANNED = re.compile(r"\b(?:grade[sd]?|scores?|scored|safe|unsafe|safer|safest|risky|riskier|best|worst)\b", re.I)


def banned(html_):
    """Judgement words in the visible text of new markup. Not counted: "Safe" with a capital S, the multisig contract ("a 3-of-5
    Safe"), and a word that is only a part of a name: joined by a hyphen, dot, slash or underscore to the characters before it
    ("fail-safe", a mechanism named in a record's own surface title; a host "docs.parallel.best"), or by a hyphen, underscore or a dot
    and a letter to the characters after it ("safe-deployments", Safe's registry). A soft break (<wbr>) is not a character."""
    txt = re.sub(r"<[^>]+>", " ", html_.replace("<wbr>", ""))
    return [m.group(0) for m in BANNED.finditer(txt) if m.group(0) != "Safe"
            and not (m.start() and txt[m.start() - 1] in "-./_") and not re.match(r"[-_]|\.\w", txt[m.end():m.end() + 2])]

_DUR = r"(\d+d(?: \d+h)?|\d+(?:\.\d+)?h|\d+s)"
_TL_ON = re.compile(r"^" + _DUR + r" minimum enforced delay on sampled (?:admin )?timelocked surfaces(?: \(.*\))?$")
_TL_ZERO = re.compile(r"^(?:No enforced delay on at least one sampled control surface \(0s|0s: |No timelock in the sampled )")
# a correction's floor sentence that starts at a 0s reading on a named control ("0s on TREE token blacklisting (...); ...") is a zero
# floor, unless the sentence leaves that reading itself in doubt: "unverified" in the reading's own clause, or in a later clause that
# is about anything other than whether a documented delay covers the control. "0s on the legacy cbBTC vault beacon upgrade path
# (3-of-6 Safe); whether the documented 24h Opt-in delay covers this vault is unverified" is a zero floor: the 0s is read from the
# chain, and what is open is the documents' coverage, not the reading (zero_on()).
_TL_ZERO_ON = re.compile(r"^0s on ")
_UNVERIFIED = re.compile(r"\bunverified\b")
_DOC_COVERS = re.compile(r"^whether the documented [^;]* covers [^;]* is unverified$")
# the upgrade path's own delay, in the upgrade fact's words: "Upgradeable behind a ≥48h delay (2d ...)" / "... with no enforced delay"
_UP_DELAY = re.compile(r"^Upgradeable behind a (?:≥48h|1h–47h) delay \(" + _DUR + r"\b")
_UP_NONE = re.compile(r"^Upgradeable with no enforced delay\b")
_DUR_ANY = re.compile(r"(?<![\w≥–.])" + _DUR + r"(?![\w–])")     # any duration in a sentence, not the class labels ≥48h and 1h–47h
_Q_NOF = re.compile(r"\b(\d{1,2})-of-(\d{1,2})\b")
_Q_CANON = re.compile(r"^Lowest controlling quorum: (?:\d{1,2}-of-\d{1,2}|a single key)$")
# 4 Dec 2026 (DEC04A): the fewest signers needed on any control is the smallest quorum the quorum fact names, whatever the order of
# its clauses, and never a documented one ("(documented 5-of-9)" is the documents' number, not a reading); a fact that leaves a control
# role holder open (not resolved, not enumerable, not enumerated) leaves the minimum open too: that holder may need fewer signers
_Q_OPEN = re.compile(r"\bnot (?:resolved|enumerable|enumerated)\b")
_Q_DOCUMENTED = re.compile(r"\(documented\b[^()]*\)")


def dur_seconds(tok):
    """'7d' / '1d 12h' / '1.5h' / '168h' / '300s' (the duration a scorecard fact sentence starts with) -> seconds."""
    m = re.fullmatch(r"(\d+)d(?: (\d+)h)?|(\d+(?:\.\d+)?)h|(\d+)s", tok)
    assert m, tok
    s = (int(m.group(1)) * DAY + int(m.group(2) or 0) * 3600 if m.group(1) else
         round(float(m.group(3)) * 3600) if m.group(3) else int(m.group(4)))
    return s


def said_seconds(t):
    """say_dur's words back to seconds: '2 days', '1 day 12 hours', '6 hours', '30 minutes', '45 seconds'"""
    m = re.fullmatch(r"(\d+) days?(?: (\d+) hours?)?|(\d+(?:\.\d+)?) hours?|(\d+) minutes?|(\d+) seconds?", t)
    assert m, t
    return (int(m.group(1)) * DAY + int(m.group(2) or 0) * 3600 if m.group(1) else round(float(m.group(3)) * 3600) if m.group(3)
            else int(m.group(4)) * 60 if m.group(4) else int(m.group(5)))


def upgrade_delay(text):
    """the seconds the upgrade path waits, by the upgrade fact's own sentence; None where the sentence names no delay of its own"""
    m = _UP_DELAY.match(text)
    return dur_seconds(m.group(1)) if m else 0 if _UP_NONE.match(text) else None


def zero_on(value):
    """True for a "0s on <control>" floor sentence whose 0s reading stands: no "unverified" in its first clause, and in a later
    clause only where that clause asks whether a documented delay covers the control (_TL_ZERO_ON above)"""
    if not _TL_ZERO_ON.match(value):
        return False
    first, *later = [c.strip() for c in value.split(";")]
    return not _UNVERIFIED.search(first) and all(_DOC_COVERS.match(c) or not _UNVERIFIED.search(c) for c in later)


def timelock_kind(state, value, up):
    """(kind, seconds) of a protocol's timelock floor, the shortest delay on any sampled control, the upgrade path included
    (scorecard.factors()). kind: "listed" (a delay above zero), "zero" (a sampled control has none), "nd" (not determined) or
    "doubt" (no single delay for the sampled controls: not determined too). up: upgrade_delay() of the protocol's upgrade fact."""
    m = _TL_ON.match(value)
    if state == "n":
        # a correction can set the upgrade fact alone: when it says the upgrade path has no enforced delay, that sampled control has none
        return ("zero", 0) if up == 0 else ("nd", None)
    if m:
        s = dur_seconds(m.group(1))
        return ("listed" if s > 0 else "zero"), s
    if _TL_ZERO.match(value) or zero_on(value):
        return "zero", 0
    return "doubt", None


def quorum_kind(state, value):
    """(kind, k, n) of a protocol's fewest signers needed on any sampled control (scorecard.factors() "quorum"). kind: "listed" (the
    smallest quorum the fact names, by (k, n), in any clause order; a single key counts as 1 of 1), "governor" (a token vote), "nd"
    (not determined) or "doubt" (the fact names no quorum, or leaves a control role holder open: not determined too)."""
    if state == "n":
        return "nd", None, None
    if value.startswith("DAO Governor"):
        return "governor", None, None
    if _Q_OPEN.search(value):
        return "doubt", None, None
    v = _Q_DOCUMENTED.sub("", value)
    qs = [(int(a), int(b)) for a, b in _Q_NOF.findall(v)] + ([(1, 1)] if "a single key" in v else [])
    if not qs:
        return "doubt", None, None
    k, n = min(qs)
    return "listed", k, n


def say_dur(s):
    """7 days / 1 day 12 hours / 2 hours / 30 minutes / 45 seconds"""
    if s >= DAY:
        d, h = divmod(s // 3600, 24)
        return f"{d} day{'s' if d != 1 else ''}" + (f" {h} hour{'s' if h != 1 else ''}" if h else "")
    if s >= 3600:
        h = s / 3600
        return f"{h:g} hour{'s' if h != 1 else ''}"
    if s >= 60 and s % 60 == 0:
        return f"{s // 60} minute{'s' if s != 60 else ''}"
    return f"{s} second{'s' if s != 1 else ''}"


def block_times(root, radar=None):
    """{(chain, block): unix time} from the pinned data in the repository: the controller-fact pins (tools/
    graph_controller_facts.json), the radar's finalized pins, and the header lines of the audit summaries every Base-EAS-attested
    record names (audits/**/*.md: "Block Timestamp" or "... Mainnet pin ... timestamp ... (`T`)"), the block_time_utc of each
    RPC-pinned record of an EAS-attested protocol (rpc-pinned.json records_in_attested_protocols) or of an RPC-pinned protocol that
    states one (rpc-pinned.json entries) and every pin of
    tools/staged/block-times.json. Two sources for one block must agree, and on each chain a later block never has an earlier time."""
    out = {}

    def put(ch, b, t, src):
        k = (ch, int(b))
        assert out.get(k, int(t)) == int(t), (k, out.get(k), t, src)
        out[k] = int(t)
    pins = json.load(open(os.path.join(root, "tools", "graph_controller_facts.json"), encoding="utf-8"))["pins"]
    for key, v in sorted(pins.items()):
        if v.get("timestamp"):
            put(key.split("@")[0], v["block_number"], v["timestamp"], key)
    for key, ch in (("refreshed_at", "ethereum"), ("refreshed_at_base", "base")):
        r = (radar or {}).get(key) or {}
        if r.get("block_number") and r.get("block_timestamp"):
            put(ch, r["block_number"], r["block_timestamp"], "radar " + key)
    # an RPC-pinned record of an EAS-attested protocol carries its block's time (rpc-pinned.json records_in_attested_protocols), and so
    # does an RPC-pinned protocol's record that compares the documentation (rpc-pinned.json entries with block_time_utc, 3 Dec 2026)
    rp = json.load(open(os.path.join(root, "docs", "api", "v1", "rpc-pinned.json"), encoding="utf-8"))
    for e in ([e for e in rp["entries"] if e.get("block_time_utc")]
              + ((rp.get("records_in_attested_protocols") or {}).get("entries") or [])):
        t_ = dt.datetime.strptime(e["block_time_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        put(e["chain"], e["block_number"], int(t_.timestamp()), e["id"])
    # every published record's block header, read on two public RPC providers (tools/staged/block-times.json): the blocks of the two
    # RPC-pinned records re-read with their controllers on 2 Dec 2026 have no other time source
    for r in json.load(open(os.path.join(root, "tools", "staged", "block-times.json"), encoding="utf-8"))["pins"]:
        put(r["chain"], r["block_number"], r["timestamp"], "block-times.json")
    for p in sorted(glob.glob(os.path.join(root, "audits", "**", "*.md"), recursive=True)):
        with open(p, encoding="utf-8", errors="replace") as fh:
            top = fh.read(6000)
        m1 = re.search(r"^- \*\*(Ethereum|Base) Mainnet Block\*\*: `(\d+)`", top, re.M)
        m2 = re.search(r"^- \*\*Block Timestamp\*\*: `(\d{10})`", top, re.M)
        if m1 and m2:
            put(m1.group(1).lower(), m1.group(2), m2.group(1), p)
        for m in re.finditer(r"^- \*\*(Ethereum|Base) Mainnet pin\*\*[^:\n]*: `(\d+)`[^\n]*?timestamp `[^`]*` \(`(\d{10})`\)", top, re.M):
            put(m.group(1).lower(), m.group(2), m.group(3), p)
    for ch in {k[0] for k in out}:
        seq = sorted((b, t) for (c, b), t in out.items() if c == ch)
        assert all(a[1] <= b[1] for a, b in zip(seq, seq[1:])), f"{ch}: block times out of order"
    return out


def day_of(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d")


def newest_day(blocks, times):
    """The date of the newest block among (chain, block) pairs: the newest block of each chain, then the later of those."""
    top = {}
    for ch, b in blocks:
        top[ch] = max(int(b), top.get(ch, 0))
    missing = [(ch, b) for ch, b in top.items() if (ch, b) not in times]
    assert not missing, f"no block time in the pinned data for {missing}"
    return day_of(max(times[(ch, b)] for ch, b in top.items()))


def _factor(card, key):
    return next(f for f in card["factors"] if f["key"] == key)


def _controller_pin(H, es, pred):
    """(chain, block) of the controller fact that decided a factor (a fact, not a record, was the evidence)."""
    cf = json.load(open(H.CONTROLLER_FACTS_SRC, encoding="utf-8"))
    hits = []
    for e in es:
        ch = H.chain_of(e)
        addrs = {e["target_contract"].lower()} | {str(e.get(k) or "").lower() for k in ("controller_address", "upstream_controller")}
        addrs.add(str((e.get("observed_delay_source") or {}).get("contract") or "").lower())
        for a in sorted(x for x in addrs if x.startswith("0x")):
            f = cf["contracts"].get(f"{ch}:{a[2:]}")
            if f and pred(f):
                pin = cf["pins"][f.get("pin") or ch]   # no pin = read at the chain's base pin (as graph_manifest.py reads it)
                hits.append((ch, int(pin["block_number"])))
    assert hits, "controller fact not found"
    return max(hits)


def protocol_facts(H, idx, sp, cards):
    """slug -> the facts the pages use, each with the record (or controller fact) and block it was read at."""
    out = {}
    for name, v in sp.items():
        # 2 Dec 2026: every fact comes from the current records; a record a later reading supersedes (tools/scorecard_corrections.json
        # supersededRecords) stays listed on its page and never decides a row here
        slug, es = v["slug"], H.CORR.current(v["entries"])
        card = cards[slug]
        by_id = {e["id"]: e for e in es}

        def where(f, pred=None):
            rid = f.get("evidenceRecordId")
            if rid and rid in by_id:
                e = by_id[rid]
                return {"rid": rid, "surface": e["surface"], "chain": H.chain_of(e), "block": int(e["block_number"])}
            ch, b = _controller_pin(H, es, pred)
            return {"rid": None, "surface": None, "chain": ch, "block": b}
        p = {"slug": slug, "name": name, "chains": [c for c in H.CHAINS if any(H.chain_of(e) == c for e in es)],
             "category": es[0].get("category", ""), "newest": {}, "status": card["grade"]}
        for e in es:
            p["newest"][H.chain_of(e)] = max(int(e["block_number"]), p["newest"].get(H.chain_of(e), 0))
        up = _factor(card, "upgrade")
        p["upgrade"] = {"state": up["state"], "text": up["value"], "seconds": upgrade_delay(up["value"])}
        # timelock floor
        f = _factor(card, "timelock")
        k_, s = timelock_kind(f["state"], f["value"], p["upgrade"]["seconds"])
        if k_ == "listed":
            p["timelock"] = {"kind": "listed", "seconds": s, "text": f["value"], **where(f, lambda c, s=s: c.get("timelock_min_delay") == s)}
        elif k_ == "zero":
            p["timelock"] = {"kind": "zero", "seconds": 0, "text": f["value"]}
        else:
            p["timelock"] = {"kind": "nd", "text": f["value"], **({"doubt": True} if k_ == "doubt" else {})}   # not determined: out
        # signer quorum: the smallest quorum the fact names, not determined while it leaves a role holder open (quorum_kind())
        f = _factor(card, "quorum")
        v_ = f["value"]
        q_, k, n = quorum_kind(f["state"], v_)
        if q_ == "listed":
            assert 1 <= k <= n, (slug, v_)
            p["quorum"] = {"kind": "listed", "k": k, "n": n, "text": v_, "canonical": bool(_Q_CANON.match(v_)),
                           **where(f, lambda c, k=k: c.get("safe_threshold") == k)}
        elif q_ == "governor":
            p["quorum"] = {"kind": "governor", "text": v_}
        else:
            p["quorum"] = {"kind": "nd", "text": v_, **({"doubt": True} if q_ == "doubt" else {})}
        # documents against the chain
        par = _factor(card, "parity")
        if par["state"] == "u":
            p["docs"] = {"kind": "uncompared"}
        elif par["state"] == "n":
            p["docs"] = {"kind": "nd", "text": par["value"]}
        elif card["grade"] == "delta":
            wd = CD.what_differs(es) or {}
            ch_ = [c for c in wd.get("changed") or [] if c.get("classification") == "parameter_delta"] or (wd.get("changed") or [])
            assert ch_, slug
            c0 = ch_[0]
            e = by_id[c0["recordId"]]
            words, cut = doc_words(H.plain(e.get("documented_reference", "") or c0["documented"]))   # the documents' words
            p["docs"] = {"kind": "listed", "finding": card["finding"], "more": len(ch_) - 1,
                         "documented": words, "documented_cut": cut, "quoted": bool(quote_marks(words)), "sourced": bool(_SOURCE.search(words)),
                         "attested": bool(e.get("base_eas_uid")) and _summary_ok(H, e),
                         "observed": _excerpt(H, e.get("onchain_observed", ""), c0["observed"]),
                         "rid": e["id"], "surface": e["surface"], "chain": H.chain_of(e), "block": int(e["block_number"])}
            assert quotes_closed(p["docs"]["documented"]) and quotes_closed(p["docs"]["observed"]), ("a shown quote is not closed", slug)
        elif card["grade"] == "protective":       # the parity factor reads the same as for aligned; the grade says the chain is stricter
            p["docs"] = {"kind": "stricter"}
        else:
            assert card["grade"] == "aligned", (slug, card["grade"])   # the side-by-side rule's last line says Aligned, exactly
            p["docs"] = {"kind": "agree"}
        assert card["grade"] in CMP_STATUS[p["docs"]["kind"]], (slug, p["docs"]["kind"], card["grade"])   # the printed rule's statuses
        p["cmp"] = cmp_facts(H, card, p["docs"], by_id) if p["docs"]["kind"] != "uncompared" else None
        out[slug] = p
    return out


_QCH = "'\"“”‘’"


def quote_marks(t):
    """(index, +1 opening / -1 closing) for each quotation mark in t; an apostrophe between two letters or digits ("Puffer's") is
    not a mark. Single and double quotes nest (a record quotes "'l1Bridge: '0x…''")."""
    ev = []
    for i, ch in enumerate(t):
        if ch not in _QCH:
            continue
        prev, nxt = (t[i - 1] if i else " "), (t[i + 1] if i + 1 < len(t) else " ")
        if ch in "“‘" and not (ch == "‘" and prev.isalnum()):
            ev.append((i, 1))
        elif ch in "'’" and prev.isalnum() and nxt.isalnum():
            continue
        elif ch in "”’":
            ev.append((i, -1))
        elif (prev.isspace() or prev in "([{:/-" or prev in _QCH) and not nxt.isspace():
            ev.append((i, 1))
        elif not prev.isspace():
            ev.append((i, -1))
    return ev


def quotes_closed(t):
    """every quotation mark opened in t is closed in t, in order"""
    d = 0
    for _, v in quote_marks(t):
        d += v
        if d < 0:
            return False
    return d == 0


DOC_WORDS = 360
_SOURCE = re.compile(r"(?:^|(?<=[\s(:'\"]))(?:[a-z0-9-]+\.)+[a-z]{2,}(?=[/\s)(:;,']|$)|\b[\w.-]+\.(?:md|txt|html)\b")


def doc_words(text, limit=DOC_WORDS, whole=False):
    """The documents' words as the record quotes them (documented_reference): whole, or when longer than limit, cut only between
    two whole parts ("; ", " / " or ". " outside every quotation and bracket; when none fits, right after a quoted source's closing
    bracket that ", " or " and " follows), so a shown quote always ends with its own mark and the source that follows it. Returns
    (text, cut). When neither fits and whole is not set, the last "; " that fits inside the source bracket after the quotes (outside
    every quotation, one bracket deep) ends it and the bracket is closed there, so the quote keeps its source. whole: when no whole
    part fits, the words whole (never cut inside a quote), up to twice the limit. Without whole, when none of these fits, the first whole
    part ending in its source bracket, up to twice the limit; else that fails."""
    t = re.sub(r"\s+", " ", (text or "").strip())
    if len(t) <= limit:
        return t, False
    marks, dq, db, inside, depth = dict(quote_marks(t)), 0, 0, [], []
    for i, ch in enumerate(t):
        if i in marks:
            dq = max(0, dq + marks[i])
        elif ch in "([":
            db += 1
        elif ch in ")]":
            db = max(0, db - 1)
        inside.append(dq or db)
        depth.append((dq, db))
    ends = [m.start() + (1 if m.group(0) == ". " else 0) for m in re.finditer(r"; | / |\. ", t) if m.start() <= limit and not inside[m.start()]]
    if not ends:   # 4 Dec 2026: else right after a whole quoted source "(...)" that ", " or " and " follows (quotes joined by "and" / ",")
        ends = [m.start() + 1 for m in re.finditer(r"\)(?=,? and |, )", t) if m.start() + 1 <= limit and not inside[m.start()]]
    if not ends and not whole:   # 4 Dec 2026 (DEC04A): else inside the source bracket after the quotes, closed (one quoted table row)
        semi = [m.start() for m in re.finditer(r"; ", t) if m.start() + 1 <= limit and depth[m.start()] == (0, 1) and t[:m.start()].count("(") >= 1
                and quote_marks(t[:m.start()])]
        if semi:
            return t[:semi[-1]].rstrip() + ")", True
        # 4 Dec 2026 (Lagoon): else the first whole part when it runs past the limit but within twice it (two quotes joined by "and"
        # and their one source bracket, then "; "): shown whole, never cut inside a quote or its source
        first = next((m.start() for m in re.finditer(r"; ", t) if not inside[m.start()]), None)
        if first is not None and first <= 2 * limit and t[:first].endswith(")") and quote_marks(t[:first]):
            return t[:first].rstrip(), True
    if not ends and whole and len(t) <= 2 * limit:
        return t, False
    assert ends, ("no whole part of the documents' words fits", t[:120])
    return t[:ends[-1]].rstrip(" ;/"), True


def _summary_ok(H, e):
    """the record's summary_doc exists and its SHA-256 is the record's summary_sha256 (what the Base attestation carries)"""
    f = os.path.join(H.ROOT, e.get("summary_doc") or "")
    if not (e.get("summary_doc") and os.path.isfile(f)):
        return False
    with open(f, "rb") as fh:
        return "0x" + hashlib.sha256(fh.read()).hexdigest() == (e.get("summary_sha256") or "").lower()


def _excerpt(H, full, short_v):
    """The record page's "What differs" excerpt (build_site.what_differs_html): the short value when it is whole, else a whole-word
    excerpt of the record's own text."""
    full, short_v = H.plain(full), H.plain(short_v)
    if not short_v.endswith("…") and len(short_v) <= 60:
        return short_v
    return H.clean_excerpt(full or short_v)


def cmp_facts(H, card, docs, by_id):
    """The two sides of a compared protocol's row in "Documents and chain, side by side" (the pages by kind), from one record: for
    a difference, the record the docs-vs-chain list shows (docs["rid"]); else the card's own evidence record. The documents' words as
    the record quotes them (documented_reference, cut as on /docs-vs-chain/), what the chain shows (onchain_observed, the record
    page's excerpt), and the contract, block and Base attestation that link the chain side. Every field is the record's."""
    rid = docs["rid"] if docs["kind"] == "listed" else card["evidence"]["recordId"]
    assert rid in by_id, (card["slug"], rid)
    e = by_id[rid]
    if docs["kind"] == "listed":
        said, cut, seen = docs["documented"], docs["documented_cut"], docs["observed"]
    else:
        said, cut = doc_words(H.plain(e.get("documented_reference", "")), whole=True)
        seen = H.clean_excerpt(H.plain(e.get("onchain_observed", "")))
    assert said and seen and quotes_closed(said) and quotes_closed(seen), ("a side-by-side side is empty or a quote is not closed", card["slug"])
    target = e["target_contract"]
    assert re.fullmatch(r"0x[0-9a-fA-F]{40}", target), (card["slug"], target)
    # a quote that uses a judgement word is not reprinted on these pages (banned()): the row links the record that holds it
    withheld = bool(banned(H.E(said)) or banned(H.E(seen)))
    sub = card.get("deltaSubcategory") if docs["kind"] == "listed" else None
    assert (docs["kind"] == "listed") == bool(sub), (card["slug"], "a Delta without its published kind of difference")
    return {"rid": rid, "chain": H.chain_of(e), "block": int(e["block_number"]), "target": target, "eas": e.get("base_eas_uid") or None,
            "said": said, "cut": cut, "seen": seen, "quoted": bool(quote_marks(said)), "sourced": bool(_SOURCE.search(said)),
            "sub": sub, "status": card["grade"], "withheld": withheld}


def lists(F):
    """The rows of each list, sorted by its fact, and what was left out and why."""
    ps = sorted(F.values(), key=lambda p: p["name"].lower())
    tl = sorted([p for p in ps if p["timelock"]["kind"] == "listed"], key=lambda p: (p["timelock"]["seconds"], p["name"].lower()))
    ms = sorted([p for p in ps if p["quorum"]["kind"] == "listed"], key=lambda p: (p["quorum"]["k"], p["quorum"]["n"], p["name"].lower()))
    dv = [p for p in ps if p["docs"]["kind"] == "listed"]                       # one fact (they differ): by protocol name
    return {
        "control/timelock/": {"rows": tl, "total": len(ps),
                              "zero": [p for p in ps if p["timelock"]["kind"] == "zero"],
                              "nd": [p for p in ps if p["timelock"]["kind"] == "nd"]},
        "control/multisig/": {"rows": ms, "total": len(ps),
                              "governor": [p for p in ps if p["quorum"]["kind"] == "governor"],
                              "nd": [p for p in ps if p["quorum"]["kind"] == "nd"]},
        "docs-vs-chain/": {"rows": dv, "total": len(ps),
                           "compared": [p for p in ps if p["docs"]["kind"] != "uncompared"],
                           "uncompared": [p for p in ps if p["docs"]["kind"] == "uncompared"],
                           "nd": [p for p in ps if p["docs"]["kind"] == "nd"],
                           "agree": [p for p in ps if p["docs"]["kind"] == "agree"],
                           "stricter": [p for p in ps if p["docs"]["kind"] == "stricter"]},
        **{f"chains/{c}/": {"rows": [p for p in ps if c in p["chains"]], "chain": c, "total": len(ps),
                            "both": [p for p in ps if all(c_ in p["chains"] for c_ in CHAIN_PAGES)],
                            "one": [p for p in ps if sum(c_ in p["chains"] for c_ in CHAIN_PAGES) == 1],
                            "neither": [p for p in ps if not any(c_ in p["chains"] for c_ in CHAIN_PAGES)],
                            "other_chains": [p for p in ps if set(p["chains"]) - set(CHAIN_PAGES)]} for c in CHAIN_PAGES},
        **kind_lists(ps),
    }


def read_kinds(raw, slugs):
    """The kinds table (bytes of data/protocol-kinds.tsv) against the published records' slugs: ({slug: (first kind, second kind or
    None)}, the problems). A problem fails the build: a published record with no row, a row whose slug is no published record (or
    a slug twice), a kind or second kind outside the closed list KINDS, the same first and second kind, a row without its four
    columns, a header that is not slug / name / kind / second kind, CR line ends, and first kinds that do not sum to the number of
    records."""
    bad = []
    t = raw.decode("utf-8")
    if "\r" in t:
        bad.append("CR line ends (the table is LF)")
    lines = t.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    head = lines[0].split("\t") if lines else []
    if tuple(head) != KINDS_HEAD:
        bad.append(f"header {head} ({len(head)} columns)")
    out, seen = {}, set()
    for n, line in enumerate(lines[1:], 2):
        c = line.split("\t")
        if len(c) != len(KINDS_HEAD):
            bad.append(f"line {n}: {len(c)} columns")
            continue
        slug, k1, k2 = c[0], c[2], c[3] or None
        if slug in seen:
            bad.append(f"line {n}: {slug} a second time")
        seen.add(slug)
        if slug not in slugs:
            bad.append(f"line {n}: {slug} is no published record")
        for k in (k1, k2):
            if k is not None and k not in KIND_OF:
                bad.append(f"line {n}: {slug}: kind {k!r} is outside the closed list")
        if k1 == k2:
            bad.append(f"line {n}: {slug}: the same first and second kind")
        out[slug] = (k1, k2)
    bad += [f"{s}: a published record with no row" for s in sorted(set(slugs) - set(out))]
    firsts = {}
    for k1, _ in out.values():
        firsts[k1] = firsts.get(k1, 0) + 1
    if sum(firsts.values()) != len(slugs):
        bad.append(f"first kinds sum to {sum(firsts.values())}, not {len(slugs)} records")
    return out, bad


def load_kinds(root, slugs):
    """read_kinds() of the table in the repository, its SHA-256 checked against KINDS_PIN; the build fails on any problem.
    Returns ({slug: (kind, second kind)}, the report line)."""
    with open(os.path.join(root, *KINDS_SRC), "rb") as fh:
        raw = fh.read()
    sha = hashlib.sha256(raw).hexdigest()
    assert sha == KINDS_PIN[1], f"{'/'.join(KINDS_SRC)} changed; set KINDS_PIN = (<the day of the change>, {sha!r})"
    kinds, bad = read_kinds(raw, slugs)
    assert not bad, f"{'/'.join(KINDS_SRC)}: " + "; ".join(bad)
    n2 = sum(1 for _, k2 in kinds.values() if k2)
    return kinds, (f"{'/'.join(KINDS_SRC)} (sha256 {sha}, pinned {KINDS_PIN[0]}): {len(kinds)} rows = {len(slugs)} published records; "
                   f"0 records with no row, 0 rows for no published record, 0 kinds outside the closed list of {len(KINDS)}, 0 rows with "
                   f"the same first and second kind; first kinds sum to {len(slugs)}; {n2} rows carry a second kind: OK")


def kind_lists(ps):
    """The rows of each kind page: every protocol whose first or second kind is on the page, with the kind and whether it is here
    by its first or second kind; by kind (the page's order), then by name, A to Z. Fails when the first-kind counts no longer give
    the page order of KINDS (most first, then by name)."""
    first = {k: sum(p["kind"] == k for p in ps) for k in KIND_OF}
    main = [KINDS_ON[pg][0] for pg in KIND_PAGES if pg != KIND_OTHER]
    for ks in (main, KINDS_ON[KIND_OTHER]):
        assert ks == sorted(ks, key=lambda k: (-first[k], k.lower())), ("reorder KINDS: the first-kind counts give another order",
                                                                         [(k, first[k]) for k in ks])
    out = {}
    for pg in KIND_PAGES:
        rows = [{"p": p, "kind": k, "by": "first" if p["kind"] == k else "second"}
                for k in KINDS_ON[pg] for p in ps if k in (p["kind"], p["kind2"])]
        out[f"kinds/{pg}/"] = {"rows": rows, "kinds": KINDS_ON[pg], "total": len(ps),
                               "groups": {k: [r for r in rows if r["kind"] == k] for k in KINDS_ON[pg]}}
    out["kinds/"] = {"total": len(ps), "second": sum(1 for p in ps if p["kind2"]), "first": first}
    return out


def others(F, slug, chain):
    """Up to five protocols on the same chain with the same first kind, by name, the ones after it in name order (wrapping)."""
    p = F[slug]
    group = sorted((q for q in F.values() if chain in q["chains"] and q["kind"] == p["kind"]), key=lambda q: q["name"].lower())
    i = next(n for n, q in enumerate(group) if q["slug"] == slug)
    rest = group[i + 1:] + group[:i]
    return p["kind"], rest[:5]


# ---- HTML ---------------------------------------------------------------------------------------------------------------------

def _n(v, key):
    """A number in the first lines, marked so the verifier can compare it with the rows."""
    return f'<span data-n="{key}">{v:,}</span>'


def _date(day):
    return f'<time datetime="{day}" data-change-date>{day}</time>'


def _reading(day):
    return f'<time datetime="{day}" data-reading-date>{day}</time>'


def _blk(H, chain, block):
    return f'{H.E(H.CHAINS[chain][0])} <span class="num">#{block:,}</span>'


def _rec(H, p, prefix, rid=None, text=None):
    href = f'{prefix}protocols/{p["slug"]}/' + (f"#{rid}" if rid else "")
    return f'<a href="{H.E(href)}">{H.E(text or p["name"])}</a>'


def page(H, idx, rel, desc, head_html, sections, crumbs=None, wide=False, css="", alt_json=""):
    """The chrome of these pages: the site's top bar and footer, one h1 (= the title tag), the first lines straight under it.
    wide: the site's wide container (memo-wide, as on /bounties/) for the long tables; the prose keeps its reading width.
    css: a page-local <style> in the head (KIND_CSS on the pages by kind); docs/styles.css is not edited.
    alt_json: the page's machine-readable JSON twin (H.head(alt_json=...)); 6 Dec 2026: /control/multisig/ only, the absolute
    address of the multisig-quorums snapshot on the API host."""
    depth = rel.count("/")
    pre = "../" * depth
    url = f"{H.BASE_URL}/{rel}"
    title = TITLES[rel]
    items = [("Pacta", f"{H.BASE_URL}/")] + (crumbs or []) + [(title, url)]
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(items)]}
    ld_json = json.dumps(ld, ensure_ascii=False, sort_keys=True).replace("</", "<\\/")
    secs_html = "".join(f'<section class="memo-sec" id="{sid}"><h2>{H.E(h)}</h2>{body}</section>\n' for sid, h, body in sections)
    body = f"""<body>
{H.topbar(pre, None)}
<main id="main" class="memo-wrap{' memo-wide' if wide else ''}">
<article class="memo" data-page="{H.E(rel)}">
<header><h1>{H.E(title)}</h1>
{head_html}</header>
{secs_html}</article>
</main>
{H.footer(H.coverage_line(idx), idx["onchain_anchoring"]["commitment_registry"], pre)}
<script type="application/ld+json">{ld_json}</script>
</body></html>
"""
    return H.head(title, desc, url, prefix=pre, og_title=title, extra=css, alt_json=alt_json) + "\n" + body


_SOFT_TOK = re.compile(r"[^\s<>]{17,}")
_SOFT_UNIT = re.compile(r"&#?\w+;|.", re.S)


def _soft_tok(t):
    """<wbr> inside one long token: after / . _ , = ? & : ; (not inside "://"), before (, at a lower-to-upper case change, and
    after every 10 characters of a run of letters and digits that holds a digit (an address or a hash, never a word); an entity
    (&amp;) is one unit and is never split."""
    units, out, run, dig = _SOFT_UNIT.findall(t), [], 0, False
    for i, u in enumerate(units):
        c = html.unescape(u)
        if i:
            pc = html.unescape(units[i - 1])
            brk = ((pc in "/._,=?&:;" and c != "/") or c == "(" or (pc.islower() and c.isupper())
                   or (run >= 10 and dig and c.isalnum()))
            if brk and i < len(units) - 1:
                out.append("<wbr>")
                run = 0
        if c.isalnum():
            run, dig = run + 1, (dig or c.isdigit()) if run else c.isdigit()
        else:
            run, dig = 0, False
        out.append(u)
    return "".join(out)


def _soft(v):
    """A table cell's HTML with soft wrap opportunities (<wbr>) inside its long tokens (contract calls, addresses, links), never
    inside a tag. The list tables are overflow-wrap: normal on wide screens (w2-table), so a word never breaks in the middle and a
    column is never narrower than its longest word; these breaks keep a 42-character address from widening its column instead.
    Below 640 px the stacked rows keep the site's overflow-wrap: anywhere. The text is unchanged (<wbr> is not a character)."""
    return "".join(p if p.startswith("<") else _SOFT_TOK.sub(lambda m: _soft_tok(m.group(0)), p) for p in re.split(r"(<[^>]+>)", v))


def _table(H, cols, rows, caption, attr="data-list-table", body="data-rows"):
    """attr / body: the table's and its tbody's marks; a list table (the default) is what the first-lines check counts, the
    side-by-side tables carry their own marks (data-cmp-table / data-cmp-rows) so they are never counted as the list."""
    th = "".join(f'<th scope="col">{H.E(c)}</th>' for c in cols)
    trs = "".join("<tr>" + "".join(f'<td data-label="{H.E(c)}">{_soft(v)}</td>' for c, v in zip(cols, r)) + "</tr>\n" for r in rows)
    return (f'<div class="tbl-wrap"><table class="stack w2-table" {attr}><caption class="sr-only">{H.E(caption)}</caption>'
            f'<thead><tr>{th}</tr></thead>\n<tbody {body}>\n{trs}</tbody></table></div>')


CORRECTION_TRACK = "community"                 # /request/?tier=community: the free document-update queue (label FREE_NOTIFY_CTA)
CALL_EXAMPLE = {"base": "moonwell-lending-base"}   # the call on /chains/base/: this record's own address (lookup.json preflightArgs)
_CACHE = {}


def _json(H, *rel):
    k = "/".join(rel)
    if k not in _CACHE:
        with open(os.path.join(H.ROOT, *rel), encoding="utf-8") as fh:
            _CACHE[k] = json.load(fh)
    return _CACHE[k]


def lookup_item(H, slug):
    return next(it for it in _json(H, "docs", "api", "v1", "lookup.json")["items"] if it.get("slug") == slug and it.get("kind") == "protocol")


def api_paths(H):
    return _json(H, "docs", "api", "v1", "openapi.json")["paths"]


def call_target(H, chain):
    """(slug, chain, address) of the one-contract example call: on Ethereum the site's example (ETHx), on Base a Base record's own
    address. The address must be one of the record's contracts in lookup.json."""
    if chain in CALL_EXAMPLE:
        it = lookup_item(H, CALL_EXAMPLE[chain])
        slug, addr = it["slug"], it["preflightArgs"]["address"]
        assert it["preflightArgs"]["chain"] == chain, it["slug"]
    else:
        slug, ch, addr = H.HERO_EXAMPLE
        assert ch == chain == "ethereum"
        it = lookup_item(H, slug)
    assert addr.lower() in {a.lower() for a in [it.get("primaryContract")] + list(it.get("relatedContracts") or []) if a}, (slug, addr)
    return slug, chain, addr, it["name"]


def _call(H, chain=None):
    B = H.B2A
    slug, ch, addr, name = call_target(H, chain or "ethereum")
    assert "/v1/check" in api_paths(H)
    url = f"{B.X402_URL}/v1/check?chain={ch}&address={addr}"
    return (f'<p>The call, for {H.E(name)} on {H.E(H.CHAINS[ch][0])}: <code>GET {H.E(url)}</code>, or the MCP tool '
            f'<code>{H.E(B.WHO_CONTROLS_TOOL)}</code> with the chain and the address. {B.WHO_CONTROLS_DAILY_QUOTA} calls a day are free, no key.</p>')


def read_next(H, pre, keys):
    lbl = {"control/timelock/": TITLES["control/timelock/"], "control/multisig/": TITLES["control/multisig/"],
           "docs-vs-chain/": TITLES["docs-vs-chain/"], "chains/ethereum/": "Protocols on Ethereum", "chains/base/": "Protocols on Base",
           **{f"learn/{k}/": t for k, t in LEARN.items()}, "listed/": TITLES["listed/"], "kinds/": "DeFi protocols by kind",
           **{f"kinds/{pg}/": KINDS_ON[pg][0] if pg != KIND_OTHER else OTHER_LABEL for pg in KIND_PAGES}}
    return "<ul>" + "".join(f'<li><a href="{pre}{k}">{H.E(lbl[k])}</a></li>' for k in keys) + "</ul>"


def tl_more(p):
    """"; <delay> on the upgrade path" where the upgrade path waits longer than the protocol's shortest delay, else "" """
    tl, u = p["timelock"], p["upgrade"]["seconds"]
    return f"; {say_dur(u)} on the upgrade path" if tl["kind"] != "nd" and u is not None and u > tl["seconds"] else ""


def tl_cell(p):
    """the Timelock delay cell: the protocol's shortest delay, then the upgrade path's delay where that path waits longer"""
    tl = p["timelock"]
    return (say_dur(tl["seconds"]) if tl["kind"] == "listed" else "none on a sampled control" if tl["kind"] == "zero"
            else "not determined") + tl_more(p)


def cells_disagree(up_txt, tl_txt):
    """Why a row's Upgradeability cell and Timelock delay cell disagree, or None. Read from the two cells' text alone: the upgrade
    path's delay (upgrade_delay()), and the timelock cell's shortest delay with its "; <delay> on the upgrade path"."""
    m = re.fullmatch(r"(?:(none on a sampled control)|(not determined)|(.+?))(?:; (.+) on the upgrade path)?", tl_txt)
    lo = 0 if m.group(1) else None if m.group(2) else said_seconds(m.group(3))
    more = said_seconds(m.group(4)) if m.group(4) else None
    u = upgrade_delay(up_txt)
    if more is not None and (lo is None or more != u or more <= lo):
        return "the timelock cell's upgrade-path delay is not the upgrade cell's, or not longer than the shortest delay"
    if u is not None and lo is None:
        return "the upgrade cell gives the upgrade path's delay, the timelock cell says not determined"
    if u is not None and u < lo:
        return "the upgrade path waits less than the timelock cell's shortest delay"
    if u is not None and u > lo and more != u:
        return "the upgrade path waits longer than the shortest delay, and the timelock cell does not say so"
    if "unverified" not in up_txt:            # a delay the upgrade sentence names in passing ("governance() is a 24h Timelock")
        for x in _DUR_ANY.finditer(up_txt):
            if lo is None or dur_seconds(x.group(1)) < lo:
                return f"the upgrade cell names {x.group(1)}, " + ("the timelock cell says not determined" if lo is None else "below the shortest delay")
    return None


def timelock_page(H, idx, L, times):
    d = L["control/timelock/"]
    rows, pre = d["rows"], "../../"
    n, z, k, m = len(rows), len(d["zero"]), len(d["nd"]), d["total"]
    day = newest_day([(p["timelock"]["chain"], p["timelock"]["block"]) for p in rows], times)
    lo, hi = rows[0]["timelock"]["seconds"], rows[-1]["timelock"]["seconds"]
    desc = (f"{n} DeFi protocols put a delay between a decision to change a contract and its effect. The list, shortest delay first, "
            "each read from the chain at a named block.")
    head_html = (f'<p class="lede" data-first-lines>{_n(n, "rows")} of the {_n(m, "total")} protocols we have checked put a delay (a timelock) '
                 'between a decision to change a contract and the change taking effect. Each protocol\'s delay is the shortest one read on '
                 f'its sampled timelocked controls; the list runs shortest delay first. The shortest delay is {H.E(say_dur(lo))}; the longest '
                 f'is {H.E(say_dur(hi))}. {_n(k, "nd")} protocols are left out because the delay could not be determined, and '
                 f'{_n(z, "zero")} because at least one of their sampled controls has a delay of zero seconds, that is no delay at all; a delay of '
                 f'zero is not a timelock. Read from the chain; newest reading {_date(day)}.</p>')
    trs = [[_rec(H, p, pre), H.E(", ".join(H.CHAINS[c][0] for c in p["chains"])),
            f'{H.E(say_dur(p["timelock"]["seconds"]))} <span class="num">({p["timelock"]["seconds"]:,} s)</span>{H.E(tl_more(p))}',
            _blk(H, p["timelock"]["chain"], p["timelock"]["block"]),
            _rec(H, p, pre, p["timelock"]["rid"], p["timelock"]["surface"]) if p["timelock"]["rid"] else "getMinDelay() of the timelock contract"]
           for p in rows]
    secs = [("list", f"{n} protocols, shortest delay first",
             _table(H, ["Protocol", "Chain", "Delay", "Read at block", "Record"], trs, "Protocols behind a timelock, shortest delay first")),
            ("meaning", "What the delay means",
             "<p>A timelock holds a decided change for a fixed time before it can run. During that time anyone can see what is coming. "
             "A longer delay gives users more time to react; it says nothing about whether a change is good.</p>" + _call(H)
             + f'<p>Changes queued right now: <a href="{pre}radar/">the radar of queued timelock operations</a>.</p>'),
            ("next", "Read next", read_next(H, pre, ["control/multisig/", "docs-vs-chain/", "chains/ethereum/", "chains/base/",
                                                     "learn/who-can-upgrade/", "learn/check-before-deposit/"]))]
    return page(H, idx, "control/timelock/", desc, head_html, secs, wide=True), {"rows": n, "stated": n, "left_out": {"not determined": k, "no delay on a sampled control": z}, "total": m, "date": day}


def multisig_page(H, idx, L, times):
    d = L["control/multisig/"]
    rows, pre = d["rows"], "../../"
    n, g, k, m = len(rows), len(d["governor"]), len(d["nd"]), d["total"]
    day = newest_day([(p["quorum"]["chain"], p["quorum"]["block"]) for p in rows], times)
    lo, hi = rows[0]["quorum"], max((p["quorum"] for p in rows), key=lambda q: (q["k"], q["n"]))
    desc = (f"{n} DeFi protocols by the fewest signers needed on any sampled control: the lowest multisig threshold found, a single key "
            "counting as 1 of 1, each read from the chain at a named block.")
    gov = (f', and {_n(g, "governor")} because {"it is" if g == 1 else "they are"} controlled by a token vote, not by signers' if g else "")
    head_html = (f'<p class="lede" data-first-lines>{_n(n, "rows")} of the {_n(m, "total")} protocols we have checked have a signer threshold on '
                 'at least one sampled control. The number is the lowest threshold of any multisig found on any sampled control (settings, '
                 'roles, pause, upgrades); a single key counts as 1 of 1. It does not say which control it is or that it can upgrade. '
                 f'The fewest signers needed is {lo["k"]} of {lo["n"]}; the most is {hi["k"]} of {hi["n"]}. The list runs fewest signers first. '
                 f'{_n(k, "nd")} protocols are left out because no signer threshold could be determined{gov}. Newest reading {_date(day)}.</p>')
    trs = []
    for p in rows:
        q = p["quorum"]
        cell = f'{q["k"]} of {q["n"]}' + ("" if q["canonical"] else f'<br><span class="s">{H.E(q["text"])}</span>')
        trs.append([_rec(H, p, pre), H.E(", ".join(H.CHAINS[c][0] for c in p["chains"])), cell,
                    _rec(H, p, pre, q["rid"], q["surface"]) if q["rid"] else "getThreshold() of the Safe; the record does not name the control",
                    _blk(H, q["chain"], q["block"])])
    secs = [("list", f"{n} protocols, fewest signers first",
             _table(H, ["Protocol", "Chain", "Fewest signers needed", "Read in the record", "Block"], trs,
                    "Protocols by the fewest signers needed on any control, fewest first")),
            ("meaning", "What the number means",
             '<p>A multisig spreads one key over several holders. "3 of 5" means any three of five holders can act together. The count says '
             'how many must agree; it does not say who they are or how they decide. A single key is one holder acting alone.</p>' + _call(H)
             + '<p>A dated, machine-readable snapshot of this list, organised by protocol as of its <code>snapshotDate</code>, is at '
             f'<code>GET {H.E(MQ.canonical_url(H))}</code>.</p>'),
            ("next", "Read next", read_next(H, pre, ["control/timelock/", "docs-vs-chain/", "chains/ethereum/", "chains/base/",
                                                     "learn/who-can-upgrade/"]))]
    return page(H, idx, "control/multisig/", desc, head_html, secs, wide=True, alt_json=MQ.canonical_url(H)), {"rows": n, "stated": n, "left_out": {"not determined": k, "token vote": g}, "total": m, "date": day}


def docs_page(H, idx, L, times):
    d = L["docs-vs-chain/"]
    rows, pre = d["rows"], "../"
    n, mc, u, k, ag, st, m = (len(rows), len(d["compared"]), len(d["uncompared"]), len(d["nd"]), len(d["agree"]), len(d["stricter"]),
                              d["total"])
    day = newest_day([(p["docs"]["chain"], p["docs"]["block"]) for p in rows], times)
    desc = (f"{n} DeFi protocols where the published documents say one thing about who controls the contracts and the chain shows another. "
            "Each difference with its block.")
    head_html = (f'<p class="lede" data-first-lines>For {_n(n, "rows")} of the {_n(mc, "compared")} protocols whose documents we compared with the '
                 'chain, the documents and the chain disagree on how the contracts are controlled. Each row names what the documents say, '
                 'what the chain shows, and the block it was read at. A difference can be an outdated document; the row states both sides '
                 f'and takes neither. Of the {_n(m, "total")} protocols we have checked, the documents of {_n(mc, "compared")} were compared with the chain '
                 f'and those of {_n(u, "uncompared")} were not; of the {_n(mc, "compared")} compared, {_n(n, "rows")} differ and are listed here. '
                 f'Not listed: {_n(ag, "agree")} where the two agree, {_n(st, "stricter")} where the chain is stricter than documented, '
                 f'and {_n(k, "nd")} where a difference is not determined. '
                 f'The list runs by protocol name, A to Z; newest reading {_date(day)}. A protocol leaves the list when a newer reading '
                 'of its record shows the two agree.</p>')
    trs = []
    for p in rows:
        dd = p["docs"]
        more = f'<br><span class="s">{dd["more"]} more on the record</span>' if dd["more"] else ""
        rec = f'{pre}protocols/{p["slug"]}/#{dd["rid"]}'
        notes = ([] if dd["quoted"] else ["The record's own summary of the documents; it quotes no words."]) \
            + ([f'The rest is on <a href="{rec}">the record</a>.'] if dd["documented_cut"] else []) \
            + ([] if dd["sourced"] else [f'The record gives no web address for these words: <a href="{rec}">read the record</a>.'])
        said = H.E(dd["documented"]) + (" …" if dd["documented_cut"] else "") + "".join(f'<br><span class="s">{x}</span>' for x in notes)
        trs.append([_rec(H, p, pre), H.E(H.CHAINS[dd["chain"]][0]),
                    said, H.E(dd["observed"]) + more, _blk(H, dd["chain"], dd["block"]),
                    _rec(H, p, pre, dd["rid"], dd["surface"])])
    assert CORRECTION_TRACK in H.TRACKS
    qn = sum(p["docs"]["quoted"] for p in rows)
    quo_t = ("Every row above quotes the documents' own words." if qn == n else
             f"{qn} of the {n} rows above quote the documents' own words; the other {n - qn} give the record's summary of them, marked in the row.")
    att = sum(p["docs"]["attested"] for p in rows)
    att_t = (("Each compared finding is attested on Base." if att == n else f"{att} of the {n} findings on this list are attested on Base.")
             + " The attestation carries the block it was read at and a fingerprint (SHA-256) of the summary that holds the quoted text; "
             "the text itself is in the public summary, not onchain.")
    secs = [("list", f"{n} protocols, A to Z",
             _table(H, ["Protocol", "Chain", "The documents say", "The chain shows", "Block", "Record"], trs,
                    "Protocols whose documents differ from the chain, by name")),
            ("how", "How a difference is found",
             "<p>Each record reads one control setting from the chain at a pinned block and records what the protocol's documents say about it. "
             f"{quo_t} Where the two differ, the record marks the difference. {att_t} "
             f'The <a href="{pre}methodology/">method page</a> gives the rules.</p>'
             f'<p>How a protocol team can have a row corrected: <a href="{pre}request/?tier={CORRECTION_TRACK}">{H.E(H.FREE_NOTIFY_CTA)}</a>, '
             'the free queue for updated documents.</p>' + _call(H)),
            ("next", "Read next", read_next(H, pre, ["control/timelock/", "control/multisig/", "chains/ethereum/", "chains/base/",
                                                     "learn/who-can-upgrade/"]))]
    return page(H, idx, "docs-vs-chain/", desc, head_html, secs, wide=True), {"rows": n, "stated": n, "left_out": {"documents not compared": u, "not determined": k, "agree": ag, "chain stricter than documented": st}, "compared": mc, "total": m, "date": day}


def q_cell(p):
    """the Fewest signers needed cell of a chain or kind page row"""
    q = p["quorum"]
    return f'{q["k"]} of {q["n"]}' if q["kind"] == "listed" else "token vote" if q["kind"] == "governor" else "not determined"


def docs_cell(p):
    """the Documents and chain cell of a chain or kind page row"""
    return {"listed": "differ", "agree": "agree", "stricter": "chain stricter than documented", "uncompared": "not compared",
            "nd": "not determined"}[p["docs"]["kind"]]


HOW_TIMELOCK = ('<p data-how-timelock>How the Timelock delay column picks: a protocol can have more than one timelock. The column gives the '
                'shortest delay read on any of its sampled controls, the upgrade path included, so one control with no delay makes it '
                '“none on a sampled control”. Where the upgrade path waits longer, the cell also gives the upgrade path\'s delay. The '
                'Upgradeability column is the upgrade path alone. “Not determined”: the published records do not settle the shortest '
                'delay.</p>')


def chain_page(H, idx, L, times, chain):
    rel = f"chains/{chain}/"
    rows, pre, cname = L[rel]["rows"], "../../", H.CHAINS[chain][0]
    n = len(rows)
    a = sum(p["timelock"]["kind"] == "listed" for p in rows)
    b = sum(p["quorum"]["kind"] == "listed" for p in rows)
    dn = sum(p["docs"]["kind"] == "listed" for p in rows)
    day = newest_day([(chain, p["newest"][chain]) for p in rows], times)
    cv = L[rel]
    both, one, nei, m = len(cv["both"]), len(cv["one"]), len(cv["neither"]), cv["total"]
    names = " and ".join(H.CHAINS[c][0] for c in CHAIN_PAGES)
    lead = ("A protocol on more than one chain is listed on the page of each" if not cv["other_chains"]
            else f"A protocol on both {names} is listed on both pages")
    cover = (f'{lead}: {_n(both, "both")} of the {_n(m, "total")} protocols we have checked are on both {names}, '
             + (f'{_n(one, "one")} on only one of the two, and {_n(nei, "neither")} on neither, so on no chain page. ' if nei
                else f'and {_n(one, "one")} on only one of the two. '))
    desc = (f"{n} DeFi protocols on {cname}: how each can be upgraded, the timelock delay and the fewest signers needed, read from the chain.")
    head_html = (f'<p class="lede" data-first-lines>We have checked {_n(n, "rows")} protocols on {cname}. {_n(a, "timelock")} are behind a timelock, '
                 f'{_n(b, "multisig")} have a signer threshold on a sampled control, and for {_n(dn, "docs")} the documents differ from the chain. '
                 f'{cover}The list runs by protocol name, A to Z. Newest reading {_date(day)}.</p>')
    trs = []
    for p in rows:
        trs.append([_rec(H, p, pre), H.E(p["upgrade"]["text"]), H.E(tl_cell(p)), q_cell(p), docs_cell(p), _blk(H, chain, p["newest"][chain])])
    other = [c for c in CHAIN_PAGES if c != chain]
    secs = [("list", f"{n} protocols on {cname}, A to Z",
             _table(H, ["Protocol", "Upgradeability", "Timelock delay", "Fewest signers needed", "Documents and chain", "Newest block"], trs,
                    f"Protocols on {cname}, by name")
             + HOW_TIMELOCK),
            ("next", "The lists", read_next(H, pre, ["control/timelock/", "control/multisig/", "docs-vs-chain/"] + [f"chains/{c}/" for c in other]
                                            + ["learn/who-can-upgrade/"]) + _call(H, chain))]
    return page(H, idx, rel, desc, head_html, secs, wide=True), {"rows": n, "stated": n, "timelock": a, "multisig": b, "docs": dn, "both": both, "one": one, "neither": nei, "total": m, "date": day}


def _pl(n, one, many):
    return one if n == 1 else many


def kind_counts(rows):
    """the counts a kind page's first lines give: rows by first and second kind, and each fact's states (they sum to the rows)"""
    ps = [r["p"] for r in rows]
    c = {"rows": len(rows), "first": sum(r["by"] == "first" for r in rows), "second": sum(r["by"] == "second" for r in rows)}
    for key, fact, states in (("timelock", "timelock", {"timelock": "listed", "zero": "zero", "tlnd": "nd"}),
                              ("quorum", "quorum", {"multisig": "listed", "governor": "governor", "qnd": "nd"}),
                              ("docs", "docs", {"docs": "listed", "agree": "agree", "stricter": "stricter", "uncompared": "uncompared",
                                                "docsnd": "nd"})):
        for k, st in states.items():
            c[k] = sum(p[fact]["kind"] == st for p in ps)
    tl = sorted(p["timelock"]["seconds"] for p in ps if p["timelock"]["kind"] == "listed")
    c["lo"], c["hi"] = (tl[0], tl[-1]) if tl else (None, None)
    return c


def kind_lede(H, c, what, groups, sort_words, day):
    """A kind page's first lines, every number from kind_counts(): a zero part of a fact is left out of the sentence (its count is
    then 0 to the check), the three facts themselves are always said."""
    n, f, s = c["rows"], c["first"], c["second"]
    rng = ("" if not c["timelock"] else f' (their shortest delays run from {H.E(say_dur(c["lo"]))} to {H.E(say_dur(c["hi"]))})' if c["lo"] < c["hi"]
           else f' (the shortest delay is {H.E(say_dur(c["lo"]))}' + (" for each" if c["timelock"] > 1 else "") + ")")
    tl = (f'For {_n(c["timelock"], "timelock")} of them a timelock delay was read{rng}'
          + (f'; for {_n(c["zero"], "zero")} at least one sampled control has no delay' if c["zero"] else "")
          + (f'; for {_n(c["tlnd"], "tlnd")} the delay is not determined' if c["tlnd"] else "") + ". ")
    g = c["governor"]
    q = (f'For {_n(c["multisig"], "multisig")} a signer threshold was read'
         + (f'; {_n(g, "governor")} {_pl(g, "is", "are")} controlled by a token vote, not by signers' if g else "")
         + (f'; for {_n(c["qnd"], "qnd")} it is not determined' if c["qnd"] else "") + ". ")
    d = (f'For {_n(c["docs"], "docs")} the documents differ from the chain'
         + (f'; for {_n(c["agree"], "agree")} they agree' if c["agree"] else "")
         + (f'; for {_n(c["stricter"], "stricter")} the chain is stricter than documented' if c["stricter"] else "")
         + (f'; for {_n(c["uncompared"], "uncompared")} they were not compared' if c["uncompared"] else "")
         + (f'; for {_n(c["docsnd"], "docsnd")} a difference is not determined' if c["docsnd"] else "") + ". ")
    return (f'<p class="lede" data-first-lines>This page lists the {_n(n, "rows")} {_pl(n, "protocol", "protocols")} we have checked {what}: '
            f'{_n(f, "first")} {_pl(f, "is", "are")} here by {_pl(f, "its", "their")} first kind and {_n(s, "second")} by {_pl(s, "its", "their")} second. '
            + (f"By kind: {groups}. " if groups else "") + f'{tl}{q}{d}{sort_words} Newest reading {_reading(day)}.</p>')


# The pages by kind and their hub: two layout rules in the page's own <style> (style-src allows inline styles), so docs/styles.css
# and every other page stay byte-identical. A date (each is a <time>) stays on one line at every width; each heading's lines are
# balanced, so a heading that wraps does not leave one word alone on its last line.
KIND_CSS = "<style>.memo time{white-space:nowrap}.memo h1,.memo h2,.memo h3{text-wrap:balance}</style>"


def kind_note(H, cday):
    """the sentence every kind page and the hub carry, and the page's change date"""
    return f'<p class="s" data-kind-note>{H.E(KIND_NOTE)}</p>\n<p class="s">Changed {_date(cday)}.</p>'


def kind_row(H, r, pre, with_kind):
    """one row of a kind page: the chain page's cells plus the chain (and, on /kinds/other/, the kind); a row that is here by its
    second kind says so under the protocol's name and links its first kind"""
    p = r["p"]
    prot = _rec(H, p, pre)
    if r["by"] == "second":
        prot += (f'<br><span class="s" data-by-second>Listed here by its second kind. First kind: '
                 f'<a href="{pre}{kind_href(p["kind"])}">{H.E(p["kind"])}</a>.</span>')
    return ([prot] + ([H.E(r["kind"])] if with_kind else [])
            + [H.E(", ".join(H.CHAINS[c][0] for c in p["chains"])), H.E(p["upgrade"]["text"]), H.E(tl_cell(p)), q_cell(p), docs_cell(p),
               "<br>".join(_blk(H, c, p["newest"][c]) for c in p["chains"])])


KIND_COLS = ["Protocol", "Chain", "Upgradeability", "Timelock delay", "Fewest signers needed", "Documents and chain", "Newest block"]


# ---- Documents and chain, side by side (the pages by kind and their hub) -----------------------------------------------------
# One mechanical rule places every protocol of a kind page in one bucket, from its published card (scorecards.json): the
# Docs-vs-chain parity state first (u: not compared, n: not determined), then the status (Delta, Protective, Aligned). The rule is
# printed above the tables as the code applies it (CMP_STATUS pins each bucket to its statuses); a row's two sides are one record's
# own words and readings, with both sources linked. No row is placed by hand, and nothing is weighed or added up into one number.
CMP_ID = "docs-chain"
CMP_TITLE = "Documents and chain, side by side"
CMP_ZERO = "Maintainer post-fix re-verification is $0 — nobody pays to change what Pacta reports."
# (bucket, the kind of p["docs"], its count in kind_counts(), the heading)
CMP_BUCKETS = (("differ", "listed", "docs", "The documents differ from the chain"),
               ("agree", "agree", "agree", "The documents and the chain agree"),
               ("stricter", "stricter", "stricter", "The chain is stricter than documented"),
               ("nd", "nd", "docsnd", "Compared, a difference not determined"),
               ("uncompared", "uncompared", "uncompared", "Not compared"))
CMP_STATUS = {"uncompared": {"observed"}, "nd": {"unresolved", "docs_updated", "recent_change"}, "listed": {"delta"},
              "stricter": {"protective"}, "agree": {"aligned"}}
CMP_CELL = {"differ": "differ", "agree": "agree", "chain stricter than documented": "stricter", "not determined": "nd",
            "not compared": "uncompared"}                 # docs_cell()'s words -> the bucket
CMP_SUBS = ("clear_weaker", "real_difference", "bookkeeping")       # the published kinds of difference, in the rule's order
CMP_COLS = ["Protocol", "The documents say", "The chain shows", "Read at"]
CMP_EXTRA = {"differ": "Kind of difference", "nd": "Why not determined"}
CMP_HUB_COLS = ["Kind", "Protocols", "Documents differ", "Agree", "Chain stricter", "Not determined", "Not compared"]


def _status_words(st):
    """a status as its record page names it, with the published meaning: 'Unresolved: Observed on chain; …'"""
    lbl, meaning = SC.GRADES[st]
    return f"{lbl.capitalize()}: {meaning}"


def cmp_rule(H, pre):
    """the rule, printed above the side-by-side tables (and the hub's table), in the order the code applies it"""
    labels = H.CORR.reviewed()["labels"]
    assert sorted(labels) == sorted(CMP_SUBS), labels
    subs = ", ".join(labels[k][0].lower() + labels[k][1:] for k in CMP_SUBS[:-1]) + " or " + labels[CMP_SUBS[-1]].lower()
    nd = sorted(CMP_STATUS["nd"], key=["unresolved", "docs_updated", "recent_change"].index)
    nd_w = ", ".join(SC.GRADES[s][0].capitalize() for s in nd[:-1]) + " or " + SC.GRADES[nd[-1]][0].capitalize()
    return (f'<p data-cmp-rule>How each protocol is placed: by the first of these five rules that its published record meets, read '
            f'from its card in <a href="{pre}api/v1/scorecards.json">/api/v1/scorecards.json</a> (the Docs-vs-chain parity state and '
            'the status its record page shows). The build applies the rules the same way on every page: no row is placed by hand, and '
            'no row is weighed against another or added up into one number.</p>\n<ol data-cmp-rules>'
            '<li>Parity state u (status Observed): <b>not compared</b>. The documents were not assessed.</li>'
            f'<li>Parity state n (status {H.E(nd_w)}): <b>compared, a difference not determined</b>. The record does not establish '
            'one; the row gives the status in the record\'s own words.</li>'
            f'<li>Status Delta: <b>the documents differ from the chain</b>. The row gives the record\'s kind of difference: {H.E(subs)}.</li>'
            '<li>Status Protective: <b>the chain is stricter than documented</b>.</li>'
            '<li>Status Aligned: <b>the documents and the chain agree</b>.</li></ol>\n')


def cmp_row(H, p, pre, b):
    """one compared row: the documents' words with the record that quotes them, what the chain shows with the contract on its
    explorer, the block it was read at and the Base attestation (when the record has one); a difference adds its published kind, a
    not determined row its status"""
    c = p["cmp"]
    ex, ex_url = H.EXPLORERS[c["chain"]]
    rec = _rec(H, p, pre, c["rid"], "the record")
    if c["withheld"]:
        said = (f'<span data-cmp-withheld>Not reprinted here: the record\'s words use a judgement word these pages do not print. '
                f'Read both sides on {rec}.</span>')
        seen_t = "On the record."
    else:
        said = (H.E(c["said"]) + (" …" if c["cut"] else "") + '<br><span class="s">'
                + (f"Quoted on {rec}" if c["quoted"] else f"The summary on {rec}; it quotes no words")
                + ("; the rest is there" if c["cut"] else "") + ("" if c["sourced"] else "; it gives no web address for them") + ".</span>")
        seen_t = c["seen"]
    seen = (H.E(seen_t) + f'<br><span class="s">Contract <a href="{ex_url}/address/{c["target"]}" target="_blank" rel="noopener">'
            f'{H.E(H.short(c["target"]))} on {ex}{H.EXT}</a></span>')
    at = (f'<a href="{ex_url}/block/{c["block"]}" target="_blank" rel="noopener">{H.E(H.CHAINS[c["chain"]][0])} '
          f'<span class="num">#{c["block"]:,}</span>{H.EXT}</a>'
          + (f'<br><a href="https://base.easscan.org/attestation/view/{H.E(c["eas"])}" target="_blank" rel="noopener">Base EAS '
             f'{H.E(H.short(c["eas"]))}{H.EXT}</a>' if c["eas"] else '<br><span class="s">No Base attestation on this record</span>'))
    extra = ([H.E(H.CORR.reviewed()["labels"][c["sub"]])] if b == "differ" else [H.E(_status_words(c["status"]))] if b == "nd" else [])
    return [_rec(H, p, pre), said, seen, at] + extra


def cmp_section(H, rows, pre):
    """("docs-chain", title, body): the rule, then one bucket each in CMP_BUCKETS order with its count, the compared ones as tables
    (by name, A to Z), the not compared ones as a line of links; the $0 line below the last, then how a team has a row corrected"""
    ps = sorted((r["p"] for r in rows), key=lambda p: (p["name"].lower(), p["slug"]))
    assert len({p["slug"] for p in ps}) == len(ps), "a protocol twice on one kind page"
    body = cmp_rule(H, pre) + (
        '<p data-cmp-sources>Each compared row shows the two sides of one record and links both sources: the documents\' words as '
        'the record quotes them, with a link to that record on the protocol\'s page, and what the chain shows, with the contract on its '
        'block explorer, the block it was read at and the record\'s Base attestation where it has one. A difference can be an outdated '
        'document; the row states both sides and takes neither.</p>\n')
    for b, kind, _, head in CMP_BUCKETS:
        g = [p for p in ps if p["docs"]["kind"] == kind]
        body += f'<h3 id="{CMP_ID}-{b}">{H.E(head)}: <span data-cmp-n="{b}">{len(g):,}</span></h3>\n'
        if not g:
            body += f'<p class="s" data-cmp-none="{b}">None on this page.</p>\n'
        elif b == "uncompared":
            body += (f'<p data-cmp-list="{b}">The documents of these protocols were not assessed; each record gives what the chain '
                     'shows: ' + ", ".join(_rec(H, p, pre) for p in g) + ".</p>\n")
        else:
            cols = CMP_COLS + ([CMP_EXTRA[b]] if b in CMP_EXTRA else [])
            body += _table(H, cols, [cmp_row(H, p, pre, b) for p in g], f"{head}, by name",
                           attr=f'data-cmp-table="{b}"', body="data-cmp-rows") + "\n"
    assert CORRECTION_TRACK in H.TRACKS
    body += (f'<p data-cmp-zero>{H.E(CMP_ZERO)}</p>\n'
             f'<p>How a protocol team can have a row corrected: <a href="{pre}request/?tier={CORRECTION_TRACK}">{H.E(H.FREE_NOTIFY_CTA)}</a>, '
             'the free queue for updated documents.</p>')
    return CMP_ID, CMP_TITLE, body


def cmp_hub(H, nums):
    """the hub's section: the rule, one row per page by kind with its counts (kind_counts()), the $0 line"""
    trs = [[f'<a href="{pg}/#{CMP_ID}">{H.E(KINDS_ON[pg][0] if pg != KIND_OTHER else OTHER_LABEL)}</a>']
           + [f'<span data-cmp-n="{k}">{nums[f"kinds/{pg}/"][k]:,}</span>' for k in ("rows",) + tuple(key for _, _, key, _ in CMP_BUCKETS)]
           for pg in KIND_PAGES]
    body = (cmp_rule(H, "../") + '<p data-cmp-hub>Each page by kind gives its protocols\' documents and chain side by side, by this '
            'rule. A protocol with a second kind is counted on the page of each.</p>\n'
            + _table(H, CMP_HUB_COLS, trs, "Documents and chain, by kind", attr='data-cmp-table="kinds"', body="data-cmp-rows")
            + f'\n<p data-cmp-zero>{H.E(CMP_ZERO)}</p>')
    return CMP_ID, CMP_TITLE, body


def kind_page(H, idx, L, times, pg):
    rel, pre = f"kinds/{pg}/", "../../"
    d = L[rel]
    rows = d["rows"]
    c = kind_counts(rows)
    n = c["rows"]
    day = newest_day([(ch, r["p"]["newest"][ch]) for r in rows for ch in r["p"]["chains"]], times)
    cday = max(day, KINDS_PIN[0])
    keys = (["control/timelock/", "control/multisig/", "docs-vs-chain/"] + [f"chains/{ch}/" for ch in CHAIN_PAGES] + ["kinds/"]
            + [f"kinds/{q}/" for q in KIND_PAGES if q != pg])
    nxt = ("next", "The lists", read_next(H, pre, keys) + _call(H))
    if pg != KIND_OTHER:
        kind = d["kinds"][0]
        desc = f"{n} DeFi protocols whose kind is {kind}: {_READ}."
        head = kind_lede(H, c, f"whose kind is “{H.E(kind)}”", None, "The list runs by protocol name, A to Z.", day)
        trs = [kind_row(H, r, pre, False) for r in rows]
        secs = [("list", f"{n} {_pl(n, 'protocol', 'protocols')}, A to Z",
                 _table(H, KIND_COLS, trs, f"Protocols whose kind is {kind}, by name") + HOW_TIMELOCK), cmp_section(H, rows, pre), nxt]
    else:
        ks = d["kinds"]
        groups = "; ".join(f'{H.E(k)} (<span data-group-n="{KIND_OF[k][1]}">{len(d["groups"][k])}</span>)' for k in ks)
        desc = f"{n} DeFi protocols of {NUM_WORDS[len(ks)]} smaller kinds, grouped by kind: {_READ}."
        head = kind_lede(H, c, f"whose kind is one of {NUM_WORDS[len(ks)]} smaller kinds", groups,
                         "The rows are grouped by kind, in the order above, and run by protocol name, A to Z, within each kind.", day)
        cols = KIND_COLS[:1] + ["Kind"] + KIND_COLS[1:]
        body = ""
        for k in ks:
            g = d["groups"][k]
            a, s2 = KIND_OF[k][1], sum(r["by"] == "second" for r in g)
            body += (f'<h3 id="{a}">{H.E(k)}: <span data-group-n="{a}">{len(g)}</span> {_pl(len(g), "protocol", "protocols")}'
                     + (f', {s2} by {_pl(s2, "its", "their")} second kind' if s2 else "") + '</h3>\n'
                     + _table(H, cols, [kind_row(H, r, pre, True) for r in g], f"Protocols whose kind is {k}, by name") + "\n")
        secs = [("list", f"{n} {_pl(n, 'protocol', 'protocols')} in {NUM_WORDS[len(ks)]} kinds", body + HOW_TIMELOCK), cmp_section(H, rows, pre), nxt]
    hub = TITLES["kinds/"]
    return (page(H, idx, rel, desc, head + "\n" + kind_note(H, cday), secs, crumbs=[(hub, f"{H.BASE_URL}/kinds/")], wide=True, css=KIND_CSS),
            {**c, "stated": n, "date": cday, "reading": day})


def kind_hub(H, idx, L, nums):
    rel, pre = "kinds/", "../"
    d = L[rel]
    lines = []
    for pg in KIND_PAGES:
        c = nums[f"kinds/{pg}/"]
        head = (f'<a href="{pg}/">{H.E(KINDS_ON[pg][0] if pg != KIND_OTHER else OTHER_LABEL)}</a>: {_n(c["rows"], "rows")} '
                f'{_pl(c["rows"], "protocol", "protocols")}, {_n(c["first"], "first")} of them by their first kind')
        if pg == KIND_OTHER:
            ks = KINDS_ON[pg]
            head += (f', in {NUM_WORDS[len(ks)]} smaller kinds: '
                     + "; ".join(f'<a href="{pg}/#{KIND_OF[k][1]}">{H.E(k)}</a> <span data-group-n="{KIND_OF[k][1]}">'
                                 f'{len(L[f"kinds/{pg}/"]["groups"][k])}</span>' for k in ks))
        lines.append(f'<li data-kind-line="{pg}">{head}</li>')
    cday = max(nums[f"kinds/{pg}/"]["date"] for pg in KIND_PAGES)
    n, s = d["total"], d["second"]
    desc = ("DeFi protocols by kind of protocol (lending, staking, bridges, stablecoins and more), one page per kind: " + _READ + ".")
    head_html = (f'<p class="lede" data-first-lines>We have checked {_n(n, "total")} protocols and given each one a first kind; {_n(s, "second")} '
                 f'also {_pl(s, "has", "have")} a second kind and {_pl(s, "is", "are")} listed on the page of each. Each page below lists the '
                 'protocols of one kind with how each can be upgraded, its timelock delay, the fewest signers needed and whether its '
                 'documents differ from the chain. The pages run by how many protocols have the kind as their first kind, most first; '
                 f'the {NUM_WORDS[len(KINDS_ON[KIND_OTHER])]} smaller kinds share one page, last.</p>\n' + kind_note(H, cday))
    secs = [("pages", "The pages, by kind", '<ul data-kind-pages>' + "".join(lines) + "</ul>"), cmp_hub(H, nums),
            ("next", "The lists", read_next(H, pre, ["control/timelock/", "control/multisig/", "docs-vs-chain/"]
                                            + [f"chains/{ch}/" for ch in CHAIN_PAGES]))]
    return page(H, idx, rel, desc, head_html, secs, css=KIND_CSS), {"total": n, "second": s, "date": cday}


def _example(H, F, times):
    """The use pages' real example: the hero record's protocol, two sentences generated from its facts, each with its block and date."""
    slug, chain, addr = H.HERO_EXAMPLE
    p = F[slug]
    tl, q = p["timelock"], p["quorum"]
    assert tl["kind"] == "listed" and q["kind"] == "listed", slug
    s1 = (f'{p["name"]}: on its sampled timelocked controls, a decided change waits at least {say_dur(tl["seconds"])} before it runs (read at {H.CHAINS[tl["chain"]][0]} '
          f'block #{tl["block"]:,} on {day_of(times[(tl["chain"], tl["block"])])}).')
    s2 = (f'The fewest signers needed on any sampled control is {q["k"]} of {q["n"]} (read at block #{q["block"]:,} on '
          f'{day_of(times[(q["chain"], q["block"])])}).')
    day = max(day_of(times[(tl["chain"], tl["block"])]), day_of(times[(q["chain"], q["block"])]))
    return p, chain, addr, s1 + " " + s2, day


def _ex(H, text):
    """a generated example answer: read from a record at build time (left out of the page-text fingerprint, see changed())"""
    return f'<span data-example>{H.E(text)}</span>'


# ---- prices, free limits, routes and tools: the site's own lists (tools/build_b2a_feeds.py, the Worker's price list as the site
# states it everywhere), each route checked against docs/api/v1/openapi.json; a tool missing from either side fails the build.

# what each MCP tool answers, one line each (checked against the tool code, 2 Dec 2026); the keys must be B2A.REMOTE_TOOLS (the 11 listed
# tools; the earlier names still answer on tools/call and are not listed here)
TOOL_WHAT = {
    "pacta_lookup_protocol": "Find a protocol, token or contract in Pacta's catalog by name, symbol, slug or 0x address",
    "pacta_inspect_controls": "Live proxy, admin, Safe signers and threshold, timelock delay, pause and mint facts on any Ethereum or Base contract",
    "pacta_trace_dependencies": "Collateral assets, minters, price sources and bridge verifiers a vault, market or token depends on",
    "pacta_get_verdict": "Live control-plane scan plus summary fields at the latest block",
    "pacta_get_dossier": "Full control-plane dossier of a protocol across its controller Safes and timelocks",
    "pacta_scan_wallet_exposure": "DeFi protocol control-plane exposure across the positions held by a wallet or Safe",
    "pacta_get_live_timelocks": "Queued timelock operations waiting now across the indexed protocols",
    "pacta_inspect_timelock_op": "Decode a timelock operation ID or calldata, and when it can run",
    "pacta_diff_proposal": "Re-run the pinned contract reads of a tracked DAO governance proposal",
    "pacta_list_commitments": "Filter Pacta's indexed records by protocol, classification or batch, from the static feed",
    "pacta_submit_request": "Queue a protocol coverage, document-update or feature request (read daily)",
}
# the tool's own words where the site's API description is not usable as a quote (its preflight text rates contracts)
PREFLIGHT_WORDS = ("Block-pinned proxy, Safe signer/threshold, timelock delay, and docs-vs-chain comparison for the contract before an agent "
                   "approves, deposits into or calls it.")


def prices(H):
    """{tool: (method and route, free a day, price after)} from the B2A constants; every route is a path of openapi.json"""
    B = H.B2A
    assert B.PRICING_MODE == "free_read" and B.WHO_CONTROLS_TOOL == "pacta_inspect_controls"
    x = {r: usd for r, usd, _ in B.X402_ENDPOINTS}
    met = {r.split("?")[0]: usd for r, _, usd in B.X402_ROUTES if r.split("?")[0] in B.METERED_PATHS}
    F_ = B.free_first
    assert (f"pacta_inspect_controls (GET /v1/check) and pacta_trace_dependencies (GET /v1/trace-dependencies): {F_(B.WHO_CONTROLS_DAILY_QUOTA)} "
            "each, with no paid overflow") in B.FREE_TIER_DOC and B.TRACE_DAILY_QUOTA == B.WHO_CONTROLS_DAILY_QUOTA
    rl = f"Free, no daily limit ({B.RATE_LIMIT_PER_MIN} a minute)"
    above = "USDC via x402 above daily allowance"
    # the two request routes: each limit as the service's API description gives it
    req, fr = api_paths(H)["/v1/requests"]["post"], api_paths(H)["/v1/feature-request"]["post"]
    per_h = re.search(r"\b(\d+) per hour per caller\b", req["summary"])
    assert per_h and f"More than {per_h.group(1)} requests per hour" in req["responses"]["429"]["description"] \
        and "(Retry-After)" in req["responses"]["429"]["description"], "openapi.json: the /v1/requests limit"
    per_d = re.search(r"\b(\d+) per caller per UTC day\b", fr["summary"])
    assert per_d and int(per_d.group(1)) == B.FEATURE_REQUEST_DAILY_LIMIT, "openapi.json and the site's feature-request limit differ"
    assert fr["responses"]["200"]["headers"]["X-Meter-Reset"]["description"].startswith("Unix seconds of the next UTC midnight"), \
        "openapi.json: the feature-request reset is no longer 00:00 UTC"
    daily = "none: free only, the count resets at 00:00 UTC"
    R = {"pacta_lookup_protocol": ("GET /v1/protocols/lookup", rl, "$0.00"),
         "pacta_inspect_controls": ("GET /v1/check", F_(B.WHO_CONTROLS_DAILY_QUOTA), daily),
         "pacta_trace_dependencies": ("GET /v1/trace-dependencies", F_(B.TRACE_DAILY_QUOTA), daily),
         "pacta_get_verdict": ("GET /v1/check/verdict", F_(B.FREE_X402_DAILY_QUOTA), f"${x['/v1/x402/verdict']} {above} (POST /v1/x402/verdict)"),
         "pacta_get_dossier": ("GET /v1/check/dossier", F_(B.FREE_X402_DAILY_QUOTA), f"${x['/v1/x402/dossier']} {above} (POST /v1/x402/dossier)"),
         "pacta_scan_wallet_exposure": ("GET /v1/check/wallet-exposure", F_(B.FREE_X402_DAILY_QUOTA),
                                        f"{met['/v1/check/wallet-exposure']} {above} (POST /v1/x402/wallet-exposure: ${x['/v1/x402/wallet-exposure']})"),
         "pacta_get_live_timelocks": ("GET /v1/briefs/live-timelocks", rl, "$0.00"),
         "pacta_inspect_timelock_op": ("GET /v1/scan/timelock-op", F_(B.FREE_SCAN_DAILY_QUOTA), f"${B.SCAN_OVERFLOW_USD} {above}"),
         "pacta_diff_proposal": ("GET /v1/scan/proposal-diff", F_(B.FREE_SCAN_DAILY_QUOTA), f"${B.SCAN_OVERFLOW_USD} {above}"),
         "pacta_list_commitments": ("GET /api/v1/index.json (static feed)", rl, "$0.00"),
         "pacta_submit_request": ("POST /v1/requests", f"Free, no daily limit ({int(per_h.group(1))} an hour)",
                                  "none: free only, a refused call gives the wait in seconds (Retry-After)")}
    assert list(R) == list(B.REMOTE_TOOLS) and list(TOOL_WHAT) == list(B.REMOTE_TOOLS), "the tool list and the price list differ"
    paths = api_paths(H)
    for t, (route, _, after) in R.items():
        assert route.split(" ", 1)[1] in paths or route == "GET /api/v1/index.json (static feed)", (t, route)
        for r in re.findall(r"(?:POST|GET) (/v1/[\w/-]+)", after):
            assert r in paths, (t, r)
    return R


def http_only(H):
    """the paid HTTP routes no MCP tool answers (calldata-sim, deep-scan): (route, price)"""
    B = H.B2A
    used = {r for v in prices(H).values() for r in re.findall(r"/v1/x402/[\w-]+", v[0] + " " + v[2])}
    out = [(r, usd) for r, usd, _ in B.X402_ENDPOINTS if r not in used]
    assert all(r in api_paths(H) for r, _ in out)
    return out


def _ptable(H, cols, rows, caption, attr, soft=False):
    """soft: as the list tables (_table): never a break inside a word on wide screens, soft breaks inside long tokens"""
    th = "".join(f'<th scope="col">{H.E(c)}</th>' for c in cols)
    trs = "".join("<tr>" + "".join(f'<td data-label="{H.E(c)}">{_soft(v) if soft else v}</td>' for c, v in zip(cols, r)) + "</tr>\n"
                  for r in rows)
    return (f'<div class="tbl-wrap"><table class="stack{" w2-table" if soft else ""}" {attr}><caption class="sr-only">{H.E(caption)}</caption>'
            f'<thead><tr>{th}</tr></thead>\n<tbody>\n{trs}</tbody></table></div>')


def price_table(H, tools):
    R = prices(H)
    return _ptable(H, ["Call (MCP tool, HTTP route)", "Free tier first, per caller", "Above the daily allowance (USDC on Base, x402)"],
                   [[f'<code>{H.E(t)}</code> (<code>{H.E(R[t][0])}</code>)', H.E(R[t][1]), H.E(R[t][2])] for t in tools],
                   "What each check costs", "data-price-table")


def tool_table(H):
    R = prices(H)
    return _ptable(H, ["Tool", "What it answers", "Free tier first", "Above the daily allowance (HTTP x402 on Base)"],
                   [[f'<code>{H.E(t)}</code>', H.E(TOOL_WHAT[t]), H.E(R[t][1]), H.E(R[t][2])] for t in H.B2A.REMOTE_TOOLS],
                   "The tools of Pacta's MCP server", "data-tool-table")


def api_words(H, path, method="get", sentences=2):
    """the first sentences of a route's description in docs/api/v1/openapi.json, word for word"""
    d = api_paths(H)[path][method]["description"]
    w = " ".join(re.split(r"(?<=\.) ", d)[:sentences])
    assert w.endswith(".") and not banned(w), (path, w)
    return w


def _resp_fields(H, path):
    """every property path of a route's 200 answer in openapi.json (a.b for nested objects)"""
    oa = _json(H, "docs", "api", "v1", "openapi.json")

    def walk(o, pre):
        if not isinstance(o, dict):
            return
        if "$ref" in o:
            yield from walk(oa["components"]["schemas"][o["$ref"].split("/")[-1]], pre)
        for k, v in (o.get("properties") or {}).items():
            yield pre + k
            yield from walk(v, pre + k + ".")
        for k in ("items", "schema", "application/json", "content"):
            if isinstance(o.get(k), dict):
                yield from walk(o[k], pre)
        for k in ("allOf", "oneOf", "anyOf"):
            for v in o.get(k) or []:
                yield from walk(v, pre)
    return set(walk(api_paths(H)[path]["get"]["responses"]["200"], ""))


# "What comes back": the who_controls answer's fields by their names in the API description (each one checked at build time)
WHO_FIELDS = [(("chain", "address"), "the network (ethereum or base) and the contract address checked."),
              (("block.number", "block.hash", "block.providers"), "the block every read was pinned to, its hash, and the two RPC providers that read it."),
              (("upgradeable", "standardProxyDetected"), "whether a standard proxy slot or upgrade beacon is set: true, false, or null when custom upgrade code cannot be ruled out."),
              (("controllerType", "controllers"), "each controller found, with its kind, a Safe's threshold and owner count, and a timelock's delay."),
              (("upgradeDelaySeconds",), "the minimum delay in seconds when the upgrade admin is a timelock; null otherwise."),
              (("facts.upgrades", "facts.ownerAndRoles", "facts.pausing", "facts.supply"), "one plain line each on upgrades, owner and roles, pausing, and supply."),
              (("isPaused", "pauseIndicatorsObserved", "mintIndicatorsObserved", "canSupplyGrow"), "whether the contract is paused, and the pause and mint signals found."),
              (("pending_operations",), "timelock operations queued for the contract, and when they can run."),
              (("castCommands",), "Foundry cast commands that reproduce every read yourself.")]


def who_fields(H):
    have = _resp_fields(H, "/v1/check")
    miss = [f for names, _ in WHO_FIELDS for f in names if f not in have]
    assert not miss, ("fields not in the /v1/check answer of openapi.json", miss)
    return "<ul>" + "".join("<li>" + ", ".join(f"<code>{H.E(f)}</code>" for f in names) + f": {H.E(t)}</li>" for names, t in WHO_FIELDS) + "</ul>"


def mcp_lines(H):
    claude = next(c for lbl, _, c in H.B2A.MCP_RECIPES if lbl == "Claude Code")
    assert H.MCP_URL in claude
    assert H.MCP_URL in H.OPENCODE_CONFIG
    return claude, json.dumps({"mcpServers": {"pacta": {"url": H.MCP_URL}}}, indent=2), H.OPENCODE_CONFIG


def learn_who(H, idx, F, times):
    rel, pre = "learn/who-can-upgrade/", "../../"
    B = H.B2A
    p, chain, addr, ex, day = _example(H, F, times)
    desc = DESC[rel]
    head_html = ('<p class="lede" data-first-lines>A contract that can be upgraded can be changed by whoever holds the upgrade key. To know who '
                 'that is you need three facts: is the contract behind a proxy, who is the proxy\'s admin, and is there a delay between a '
                 'decision and its effect (a timelock). For any contract on Ethereum or Base, Pacta reads these facts from the chain at a '
                 'finalized block and returns what the contract exposes in one answer. Where a contract uses its own upgrade code that '
                 'cannot be read this way, the answer says "not determined" instead of guessing.</p>'
                 f'<p class="s">Changed {CHANGED}. The example on this page was read from the chain; its newest reading is from {_reading(day)}.</p>')
    cname = H.CHAINS[chain][0]
    claude, *_ = mcp_lines(H)
    secs = [("ask", "Ask it yourself",
             f'<p>One line, no key, {B.WHO_CONTROLS_DAILY_QUOTA} answers a day free:</p>'
             + H.term(f'curl -s "{B.X402_URL}/v1/check?chain={chain}&address={addr}"', "Ask with curl", "Copy the curl line",
                      marker="who-can-upgrade:call")),
            ("agent", "Ask it from an agent",
             "<p>Add the server once:</p>" + H.term(claude, "Add the MCP server", "Copy the MCP line", marker="who-can-upgrade:connect")
             + f'<p>Then ask in words: "Who controls {H.E(addr)} on {cname}?" The agent calls the tool <code>{H.E(B.WHO_CONTROLS_TOOL)}</code>.</p>'),
            ("answer", "What comes back", "<p>The fields of the answer, by their names in the API description:</p>" + who_fields(H)),
            ("example", "One real example",
             f'<p>{_ex(H, ex)} Full record: {_rec(H, p, pre, text="/protocols/" + p["slug"] + "/")}.</p>'),
            ("limits", "What it does not tell you",
             "<p>It tells you who can change the contract and how fast. It does not tell you whether they will, and it is not a rating.</p>"),
            ("questions", "Questions people ask",
             "<h3>What is a proxy admin?</h3><p>A proxy is a contract that passes every call on to a separate implementation contract, so the "
             "code behind one address can be replaced. The proxy admin is the account allowed to replace it.</p>"
             "<h3>What is a timelock?</h3><p>A timelock is a contract that holds a decided change for a fixed delay before it can run. While "
             "the change waits, anyone can see it.</p>"
             "<h3>What if the documents say something else than the chain?</h3><p>The record shows both: the value read from the chain at a "
             f'named block and the words of the documents. Where they differ, the protocol is on <a href="{pre}docs-vs-chain/">'
             f'{H.E(TITLES["docs-vs-chain/"])}</a>.</p>'),
            ("next", "Read next", read_next(H, pre, ["control/timelock/", "control/multisig/", f"chains/{chain}/", "learn/check-before-deposit/"]))]
    return page(H, idx, rel, desc, head_html, secs, crumbs=[]), {"example_read": day, "newest_input": day}


def worked_run(H, idx, F, times):
    """/learn/check-before-deposit/: one protocol, three calls, each answer the records hold (with its block and date), or said to
    be missing. Ethena USDe was asked for; its records decide no upgrade path, and the site's records hold no dependency links
    and no re-reading for it, so the run uses the site's example protocol (Stader Labs ETHx) throughout."""
    B = H.B2A
    slug, chain, addr = H.HERO_EXAMPLE
    p, it = F[slug], lookup_item(H, slug)
    safe = it["preflightArgs"]["address"]
    q, dd = p["quorum"], p["docs"]
    rec = next(e for e in idx["entries"] if e["id"] == q["rid"])
    assert rec["target_contract"].lower() == safe.lower() and safe.lower() != addr.lower(), slug
    assert addr.lower() in {a.lower() for a in it.get("relatedContracts") or []}, slug
    deps = _json(H, "tools", "graph_dependencies.json")["dependencies"]
    has_deps = any(addr.lower()[2:] == r.get("contract_hex") for d in deps for r in d.get("reads") or []) or \
        any(slug in (d.get("downstream_slug"), d.get("upstream_slug")) for d in deps)
    rereads = [r for e in idx["entries"] if e.get("protocol") == rec.get("protocol") for r in e.get("reverified") or []]
    _, _, _, ex, day = _example(H, F, times)
    qday = day_of(times[(q["chain"], q["block"])])
    cname = H.CHAINS[chain][0]
    a1 = ex
    a2 = (f'At {cname} block #{q["block"]:,} on {qday} the record read this Safe\'s signer threshold: {q["k"]} of {q["n"]}.'
          + (f' The documents say: {dd["documented"]}' if dd["kind"] == "listed" and dd["rid"] == q["rid"] else ""))
    days = [day, qday]
    assert not has_deps and not rereads, "the worked run says the records hold no dependency link and no re-reading: rewrite it"
    assert rec["block_number"] == q["block"], "call 4 reads the Safe of the signer-threshold reading in the first answer"
    items = [
        (f'<code>{H.E(B.WHO_CONTROLS_TOOL)}</code> on the ETHx token contract <code>{H.E(addr)}</code>, the contract a depositor receives.',
         f'Pacta\'s record holds: {_ex(H, a1)}'),
        ('<code>pacta_trace_dependencies</code> on the same contract.',
         'The records on this site hold no dependency link for this contract, so no example answer is shown here.'),
        ('<code>pacta_get_live_timelocks</code>, the operations queued now in the tracked timelocks.',
         'The answer depends on what is queued on the chain when the agent calls, so no example answer is shown here.'),
        (f'The one-call version, <code>pacta_get_verdict</code>, on the Stader Manager Safe <code>{H.E(safe)}</code>, because that '
         'is the contract whose signer threshold Pacta\'s record reads.', f'Pacta\'s record holds: {_ex(H, a2)}')]
    html_ = (f'<p>One protocol, {H.E(p["name"])}, four calls: the three checks and the one-call version. What follows each call is what '
             'Pacta\'s published records hold for it, with its block and date. A live call reads the chain now, so you should get an '
             'answer like this one, not necessarily the same.</p><ol>'
             + "".join(f"<li>{c} {a_}</li>" for c, a_ in items) + "</ol>")
    return html_, max(days), safe


def learn_deposit(H, idx, F, times):
    rel, pre = "learn/check-before-deposit/", "../../"
    B = H.B2A
    R = prices(H)
    p, chain, addr, ex, day = _example(H, F, times)
    run, run_day, safe = worked_run(H, idx, F, times)
    desc = DESC[rel]
    head_html = ('<p class="lede" data-first-lines>Before an agent deposits, it should know three things about the contract it is about to '
                 'trust: who can change it, what it depends on, and what is queued in its timelock. Each is one call. '
                 f'No API key or account is needed: {B.WHO_CONTROLS_TOOL} and {B.TRACE_TOOL} are free for {B.WHO_CONTROLS_DAILY_QUOTA} calls '
                 'a day each, pacta_get_live_timelocks is free with no daily limit, and the one-call version pacta_get_verdict is free for '
                 f'{B.FREE_X402_DAILY_QUOTA} calls a day (then {R["pacta_get_verdict"][2].split(" ")[0]} USDC per call on Base over x402).</p>'
                 f'<p class="s">Changed {CHANGED}. The worked run on this page was read from the chain; its newest reading is from {_reading(run_day)}.</p>')
    u = B.X402_URL
    secs = [("checks", "The three checks, in order",
             f'<ol><li>Who can change it: the MCP tool <code>{H.E(B.WHO_CONTROLS_TOOL)}</code>, or <code>GET {u}/v1/check?chain=ethereum&amp;address=0x…</code>. '
             'Stop here if the answer surprises you.</li>'
             f'<li>What it depends on: the MCP tool <code>{H.E(B.TRACE_TOOL)}</code>, or <code>GET {u}/v1/trace-dependencies?chain=ethereum&amp;address=0x…</code>. '
             f'In the API description\'s own words: “{H.E(api_words(H, "/v1/trace-dependencies"))}”</li>'
             f'<li>What is queued in its timelock: the MCP tool <code>pacta_get_live_timelocks</code>, or <code>GET {u}/v1/briefs/live-timelocks</code> '
             '(the operations queued now in the tracked timelocks); for one operation the agent already knows, '
             f'<code>pacta_inspect_timelock_op</code> (or <code>GET {u}/v1/scan/timelock-op</code>).</li></ol>'
             f'<p data-one-call>Or one call for the whole picture: <code>GET {u}/v1/check/preflight?chain=ethereum&amp;address=0x…</code> '
             f'(over MCP, <code>pacta_get_verdict</code>). In the route\'s own words: “{H.E(PREFLIGHT_WORDS)}”</p>'
             + H.term(f'curl -s "{u}/v1/check?chain={chain}&address={addr}"', "Check 1 with curl", "Copy the first check",
                      marker="check-before-deposit:call")),
            ("run", "A worked run", run),
            ("cost", "What it costs",
             price_table(H, ["pacta_inspect_controls", "pacta_trace_dependencies", "pacta_get_live_timelocks", "pacta_get_verdict"])
             + f'<p>Where a route charges over x402, payment is per call in USDC on Base to <code>{H.E(B.PAY_TO)}</code>. A call that needs '
             'payment answers HTTP 402 with the price and the payment requirements; the agent signs the Base USDC authorization and repeats '
             'the HTTP call with X-PAYMENT (v1) or PAYMENT-SIGNATURE (v2). No account, no API key.</p>'),
            ("limits", "What it does not do", "<p>It does not decide for the agent. It returns facts and where they were read.</p>"),
            ("next", "Read next", read_next(H, pre, ["learn/who-can-upgrade/", "learn/connect-mcp-agent/", "docs-vs-chain/"]))]
    assert "X-PAYMENT" in B.X402_DOC and "PAYMENT-SIGNATURE" in B.X402_DOC
    return page(H, idx, rel, desc, head_html, secs), {"example_read": run_day, "newest_input": run_day}


def learn_connect(H, idx, F, times):
    rel, pre = "learn/connect-mcp-agent/", "../../"
    B = H.B2A
    p, chain, addr, ex, day = _example(H, F, times)
    claude, cursor, opencode = mcp_lines(H)
    assert "Streamable HTTP" in B.MCP_STATUS
    desc = DESC[rel]
    head_html = ('<p class="lede" data-first-lines>Pacta is an MCP server and a web API that tells an agent who can upgrade, pause or change a '
                 'DeFi contract. Adding it takes one line. The tools are free within their limits and need no key; where a paid call '
                 'exists, the agent pays for it itself, per call. The table below says which.</p>'
                 f'<p class="s">Changed {CHANGED}. The example answer on this page was read from the chain; its newest reading is from {_reading(day)}.</p>')
    only = http_only(H)
    secs = [("add", "Add it",
             H.term(claude, "Claude Code", "Copy the Claude Code line", marker="connect-mcp-agent:claude-code")
             + H.term(cursor, "Cursor (mcp.json)", "Copy the Cursor lines", marker="connect-mcp-agent:cursor")
             + H.term(opencode, H.OPENCODE_TITLE, "Copy the OpenCode lines", marker="connect-mcp-agent:opencode")
             + f'<p>Any MCP client: the address is <code>{H.E(H.MCP_URL)}</code>, transport Streamable HTTP.</p>'
             f'<p>No MCP: the same over the web API, described at <code>{H.E(H.OPENAPI_URL)}</code>.</p>'),
            ("first", "The first call",
             f'<p>Ask about the {H.E(p["name"])} token: "Who controls {H.E(addr)} on {H.E(H.CHAINS[chain][0])}?" You should get an answer like this one. '
             f'Pacta\'s record holds: {_ex(H, ex)}</p>'),
            ("tools", "The tools", tool_table(H)
             + "<p>Two HTTP routes charge from the first call and have no MCP tool: " + " and ".join(f'<code>POST {H.E(r)}</code> (${H.E(usd)} a call)' for r, usd in only)
             + f". {H.E(B.METER_NOTE)}</p>"),
            ("pay", "How an agent pays",
             '<p>When a call goes over its free daily allowance, or calls a paid-only HTTP route, the API answers HTTP 402 Payment Required '
             f'with the exact USDC price on Base and the receiving address (<code>{H.E(B.PAY_TO)}</code>). An x402-capable agent signs a '
             'Base USDC transfer authorization locally, without creating an account or storing a card. It repeats the same HTTP request '
             'with the X-PAYMENT (v1) or PAYMENT-SIGNATURE (v2) header and receives the JSON answer.</p>'),
            ("listed", "Where it is listed", f'<p><a href="{pre}listed/">{H.E(TITLES["listed/"])}</a></p>'),
            ("next", "Read next", read_next(H, pre, ["learn/who-can-upgrade/", "learn/check-before-deposit/"]))]
    return page(H, idx, rel, desc, head_html, secs), {"example_read": day, "newest_input": day}


# The listings, each entry as checked over HTTP on 2 Dec 2026 (the five older entries also on
# 28 Nov 2026, the x402-list.com entry page "member since 2026-11-20"): (name, what it lists, link to our entry, note on the link,
# the day we were listed). Each link is our own entry,
# never a directory's front page (a sponsor row there is not part of the directory). A directory whose entry answered 404 or
# could not be checked is left out; LISTINGS_LEFT_OUT counts them.
LISTINGS = [
    ("402index.io", "the Pacta x402 API endpoints on Base", "https://402index.io/api/v1/services?q=pacta",
     "returns data, not a page", "2026-11-26"),
    ("Agentic.Market", "the Pacta x402 endpoints on api.pacta.wtf", "https://agentic.market/services/api-pacta-wtf",
     None, "2026-11-25"),
    ("x402-list.com", "x402 services", "https://x402-list.com/services/pacta-control-plane-verification",
     "our entry in the directory", "2026-11-20"),
    ("punkpeye/awesome-mcp-servers", "the Pacta MCP server entry in the public GitHub list (merged PR #19455)",
     "https://github.com/punkpeye/awesome-mcp-servers/pull/19455", None, "2026-11-17"),
    ("Glama MCP connectors", "the remote Streamable HTTP connector {MCP_NAME} ({MCP_URL})",
     "https://glama.ai/mcp/connectors/io.github.Fractal-Neurons/pacta", None, "2026-11-14"),
    ("Glama MCP directory", "the Pacta MCP server, its tools and their schema",
     "https://glama.ai/mcp/servers/Fractal-Neurons/pacta", None, "2026-11-14"),
    ("Official MCP Registry", "the remote MCP server {MCP_NAME} ({MCP_URL})",
     "https://registry.modelcontextprotocol.io/v0/servers?search={MCP_NAME}", "returns data, not a page", "2026-11-14"),
    ("Base EAS explorer (base.easscan.org)", "the onchain schema and the batch attestations of Pacta's findings by pacta.base.eth",
     "https://base.easscan.org/schema/view/{EAS_SCHEMA}", None, "2026-11-12"),
    ("GitHub", "the public source repository, the evidence summaries, llms.txt and SKILL.md",
     "{REPO}", None, "2026-11-12"),
]
LISTINGS_LEFT_OUT = ("npmjs.com", "smithery.ai", "pulsemcp.com", "mcp.so")   # 404, 500, 0 results, 404 (checked 2026-12-02)
LISTINGS_CHECKED = "2026-12-02"
LISTED_DESC = ("Pacta reads who can upgrade, pause or change DeFi contracts on Ethereum and Base, compares what a protocol's documents say "
               "with the chain, and attests the compared findings onchain on Base.")


def listings(H):
    v = {"MCP_NAME": H.B2A.MCP_NAME, "MCP_URL": H.MCP_URL, "EAS_SCHEMA": H.B2A.EAS_SCHEMA, "REPO": H.REPO}
    rows = [(n, w.format(**v), u.format(**v), note, d) for n, w, u, note, d in LISTINGS]
    assert all(u.startswith("https://") for _, _, u, _, _ in rows) and len({n for n, *_ in rows}) == len(rows)
    front = [u for _, _, u, _, _ in rows if urllib.parse.urlsplit(u).path in ("", "/")]
    assert not front, f"a listing links a directory's front page, not our entry: {front}"
    return sorted(sorted(rows, key=lambda r: r[0].lower()), key=lambda r: r[4], reverse=True)   # newest first, then A to Z


def listed_page(H, idx):
    rel, pre = "listed/", "../"
    rows = listings(H)
    newest = rows[0][4]
    desc = DESC[rel]
    head_html = ('<p class="lede" data-first-lines>Pacta\'s MCP server and its pay-per-call API are listed in the places below. Each link goes to '
                 'our entry there. If you run a directory of MCP servers, x402 services or DeFi tools and want '
                 'to list us, the facts you need are on this page.</p>'
                 f'<p class="s">Changed {CHANGED}.</p>')
    facts = [("Name", H.E(H.ORG_LD["name"])), ("Description", H.E(LISTED_DESC)),
             ("MCP address", f'<code>{H.E(H.MCP_URL)}</code>'), ("API description", f'<code>{H.E(H.OPENAPI_URL)}</code>'),
             ("Price list", f'<a href="{pre}#pricing">{H.E(H.BASE_URL)}/#pricing</a>'),
             ("Contact", H.E(H.CONTACT))]
    trs = [[H.E(n), H.E(w), f'<a href="{H.E(u)}" target="_blank" rel="noopener">{H.E(u)}</a>' + (f'<br><span class="s">{H.E(note)}</span>' if note else ""),
            f'<span class="nowrap">{H.E(d)}</span>'] for n, w, u, note, d in rows]
    k = len(LISTINGS_LEFT_OUT)
    secs = [("listings", f"{len(rows)} listings, newest first",
             _ptable(H, ["Listing", "What it lists", "Our entry", "Listed"], trs, "Where Pacta is listed, newest first", "data-listings", soft=True)
             + f'<p data-listed-left-out>{k} more director{"ies are" if k != 1 else "y is"} left out: our entry there answered 404 or could '
             f'not be verified when the list was checked on {LISTINGS_CHECKED}.</p>'),
            ("directories", "For directories",
             '<dl class="memo-meta">' + "".join(f"<dt>{k_}</dt><dd>{v}</dd>" for k_, v in facts) + "</dl>"),
            ("next", "Read next", read_next(H, pre, ["learn/connect-mcp-agent/", "learn/who-can-upgrade/"]))]
    return page(H, idx, rel, desc, head_html, secs), {"listings": len(rows), "left_out": k, "newest_listing": newest, "newest_input": newest}


# ---- the change date of the use pages and /listed/: the day the page's own text last changed. TEXT_PINS holds that day with a
# fingerprint of the text (the article without its generated example answers and dates); a changed text fails the build until
# its pin is set again. The page shows the later of that day and its newest input (the example's reading, the newest listing).
CHANGED = "@@CHANGED@@"
TEXT_PINS = {"learn/who-can-upgrade/": ("2026-12-02", "7d91b40b3fe3d6b9"),
             "learn/check-before-deposit/": ("2026-12-02", "24aad7a661a77603"),
             "learn/connect-mcp-agent/": ("2026-12-03", "5f57fe2c2a88d644"),   # 3 Dec 2026: the two scan tools show the 100/day meter and $0.01 overflow
             "listed/": ("2026-12-02", "c1465f0aed43dc76")}


def text_fingerprint(html_):
    art = html_.split('<article class="memo" data-page=', 1)[1].split("</article>", 1)[0]
    art = re.sub(r"<span data-example>.*?</span>", "", art, flags=re.S)
    art = re.sub(r"<time [^>]*>.*?</time>", "", art.replace(CHANGED, ""), flags=re.S)
    return hashlib.sha256(art.encode("utf-8")).hexdigest()[:16]


def changed(rel, html_, newest_input):
    fp = text_fingerprint(html_)
    pin = TEXT_PINS.get(rel)
    assert pin and pin[1] == fp, f"{rel}: the page text changed; set TEXT_PINS[{rel!r}] = (<the day of the change>, {fp!r})"
    day = max(d for d in (pin[0], newest_input) if d)
    assert html_.count(CHANGED) == 1, rel
    return html_.replace(CHANGED, _date(day)), day


MQ_SNAPSHOT_URL = "https://api.pacta.wtf/v1/snapshots/multisig-quorums"
MQ_POINTER = (f'<p class="s" data-multisig-snapshot>Dated multisig-quorums snapshot (JSON): '
              f'<a href="{MQ_SNAPSHOT_URL}">{MQ_SNAPSHOT_URL}</a></p>')


def record_links(H, F, slug):
    """The links block straight under a record page's lede: up to its chain page, its kind page or pages and each list it is on,
    five others of the same chain and first kind, and how to check it yourself."""
    p, pre = F[slug], "../../"
    L = [f'<a href="{pre}chains/{c}/">On {H.E(H.CHAINS[c][0])}</a>' for c in p["chains"] if c in CHAIN_PAGES]
    L.append(f'<a href="{pre}{kind_href(p["kind"])}">Kind: {H.E(p["kind"])}</a>')
    if p["kind2"]:
        L.append(f'<a href="{pre}{kind_href(p["kind2"])}">Second kind: {H.E(p["kind2"])}</a>')
    if p["timelock"]["kind"] == "listed":
        L.append(f'<a href="{pre}control/timelock/">Behind a timelock of {H.E(say_dur(p["timelock"]["seconds"]))}</a>')
    if p["quorum"]["kind"] == "listed":
        L.append(f'<a href="{pre}control/multisig/">Fewest signers needed on any control: {p["quorum"]["k"]} of {p["quorum"]["n"]}</a>')
    if p["docs"]["kind"] == "listed":
        L.append(f'<a href="{pre}docs-vs-chain/">Documents differ from the chain</a>')
    L.append(f'<a href="{pre}learn/who-can-upgrade/">How to check this yourself</a>')
    lines = [f'<p class="s" data-fact-lists>{H.SEP.join(L)}</p>']
    for c in p["chains"]:
        k, os_ = others(F, slug, c)
        if not os_:
            continue
        where = f"Others on {H.CHAINS[c][0]} of the same kind ({k})"
        lines.append(f'<p class="s" data-others>{H.E(where)}: ' + ", ".join(f'<a href="../{q["slug"]}/">{H.E(q["name"])}</a>' for q in os_) + "</p>")
    if p["status"] != "observed":   # 6 Dec 2026: a compared record's page points to the dated multisig-quorums snapshot (an Observed page is unchanged)
        lines.append(MQ_POINTER)
    return '<nav class="fact-links" aria-label="Lists this record is on" data-fact-links>' + "".join(lines) + "</nav>"


def build(H, idx, sp, cards, radar):
    """{relative path: html} for the new pages, the facts, and the per-page numbers for check()."""
    times = block_times(H.ROOT, radar)
    F = protocol_facts(H, idx, sp, cards)
    kinds, table_line = load_kinds(H.ROOT, set(F))
    for s, (k1, k2) in kinds.items():
        F[s]["kind"], F[s]["kind2"] = k1, k2
    L = lists(F)
    out, nums = {}, {"table": table_line}
    for rel, fn in (("control/timelock/", timelock_page), ("control/multisig/", multisig_page), ("docs-vs-chain/", docs_page)):
        out[rel], nums[rel] = fn(H, idx, L, times)
    for c in CHAIN_PAGES:
        out[f"chains/{c}/"], nums[f"chains/{c}/"] = chain_page(H, idx, L, times, c)
    for rel, fn in (("learn/who-can-upgrade/", learn_who), ("learn/check-before-deposit/", learn_deposit),
                    ("learn/connect-mcp-agent/", learn_connect)):
        out[rel], nums[rel] = fn(H, idx, F, times)
    out["listed/"], nums["listed/"] = listed_page(H, idx)
    for rel in [f"learn/{k}/" for k in LEARN] + ["listed/"]:
        out[rel], nums[rel]["date"] = changed(rel, out[rel], nums[rel].pop("newest_input", None))
    kp = {}
    for pg in KIND_PAGES:
        kp[f"kinds/{pg}/"], nums[f"kinds/{pg}/"] = kind_page(H, idx, L, times, pg)
    out["kinds/"], nums["kinds/"] = kind_hub(H, idx, L, nums)
    out.update(kp)
    assert list(out) == PAGES + KIND_RELS
    return out, F, L, nums


def first_lines_counts(html_):
    """The numbers marked in a page's first lines (data-n) and the rows of its list table."""
    m = re.search(r'<p class="lede" data-first-lines>(.*?)</p>', html_, re.S)
    ns = {}
    for k, v in (re.findall(r'<span data-n="([a-z]+)">([\d,]+)</span>', m.group(1)) if m else []):
        v = int(v.replace(",", ""))
        ns[k] = v if ns.get(k, v) == v else -1                                   # one key marked twice with two values: no count matches

    t = re.search(r"<tbody data-rows>(.*?)</tbody>", html_, re.S)
    return ns, (len(re.findall(r"<tr>", t.group(1))) if t else None)


def check(out, L, nums):
    """Rule a: a count in a page's first lines equals the rows under it (and the parts add up to the protocols checked). Returns the
    report lines; raises AssertionError on the first mismatch."""
    lines, bad = [], []
    for rel in LIST_PAGES + tuple(f"chains/{c}/" for c in CHAIN_PAGES):
        ns, rows = first_lines_counts(out[rel])
        ok = ns.get("rows") == rows == len(L[rel]["rows"])
        parts = ""
        if rel == "control/timelock/":
            ok &= ns["rows"] + ns["nd"] + ns["zero"] == ns["total"] == L[rel]["total"]
            parts = f'; {ns["rows"]} listed + {ns["nd"]} not determined + {ns["zero"]} with no delay on a sampled control = {ns["total"]} protocols'
        elif rel == "control/multisig/":
            ok &= ns["rows"] + ns["nd"] + ns.get("governor", 0) == ns["total"] == L[rel]["total"]
            parts = f'; {ns["rows"]} listed + {ns["nd"]} not determined + {ns.get("governor", 0)} token vote = {ns["total"]} protocols'
        elif rel == "docs-vs-chain/":
            d = L[rel]
            ok &= ns["compared"] == len(d["compared"]) and ns["uncompared"] == len(d["uncompared"]) and ns["nd"] == len(d["nd"]) \
                and ns["agree"] == len(d["agree"]) and ns["stricter"] == len(d["stricter"]) \
                and ns["rows"] + ns["nd"] + ns["agree"] + ns["stricter"] == ns["compared"] \
                and ns["compared"] + ns["uncompared"] == ns["total"] == d["total"]
            parts = (f'; {ns["rows"]} differ + {ns["nd"]} not determined + {ns["agree"]} agree + {ns["stricter"]} chain stricter than '
                     f'documented = {ns["compared"]} compared; '
                     f'+ {ns["uncompared"]} not compared = {ns["total"]} protocols')
        else:
            t = re.search(r"<tbody data-rows>(.*?)</tbody>", out[rel], re.S).group(1)
            cells = [re.findall(r'<td data-label="([^"]+)">(.*?)</td>', r) for r in re.findall(r"<tr>(.*?)</tr>", t)]
            tl = sum(1 for r in cells if not _txt(dict(r)["Timelock delay"]).startswith(("none on a sampled control", "not determined")))
            ms = sum(1 for r in cells if re.fullmatch(r"\d+ of \d+", dict(r)["Fewest signers needed"]))
            dv = sum(1 for r in cells if dict(r)["Documents and chain"] == "differ")
            ok &= ns["timelock"] == tl == nums[rel]["timelock"] and ns["multisig"] == ms == nums[rel]["multisig"] and ns["docs"] == dv == nums[rel]["docs"]
            cv, rows_all = L[rel], sum(len(L[f"chains/{c}/"]["rows"]) for c in CHAIN_PAGES)
            nei = ns.get("neither", 0)
            ok &= len(CHAIN_PAGES) == 2 and ns["both"] == len(cv["both"]) and ns["one"] == len(cv["one"]) and nei == len(cv["neither"]) \
                and ns["both"] + ns["one"] + nei == ns["total"] == cv["total"] and rows_all == ns["one"] + 2 * ns["both"]
            parts = (f'; behind a timelock {ns["timelock"]} = {tl} rows, signer threshold {ns["multisig"]} = {ms} rows, '
                     f'documents differ {ns["docs"]} = {dv} rows; ' + " + ".join(str(len(L[f"chains/{c}/"]["rows"])) for c in CHAIN_PAGES)
                     + f' rows on the two chain pages = {ns["one"]} on one chain + 2 x {ns["both"]} on both; {ns["one"]} + {ns["both"]} + {nei} on neither = {ns["total"]} protocols')
        # the count a description leads with (meta description, og: and twitter: copies) is the number of rows too
        dn = [int(m.group(1)) if m else None for m in (re.match(r"(\d+) DeFi protocols ", html.unescape(c)) for c in re.findall(
            r'<meta (?:name|property)="(?:description|og:description|twitter:description)" content="([^"]*)"', out[rel]))]
        ok &= bool(dn) and set(dn) == {rows}
        parts += f'; description {"/".join(str(x) for x in sorted(set(dn), key=str))} = {rows} rows'
        lines.append(f'/{rel}: first lines {ns.get("rows")} = {rows} rows{parts}: {"OK" if ok else "MISMATCH"}')
        if not ok:
            bad.append(rel)
    # the two cells of a chain page row agree: the Upgradeability cell's delay and the Timelock delay cell (cells_disagree())
    for c in CHAIN_PAGES:
        t = re.search(r"<tbody data-rows>(.*?)</tbody>", out[f"chains/{c}/"], re.S).group(1)
        rows = [dict(re.findall(r'<td data-label="([^"]+)">(.*?)</td>', r)) for r in re.findall(r"<tr>(.*?)</tr>", t)]
        why = [(_txt(r["Protocol"]), w) for r in rows for w in [cells_disagree(_txt(r["Upgradeability"]), _txt(r["Timelock delay"]))] if w]
        more = sum("on the upgrade path" in _txt(r["Timelock delay"]) for r in rows)
        lines.append(f'/chains/{c}/: the Upgradeability and Timelock delay cells agree on {len(rows) - len(why)} of {len(rows)} rows '
                     f'({more} {"gives" if more == 1 else "give"} the upgrade path\'s longer delay): {"OK" if not why else "MISMATCH " + "; ".join(f"{n}: {w}" for n, w in why)}')
        if why:
            bad.append(f"chains/{c}/")
    kl, kb = check_kinds(out, L, nums)
    lines += kl
    bad += kb
    assert not bad, "first-line counts differ from the rows, or two cells of a row disagree: " + "; ".join(lines)
    return lines


def _list_rows(html_):
    """[(the group anchor before the table or None, {column: cell html})] of every list table on a page, in order"""
    out = []
    for m in re.finditer(r'(?:<h3 id="([a-z-]+)">.*?</h3>\n)?<div class="tbl-wrap"><table class="stack w2-table" data-list-table>.*?<tbody data-rows>(.*?)</tbody>',
                         html_, re.S):
        out += [(m.group(1), dict(re.findall(r'<td data-label="([^"]+)">(.*?)</td>', r))) for r in re.findall(r"<tr>(.*?)</tr>", m.group(2))]
    return out


def kind_counts_html(rows):
    """kind_counts() recomputed from a kind page's printed cells alone"""
    tl = [_txt(r["Timelock delay"]) for r in rows]
    q = [_txt(r["Fewest signers needed"]) for r in rows]
    dc = [_txt(r["Documents and chain"]) for r in rows]
    c = {"rows": len(rows), "second": sum("data-by-second" in r["Protocol"] for r in rows),
         "zero": sum(x.startswith("none on a sampled control") for x in tl), "tlnd": sum(x.startswith("not determined") for x in tl),
         "multisig": sum(bool(re.fullmatch(r"\d+ of \d+", x)) for x in q), "governor": q.count("token vote"), "qnd": q.count("not determined"),
         "docs": dc.count("differ"), "agree": dc.count("agree"), "stricter": dc.count("chain stricter than documented"),
         "uncompared": dc.count("not compared"), "docsnd": dc.count("not determined")}
    c["first"] = c["rows"] - c["second"]
    c["timelock"] = c["rows"] - c["zero"] - c["tlnd"]
    lo = [said_seconds(x.split(";", 1)[0]) for x in tl if not x.startswith(("none on a sampled control", "not determined"))]
    c["lo"], c["hi"] = (min(lo), max(lo)) if lo else (None, None)
    return c


KIND_KEYS = ("rows", "first", "second", "timelock", "zero", "tlnd", "multisig", "governor", "qnd", "docs", "agree", "stricter", "uncompared",
             "docsnd")


def check_kinds(out, L, nums):
    """Rule a on the kind pages and the hub: each count in a page's first lines (and each group's count on /kinds/other/) equals the
    rows under it as printed, each fact's parts add up to the rows, the delay range is the rows' own, the description leads with the
    row count, the rows are the table's (by first or second kind as marked), and the two cells of every row agree (cells_disagree()).
    The hub's lines are the pages' counts, and its first-kind counts add up to every published record."""
    lines, bad = [], []
    for pg in KIND_PAGES:
        rel = f"kinds/{pg}/"
        t, d = out[rel], L[rel]
        ns, _ = first_lines_counts(t)
        lede = re.search(r'<p class="lede" data-first-lines>(.*?)</p>', t, re.S).group(1)
        rows = _list_rows(t)
        cells = [r for _, r in rows]
        got = kind_counts_html(cells)
        said = {k: ns.get(k, 0) for k in KIND_KEYS}
        ok = said == {k: got[k] for k in KIND_KEYS} == {k: nums[rel][k] for k in KIND_KEYS} and got["rows"] == len(d["rows"]) > 0
        ok &= (got["first"] + got["second"] == got["timelock"] + got["zero"] + got["tlnd"] == got["multisig"] + got["governor"] + got["qnd"]
               == got["docs"] + got["agree"] + got["stricter"] + got["uncompared"] + got["docsnd"] == got["rows"])
        rng = re.search(r"\(their shortest delays run from (.+?) to (.+?)\)|\(the shortest delay is (.+?)(?: for each)?\)", _txt(lede))
        ok &= (got["timelock"] == 0 and not rng) or bool(rng and ((said_seconds(rng.group(1)), said_seconds(rng.group(2))) if rng.group(1)
                                                             else (said_seconds(rng.group(3)),) * 2) == (got["lo"], got["hi"]))
        # the rows are the table's: the protocols and the kind and the first-or-second mark of each, in order
        slugs = [re.match(r'<a href="\.\./\.\./protocols/([a-z0-9-]+)/">', r["Protocol"]).group(1) for r in cells]
        ok &= slugs == [r["p"]["slug"] for r in d["rows"]]
        ok &= [("data-by-second" in r["Protocol"]) for r in cells] == [r["by"] == "second" for r in d["rows"]]
        ok &= all((r["p"]["kind"] if r["by"] == "first" else r["p"]["kind2"]) == r["kind"] for r in d["rows"])
        if pg == KIND_OTHER:
            # each group's count, in the first lines and in its heading, is the rows of its table
            want = {KIND_OF[k][1]: len(g) for k, g in d["groups"].items()}
            marks = [(a, int(v)) for a, v in re.findall(r'<span data-group-n="([a-z-]+)">(\d+)</span>', t)]
            ok &= all(_txt(r["Kind"]) == next(k for k in d["kinds"] if KIND_OF[k][1] == a) for a, r in rows)
            ok &= [a for a, _ in rows] == [KIND_OF[r["kind"]][1] for r in d["rows"]]
            ok &= sorted(marks) == sorted(list(want.items()) * 2) and sum(want.values()) == got["rows"]
            parts = "; groups (first lines and heading) " + ", ".join(f"{a} {'/'.join(str(v) for a_, v in marks if a_ == a)} = {n_} rows" for a, n_ in want.items())
        else:
            ok &= "Kind" not in cells[0]
            parts = ""
        dn = [int(m.group(1)) if m else None for m in (re.match(r"(\d+) DeFi protocols ", html.unescape(c)) for c in re.findall(
            r'<meta (?:name|property)="(?:description|og:description|twitter:description)" content="([^"]*)"', t))]
        ok &= bool(dn) and set(dn) == {got["rows"]}
        lines.append(f'/{rel}: first lines {said["rows"]} = {got["rows"]} rows ({got["first"]} by first kind + {got["second"]} by second); '
                     f'timelock {got["timelock"]} + no delay on a sampled control {got["zero"]} + not determined {got["tlnd"]}; '
                     f'signer threshold {got["multisig"]} + token vote {got["governor"]} + not determined {got["qnd"]}; '
                     f'documents differ {got["docs"]} + agree {got["agree"]} + chain stricter than documented {got["stricter"]} '
                     f'+ not compared {got["uncompared"]} + not determined {got["docsnd"]}'
                     f'{parts}; description {"/".join(str(x) for x in sorted(set(dn), key=str))} = {got["rows"]} rows: {"OK" if ok else "MISMATCH"}')
        why = [(_txt(r["Protocol"]), w) for r in cells for w in [cells_disagree(_txt(r["Upgradeability"]), _txt(r["Timelock delay"]))] if w]
        more = sum("on the upgrade path" in _txt(r["Timelock delay"]) for r in cells)
        lines.append(f'/{rel}: the Upgradeability and Timelock delay cells agree on {len(cells) - len(why)} of {len(cells)} rows '
                     f'({more} {"gives" if more == 1 else "give"} the upgrade path\'s longer delay): {"OK" if not why else "MISMATCH " + "; ".join(f"{n}: {w}" for n, w in why)}')
        if not ok or why:
            bad.append(rel)
    # the hub: one line per page, in KIND_PAGES order, with the page's own counts; first kinds add up to every published record
    t, d = out["kinds/"], L["kinds/"]
    ns, _ = first_lines_counts(t)
    hub = re.findall(r'<li data-kind-line="([a-z-]+)"><a href="([a-z-]+)/">.*?<span data-n="rows">([\d,]+)</span>.*?<span data-n="first">([\d,]+)</span>(.*?)</li>', t, re.S)
    ok = [h[0] for h in hub] == [h[1] for h in hub] == KIND_PAGES
    ok &= all((int(r_), int(f_)) == (nums[f"kinds/{pg}/"]["rows"], nums[f"kinds/{pg}/"]["first"]) for pg, _, r_, f_, _ in hub)
    og = {a: int(v) for h in hub if h[0] == KIND_OTHER for a, v in re.findall(r'<span data-group-n="([a-z-]+)">(\d+)</span>', h[4])}
    ok &= og == {KIND_OF[k][1]: len(g) for k, g in L[f"kinds/{KIND_OTHER}/"]["groups"].items()}
    firsts = sum(int(f_) for *_, f_, _ in hub)
    listed = sum(int(r_) for _, _, r_, _, _ in hub)
    ok &= firsts == ns.get("total") == d["total"] == sum(d["first"].values()) and listed == firsts + ns.get("second", -1) and ns["second"] == d["second"]
    lines.append(f'/kinds/: {len(hub)} page lines, each = its page\'s rows and first-kind count; first kinds {firsts} = {ns.get("total")} protocols '
                 f'checked; listed {listed} = {firsts} + {ns.get("second")} with a second kind: {"OK" if ok else "MISMATCH"}')
    if not ok:
        bad.append("kinds/")
    lines.append("kinds table: " + nums["table"])
    cl, cb = check_cmp(out, L, nums)
    return lines + cl, bad + cb


def _pslug(cell):
    """the protocol slug a row's Protocol cell links (its record page), or None"""
    m = re.match(r'<a href="\.\./\.\./protocols/([a-z0-9-]+)/">', cell)
    return m.group(1) if m else None


def cmp_parse(html_):
    """What a page's "Documents and chain, side by side" section prints, from its HTML alone: (the section, {bucket: (the count in its
    heading, [(protocol slug, {column: cell html})] of its table or its line of links)}); None when the page has no such section."""
    m = re.search(r'<section class="memo-sec" id="' + CMP_ID + r'"><h2>[^<]*</h2>(.*?)</section>', html_, re.S)
    if not m:
        return None
    s, got = m.group(1), {}
    for b, *_ in CMP_BUCKETS:
        hm = re.findall(r'<h3 id="' + CMP_ID + "-" + b + r'">[^<]*: <span data-cmp-n="' + b + r'">([\d,]+)</span></h3>\n(.*?)(?=<h3 |<p data-cmp-zero>)', s, re.S)
        if len(hm) != 1:
            got[b] = (None, [])
            continue
        n, part = int(hm[0][0].replace(",", "")), hm[0][1]
        if b == "uncompared":
            rows = [(sl, {}) for sl in re.findall(r'<a href="\.\./\.\./protocols/([a-z0-9-]+)/">', part)]
        else:
            tb = re.findall(r'<table class="stack w2-table" data-cmp-table="' + b + r'">.*?<tbody data-cmp-rows>(.*?)</tbody>', part, re.S)
            rows = [(_pslug(c.get("Protocol", "")), c)
                    for c in (dict(re.findall(r'<td data-label="([^"]+)">(.*?)</td>', r)) for r in re.findall(r"<tr>(.*?)</tr>", "".join(tb)))]
        got[b] = (n, rows)
    return s, got


def check_cmp(out, L, nums):
    """Rule a on the side-by-side sections: on each page by kind, each bucket's count is the rows printed under it and the page's
    first-lines count; every protocol of the list is in exactly the bucket its own "Documents and chain" cell names; each bucket runs by
    name; each compared row links both sources of its record (the record's anchor on its page; the contract and block on its chain's
    explorer; the Base attestation exactly when the record has one); the rule is above the first bucket and the $0 line below the last,
    once each. The hub's table gives each page's counts, in page order."""
    lines, bad = [], []
    for pg in KIND_PAGES:
        rel = f"kinds/{pg}/"
        t = out[rel]
        parsed = cmp_parse(t)
        ok = parsed is not None
        s, got = parsed or ("", {b: (None, []) for b, *_ in CMP_BUCKETS})
        listed = sorted((_pslug(c["Protocol"]), CMP_CELL[_txt(c["Documents and chain"])]) for _, c in _list_rows(t))
        placed = sorted((sl, b) for b, (_, rows) in got.items() for sl, _ in rows)
        ok &= placed == listed
        facts = {r["p"]["slug"]: r["p"] for r in L[rel]["rows"]}
        links = 0
        for b, kind, key, _ in CMP_BUCKETS:
            n, rows = got[b]
            ok &= n == len(rows) == nums[rel][key]
            if not all(sl in facts for sl, _ in rows):      # a row that is not one of the page's protocols (placed != listed above)
                ok = False
                continue
            ok &= [facts[sl]["name"].lower() for sl, _ in rows] == sorted(facts[sl]["name"].lower() for sl, _ in rows)
            for sl, c in rows:
                if b == "uncompared":
                    continue
                f = facts[sl]["cmp"]
                ex = BS_EXPLORERS[f["chain"]]
                doc = f'href="../../protocols/{sl}/#{f["rid"]}"'
                eas = f'href="https://base.easscan.org/attestation/view/{f["eas"]}"'
                ok &= (doc in c.get("The documents say", "") and f'href="{ex}/address/{f["target"]}"' in c.get("The chain shows", "")
                       and f'href="{ex}/block/{f["block"]}"' in c.get("Read at", "")
                       and (eas in c.get("Read at", "")) == bool(f["eas"]) and ("easscan" in c.get("Read at", "")) == bool(f["eas"]))
                ok &= (b in CMP_EXTRA) == (CMP_EXTRA.get(b) in c)
                links += 1
        rule_at, zero_at = s.find("<p data-cmp-rule>"), s.find("<p data-cmp-zero>")
        first_h3 = s.find(f'<h3 id="{CMP_ID}-')
        ok &= (s.count("<p data-cmp-rule>") == s.count("<ol data-cmp-rules>") == 1 and 0 <= rule_at < first_h3
               and t.count(f"<p data-cmp-zero>{html.escape(CMP_ZERO, quote=True)}</p>") == 1 and zero_at > s.rfind("</table>")
               and zero_at > s.rfind(f'<h3 id="{CMP_ID}-'))
        lines.append(f'/{rel}: documents and chain side by side: '
                     + " + ".join(f"{b} {got[b][0]}" for b, *_ in CMP_BUCKETS) + f" = {len(placed)} of {len(listed)} list rows, each in the "
                     f"bucket its row names; both sources linked on {links} compared rows; rule above, $0 line below: {'OK' if ok else 'MISMATCH'}")
        if not ok:
            bad.append(rel)
    t = out["kinds/"]
    parsed = cmp_parse(t)
    tb = re.findall(r'<table class="stack w2-table" data-cmp-table="kinds">.*?<tbody data-cmp-rows>(.*?)</tbody>', parsed[0] if parsed else "", re.S)
    hub = [(re.match(r'<a href="([a-z-]+)/#' + CMP_ID + '">', c["Kind"]).group(1), [int(v.replace(",", "")) for v in re.findall(r'<span data-cmp-n="[a-z]+">([\d,]+)</span>', r)])
           for r in re.findall(r"<tr>(.*?)</tr>", "".join(tb)) for c in [dict(re.findall(r'<td data-label="([^"]+)">(.*?)</td>', r))]]
    want = [(pg, [nums[f"kinds/{pg}/"][k] for k in ("rows",) + tuple(key for _, _, key, _ in CMP_BUCKETS)]) for pg in KIND_PAGES]
    ok = parsed is not None and hub == want and all(v[0] == sum(v[1:]) for _, v in hub) \
        and t.count(f"<p data-cmp-zero>{html.escape(CMP_ZERO, quote=True)}</p>") == 1 and t.count("<ol data-cmp-rules>") == 1
    lines.append(f"/kinds/: documents and chain by kind: {len(hub)} rows, each its page's counts, each adding up to its page's rows: {'OK' if ok else 'MISMATCH'}")
    if not ok:
        bad.append("kinds/")
    return lines, bad


BS_EXPLORERS = {"ethereum": "https://etherscan.io", "base": "https://basescan.org"}   # build_site.EXPLORERS' addresses (pinned by a test)


def _txt(cell):
    """a table cell's text: no tags (the soft breaks), no entities"""
    return html.unescape(re.sub(r"<[^>]+>", "", cell))
