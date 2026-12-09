"""Offline test of the multisig-quorums snapshot (tools/build_multisig_quorums_snapshot.py; 0 network calls).

6 Dec 2026: data/snapshots/multisig-quorums.json holds every protocol /control/multisig/ lists, organised by protocol, as one dated
static file; the API host answers it from memory (GET https://api.pacta.wtf/v1/snapshots/multisig-quorums, pacta-core
scripts/sync-multisig-quorums-snapshot.py). Checked here:

1. the file sits outside docs/ (no copy is published as a static file) and is byte-for-byte what the build makes now;
2. its shape: the keys in their order, the schema, version = snapshotDate + ".1", the three addresses;
3. it reconciles with the built page: one entry per row (slug A-Z) with the row's fewest signers and block, the first-line counts
   (191 with a determined minimum + 1 token vote + 132 not determined = 324 on the base data) and the "Newest reading" date the
   description names; snapshotDate is the UTC day of the newest block the snapshot prints (rows, controllers and comparisons), on or
   after the page's "Newest reading" (2026-12-04 and 2026-12-03 on the base data);
4. the documentation part: closed states, diffFlag = differ = a Delta, the counts are the entries';
5. the controllers: closed kinds, lowercase addresses, every one found in a pinned file (controller facts, controller chains or a
   current record): no address is made up; an owner list only from the controller facts; the records' Safe kinds and safe_quorum
   shapes ("multisig_safe", "safe", "Safe k-of-n (vX)"; "k-of-n", "k of n", {"threshold", "owners"}), a record that read the Safe
   itself, and a newer record read of a Safe's quorum over an older controller fact;
6. no rating, price or schedule word ("nightly", "every night", "calendar", "first tuesday", "scheduled", "sends written notice",
   "safe", "unsafe", "verified", "trusted", "secure", "risky", a dollar sign; "Safe", the multisig contract, is allowed) in the
   snapshot's words, the page sentence, the llms lines or the route's OpenAPI summaries and descriptions; a record's words that carry one are left out
   (13 summaries, 5 surface titles on the base data) while the record ids stay; and in the description, the page sentence, the llms
   lines and the OpenAPI texts no promise to regenerate the snapshot ("regenerates", "whenever") and no row count ("all 191 rows"):
   pacta.wtf and the API host are deployed apart;
7. the pointers: the head alternate and the one sentence on /control/multisig/, one line in llms.txt, /llms/ and llms-full.txt, the
   route in both copies of openapi.json, the one line at the end of the links block of every record page whose status is not
   Observed (fact_pages.MQ_POINTER; 223 on the base data), and the two research briefs and their JSON twins (tools/
   research_briefs.py); no other page names it;
8. frozen through 16 Dec 2026: the homepage, /disclosure/, /pricing/, /for-protocols/, /methodology/, every other page for
   assistants and page by kind, and the top navigation and footer of /control/multisig/, /llms/ and /request/ are byte-for-byte those
   of the build at a8a53554 (sha256 pins); /request/ is byte-for-byte that build's page outside the body of its "Reports from
   outside" table, whose rows are that build's rows byte-for-byte, newest first (submitted day, then checked day, then the later JSON
   entry on top). The 101 Observed record pages and all 324 record JSON files are byte-for-byte those of the build at 46c92b32; the
   223 other record pages are that build's pages with the one pointer line added at the end of their links block, nothing else
   (no head alternate added).

    python3 -m pytest tools/test_multisig_quorums_snapshot.py   (or: python3 tools/test_multisig_quorums_snapshot.py)
"""
import collections
import glob
import hashlib
import html
import json
import os
import re
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.join(HERE, "..")
DOCS = os.path.join(ROOT, "docs")

import build_multisig_quorums_snapshot as MQ  # noqa: E402
import build_site as BS  # noqa: E402
import fact_pages as FP  # noqa: E402

URL = "https://api.pacta.wtf/v1/snapshots/multisig-quorums"
# the base data (a8a53554): moves with a catalog update (re-pin with the page). date: snapshotDate (the newest printed block: 3F's
# REPAYER Safe read at Ethereum #26,558,245); fewest_date: the page's "Newest reading" (the newest fewest-signers block)
EXPECTED = {"rows": 191, "governor": 1, "nd": 132, "total": 324, "date": "2026-12-04", "fewest_date": "2026-12-03", "controllers": 202,
            "with_owners": 117, "without_controller": 50, "newer_record_reads": 1, "summaries_left_out": 13, "surfaces_left_out": 5}
DESCRIPTION = ("A dated static snapshot of the rows of https://pacta.wtf/control/multisig/ as of snapshotDate, organised by protocol: for each, "
               "the fewest signers needed on any sampled control (a single key counts as 1 of 1) with the record and block it was read in, the "
               "sampled multisig and single-key controllers from pinned block reads, and how the protocol's documentation compares with the "
               "chain. Built from Pacta's pinned repository data as of this Worker deploy (version and snapshotDate in the response); "
               "snapshotDate is the UTC day of the newest block read in this snapshot (the fewest-signers column on /control/multisig/ has "
               "newest reading {fewest_day}). It holds no live RPC read and no on-demand batch comparison of addresses.")
SENTENCE = ('<p>A dated, machine-readable snapshot of this list, organised by protocol as of its <code>snapshotDate</code>, is at '
            '<code>GET https://api.pacta.wtf/v1/snapshots/multisig-quorums</code>.</p>')
LLMS_LINE = ('schema `pacta.multisig_quorums_snapshot_answer.v1`; free, keyless GET: a dated static snapshot of the list "Protocols by the '
             'fewest signers needed on any control" (Guides and lists), organised by protocol as of its snapshotDate (the fewest signers '
             'needed on any sampled control, the sampled multisig and single-key controllers with their blocks, and how the documentation '
             'compares with the chain); ?protocol=<slug> returns one protocol. Built from Pacta\'s pinned repository data as of the current '
             'Worker deploy (version and snapshotDate in the response); no live RPC read and no batch comparison of addresses.')
# no promise to regenerate the snapshot and no row count in its prose (pacta.wtf and the API host are deployed apart)
NEVER = re.compile(r"regenerates|whenever|\ball \d+ rows\b")
TOP = ["schema", "version", "snapshotDate", "canonicalUrl", "methodologyUrl", "disclosureUrl", "description", "counts", "protocols"]
COUNTS = ["indexedTotal", "determinedMinimums", "tokenGovernor", "notDetermined", "docsCompared", "docsDiffer", "docsStricterOnChain",
          "docsAgree", "docsUncompared", "docsDiffNotDetermined"]
