"""Research briefs (6 Dec 2026): two dated pages under /briefs/ and their JSON twins, built from files the repository holds.

  /briefs/control-plane-2026-12-06/            the 30-family control-plane brief: the rows of the pre-registered sampling frame
  /briefs/control-plane-2026-12-06.json        (data/briefs/control-plane-2026-12-06-sampling-frame.json: DefiLlama non-CEX protocols by
                                               Ethereum + Base TVL at the frame's fetchedAtUtc, one primary compared Pacta record per
                                               protocol family), each with its held status, the reading the status rests on, its upgrade
                                               path, fewest signers and timelock delay; the higher-ranked DefiLlama entries that are not
                                               rows, with the frame's reason, word for word
  /briefs/post-quantum-readiness-2026-12-06/   the essay: the same rows read for upgrade path and signers, the catalogue's upgrade-path
  /briefs/post-quantum-readiness-2026-12-06.json   classes and the multisig-quorums snapshot's controller counts

Every count, block, date, status and amount comes from: the frame, docs/api/v1/scorecards.json, docs/protocols/<slug>.json (the
status reading, build_site.status_read), data/snapshots/multisig-quorums.json and the record facts of tools/fact_pages.py (the cells
of the chain pages: upgrade fact, timelock delay, fewest signers). The one typed outside source is the publication both pages cite
(NIST_IR_8547: its title, address and signature milestones), which no held file carries. No price, no "$", no rating word
(fact_pages.BANNED), no live call (the pages link /scan/ for a check). The two pages are not in lookup.json, feed.xml or the radar /
onboarding brief lists (build_site.BRIEFS); sitemap.xml lists both with lastmod DAY. build_site.build_all() calls write() after it
has written scorecards.json and every /protocols/<slug>.json.
"""
import collections
import datetime as dt
import decimal
import json
import os
import re

SLUG_CP = "control-plane-2026-12-06"
SLUG_PQ = "post-quantum-readiness-2026-12-06"
SLUGS = (SLUG_CP, SLUG_PQ)
DAY = SLUG_CP[-10:]   # the sampling frame's day (load() checks it): the briefs' date and their sitemap lastmod
FRAME_REL = ("data", "briefs", "control-plane-2026-12-06-sampling-frame.json")
FRAME_SCHEMA = "pacta.brief_sampling_frame.v1"
SCHEMA_CP = "pacta.control_plane_brief.v1"
SCHEMA_PQ = "pacta.post_quantum_readiness_brief.v1"
STATUSES = ("aligned", "delta", "protective", "unresolved")    # a frame row is a compared record: never Observed
STATUS_DIRECTION = {"aligned": "docs match chain", "delta": "docs differ from chain", "protective": "chain stricter than docs",
                    "unresolved": "not established"}
QUESTION = ("Does this protocol's published documentation state the same upgrade, timelock, and signer control plane that is deployed "
            "on chain at the cited finalized block?")
DELTA_NOTE = ("A Delta is not a security breach, exploit, or safety rating — it is a verified difference between published documentation "
              "and deployed on-chain state at a finalized block. The chain is the record.")
TITLE_PQ = "DeFi Post-Quantum Migration Readiness: Which Protocols Can Upgrade in Place — and Who Holds the Keys Today"
CRUMB_PQ = "DeFi post-quantum migration readiness"
# the one outside source both pages cite (no held file carries it): NIST's transition report and its signature milestones
NIST_IR_8547 = {"source": "NIST IR 8547", "title": "Transition to Post-Quantum Cryptography Standards",
                "url": "https://csrc.nist.gov/pubs/ir/8547/final",
                "milestones": ("2030 deprecation and 2035 disallowance milestones for quantum-vulnerable public-key signature algorithms, "
                               "ECDSA included, under NIST standards and guidelines")}
NIST_LINK = f'<a href="{NIST_IR_8547["url"]}" rel="noopener noreferrer">NIST IR 8547</a>'
RECHECK_HREF = "../../request/?tier=community"
RECHECK_LABEL = "Request a free re-check or doc update"

# the upgrade path, read from the upgrade fact's own sentence (fact_pages.upgrade_delay() first: the delay the sentence names)
MOBILITY = [("delay", "Upgradeable behind an enforced delay"),
            ("no_delay", "Upgradeable with no enforced delay"),
            ("unsettled", "Upgradeable; the delay is not settled by the records"),
            ("not_proxy", "Sampled contract not upgradeable (not a proxy, immutable or renounced)"),
            ("nd", "Upgrade path not in the published records")]