ENTRY = ["slug", "name", "chains", "status", "recordUrl", "recordJsonUrl", "fewestSigners", "controllers", "documentation"]
FEWEST = ["threshold", "ownersCount", "canonical", "text", "chain", "blockNumber", "blockDateUtc", "recordId", "surface"]
CTL = ["chain", "targetContract", "controllerAddress", "controllerKind", "observedThreshold", "observedOwnersCount", "observedOwners", "blockNumber"]
DOC = ["comparisonState", "diffFlag", "documentedSummary", "observedSummary", "comparisonRecordId", "comparisonBlockNumber"]
STATES = {"agree", "differ", "chain_stricter", "uncompared", "not_determined"}
# the words, written out here on their own (not MQ.TERMS): a word is not part of a longer word or identifier (letters, digits, "_")
WORDS = ["nightly", "every night", "calendar", "first tuesday", "scheduled", "sends written notice", "safe", "unsafe", "verified",
         "trusted", "secure", "risky"]
WORD_RE = re.compile(r"(?<![A-Za-z0-9_])(?:" + "|".join(re.escape(w) for w in WORDS) + r")(?![A-Za-z0-9_])|\$", re.I)
ID_KEYS = {"slug", "recordId", "comparisonRecordId", "recordUrl", "recordJsonUrl", "canonicalUrl", "methodologyUrl", "disclosureUrl"}
ID_SHAPE = re.compile(r"^(?:https://[a-z0-9.]+(?:/[a-z0-9-]+)*(?:/|\.json)?|[a-z0-9]+(?:-[a-z0-9]+)*)$")
ADDR = re.compile(r"^0x[0-9a-f]{40}$")
# frozen through 16 Dec 2026 (sha256 of the build at a8a53554): sha256 over "<path under docs/>\0<sha256 of the file>\n", paths sorted
FROZEN_PAGES = ["index.html", "disclosure/index.html", "pricing/index.html", "for-protocols/index.html", "methodology/index.html"]
FROZEN_PAGES_SHA256 = "9a0cf03eec56638564e1a74138ecf5db09fa8c9e56c7dccf98643c105b25b659"     # the 5 + the 19 other pages for assistants / by kind
# /request/ at a8a53554: the page with the body of its "Reports from outside" table taken out (UTF-8), and the table's rows (each
# <tr data-rr="...">...</tr>) sorted as strings and joined with "\n"
RR_TBODY_RE = r'<table class="tbl rr-tbl" data-request-resolutions>.*?<tbody>(.*?)</tbody></table>'
RR_ROW_RE = r'<tr data-rr="([^"]+)">.*?</tr>'
REQUEST_OUTSIDE_ROWS_SHA256 = "9561db5827cf10ceec84474898970f775be901abdb46930ae0c170e66def4415"
REQUEST_ROWS_SHA256 = "aa165b4a1f98e7fc4f7a71eb3bb22c3d5137057fa9748a8e930c717774128f8e"
# 7 Dec 2026: three report rows join the table (two reports of 1 December 2026 and Concrete's follow-up of 7 December 2026); the seven
# rows above stay byte for byte, and the three new rows are pinned on their own (sorted the same way)
REQUEST_ROWS_DEC07 = {"REQ-2026-1912b1db", "REQ-2026-d0e12473", "REQ-2026-7b41114e"}
REQUEST_ROWS_DEC07_SHA256 = "c74d66a92ce4abb37662526b27d4adf386606796cba71f75f035ac245ba341f8"
# 9 Dec 2026: REQ-2026-401647eb (StableHodl, a report from outside of 9 December 2026) joins the table; the ten rows above stay as
# pinned, and the new row has its own pin
REQUEST_ROWS_DEC09 = {"REQ-2026-401647eb"}
REQUEST_ROW_401647EB_SHA256 = "bb932e5f1bf9af70638746091c21dfcce87f034d80c901353ef588f1cf8e6d51"
# 9 Dec 2026: StableHodl's RPC-pinned record is read again at finalized Ethereum block 26,590,521 (StableHodl stays Observed). Three of
# the 24 pages above print StableHodl's newest block or the day of the newest reading it is: /chains/ethereum/ (its row's "Newest block"
# cell and the "Newest reading" date), /kinds/ (the "Changed" date) and /kinds/yield-strategies/ (its row's cell and both dates). With
# those cells put back, each exactly as often as it stands, the 24 pages are the a8a53554 build byte for byte; as built they have
# their own pin
_DEC09_DATE = lambda attr, n: (re.compile(rb'<time datetime="2026-12-09" ' + attr + rb'>2026-12-09</time>'),
                               lambda m: b'<time datetime="2026-12-04" ' + attr + b'>2026-12-04</time>', n)
_DEC09_BLOCK = (re.compile(rb'Ethereum <span class="num">#26,590,521</span>'), lambda m: b'Ethereum <span class="num">#26,466,974</span>', 1)
# 9 Dec 2026, later: StableHodl's Upgradeability cell on the same two row pages says what the record read again shows (a scoped label
# override); put back the same way
_DEC09_UPGRADE = (re.compile(rb'<td data-label="Upgradeability">Upgradeable; one Admin-wallet call \(ADMIN_ROLE\), no queued step at block 26,590,521 \(off-chain MPC unverifiable on chain\)</td>'), lambda m: b'<td data-label="Upgradeability">Upgradeable; the delay gating the upgrade path is not in the published records</td>', 1)
FROZEN_DEC09_BACK = {"chains/ethereum/index.html": [_DEC09_DATE(b"data-change-date", 1), _DEC09_BLOCK, _DEC09_UPGRADE],
                     "kinds/index.html": [_DEC09_DATE(b"data-change-date", 1)],
                     "kinds/yield-strategies/index.html": [_DEC09_DATE(b"data-reading-date", 1), _DEC09_DATE(b"data-change-date", 1), _DEC09_BLOCK,
                                                           _DEC09_UPGRADE]}
# 9 Dec 2026, later: /v1/requests/resolutions answers POST, so app.src.js moves and with it the app.js ?v= stamp of every page
# (5cd2998d -> 2e66861f); put back once on each of the 24 pages that load it (/pricing/ loads no app.js). /request/ outside its table body also puts back its confirmation box
# (the on-page link, then the POST call and its JSON body as text: no link to the API) and its one new CSS rule
_DEC09_STAMP = (re.compile(rb'app\.js\?v=2e66861f'), lambda m: b'app.js?v=5cd2998d', 1)
REQUEST_DEC09_POST_BACK = [_DEC09_STAMP, (re.compile(rb'#req-done \[data-req-body\]\{overflow-wrap:anywhere\}'), lambda m: b'', 1),
                           (re.compile(re.escape('href="#resolutions">/request/#resolutions</a>. Through the API: <code data-req-res>POST https://api.pacta.wtf/v1/requests/resolutions</code> with the JSON body <code data-req-body>{"request_id":"&lt;id&gt;"}</code>. For'.encode())), lambda m: 'href="#resolutions">/request/#resolutions</a> or <a data-req-res href="https://api.pacta.wtf/v1/requests/resolutions">https://api.pacta.wtf/v1/requests/resolutions?request_id=&lt;id&gt;</a>; for'.encode(), 1)]