MOBILITY_LABEL = dict(MOBILITY)
ND_UPGRADE = "Upgrade path not in the published records"
_NOT_PROXY = re.compile(r"not a proxy|[Nn]on-proxy|empty EIP-1967|implementation slot is 0x0|^Not upgradeable|^Immutable")
_UPGRADEABLE = re.compile(r"^Upgradeable|upgradeAndCall")
# a sentence that leaves another path, mechanism or contract open: its not-a-proxy reading does not settle the upgrade path
_SCOPE_OPEN = re.compile(r"not assessed|unassessed|not verified|not established|not determined|not characteri[sz]ed", re.I)
NOT_PROXY_RULE = ("Sampled contract not upgradeable only when the record's upgradeability reading is determined and its sentence leaves "
                  "no other upgrade path, mechanism or contract not assessed, unassessed, not verified, not established, not determined "
                  "or not characterized; any other not-a-proxy reading counts as upgrade path not in the published records.")
DELAY_RULE = ("Upgradeable behind an enforced delay only when the sentence leaves no other upgrade path, mechanism or contract open (the "
              "same words); a named delay with another path open counts as upgradeable with the delay not settled by the records.")
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


def mobility(FP, text, state):
    """(class, seconds) of an upgrade fact (text: the scorecard factor's sentence, state: its factor state, "n" = not determined):
    delay (the sentence names a delay above zero and leaves no other path open), no_delay (it names none), nd (the path is not in
    the published records),
    not_proxy (a sampled contract is not a proxy, not upgradeable, immutable or renounced, the reading is determined and the sentence
    leaves no other path, mechanism or contract open; other contracts may differ), unsettled (upgradeable, and the sentence settles
    no single delay, or names one while another path stays open). A not-a-proxy sentence with an undetermined reading or an open
    scope (_SCOPE_OPEN) is nd, never not_proxy; a named delay with an open scope is unsettled, never delay (the other path may have
    none)."""
    d = FP.upgrade_delay(text)
    if d:
        return ("unsettled", None) if _SCOPE_OPEN.search(text) else ("delay", d)
    if d == 0:
        return "no_delay", 0
    if text == ND_UPGRADE:
        return "nd", None
    if _NOT_PROXY.search(text):
        return ("nd" if state == "n" or _SCOPE_OPEN.search(text) else "not_proxy"), None
    assert _UPGRADEABLE.search(text), f"an upgrade fact in no class: {text!r}"
    return "unsettled", None


def mobility_label(FP, key, seconds):
    return MOBILITY_LABEL[key] + (f" ({FP.say_dur(seconds)})" if key == "delay" else "")


def _cents(v):
    return int(decimal.Decimal(str(v)) * 100)


def day_long(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} {_MONTHS[d.month - 1]} {d.year}"


def usd_b(v):
    return f"{v / 1e9:.2f}B USD"


def usd(v):
    return f"{v:,.2f} USD"


def plural(n, one, many=None):
    return f"{n:,} {one if n == 1 else (many or one + 's')}"


def _json(*p):
    with open(os.path.join(*p), encoding="utf-8") as fh:
        return json.load(fh)


def load(H):
    """The held inputs: the frame, scorecards.json, the multisig-quorums snapshot (each as written)."""
    frame = _json(H.ROOT, *FRAME_REL)
    assert frame["schema"] == FRAME_SCHEMA and frame["briefSlug"] == SLUG_CP and frame["fetchedAtUtc"][:10] == DAY, "sampling frame"
    return frame, _json(H.DOCS, "api", "v1", "scorecards.json"), _json(H.ROOT, *H.MQ.REL)


def rows(H, idx, radar, frame, sc, mq):
    """The frame's rows in its order, each joined to its held record: status (scorecard grade, = the frame's preregistered status),
    the status reading (/protocols/<slug>.json), the record facts (fact_pages) and the snapshot's fewest signers and controllers."""
    FP = H.FP
    F = H.wave(idx, radar)["F"]
    cards = {c["slug"]: c for c in sc["protocols"]}
    subs = sc["deltaSubcategories"]
    snap = {p["slug"]: p for p in mq["protocols"]}
    out = []
    for i, r in enumerate(frame["selected30"], 1):
        slug = r["pactaSlug"]
        c, p = cards[slug], F[slug]
        doc = _json(H.DOCS, "protocols", f"{slug}.json")
        st = c["grade"]
        assert r["row"] == i and st == r["preregisteredStatus"] == doc["statusKey"] and st in STATUSES, (slug, st, r["preregisteredStatus"])
        # the frame rounds each figure to the cent on its own: Ethereum + Base is the combined figure to within one cent
        assert abs(_cents(r["ethTvlUsd"]) + _cents(r["baseTvlUsd"]) - _cents(r["ethPlusBaseTvlUsd"])) <= 1, slug
        key, secs = mobility(FP, p["upgrade"]["text"], p["upgrade"]["state"])
        s = snap.get(slug)
        if s:
            fw = s["fewestSigners"]
            assert p["quorum"]["kind"] == "listed" and (fw["threshold"], fw["ownersCount"]) == (p["quorum"]["k"], p["quorum"]["n"]), slug
            kinds = collections.Counter(x["controllerKind"] for x in s["controllers"])
            quorum = {"source": "multisig-quorums snapshot", "threshold": fw["threshold"], "ownersCount": fw["ownersCount"],
                      "text": f'{fw["threshold"]} of {fw["ownersCount"]}'}
            ctl = {"safeMultisig": kinds.get("safe_multisig", 0), "singleKey": kinds.get("single_key", 0)}
            assert sum(ctl.values()) == len(s["controllers"]), slug
        else:
            quorum = {"source": "record facts", "threshold": None, "ownersCount": None, "text": FP.q_cell(p)}
            ctl = None
        out.append({
            "row": r["row"],
            "defillama": {"rank": r["defillamaEthBaseRank"], "slug": r["defillamaSlug"], "name": r["defillamaName"],
                          "category": r["defillamaCategory"], "ethTvlUsd": r["ethTvlUsd"], "baseTvlUsd": r["baseTvlUsd"],
                          "ethPlusBaseTvlUsd": r["ethPlusBaseTvlUsd"]},
            "slug": slug, "name": c["name"], "page": f"{H.BASE_URL}/protocols/{slug}/", "json": f"{H.BASE_URL}/protocols/{slug}.json",
            "status": st, "statusWord": H.STATUS_WORD[st], "direction": STATUS_DIRECTION[st],
            "deltaSubcategory": c.get("deltaSubcategory"), "deltaSubcategoryLabel": subs[c["deltaSubcategory"]] if st == "delta" else None,
            "finding": None if st == "aligned" else c["finding"],
            "upgradePath": {"class": key, "label": mobility_label(FP, key, secs), "delaySeconds": secs, "fact": p["upgrade"]["text"],
                            "factState": p["upgrade"]["state"]},
            "fewestSigners": quorum,
            "sampledControllers": ctl,
            "timelock": {"kind": p["timelock"]["kind"], "seconds": p["timelock"].get("seconds"), "text": FP.tl_cell(p)},
            "statusRead": {"recordId": doc["statusRecordId"], "chain": doc["chain"], "pinnedBlock": doc["pinnedBlock"],
                           "blockHash": doc["blockHash"], "readMethod": doc["readMethod"], "readDate": doc["readDate"]},
        })
    return out


def tallies(H, frame, sc, mq, R):
    """Every figure the two pages print, from the rows, the catalogue and the snapshot."""
    FP = H.FP
    t = frame["totalsUsd"]
    for k in ("ethPlusBaseTvlUsd", "ethTvlUsd", "baseTvlUsd"):     # exact to the cent
        assert sum(_cents(r["defillama"][k]) for r in R) == _cents(t[k]), f"the frame's {k} is not its rows' sum"
    assert f'{t["ethPlusBaseTvlUsd"] / 1e9:.2f}' == f'{t["ethPlusBaseBillionsRounded2"]:.2f}'
    status = collections.Counter(r["status"] for r in R)
    fam_mob = collections.Counter(r["upgradePath"]["class"] for r in R)
    ups = [next(f for f in c["factors"] if f["key"] == "upgrade") for c in sc["protocols"]]
    cat_mob = collections.Counter(mobility(FP, f["value"], f["state"])[0] for f in ups)
    ctl = [x for p in mq["protocols"] for x in p["controllers"]]
    kinds = collections.Counter(x["controllerKind"] for x in ctl)
    k = mq["counts"]
    assert sum(cat_mob.values()) == len(sc["protocols"]) == k["indexedTotal"] and sum(fam_mob.values()) == len(R) == sum(status.values())
    assert set(kinds) <= {"safe_multisig", "single_key"} and len(mq["protocols"]) == k["determinedMinimums"]
    rank_cut = R[-1]["defillama"]["rank"]
    left = frame["higherRankedNotIn30"]
    assert all(x["defillamaEthBaseRank"] < rank_cut for x in left)
    assert sorted([r["defillama"]["rank"] for r in R] + [x["defillamaEthBaseRank"] for x in left]) == list(range(1, rank_cut + 1)), "ranks 1..cut"
    return {"rows": len(R), "status": {s: status.get(s, 0) for s in STATUSES}, "familyMobility": {m: fam_mob.get(m, 0) for m, _ in MOBILITY},
            "catalogMobility": {m: cat_mob.get(m, 0) for m, _ in MOBILITY}, "indexed": k["indexedTotal"],
            "determined": k["determinedMinimums"], "controllers": len(ctl), "safe": kinds.get("safe_multisig", 0),
            "singleKey": kinds.get("single_key", 0), "ownerLists": sum(x["observedOwners"] is not None for x in ctl),
            "docsCompared": k["docsCompared"], "docsDiffer": k["docsDiffer"], "snapshotDate": mq["snapshotDate"],
            "left": len(left), "rankCut": rank_cut, "frameDay": frame["fetchedAtUtc"][:10],
            "frameTime": frame["fetchedAtUtc"][:10] + " " + frame["fetchedAtUtc"][11:16] + " UTC"}


# ---- HTML -----------------------------------------------------------------------------------------------------------------------