FROZEN_PAGES_DEC09_SHA256 = "49eb9564f7e359ff226b84c5064c6682a509ce7c81f04b9c7bff3117b5c48d84"
# 9 Dec 2026: StableHodl's page and record JSON (Observed, so among the files of OBSERVED_RECORDS_SHA256): (sha256 at 46c92b32, as built).
# With the earlier sha256 in their place, the 101 + 324 files are the ones pinned
OBSERVED_DEC09 = {"protocols/stablehodl/index.html": ("a735787d8bf299b2ea5bfc6392081fa5e880fb2c58eb447e54a9175c28abddf5",
                                                      "faebb8afe46494f04986847aef5908e508d648368d07d6a35331374d88354d50"),
                  "protocols/stablehodl.json": ("775911feeecb5cd808b8781799d19112226754d4ec5334d212ad924aa2cafc34",
                                                "b05ecd0e027ac76c997c99fcc8b45c4ba9bd5f988b3280d2e782de0f5d0a6aa9")}
# the record files at 46c92b32 (the same digest): the 101 Observed record pages + all 324 record JSON files; the 223 other record
# pages with the pointer line taken out (they hold it once, at the end of their links block)
OBSERVED_RECORDS_SHA256 = "e4182afa6f350ffe2b0d6860490a9da77e26e53f85bc8b3fa371de3370d54917"
COMPARED_PAGES_SHA256 = "108d9cd74d13c10c5b19396af1e6be3cc5f3bc49ab6dc670e22cf1b4f79f5e34"
# 7 Dec 2026: Concrete's page appends the clarification of 7 December 2026 (REQ-2026-7b41114e) at the end of four paragraphs (its scope,
# printed twice, its documented reference and its on-chain observation); with those four appended texts taken out it is the 46c92b32
# page byte for byte, so it joins the 223 that way
CONCRETE_DEC07_RE = re.compile(rb" (?:Clarified|Re-read) on 7 December 2026(?:(?!</p>).)*", re.S)
CONCRETE_DEC07_SHA256 = "6f3fefc94e297fda7be285ede27f0584dd5931420ef4c8a2e6eca73d3eca8139"   # the page, the pointer line taken out
# 7 Dec 2026, later: two passages of Concrete's answer and of its appended texts are reworded (the census of the Safe's nonces; a
# newly registered implementation waits 24 hours only ordinarily). With the earlier wording put back, each passage exactly as often
# as it stands, REQ-2026-7b41114e's row and Concrete's page are the ones pinned above byte for byte; the reworded ones have own pins
_ADDR = rb'((?:<span class="[a-z-]+">)?0x[0-9a-fA-F]{40}(?:</span>)?|0x[0-9a-fA-F]{8}\xe2\x80\xa6[0-9a-fA-F]{4})'
_CENSUS = (rb"nonce\(\) is 112\. Of 105 saved execTransaction calldata records reconstructed, 103 ECDSA signatures recover " + _ADDR
           + rb"; two v=1 approved-hash/sender-authorization entries encode " + _ADDR + rb" and " + _ADDR + rb"(, which is not a current owner|"
           rb" \(not a current owner\))\. Six additional entries described by the producer as DelegationManager routes lack matching sealed "
           rb"transaction inputs/receipts, and one nonce is unattributed; this is not a receipt-level execution census\.")
REWORDED_ROW = [
    (re.compile(_CENSUS), lambda m: b"nonce() is 112; of 105 execTransaction calls reconstructed, 103 carry an ECDSA signature that recovers "
     + m.group(1) + b" and 2 are on-chain approvals (v = 1) by " + m.group(2) + b" and by " + m.group(3) + m.group(4)
     + b"; 6 executions routed through a DelegationManager contract were not reconstructed and 1 nonce is not attributed, so this is not "
     b"a count of all 112.", 1),
    (re.compile(rb"ordinarily gates any newly registered implementation, unless that 2-of-3 Safe, the timelock admin, invokes its immediate "
                rb"override\."), lambda m: b"gates any newly registered implementation.", 1)]
REWORDED_PAGE = [
    (re.compile(_CENSUS), lambda m: b"nonce() is 112: of 105 execTransaction calls reconstructed, 103 carry an ECDSA signature that recovers "
     + m.group(1) + b" and 2 are on-chain approvals (v = 1), by " + m.group(2) + b" and by " + m.group(3) + m.group(4)
     + b"; 6 executions routed through a DelegationManager contract were not reconstructed and 1 nonce is not attributed.", 1),
    (re.compile(rb"therefore ordinarily waits 24 hours unless the separate 2-of-3 timelock admin invokes its immediate override; while it "
                rb"waits it is open to cancellation, and"), lambda m: b"therefore waits out the 24h delay, open to cancellation, and", 2)]
REQUEST_ROW_7B41114E_SHA256 = "7f825c8c8aa359466b38fd417edf3ab49d8fcba0a448cfbbf315b003668ff70c"
CONCRETE_DEC07_REWORDED_SHA256 = "49c9924eece99824ecedbc3c90108d551ffbde5639bf10d3e2efd905afd5213f"   # the page, the pointer line taken out


def put_back(b, pairs):
    """The earlier wording put back: each pattern must match exactly as often as given."""
    for rx, repl, n in pairs:
        b, k = rx.subn(repl, b)
        if k != n:
            raise AssertionError(f"{rx.pattern[:60]!r}: {k} matches, not {n}")
    return b


def unstamp(rel, b):
    """9 Dec 2026, later: an HTML page with the app.js ?v= stamp put back (exactly once); a JSON file is read as it is"""
    return put_back(b, [_DEC09_STAMP]) if rel.endswith(".html") else b
NAV_RE = r'<nav data-slot="navigation-menu" class="nav" aria-label="Primary">.*?</nav>'
CHROME = {("control", "multisig", "index.html"): ("1df4698179ebbf5a630409e3dcf7ab1956867a3640c443531fd14e51638552c2",
                                                   "8ec248b26c3a0802c0fef578dc8b843cae952c6b7c4a4510df9e1613f9d3969a"),
          ("llms", "index.html"): ("8a3c295335ccce0b890b84fb9cc5f54cb9e4778462fa65bd1e391010d26000fe",
                                   "49cd648a94b5b134cc8a5816c493523f88f354a8a770f8389bdf02934b02895c"),
          ("request", "index.html"): ("8a3c295335ccce0b890b84fb9cc5f54cb9e4778462fa65bd1e391010d26000fe",
                                      "49cd648a94b5b134cc8a5816c493523f88f354a8a770f8389bdf02934b02895c")}