def _table(H, cols, trs, caption, attr):
    """The site's list table (fact_pages._table): stacked below 640 px with each cell's label, soft breaks in long tokens."""
    FP = H.FP
    th = "".join(f'<th scope="col">{H.E(c)}</th>' for c in cols)
    body = "".join("<tr>" + "".join(f'<td data-label="{H.E(c)}">{FP._soft(v)}</td>' for c, v in zip(cols, r)) + "</tr>\n" for r in trs)
    return (f'<div class="tbl-wrap"><table class="stack w2-table" {attr}><caption class="sr-only">{H.E(caption)}</caption>'
            f'<thead><tr>{th}</tr></thead>\n<tbody>\n{body}</tbody></table></div>')


def _proto(H, r):
    return (f'<a href="../../protocols/{H.E(r["slug"])}/">{H.E(r["name"])}</a><br>'
            f'{H.E(usd_b(r["defillama"]["ethPlusBaseTvlUsd"]))} · DefiLlama: {H.E(r["defillama"]["name"])}')


def _status(H, r):
    st = r["status"]
    out = f'<span class="badge {H.STATUS_BADGE[st]}">{H.E(r["statusWord"])}</span> — {H.E(r["direction"])}'
    if r["deltaSubcategoryLabel"]:
        out += f'<br>{H.E(r["deltaSubcategoryLabel"])}'
    if r["finding"]:
        out += f'<br>{H.E(r["finding"])}'
    return out


def _read(H, r):
    s = r["statusRead"]
    return f'{H.E(H.CHAINS[s["chain"]][0])} <span class="num">#{s["pinnedBlock"]:,}</span> ({H.E(H.day_short(s["readDate"]))})'


def _signers(r):
    q = r["fewestSigners"]
    return f'{q["text"]} (snapshot)' if q["threshold"] else q["text"]


def _controllers(r):
    c, q = r["sampledControllers"], r["fewestSigners"]
    if c is None:
        return f'Not in the snapshot; fewest signers {q["text"]}'
    parts = ([plural(c["safeMultisig"], "Safe")] if c["safeMultisig"] else []) + ([plural(c["singleKey"], "single key", "single keys")] if c["singleKey"] else [])
    return (", ".join(parts) if parts else "No controller entry in the snapshot") + f'; fewest signers {q["text"]}'


def _shell(H, idx, slug, title, desc, crumb, content):
    reg = idx["onchain_anchoring"]["commitment_registry"]
    body = f"""<body>
{H.topbar("../../")}
<main id="main" class="memo-wrap">
<nav class="crumbs breadcrumb" aria-label="Breadcrumb"><a href="../../">Pacta</a><span aria-hidden="true">/</span><a href="../../protocols/">Protocols</a><span aria-hidden="true">/</span><span>{H.E(crumb)}</span></nav>
<article class="memo" data-research-brief="{H.E(slug)}">
{content}</article>
<div class="memo-foot"><span>Read-only on-chain analysis. Not investment advice. Errors are corrected under the <a href="../../disclosure/">disclosure policy</a>.</span><a href="{RECHECK_HREF}" data-recheck>{H.E(RECHECK_LABEL)}{H.ARR}</a></div>
</main>
{H.footer(H.coverage_line(idx), reg, "../../")}
</body></html>
"""
    return H.head(title, desc, f"{H.BASE_URL}/briefs/{slug}/", prefix="../../", og_title=title, og_type="article",
                  alt_json=f"../{slug}.json") + "\n" + body


def _self_check(H, T, mq_url):
    return ("<ul>"
            f'<li><a href="../../scan/">Free control-plane exposure scan</a>: paste any wallet, Safe or protocol on /scan/ (read-only).</li>'
            f'<li><a href="../../check/">Who controls this contract?</a> The upgrade admin, owner, Safe quorum and timelock delay of any '
            "address, read in your browser at one pinned block.</li>"
            f'<li><a href="../../control/multisig/">Fewest signers needed, every listed protocol</a>, and the dated snapshot behind it '
            f'(snapshotDate {H.E(T["snapshotDate"])}): <a href="{H.E(mq_url)}">{H.E(mq_url)}</a></li>'
            f'<li><a href="../../disclosure/">Disclosure and error-correction policy</a>: how a protocol replies and how a wrong row is corrected.</li>'
            f'<li><a href="{RECHECK_HREF}">Free doc-update and post-fix re-check queue</a>: a protocol that fixes its documents or its contracts '
            "asks for a new reading here; the result can still be Delta.</li>"
            "</ul>")


def title_cp(T):
    return (f"{T['rows']} Highest-Ranked Compared DeFi Protocol Families on Ethereum and Base: Published Control Plane vs Chain "
            f"({day_long(T['frameDay'])})")


def crumb_cp(T):
    d = dt.date.fromisoformat(T["frameDay"])
    return f"{T['rows']} compared protocol families brief ({d.day} {_MONTHS[d.month - 1][:3]} {d.year})"


def status_line(H, T):
    s = T["status"]
    return (f'{s["aligned"]} {H.STATUS_WORD["aligned"]}, {s["delta"]} {H.STATUS_WORD["delta"]}, {s["protective"]} {H.STATUS_WORD["protective"]} '
            f'(on-chain control stricter than documented), {s["unresolved"]} {H.STATUS_WORD["unresolved"]} = {T["rows"]}')


def page_cp(H, idx, frame, T, R, mq_url):
    t = frame["totalsUsd"]
    s = T["status"]
    title = title_cp(T)
    desc = (f"The {T['rows']} highest-ranked DeFi protocol families on Ethereum and Base by TVL (DefiLlama, {T['frameTime']}) that hold a "
            f"compared Pacta record, each read against its published documentation at a pinned block: {s['aligned']} Aligned, "
            f"{s['delta']} Delta, {s['protective']} Protective, {s['unresolved']} Unresolved.")
    kpi = lambda k, v, sub: f'<div class="kpi"><div class="k">{H.E(k)}</div><div class="v">{H.E(v)}</div><div class="s">{H.E(sub)}</div></div>'
    strip = ('<div class="meta-grid" data-brief-summary>'
             + kpi("Sampling frame", "DefiLlama", T["frameTime"])
             + kpi("Ethereum + Base TVL", usd_b(t["ethPlusBaseTvlUsd"]), usd(t["ethPlusBaseTvlUsd"]))
             + kpi("Rows", f"{T['rows']}", "one primary compared record per protocol family")
             + kpi("Held status", f"{s['aligned']} Aligned · {s['delta']} Delta", f"{s['protective']} Protective · {s['unresolved']} Unresolved")
             + "</div>")
    cols = ["#", "Protocol", "Status and direction", "Control-plane mobility", "Sampled quorum / delay", "Pinned block and read date"]
    trs = [[f'{r["row"]} (Rank {r["defillama"]["rank"]})', _proto(H, r), _status(H, r), H.E(r["upgradePath"]["label"]),
            f'Fewest signers: {H.E(_signers(r))}<br>Delay: {H.E(r["timelock"]["text"])}', _read(H, r)] for r in R]
    left_cols = ["DefiLlama rank", "Name", "Ethereum + Base TVL", "Why it is not a row"]
    left = [[f'{x["defillamaEthBaseRank"]}', H.E(x["defillamaName"]), H.E(usd_b(x["ethPlusBaseTvlUsd"])), H.E(x["reason"])]
            for x in frame["higherRankedNotIn30"]]
    content = f"""<header><h1>{H.E(title)}</h1>
<p class="lede" data-brief-question>One question, asked of each of the {T['rows']} rows: {H.E(QUESTION)}</p>
<p data-delta-note><b>{H.E(DELTA_NOTE)}</b></p>
<p data-pq-bridge>Post-quantum migration planning, such as the cryptographic inventories that {NIST_LINK} (<i>{H.E(NIST_IR_8547['title'])}</i>) starts from, depends on whether a protocol's contracts are immutable or upgradeable, and on who controls the upgrade path. The companion essay reads the same rows that way: <a href="../{SLUG_PQ}/">DeFi Post-Quantum Migration Readiness</a>.</p>
</header>
{strip}
<section class="memo-sec" id="rows"><h2>The {T['rows']} rows, by Ethereum + Base TVL</h2>
<p>Held status of the {T['rows']} rows: {H.E(status_line(H, T))}. Each status is the one on the protocol's own page, read at the block in the last column; the mobility, quorum and delay cells are the same facts the chain pages print.</p>
{_table(H, cols, trs, title, 'data-brief-rows')}
</section>
<section class="memo-sec" id="frame"><h2>How the {T['rows']} rows were chosen</h2>
<p>The rows are DefiLlama's non-CEX protocols ranked by combined Ethereum + Base TVL at {H.E(T['frameTime'])} (<code>https://api.llama.fi/protocols</code>; sha256 of the raw response <code>{H.E(frame['rawSourceSha256'])}</code>), with one primary compared Pacta record per protocol family. The frame was fixed before this page was built. Together the {T['rows']} rows hold {H.E(usd(t['ethPlusBaseTvlUsd']))} of Ethereum + Base TVL ({H.E(usd_b(t['ethPlusBaseTvlUsd']))}: {H.E(usd_b(t['ethTvlUsd']))} on Ethereum, {H.E(usd_b(t['baseTvlUsd']))} on Base). TVL is DefiLlama's figure at that minute; the status and every block are Pacta's.</p>
<p>The {T['left']} DefiLlama entries ranked above rank {T['rankCut']} that are not rows, and why:</p>
{_table(H, left_cols, left, "Higher-ranked DefiLlama entries that are not rows", 'data-brief-left-out')}
</section>
<section class="memo-sec" id="self-check"><h2>Check any row yourself, or reply</h2>
{_self_check(H, T, mq_url)}
</section>
"""
    return _shell(H, idx, SLUG_CP, title, desc, crumb_cp(T), content)