def read(*p, mode="r"):
    with open(os.path.join(DOCS, *p), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()


def words(text):
    """WORD_RE hits in text; "Safe" with a capital S (the multisig contract) is not one."""
    return [m.group(0) for m in WORD_RE.finditer(text or "") if m.group(0) != "Safe"]


def strings(v, where=""):
    if isinstance(v, str):
        yield where, v
    elif isinstance(v, dict):
        for k, x in v.items():
            yield f"{where}.{k}#key", k                     # a key is always read as words
            yield from strings(x, f"{where}.{k}")
    elif isinstance(v, list):
        for i, x in enumerate(v):
            yield from strings(x, f"{where}[{i}]")


def prose(doc):
    return [(w, t) for w, t in strings(doc) if not (w.rsplit(".", 1)[-1] in ID_KEYS and ID_SHAPE.match(t))]


def digest_back(rels, back):
    """digest() of the files with the pairs of back[<path>] put back into the file at <path> (put_back: exact counts)"""
    return hashlib.sha256("".join(f"{r}\0{hashlib.sha256(put_back(read(*r.split('/'), mode='rb'), back.get(r, []))).hexdigest()}\n"
                                  for r in sorted(rels)).encode()).hexdigest()


def digest(rels, strip=b""):
    return hashlib.sha256("".join(f"{r}\0{hashlib.sha256(read(*r.split('/'), mode='rb').replace(strip, b'') if strip else read(*r.split('/'), mode='rb')).hexdigest()}\n"
                                  for r in sorted(rels)).encode()).hexdigest()


def statuses():
    with open(os.path.join(DOCS, "api", "v1", "scorecards.json"), encoding="utf-8") as f:
        return {c["slug"]: c["grade"] for c in json.load(f)["protocols"]}


class Snapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = os.path.join(ROOT, *MQ.REL)
        with open(cls.path, encoding="utf-8") as f:
            cls.text = f.read()
        cls.doc = json.loads(cls.text)
        cls.P = cls.doc["protocols"]
        cls.idx, cls.radar = BS.load()
        cls.wv = BS.wave(cls.idx, cls.radar)
        cls.page = read("control", "multisig", "index.html")

    def test_outside_docs_and_in_step_with_the_build(self):
        self.assertEqual(os.path.relpath(self.path, ROOT).split(os.sep), ["data", "snapshots", "multisig-quorums.json"])
        self.assertEqual(glob.glob(os.path.join(DOCS, "**", "multisig-quorums*"), recursive=True), [], "no static copy under docs/")
        again = MQ.render(MQ.snapshot(BS, self.idx, self.radar, BS.site_protocols(self.idx), self.wv))
        self.assertEqual(again, self.text, "the file is what the build makes")
        self.assertEqual(again, MQ.render(json.loads(again)), "stable rendering")
        src = open(os.path.join(HERE, "build_multisig_quorums_snapshot.py"), encoding="utf-8").read()
        self.assertIsNone(re.search(r"date\.today\(|datetime\.now\(|datetime\.utcnow\(|time\.time\(|urllib|requests\.|socket", src), "no clock, no network")

    def test_shape(self):
        d = self.doc
        self.assertEqual(list(d), TOP)
        self.assertEqual(list(d["counts"]), COUNTS)
        self.assertEqual([d["schema"], d["canonicalUrl"], d["methodologyUrl"], d["disclosureUrl"]],
                         ["pacta.multisig_quorums_snapshot.v1", URL, "https://pacta.wtf/control/multisig/", "https://pacta.wtf/disclosure/"])
        self.assertEqual(d["version"], d["snapshotDate"] + ".1")
        self.assertTrue(os.path.isfile(os.path.join(DOCS, "disclosure", "index.html")))
        self.assertEqual(d["description"], DESCRIPTION.format(fewest_day=EXPECTED["fewest_date"]))
        for bad in ("regenerates", "whenever", "all 191 rows"):
            self.assertNotIn(bad, d["description"])
        for p in self.P:
            self.assertEqual(list(p), ENTRY, p["slug"])
            self.assertEqual(list(p["fewestSigners"]), FEWEST, p["slug"])
            self.assertEqual(list(p["documentation"]), DOC, p["slug"])
            for c in p["controllers"]:
                self.assertEqual(list(c), CTL, p["slug"])
            self.assertEqual([p["recordUrl"], p["recordJsonUrl"]], [f"https://pacta.wtf/protocols/{p['slug']}/", f"https://pacta.wtf/protocols/{p['slug']}.json"])
            self.assertTrue(os.path.isfile(os.path.join(DOCS, "protocols", p["slug"], "index.html")), p["slug"])
            self.assertEqual(json.loads(read("protocols", p["slug"] + ".json"))["statusKey"], p["status"], p["slug"])
            f = p["fewestSigners"]
            self.assertTrue(1 <= f["threshold"] <= f["ownersCount"] and re.fullmatch(r"\d{4}-\d\d-\d\d", f["blockDateUtc"]), p["slug"])

    def test_rows_and_counts_match_the_page(self):
        tb = re.search(r"<tbody data-rows>(.*?)</tbody>", self.page, re.S).group(1)
        cells = [dict(re.findall(r'<td data-label="([^"]+)">(.*?)</td>', r)) for r in re.findall(r"<tr>(.*?)</tr>", tb)]
        rows = {re.search(r'href="../../protocols/([^/"]+)/"', c["Protocol"]).group(1):
                (tuple(int(x) for x in re.match(r"(\d+) of (\d+)", c["Fewest signers needed"]).groups()),
                 int(re.search(r"#([\d,]+)</span>", c["Block"]).group(1).replace(",", ""))) for c in cells}
        self.assertEqual([p["slug"] for p in self.P], sorted(rows), "one entry per row, slug A-Z")
        for p in self.P:
            f = p["fewestSigners"]
            self.assertEqual(rows[p["slug"]], ((f["threshold"], f["ownersCount"]), f["blockNumber"]), p["slug"])
        ns, n = FP.first_lines_counts(self.page)
        c = self.doc["counts"]
        self.assertEqual([c["determinedMinimums"], c["tokenGovernor"], c["notDetermined"], c["indexedTotal"]],
                         [ns["rows"], ns.get("governor", 0), ns["nd"], ns["total"]])
        self.assertEqual([c["determinedMinimums"], c["tokenGovernor"], c["notDetermined"], c["indexedTotal"], len(self.P), n],
                         [EXPECTED["rows"], EXPECTED["governor"], EXPECTED["nd"], EXPECTED["total"], EXPECTED["rows"], EXPECTED["rows"]])
        day = re.search(r'Newest reading <time datetime="(\d{4}-\d\d-\d\d)" data-change-date>', self.page).group(1)
        self.assertEqual([self.doc["snapshotDate"], day], [EXPECTED["date"], EXPECTED["fewest_date"]])
        self.assertEqual(max(p["fewestSigners"]["blockDateUtc"] for p in self.P), day, "the newest fewest-signers block's day")
        self.assertGreaterEqual(self.doc["snapshotDate"], day, "never before the page's Newest reading")
        self.assertIn(f"has newest reading {day})", self.doc["description"])

    def test_snapshot_date_is_the_newest_printed_block_day(self):
        """snapshotDate = the UTC day of the newest block the snapshot prints (fewestSigners, controllers[], comparison blocks): the
        newest block of each chain, dated by the pinned data (fact_pages.block_times()) or, for a controller-chain view read, that file's
        readDate; the rows alone give the page's day (the controllers move it), and every dated printed block is on or before it"""
        times = FP.block_times(BS.ROOT, self.radar)
        cc = json.load(open(os.path.join(HERE, "controller_chains_20261202.json"), encoding="utf-8"))
        view = {(ch, b) for ch, bs in cc["pins"]["viewReads"].items() if isinstance(bs, list) for b in bs}
        chain_of = {e["id"]: BS.chain_of(e) for v in BS.site_protocols(self.idx).values() for e in v["entries"]}

        def day(blocks):
            top = {}
            for ch, b in blocks:
                top[ch] = max(b, top.get(ch, 0))
            for k in top.items():
                self.assertTrue(k in times or k in view, f"no day for the newest block {k}")
            return max(FP.day_of(times[k]) if k in times else cc["readDate"] for k in top.items()), max(top.items(), key=lambda k: times.get(k, 0))
        rows = [(p["fewestSigners"]["chain"], p["fewestSigners"]["blockNumber"]) for p in self.P]
        ctls = [(c["chain"], c["blockNumber"]) for p in self.P for c in p["controllers"]]
        cmps = [(chain_of[p["documentation"]["comparisonRecordId"]], p["documentation"]["comparisonBlockNumber"])
                for p in self.P if p["documentation"]["comparisonRecordId"]]
        self.assertEqual(len(cmps), self.doc["counts"]["docsCompared"])
        got, newest = day(rows + ctls + cmps)
        self.assertEqual([got, self.doc["snapshotDate"], self.doc["version"]], [EXPECTED["date"], EXPECTED["date"], EXPECTED["date"] + ".1"])
        self.assertEqual(newest, ("ethereum", 26558245), "3F's REPAYER Safe read")
        self.assertEqual(day(rows)[0], EXPECTED["fewest_date"], "the rows alone: the page's Newest reading")
        for k in set(rows + ctls + cmps):
            if k in times:
                self.assertLessEqual(FP.day_of(times[k]), self.doc["snapshotDate"], k)
        # the generator's own functions agree, and a missing day stops the build
        self.assertEqual(MQ.snapshot_day(rows + ctls + cmps, MQ.block_days(times, cc)), self.doc["snapshotDate"])
        with self.assertRaises(AssertionError):
            MQ.snapshot_day([("ethereum", 1)], {})

    def test_documentation(self):
        st = collections.Counter(p["documentation"]["comparisonState"] for p in self.P)
        self.assertLessEqual(set(st), STATES)
        c = self.doc["counts"]
        self.assertEqual([c["docsAgree"], c["docsDiffer"], c["docsStricterOnChain"], c["docsUncompared"], c["docsDiffNotDetermined"]],
                         [st["agree"], st["differ"], st["chain_stricter"], st["uncompared"], st["not_determined"]])
        self.assertEqual(c["docsCompared"], len(self.P) - st["uncompared"])
        for p in self.P:
            d = p["documentation"]
            self.assertEqual(d["diffFlag"], d["comparisonState"] == "differ", p["slug"])
            self.assertEqual(p["status"] == "delta", d["comparisonState"] == "differ", p["slug"])
            none = d["comparisonState"] == "uncompared"
            self.assertEqual(none, d["comparisonRecordId"] is None, p["slug"])
            self.assertEqual(none, d["comparisonBlockNumber"] is None, p["slug"])
            self.assertEqual(d["documentedSummary"] is None, d["observedSummary"] is None, p["slug"])

    def test_record_words_left_out_only_when_they_carry_a_listed_word(self):
        rows = {p["slug"]: p for p in self.wv["L"]["control/multisig/"]["rows"]}
        out_s = out_f = 0
        for p in self.P:
            r, d, f = rows[p["slug"]], p["documentation"], p["fewestSigners"]
            cmp_ = r["cmp"]
            if cmp_ is None:
                self.assertIsNone(d["documentedSummary"], p["slug"])
            elif d["documentedSummary"] is None:
                out_s += 1
                self.assertTrue(cmp_["withheld"] or words(cmp_["said"]) or words(cmp_["seen"]), p["slug"])
                self.assertEqual([d["comparisonRecordId"], d["comparisonBlockNumber"]], [cmp_["rid"], cmp_["block"]], "the ids stay")
            else:
                self.assertEqual([d["documentedSummary"], d["observedSummary"]], [cmp_["said"], cmp_["seen"]], p["slug"])
            q = r["quorum"]
            self.assertEqual(f["recordId"], q["rid"], p["slug"])
            if q["surface"] and f["surface"] is None:
                out_f += 1
                self.assertTrue(words(q["surface"]), p["slug"])
            elif q["surface"]:
                self.assertEqual(f["surface"], q["surface"], p["slug"])
        self.assertEqual([out_s, out_f], [EXPECTED["summaries_left_out"], EXPECTED["surfaces_left_out"]])

    def test_no_rating_price_or_schedule_word(self):
        # negative controls: the scan finds each listed word and a dollar sign, and lets the multisig contract's name and the kinds through
        for bad in ["a verified owner", "SAFE to use", "fail-safe recovery", "costs $0.01", "Nightly re-read", "scheduled by the admin",
                    "every night", "first Tuesday", "Secure Mint", "risky"]:
            self.assertTrue(words(bad), bad)
        for ok in ["a 3-of-5 Safe", "safe_multisig", "multisig_safe", "unscheduledx", "trustedness"]:
            self.assertEqual(words(ok), [], ok)
        bad = [(w, words(t)) for w, t in prose(self.doc) if words(t)]
        self.assertEqual(bad, [], "snapshot words")
        ids = [t for w, t in strings(self.doc) if w.rsplit(".", 1)[-1] in ID_KEYS]
        self.assertTrue(ids and all(ID_SHAPE.match(t) for t in ids), "every exempt value is an identifier or an address")
        self.assertEqual(self.page.count(SENTENCE), 1)
        llms = [ln for f in ("llms.txt", "llms-full.txt") for ln in read(f).splitlines() if URL in ln]
        mirror = [ln for ln in read("llms", "index.html").splitlines() if URL in ln]
        self.assertEqual([len(llms), len(mirror)], [2, 1])
        for t in [SENTENCE, self.doc["description"]] + llms + mirror:
            self.assertEqual(words(re.sub(r"<[^>]+>", " ", t)), [], t[:80])
            self.assertEqual(NEVER.findall(t), [], t[:80])
        for p in (("openapi.json",), ("api", "v1", "openapi.json")):     # the text (summaries, descriptions), not schema syntax ($ref, patterns)
            op = json.loads(read(*p))["paths"]["/v1/snapshots/multisig-quorums"]
            texts = [(w, t) for w, t in strings(op) if w.rsplit(".", 1)[-1] in ("summary", "description")]
            self.assertGreaterEqual(len(texts), 10, p)
            self.assertEqual([(w, words(t)) for w, t in texts if words(t)], [], p)
            self.assertEqual([(w, NEVER.findall(t)) for w, t in texts if NEVER.search(t)], [], p)
        # negative controls: the earlier wording is caught
        for bad in ("Pacta regenerates it whenever it publishes a catalog update", "a dated static snapshot of all 191 rows of the list"):
            self.assertTrue(NEVER.search(bad), bad)

    def test_controllers_come_from_pinned_files(self):
        cf = json.load(open(BS.CONTROLLER_FACTS_SRC, encoding="utf-8"))
        facts = cf["contracts"]
        cc = json.load(open(os.path.join(HERE, "controller_chains_20261202.json"), encoding="utf-8"))
        known = {(ln["chain"], ln["holder"].lower()) for e in cc["entries"] for ln in e["links"] if ln.get("holder")}
        known |= {(k.split(":")[0], "0x" + k.split(":")[1]) for k, v in facts.items() if v.get("safe_threshold")}
        sp = {v["slug"]: v for v in BS.site_protocols(self.idx).values()}
        n = owners = empty = newer = 0
        for p in self.P:
            recs = BS.CORR.current(sp[p["slug"]]["entries"])
            mine = {(BS.chain_of(e), (e.get(k) or "").lower()) for e in recs for k in ("controller_address", "upstream_controller", "target_contract")}
            empty += not p["controllers"]
            keys = [(c["chain"], c["targetContract"], c["controllerAddress"]) for c in p["controllers"]]
            self.assertEqual(keys, sorted(set(keys)), p["slug"])
            for c in p["controllers"]:
                n += 1
                self.assertTrue(ADDR.match(c["targetContract"]) and ADDR.match(c["controllerAddress"]), p["slug"])
                self.assertIn(c["controllerKind"], ("safe_multisig", "single_key"))
                self.assertIn((c["chain"], c["controllerAddress"]), known | mine, f"{p['slug']}: an address no pinned file names")
                self.assertTrue(1 <= c["observedThreshold"] <= c["observedOwnersCount"] and isinstance(c["blockNumber"], int), p["slug"])
                if c["controllerKind"] == "single_key":
                    self.assertEqual([c["observedThreshold"], c["observedOwnersCount"], c["observedOwners"]], [1, 1, None], p["slug"])
                f = facts.get(f"{c['chain']}:{c['controllerAddress'][2:]}")
                if f and f.get("safe_threshold"):
                    pin = cf["pins"][f.get("pin") or c["chain"]]["block_number"]
                    if [c["observedThreshold"], c["observedOwnersCount"]] != [f["safe_threshold"], f["safe_owners"]]:
                        # a current record read this Safe later than the fact's pin with another quorum: the record's values and
                        # block, no owner list
                        newer += 1
                        self.assertGreater(c["blockNumber"], pin, p["slug"])
                        self.assertIsNone(c["observedOwners"], p["slug"])
                        self.assertTrue(any(int(e["block_number"]) == c["blockNumber"] and BS.chain_of(e) == c["chain"]
                                            and MQ.quorum(e.get("safe_quorum")) == (c["observedThreshold"], c["observedOwnersCount"])
                                            for e in recs), p["slug"])
                        continue
                    self.assertEqual(c["blockNumber"], pin, p["slug"])
                if c["observedOwners"] is not None:
                    owners += 1
                    self.assertEqual(c["observedOwners"], ["0x" + h.lower() for h in sorted(f["safe_owner_hex"])], p["slug"])
                    self.assertTrue(all(ADDR.match(o) for o in c["observedOwners"]), p["slug"])
                else:
                    self.assertFalse(f and f.get("safe_owner_hex"), p["slug"])
        self.assertEqual([n, owners, empty, newer], [EXPECTED["controllers"], EXPECTED["with_owners"], EXPECTED["without_controller"],
                                                     EXPECTED["newer_record_reads"]])

    def test_legacy_safe_kinds_and_quorum_shapes(self):
        """The records' Safe kinds and safe_quorum shapes: 3F's REPAYER Safe ("Safe 2-of-3 (v1.4.1)", "2 of 3") is listed 2-of-3 at
        Ethereum #26,558,245; Polygon's mapping Safe, read by itself ({"threshold": 4, "owners": 12}, no controller fields) at
        #26,541,848, later than the controller fact's 4-of-13 pin, is listed 4-of-12 as its fewest signers says"""
        for kind in ("multisig_safe", "safe", "Safe 2-of-3 (v1.4.1)", "Safe 3-of-6"):
            self.assertTrue(MQ.safe_kind(kind), kind)
        for kind in ("eoa", "timelock", "UpgradeableBeacon", "Safeguard", "", None, 3):
            self.assertFalse(MQ.safe_kind(kind), kind)
        for q, want in (("2-of-3", (2, 3)), ("2 of 3", (2, 3)), ({"threshold": 4, "owners": 12}, (4, 12)), ("10-of-13", (10, 13))):
            self.assertEqual(MQ.quorum(q), want, q)
        for q in ("2/3", "2-of-3 ", "0-of-3", "two of three", "", None, 3, {"threshold": True, "owners": 3}, {"threshold": 2}, ["2", "3"]):
            self.assertIsNone(MQ.quorum(q), q)
        P = {p["slug"]: p for p in self.P}
        rep = [c for c in P["3f"]["controllers"] if c["controllerAddress"] == "0xe1dd48d8797d83bb98ada9b4cf8a1c39554d0cb5"]
        self.assertEqual([(c["chain"], c["targetContract"], c["controllerKind"], c["observedThreshold"], c["observedOwnersCount"],
                           c["observedOwners"], c["blockNumber"]) for c in rep],
                         [("ethereum", "0xe1dd48d8797d83bb98ada9b4cf8a1c39554d0cb5", "safe_multisig", 2, 3, None, 26558245)])
        pb, f = P["polygon-bridge"], P["polygon-bridge"]["fewestSigners"]
        safe = [c for c in pb["controllers"] if c["controllerAddress"] == "0x424bde99fcfb68c5a1218fd3215caffd031f19c4"]
        self.assertEqual([(c["targetContract"], c["observedThreshold"], c["observedOwnersCount"], c["observedOwners"], c["blockNumber"]) for c in safe],
                         [("0x424bde99fcfb68c5a1218fd3215caffd031f19c4", 4, 12, None, 26541848)])
        self.assertEqual([f["threshold"], f["ownersCount"], f["blockNumber"], f["recordId"]],
                         [4, 12, 26541848, "polygon-bridge-mapping-safe-4of12-rpc-20261202"])
        fact = json.load(open(BS.CONTROLLER_FACTS_SRC, encoding="utf-8"))
        old = fact["contracts"]["ethereum:424bde99fcfb68c5a1218fd3215caffd031f19c4"]
        self.assertEqual([old["safe_threshold"], old["safe_owners"], fact["pins"][old["pin"]]["block_number"]], [4, 13, 26449594], "the older fact")


class Pointers(unittest.TestCase):
    def test_head_alternate_and_one_sentence(self):
        page = read("control", "multisig", "index.html")
        self.assertEqual(re.findall(r'<link rel="alternate" type="application/json" href="([^"]*)">', page), [URL])
        self.assertLess(page.index(f'type="application/json" href="{URL}"'), page.index("</head>"))
        meaning = re.search(r'<section class="memo-sec" id="meaning">(.*?)</section>', page, re.S).group(1)
        want = ('<p>A dated, machine-readable snapshot of this list, organised by protocol as of its <code>snapshotDate</code>, is at '
                f'<code>GET {html.escape(URL)}</code>.</p>')
        self.assertEqual(want, SENTENCE)
        self.assertTrue(meaning.endswith(want), "appended to What the number means")
        self.assertEqual([page.count(want), page.count(URL)], [1, 2])

    def test_llms_lines(self):
        line = BS.B2A.multisig_snapshot_doc()
        self.assertEqual(line, LLMS_LINE)
        self.assertIn(f'snapshot of the list "{FP.TITLES["control/multisig/"]}" (Guides and lists)', line)
        self.assertNotIn("https://pacta.wtf/control/multisig/", line, "each page for assistants is named once in an llms file")
        txt, full, mirror = read("llms.txt"), read("llms-full.txt"), read("llms", "index.html")
        self.assertEqual(txt.count(f"\n- [{URL}]({URL}): {line}\n"), 1)
        self.assertEqual(txt.count(URL), 2)
        self.assertLess(txt.index("\n## Agent feeds\n"), txt.index(URL))
        self.assertLess(txt.index(URL), txt.index("\n## Data\n"))
        self.assertEqual(full.count(f"\n- {URL}: {line}\n"), 1)
        self.assertEqual(full.count(URL), 1)
        self.assertLess(full.index("\n## Feeds (all free, no key, no paywall)\n"), full.index(URL))
        self.assertLess(full.index(URL), full.index("\n## How to verify any value\n"))
        self.assertEqual(mirror.count(html.escape(f"- [{URL}]({URL}): {line}")), 1)       # the mirror escapes quotes too

    def test_openapi_documents_the_route(self):
        for p in (("openapi.json",), ("api", "v1", "openapi.json")):
            op = json.loads(read(*p))["paths"]["/v1/snapshots/multisig-quorums"]
            self.assertEqual(list(op), ["get"], p)
            self.assertEqual([x["name"] for x in op["get"]["parameters"]], ["protocol", "date"], p)
            self.assertEqual(sorted(op["get"]["responses"]), ["200", "400"], p)
            # no held date in the static document (it outlives a Worker deploy); the runtime answer's usage names it
            self.assertEqual(op["get"]["parameters"][1]["description"],
                             "Optional: the held snapshotDate (returned in snapshotDate); another date is a 400 (snapshot_date_not_held, heldSnapshotDate)")
            self.assertEqual(op["get"]["responses"]["200"]["content"]["application/json"]["schema"]["properties"]["snapshotDate"]["description"],
                             "The UTC day of the newest block read in this snapshot")
            self.assertIsNone(re.search(r"\d{4}-\d\d-\d\d", json.dumps(op)), p)

    def test_record_pages_point_to_it_unless_observed(self):
        want = ('<p class="s" data-multisig-snapshot>Dated multisig-quorums snapshot (JSON): '
                f'<a href="{URL}">{URL}</a></p>')
        self.assertEqual(FP.MQ_POINTER, want)
        self.assertEqual(FP.MQ_SNAPSHOT_URL, URL)
        self.assertEqual(FP.banned(re.sub(r"<[^>]+>", " ", want)), [])
        self.assertNotIn("$", want)
        st = statuses()
        self.assertEqual(collections.Counter(st.values()), {"aligned": 153, "observed": 101, "delta": 58, "protective": 7, "unresolved": 5})
        for slug, g in st.items():
            page = read("protocols", slug, "index.html")
            nav = re.findall(r'<nav class="fact-links" aria-label="Lists this record is on" data-fact-links>.*?</nav>', page, re.S)
            self.assertEqual(len(nav), 1, slug)
            if g == "observed":
                self.assertEqual(page.count(URL), 0, slug)
            else:
                self.assertTrue(nav[0].endswith(want + "</nav>"), slug)
                self.assertEqual([page.count(want), page.count(URL)], [1, 2], slug)
            self.assertEqual(re.findall(r'<link rel="alternate" type="application/json" href="([^"]*)">', page), [f"../{slug}.json"], slug)

    def test_no_other_page_names_it(self):
        named = sorted(os.path.relpath(f, DOCS) for f in glob.glob(os.path.join(DOCS, "**", "*"), recursive=True)
                       if os.path.isfile(f) and f.endswith((".html", ".txt", ".json", ".xml", ".md"))
                       and "snapshots/multisig-quorums" in open(f, encoding="utf-8", errors="replace").read())
        compared = [f"protocols/{s}/index.html" for s, g in statuses().items() if g != "observed"]
        self.assertEqual(len(compared), 223)
        briefs = [f"briefs/{s}{x}" for s in ("control-plane-2026-12-06", "post-quantum-readiness-2026-12-06") for x in ("/index.html", ".json")]
        self.assertEqual(named, sorted(["api/v1/openapi.json", "control/multisig/index.html", "llms-full.txt", "llms.txt", "llms/index.html",
                                        "openapi.json"] + compared + briefs))
        self.assertEqual(read("request", "index.html").count("snapshots/multisig-quorums"), 0)


class Freeze(unittest.TestCase):
    def test_frozen_pages_and_records_byte_identical(self):
        others = [r + "index.html" for r in FP.PAGES + FP.KIND_RELS if r != "control/multisig/"]
        self.assertEqual(len(FROZEN_PAGES + others), 24)
        self.assertNotIn("request/index.html", FROZEN_PAGES + others)
        self.assertEqual(digest_back(FROZEN_PAGES + others, {r: FROZEN_DEC09_BACK.get(r, []) + ([] if r == "pricing/index.html" else [_DEC09_STAMP])
                                                             for r in FROZEN_PAGES + others}), FROZEN_PAGES_SHA256)
        self.assertNotIn(b"app.js", read("pricing", "index.html", mode="rb"))
        self.assertTrue(set(FROZEN_DEC09_BACK) <= set(FROZEN_PAGES + others))
        self.assertEqual(digest(FROZEN_PAGES + others), FROZEN_PAGES_DEC09_SHA256)
        slugs = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(DOCS, "protocols", "*", "index.html")))
        self.assertEqual(len(slugs), 324)
        st = statuses()
        self.assertEqual(sorted(st), slugs)
        obs = [s for s in slugs if st[s] == "observed"]
        cmp_ = [s for s in slugs if st[s] != "observed"]
        self.assertEqual([len(obs), len(cmp_)], [101, 223])
        files = [f"protocols/{s}/index.html" for s in obs] + [f"protocols/{s}.json" for s in slugs]
        file_sha = lambda r: hashlib.sha256(unstamp(r, read(*r.split("/"), mode="rb"))).hexdigest()
        self.assertTrue(set(OBSERVED_DEC09) <= set(files))
        self.assertEqual({r: file_sha(r) for r in OBSERVED_DEC09}, {r: v[1] for r, v in OBSERVED_DEC09.items()})
        self.assertEqual(hashlib.sha256("".join(f"{r}\0{OBSERVED_DEC09[r][0] if r in OBSERVED_DEC09 else file_sha(r)}\n"
                                                for r in sorted(files)).encode()).hexdigest(), OBSERVED_RECORDS_SHA256)
        # the 223 others: the pointer line taken out (once each, checked in Pointers), each page is the 46c92b32 page byte for byte
        ptr, cc = FP.MQ_POINTER.encode(), "protocols/concrete/index.html"
        self.assertIn("concrete", cmp_)
        page = unstamp(cc, read(*cc.split("/"), mode="rb")).replace(ptr, b"")
        self.assertEqual(hashlib.sha256(page).hexdigest(), CONCRETE_DEC07_REWORDED_SHA256)
        self.assertEqual(hashlib.sha256(put_back(page, REWORDED_PAGE)).hexdigest(), CONCRETE_DEC07_SHA256)
        self.assertEqual(len(CONCRETE_DEC07_RE.findall(page)), 4)
        sha = {r: hashlib.sha256(CONCRETE_DEC07_RE.sub(b"", page) if r == cc else unstamp(r, read(*r.split("/"), mode="rb")).replace(ptr, b"")).hexdigest()
               for r in (f"protocols/{s}/index.html" for s in cmp_)}
        self.assertEqual(hashlib.sha256("".join(f"{r}\0{sha[r]}\n" for r in sorted(sha)).encode()).hexdigest(), COMPARED_PAGES_SHA256)

    def test_request_page_moves_only_the_order_of_its_table_rows(self):
        h = read("request", "index.html")
        self.assertEqual(h.count('<table class="tbl rr-tbl" data-request-resolutions>'), 1)
        m = re.search(RR_TBODY_RE, h, re.S)
        outside = h[:m.start(1)] + h[m.end(1):]
        self.assertEqual(hashlib.sha256(put_back(outside.encode(), REQUEST_DEC09_POST_BACK)).hexdigest(), REQUEST_OUTSIDE_ROWS_SHA256)
        rows = [r.group(0) for r in re.finditer(RR_ROW_RE, m.group(1), re.S)]
        self.assertEqual("".join(rows), m.group(1))                  # the body holds the rows and nothing else
        rid = lambda r: re.match(RR_ROW_RE, r, re.S).group(1)
        self.assertEqual(hashlib.sha256("\n".join(sorted(r for r in rows if rid(r) not in REQUEST_ROWS_DEC07 | REQUEST_ROWS_DEC09)).encode()).hexdigest(),
                         REQUEST_ROWS_SHA256)
        self.assertEqual([hashlib.sha256(r.encode()).hexdigest() for r in rows if rid(r) in REQUEST_ROWS_DEC09], [REQUEST_ROW_401647EB_SHA256])
        self.assertEqual(sorted(rid(r) for r in rows if rid(r) in REQUEST_ROWS_DEC07), sorted(REQUEST_ROWS_DEC07))
        back = lambda r: put_back(r.encode(), REWORDED_ROW).decode() if rid(r) == "REQ-2026-7b41114e" else r
        self.assertEqual(hashlib.sha256("\n".join(sorted(back(r) for r in rows if rid(r) in REQUEST_ROWS_DEC07)).encode()).hexdigest(),
                         REQUEST_ROWS_DEC07_SHA256)
        self.assertEqual(hashlib.sha256(next(r for r in rows if rid(r) == "REQ-2026-7b41114e").encode()).hexdigest(),
                         REQUEST_ROW_7B41114E_SHA256)
        with open(os.path.join(DOCS, "api", "v1", "request-resolutions.json"), encoding="utf-8") as f:
            items = json.load(f)["items"]
        newest_first = [it["request_id"] for _, it in sorted(enumerate(items), key=lambda x: (x[1]["submitted_date"], x[1]["checked_date"], x[0]),
                                                              reverse=True)]
        self.assertEqual(re.findall(RR_ROW_RE, m.group(1), re.S), newest_first)

    def test_navigation_and_footer_untouched(self):
        for p, (nav_sha, foot_sha) in CHROME.items():
            h = read(*p)
            nav = re.search(NAV_RE, h, re.S).group(0)
            foot = re.search(r"<footer.*?</footer>", h, re.S).group(0)
            self.assertEqual([hashlib.sha256(nav.encode()).hexdigest(), hashlib.sha256(foot.encode()).hexdigest()], [nav_sha, foot_sha], p)
            self.assertNotIn("snapshots/multisig-quorums", nav + foot, p)


if __name__ == "__main__":
    unittest.main()