def page_pq(H, idx, frame, T, R, mq_url):
    t = frame["totalsUsd"]
    s = T["status"]
    desc = ("Which DeFi protocols on Ethereum and Base can upgrade signature and authority logic in place, and who holds the keys today: "
            f"upgrade paths, sampled Safe and single-key controllers and timelock delays across Pacta's indexed protocols and the "
            f"{T['rows']} compared protocol families of the control-plane brief, read from block-pinned records.")
    mob_rows = [[H.E(lbl), f"{T['familyMobility'][k]}", f"{T['catalogMobility'][k]}"] for k, lbl in MOBILITY]
    mob_rows.append(["Total", f"{T['rows']}", f"{T['indexed']}"])
    cols = ["Protocol", "Upgrade path", "Sampled controllers and quorum", "Timelock lead time", "Docs vs chain", "Pinned block"]
    trs = [[f'{r["row"]}. ' + _proto(H, r), H.E(r["upgradePath"]["label"]), H.E(_controllers(r)), H.E(r["timelock"]["text"]),
            f'<span class="badge {H.STATUS_BADGE[r["status"]]}">{H.E(r["statusWord"])}</span>', _read(H, r)] for r in R]
    nd_q = sum(r["sampledControllers"] is None for r in R)
    content = f"""<header><h1>{H.E(TITLE_PQ)}</h1>
<p class="lede">When post-quantum signature verification arrives on Ethereum and Base, two things decide how a DeFi protocol moves: whether its contracts can change their logic in place, and who signs that change. Pacta's block-pinned records answer the second question for many protocols today. This essay reads them for the {T['rows']} compared protocol families of the {T['rows']}-family control-plane brief (the highest-ranked DeFi protocol families by Ethereum + Base TVL that hold a compared Pacta record: {H.E(usd_b(t['ethPlusBaseTvlUsd']))}) and for the whole catalogue, and says where the records stop.</p>
</header>
<section class="memo-sec" id="inventory"><h2>Why cryptographic inventories start with contract upgradeability and signers</h2>
<p>Public-key migration roadmaps such as {NIST_LINK} (<i>{H.E(NIST_IR_8547['title'])}</i>, setting {H.E(NIST_IR_8547['milestones'])}) start with an inventory of where quantum-vulnerable signatures sit and how each system rotates its keys or its signature verifiers. On Ethereum and Base, accounts sign with <code>secp256k1</code> ECDSA, contracts check those signatures with <code>ecrecover</code>, and a contract can stand in as a signer through <code>EIP-1271</code>. For smart-contract positions, the inventory comes down to two on-chain questions at a pinned block: whether a protocol's contracts can upgrade their logic in place, and who holds the keys on that upgrade path today.</p>
<p>Nothing here predicts a date. The records below say how each protocol's control plane is wired at a pinned block.</p>
</section>
<section class="memo-sec" id="three-layers"><h2>Three layers, not one label: why a pass/fail quantum label misleads</h2>
<ol data-three-layers>
<li><b>Layer 1 — User wallets (<code>secp256k1</code> ECDSA).</b> Every externally owned account on Ethereum and Base signs with secp256k1 ECDSA. Moving those accounts needs network-level account abstraction or new signature precompiles; no single DeFi protocol controls how an L1 externally owned account signs.</li>
<li><b>Layer 2 — Contract upgradeability vs ossification.</b> An immutable core contract, or an immutable signature verifier (<code>ecrecover</code>, <code>EIP-712</code> permit), cannot swap its logic in place: moving means deploying new contracts and moving user liquidity. Upgradeable proxies (<code>TransparentUpgradeableProxy</code>, <code>UUPS</code>, <code>BeaconProxy</code>) can upgrade their logic in place, subject to whoever controls the upgrade path.</li>
<li><b>Layer 3 — Control-plane signers (where Pacta's dataset sits).</b> Who controls the upgrade path today, and can those controllers adopt post-quantum signers early? Of Pacta's {T['indexed']} indexed protocols, {T['determined']} have a determined signer minimum, and the snapshot dated {H.E(T['snapshotDate'])} samples {T['controllers']} controllers behind them: {T['safe']} are Safe (Gnosis Safe) multisigs and {T['singleKey']} are single externally owned keys (1 of 1). A Safe can take a contract as an owner and accept that owner's signature through EIP-1271 (Safe's <code>ISignatureValidator</code>), so a multisig control plane can move to post-quantum signer verification once an on-chain verifier contract is deployed, without a new Safe address. A transaction guard can add checks to the transactions the owners sign; transactions an enabled module sends do not pass that guard (newer Safe versions add a separate module guard for them). Pacta's records do not read which guards or modules a Safe has installed. A single externally owned key cannot move that way: its holder first has to transfer the ownership or the role.</li>
</ol>
<p>None of the three layers gives a pass or a fail on its own. An upgradeable core held by one key and an immutable core no key can change are different migration problems; a single quantum label hides which one a protocol has.</p>
</section>
<section class="memo-sec" id="data"><h2>What on-chain data shows across all {T['indexed']} indexed protocols and the {T['rows']} compared protocol families ({H.E(usd_b(t['ethPlusBaseTvlUsd']))})</h2>
<p>Every figure below is read when the site is built from Pacta's held files: the scorecards, each protocol's record, the dated multisig-quorums snapshot (snapshotDate {H.E(T['snapshotDate'])}) and the pinned sampling frame of the <a href="../{SLUG_CP}/">{T['rows']}-family control-plane brief</a> (DefiLlama, {H.E(T['frameTime'])}).</p>
<h3>Upgrade path, as the records read it</h3>
<p>Each protocol's upgrade fact, sorted into one class by its own sentence. A sampled contract that is not a proxy says nothing about the protocol's other contracts, so a record counts as not upgradeable only when its upgradeability reading is determined and its sentence leaves no other path, mechanism or contract unassessed; an empty EIP-1967 slot read with other paths left open counts as an upgrade path not in the published records. Likewise a named delay counts as an enforced delay only when no other upgrade path is left undetermined; otherwise the delay is not settled.</p>
{_table(H, ["Upgrade path", f"{T['rows']} compared families", f"All {T['indexed']} indexed"], mob_rows, "Upgrade-path classes", 'data-pq-mobility')}
<h3>Who holds the keys</h3>
<p>The snapshot samples {T['controllers']} controllers behind the {T['determined']} rows with a determined signer minimum: {T['safe']} Safe multisigs and {T['singleKey']} single keys; {T['ownerLists']} of them carry their owner list. {nd_q} of the {T['rows']} rows are not in the snapshot: their records settle no signer minimum.</p>
<h3>Documentation first, rotation second</h3>
<p>A key rotation starts from the documented list of who holds which key. In the snapshot, {T['docsDiffer']} of the {T['docsCompared']} rows whose documentation Pacta compared show a Delta between the published documentation and the deployed chain state, and so do {s['delta']} of the {T['rows']} rows. {H.E(DELTA_NOTE)}</p>
<h3>Upgrade and signer mobility across the {T['rows']} compared protocol families</h3>
{_table(H, cols, trs, f"Upgrade and signer mobility across the {T['rows']} compared protocol families", 'data-pq-rows')}
</section>
<section class="memo-sec" id="check"><h2>Check any protocol or download the full dataset (free, no key)</h2>
<ul>
<li><a href="../../scan/">Pre-flight check of any wallet, Safe or protocol</a> on /scan/ (free, read-only), or <a href="../../check/">who controls this contract?</a> for one address.</li>
<li>The dated multisig-quorums snapshot (snapshotDate {H.E(T['snapshotDate'])}): <a href="{H.E(mq_url)}">{H.E(mq_url)}</a>, and the page it comes from: <a href="../../control/multisig/">fewest signers needed, every listed protocol</a>.</li>
<li><a href="../{SLUG_CP}/">The {T['rows']}-family control-plane brief</a>: the same rows, status by status, with the frame and the entries left out.</li>
<li><a href="../../disclosure/">Disclosure and error-correction policy</a>.</li>
<li><a href="{RECHECK_HREF}">Free doc-update and post-fix re-check queue</a>.</li>
</ul>
<p>What this essay does not claim: no quantum readiness label for any protocol, no date for post-quantum signatures on Ethereum or Base, and no reading of contracts the records did not sample. Status words compare documentation with the chain; they are not a security rating.</p>
</section>
"""
    return _shell(H, idx, SLUG_PQ, TITLE_PQ, desc, CRUMB_PQ, content)


# ---- JSON -----------------------------------------------------------------------------------------------------------------------

def doc_cp(H, frame, T, R, mq_url):
    return {"schema": SCHEMA_CP, "slug": SLUG_CP, "title": title_cp(T), "page": f"{H.BASE_URL}/briefs/{SLUG_CP}/",
            "companion": f"{H.BASE_URL}/briefs/{SLUG_PQ}/", "briefDate": T["frameDay"], "question": QUESTION, "deltaNote": DELTA_NOTE,
            "samplingFrame": {"schema": frame["schema"], "source": frame["source"], "fetchedAtUtc": frame["fetchedAtUtc"],
                              "rawSourceSha256": frame["rawSourceSha256"], "preregistrationSha12": frame["preregistrationSha12"],
                              "rule": "DefiLlama non-CEX protocols ranked by combined Ethereum + Base TVL; one primary compared Pacta record per protocol family"},
            "totalsUsd": frame["totalsUsd"], "statusCounts": {**T["status"], "total": T["rows"]},
            "rows": R, "higherRankedNotIn30": frame["higherRankedNotIn30"],
            "selfCheck": {"scan": f"{H.BASE_URL}/scan/", "multisigList": f"{H.BASE_URL}/control/multisig/", "multisigSnapshot": mq_url,
                          "multisigSnapshotDate": T["snapshotDate"], "disclosure": f"{H.BASE_URL}/disclosure/",
                          "recheck": f"{H.BASE_URL}/request/?tier=community"}}


def doc_pq(H, frame, T, R, mq_url):
    keep = ("row", "slug", "name", "page", "status", "statusWord", "upgradePath", "fewestSigners", "sampledControllers", "timelock", "statusRead")
    return {"schema": SCHEMA_PQ, "slug": SLUG_PQ, "title": TITLE_PQ, "page": f"{H.BASE_URL}/briefs/{SLUG_PQ}/",
            "companion": f"{H.BASE_URL}/briefs/{SLUG_CP}/", "briefDate": T["frameDay"], "outsideContext": NIST_IR_8547,
            "mobilityClasses": [{"class": k, "label": lbl} for k, lbl in MOBILITY], "notProxyRule": NOT_PROXY_RULE, "delayRule": DELAY_RULE,
            "catalog": {"indexedTotal": T["indexed"], "upgradePath": T["catalogMobility"],
                        "multisigQuorumsSnapshot": {"url": mq_url, "snapshotDate": T["snapshotDate"], "determinedMinimums": T["determined"],
                                                    "sampledControllers": T["controllers"], "safeMultisig": T["safe"], "singleKey": T["singleKey"],
                                                    "ownerLists": T["ownerLists"], "docsCompared": T["docsCompared"], "docsDiffer": T["docsDiffer"]}},
            "comparedFamilies": {"rows": T["rows"], "ethPlusBaseTvlUsd": frame["totalsUsd"]["ethPlusBaseTvlUsd"], "upgradePath": T["familyMobility"],
                    "statusCounts": {**T["status"], "total": T["rows"]},
                    "notInSnapshot": sum(r["sampledControllers"] is None for r in R),
                    "rows": [{**{k: r[k] for k in keep}, "ethPlusBaseTvlUsd": r["defillama"]["ethPlusBaseTvlUsd"]} for r in R]},
            "notClaimed": ["no quantum readiness label for any protocol", "no date for post-quantum signatures on Ethereum or Base",
                           "no reading of contracts the records did not sample"]}


def dumps(doc):
    return json.dumps(doc, indent=1, ensure_ascii=False) + "\n"


def build(H, idx, radar):
    """{path under docs/: text} for the two pages and their JSON twins."""
    frame, sc, mq = load(H)
    mq_url = H.MQ.canonical_url(H)
    assert mq_url == H.FP.MQ_SNAPSHOT_URL, mq_url
    R = rows(H, idx, radar, frame, sc, mq)
    T = tallies(H, frame, sc, mq, R)
    out = {f"briefs/{SLUG_CP}/index.html": page_cp(H, idx, frame, T, R, mq_url),
           f"briefs/{SLUG_CP}.json": dumps(doc_cp(H, frame, T, R, mq_url)),
           f"briefs/{SLUG_PQ}/index.html": page_pq(H, idx, frame, T, R, mq_url),
           f"briefs/{SLUG_PQ}.json": dumps(doc_pq(H, frame, T, R, mq_url))}
    for rel, text in out.items():
        assert "$" not in text, f"{rel}: a dollar sign"
        assert "/v1/scan/" not in text, f"{rel}: a live scan call"
        bad = H.FP.banned(re.sub(r"<[^>]+>", " ", text)) if rel.endswith(".html") else H.FP.banned(text)
        assert not bad, (rel, bad)
    return out


def write(H, idx, radar, w):
    for rel, text in build(H, idx, radar).items():
        w(rel, text)


def llms_lines(base, md):
    """The "Research briefs (block-pinned)" section of llms.txt (md: markdown links) and llms-full.txt (plain addresses)."""
    link = (lambda u: f"[{u}]({u})") if md else (lambda u: u)
    cp, pq = f"{base}/briefs/{SLUG_CP}/", f"{base}/briefs/{SLUG_PQ}/"
    return ["## Research briefs (block-pinned)",
            f"- {link(cp)}: the highest-ranked DeFi protocol families on Ethereum and Base by TVL that hold a compared Pacta record "
            "(DefiLlama, pinned sampling frame; one row per family), each with its "
            "held docs-vs-chain status, the block it was read at, its upgrade path, fewest signers and timelock delay; the higher-ranked "
            f"entries left out, with the reason. JSON: {link(cp[:-1] + '.json')} (schema `{SCHEMA_CP}`).",
            f"- {link(pq)}: DeFi post-quantum migration readiness: which of those protocols can upgrade in place and who holds the keys "
            "today (upgrade paths, sampled Safe and single-key controllers); no pass/fail label. "
            f"JSON: {link(pq[:-1] + '.json')} (schema `{SCHEMA_PQ}`)."]
