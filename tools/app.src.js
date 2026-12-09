// Pacta site: theme, live countdowns, copy buttons, live pre-flight checker, control-plane inspector, index filter + drawers,
// request builder, self-serve Base USDC checkout, and host-gated X conversion measurement (uwt.js on pacta.wtf / pacta.fractalneurons.com only). Data comes from this site's own /api/v1/*.json files; the one exception is the
// pre-flight checker, which calls Pacta's own free API (data-api on .pf) only after an explicit submit or preset click.
// Record text is inserted with textContent (never innerHTML). Every control works without a mail client.
(function () {
  "use strict";
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) { if (k === "text") n.textContent = attrs[k]; else n.setAttribute(k, attrs[k]); });
    (kids || []).forEach(function (c) { if (c !== null && c !== undefined) n.appendChild(typeof c === "string" ? document.createTextNode(c) : c); });
    return n;
  }
  function short(h, a, b) { return h.slice(0, a) + "…" + h.slice(-b); }
  // v4.4 (R-V4): link markers are inline Lucide arrows (aria-hidden), never a raw → / ↗ glyph: the self-hosted Inter subset has
  // no arrows, so a raw glyph shows as a missing-glyph box wherever the OS lacks a fallback font. Same markup as ui.arrow().
  var ARROW_D = { right: "M5 12h14M12 5l7 7-7 7", "up-right": "M7 7h10v10M7 17 17 7" };
  function arrowIcon(kind) {
    var s = document.createElementNS("http://www.w3.org/2000/svg", "svg"), p = document.createElementNS("http://www.w3.org/2000/svg", "path");
    s.setAttribute("class", "i ia"); s.setAttribute("viewBox", "0 0 24 24"); s.setAttribute("aria-hidden", "true");
    p.setAttribute("d", ARROW_D[kind] || ARROW_D.right); s.appendChild(p);
    return s;
  }
  // a link whose visible text is the label followed by the arrow (kind "up-right" for external links)
  function arrowLink(attrs, label, kind) { return el("a", attrs, [String(label), arrowIcon(kind)]); }
  // v4.2: a staging build (build_site.py --base-path) records its mount on <html data-base-path>; runtime site links follow it
  // same rule as build_site.valid_base_path(): segments of [A-Za-z0-9._-], never a standalone "." or ".." (no escaping the mount)
  var BASE = (function () { var b = document.documentElement.getAttribute("data-base-path") || ""; return /^(?:\/(?!\.{1,2}(?:\/|$))[A-Za-z0-9._-]+)+$/.test(b) ? b : ""; })();
  function siteUrl(u) { var m = /^https:\/\/pacta\.wtf(\/[^\s"<>]*)$/.exec(String(u)); return BASE && m ? BASE + m[1] : String(u); }
  function num(n) { return Number(n).toLocaleString("en-US"); }

  // ---- opt-in Founder / internal QA tag (?internal=1 sets pacta_internal=1; ?internal=0 or footer [Turn off] clears it) ----
  // Normal external visitors NEVER write to browser storage; getItem is read-only unless ?internal=1 or ?internal=0 is in the URL.
  var INTERNAL_QA_KEY = "pacta_internal";
  function clearInternalQaStorage() { try { localStorage.removeItem(INTERNAL_QA_KEY); } catch (e) { /* storage disabled */ } }
  function stripInternalParam() {
    try {
      var raw = String((location && location.search) || "");
      if (!/[?&]internal=[01](?:&|$)/.test(raw)) return;
      var parts = raw.replace(/^\?/, "").split("&").filter(function (kv) { return kv && !/^internal=[01]$/.test(kv); });
      var nextSearch = parts.length ? "?" + parts.join("&") : "";
      var nextUrl = String((location && location.pathname) || "/") + nextSearch + String((location && location.hash) || "");
      if (window.history && typeof window.history.replaceState === "function") window.history.replaceState(null, "", nextUrl);
    } catch (e) { /* ignore */ }
  }
  function syncInternalQaFlag() {
    var search = String((location && location.search) || "");
    var host = String((location && location.hostname) || "");
    var m = /(?:^|[?&])internal=(1|0)(?:&|$)/.exec(search);
    var param = m ? m[1] : null;
    if (param === "1") {
      try { localStorage.setItem(INTERNAL_QA_KEY, "1"); } catch (e) { /* storage disabled */ }
      stripInternalParam();
      window.__pactaInternal = 1;
      return;
    }
    if (param === "0") {
      clearInternalQaStorage();
      stripInternalParam();
      window.__pactaInternal = 0;
      return;
    }
    var stored = null;
    try { stored = localStorage.getItem(INTERNAL_QA_KEY); } catch (e) { /* storage disabled */ }
    window.__pactaInternal = (stored === "1" || host === "pacta.dri.network") ? 1 : 0;
  }
  syncInternalQaFlag();
  function isInternalQa() { return window.__pactaInternal === 1; }
  function checkerCallerAgent() { return isInternalQa() ? "pacta-founder-qa" : "pacta-wtf-checker"; }
  function initInternalQaBadge() {
    if (!isInternalQa()) return;
    var wrap = $(".ftr .wrap") || $(".ftr");
    if (!wrap || $("[data-internal-qa-badge]", wrap)) return;
    var offBtn = el("button", { type: "button", class: "qa-mode-off", "data-internal-qa-off": "1", text: "Turn off" });
    var bar = el("div", { class: "qa-mode-bar", "data-internal-qa-badge": "1", role: "status" }, [
      el("span", { class: "qa-mode-dot", "aria-hidden": "true" }),
      el("span", { text: "Internal QA mode active (excluded from external funnel) · " }),
      offBtn
    ]);
    offBtn.addEventListener("click", function () {
      clearInternalQaStorage();
      window.__pactaInternal = 0;
      bar.hidden = true;
    });
    wrap.appendChild(bar);
  }

  // ---- theme: Paper (default) / Slate ---------------------------------------------------------------
  // ---- theme: Light / Dark / System (U2) on a .dark class; System follows prefers-color-scheme, also when it changes ----------
  function applyTheme(pref) {
    var dark = pref === "dark" || (pref === "system" && systemDark());
    document.documentElement.classList.toggle("dark", dark);
    document.documentElement.setAttribute("data-theme-pref", pref);
    var word = pref === "system" ? "System" : pref === "dark" ? "Dark" : "Light";
    $$("[data-theme-set]").forEach(function (b) {
      b.setAttribute(b.hasAttribute("data-theme-sheet") ? "aria-pressed" : "aria-checked", String(b.getAttribute("data-theme-set") === pref));
    });
    var btn = $("[data-theme-btn]"); if (btn) btn.setAttribute("aria-label", "Theme: " + word);
    $$("[data-theme-label]").forEach(function (n) { n.textContent = word; });   // v4.7 W5: the visible label follows theme.js state
  }
  function setThemePref(pref) {
    if (pref !== "light" && pref !== "dark") pref = "system";
    try { if (pref === "system") localStorage.removeItem(THEME_KEY); else localStorage.setItem(THEME_KEY, pref); } catch (e) { /* private mode */ }
    applyTheme(pref);
  }
  function initTheme() {
    applyTheme(themePref());
    var root = $("[data-theme-menu]"), btn = $("[data-theme-btn]"), menu = $("#theme-menu");
    if (btn && menu) {
      var close = function (focusBtn) { menu.hidden = true; btn.setAttribute("aria-expanded", "false"); if (focusBtn) btn.focus(); };
      var open = function () {
        menu.hidden = false; btn.setAttribute("aria-expanded", "true");
        var cur = $('[aria-checked="true"]', menu) || $("[data-theme-set]", menu); if (cur) cur.focus();
      };
      btn.addEventListener("click", function () { if (menu.hidden) open(); else close(false); });
      menu.addEventListener("click", function (ev) {
        var it = ev.target && ev.target.closest ? ev.target.closest("[data-theme-set]") : null; if (!it) return;
        setThemePref(it.getAttribute("data-theme-set")); close(true);
      });
      menu.addEventListener("keydown", function (ev) {
        var items = $$("[data-theme-set]", menu), i = items.indexOf(document.activeElement);
        if (ev.key === "Escape") { ev.preventDefault(); close(true); }
        else if (ev.key === "ArrowDown") { ev.preventDefault(); items[(i + 1) % items.length].focus(); }
        else if (ev.key === "ArrowUp") { ev.preventDefault(); items[(i - 1 + items.length) % items.length].focus(); }
        else if (ev.key === "Tab") close(false);
      });
      document.addEventListener("click", function (ev) { if (!menu.hidden && root && !root.contains(ev.target)) close(false); });
    }
    $$("[data-theme-sheet]").forEach(function (b) { b.addEventListener("click", function () { setThemePref(b.getAttribute("data-theme-set")); }); });
    try {
      var mq = window.matchMedia("(prefers-color-scheme: dark)"), follow = function () { if (themePref() === "system") applyTheme("system"); };
      if (mq.addEventListener) mq.addEventListener("change", follow); else if (mq.addListener) mq.addListener(follow);
    } catch (e) { /* no matchMedia */ }
  }

  // ---- countdowns (an ETA is when execution becomes possible, not a guarantee) -----------------------
  function fmt(sec) {
    var d = Math.floor(sec / 86400), h = Math.floor(sec % 86400 / 3600), m = Math.floor(sec % 3600 / 60);
    return (d ? d + "d " : "") + h + "h " + m + "m";
  }
  // the hero livebar names the next queued ETA that has not elapsed yet (the static build names the earliest one)
  function advanceLivebar(now) {
    var lb = $(".livebar[data-etas]"); if (!lb) return;
    var next = (lb.getAttribute("data-etas") || "").split(";").map(function (x) {
      var i = x.indexOf("|"); return { eta: parseInt(x.slice(0, i), 10), p: x.slice(i + 1) };
    }).filter(function (o) { return o.eta > now && o.p; })[0];
    var p = $(".lb-p", lb), cd = $(".countdown", lb), wrap = $(".lb-next", lb);
    if (!p || !cd || !wrap) return;
    if (next) { p.textContent = next.p; cd.setAttribute("data-eta", String(next.eta)); }
    else { wrap.textContent = "Next: every queued operation is past its ETA; check the Radar for execution state"; }
  }
  function tick() {
    var now = Math.floor(Date.now() / 1000);
    advanceLivebar(now);
    $$("[data-eta]").forEach(function (n) {
      var eta = parseInt(n.getAttribute("data-eta"), 10);
      if (!eta) return;
      n.textContent = eta > now ? "Execution window opens in " + fmt(eta - now) : "Window open — verify execution state";
    });
  }

  // ---- live timelock re-check (read-only): one GET to the free /v1/briefs/live-timelocks on timelock briefs and #radar.
  //      Badges (data-ops) change only through textContent + class; any failure keeps the static block-pinned state.
  //      No polling, no reload, no markup from the network. --------------------------------------------------------------
  var OP_LABEL = { executed: "Executed", ready: "Window open", pending: "Waiting", unknown: "Cancelled or unknown", mixed: "Mixed" };   // title case, as Scorecards
  var OP_STATES = ["executed", "ready", "pending", "unknown", "mixed"];
  var LIVE_TL_RE = /^https:\/\/(?:api\.pacta\.wtf|pacta\.fractalneurons\.com|pacta-x402\.pacta\.workers\.dev)\/v1\/briefs\/live-timelocks(\?[a-z_=&.-]*)?$/;
  function liveOpState(op) {
    var l = op && typeof op.live === "object" && op.live ? op.live : {};
    if (l.isOperationDone === true || l.status === "done") return "executed";
    if (l.status === "ready" && l.isOperationPending !== false) return "ready";
    if (l.status === "pending") return "pending";
    if (l.status === "unset") return "unknown";
    return null;
  }
  function setOpState(b, st) {
    b.textContent = OP_LABEL[st];
    OP_STATES.forEach(function (c) { b.classList.toggle(c, c === st); });
    b.setAttribute("data-opstate", st);
    b.setAttribute("data-live", "1");
  }
  // v4.6: the radar is multi-chain. Block numbers are kept per chain (an Ethereum and a Base block are never compared).
  function blkFmt(n) { return "#" + n.toLocaleString("en-US"); }
  function blkPill(b) { return (b.ethereum ? blkFmt(b.ethereum) : "") + (b.base ? (b.ethereum ? " · " : "") + "Base " + blkFmt(b.base) : ""); }
  function blkLine(b) {
    return b.ethereum && b.base ? "blocks Ethereum " + blkFmt(b.ethereum) + " and Base " + blkFmt(b.base)
      : "block " + (b.base ? "Base " + blkFmt(b.base) : blkFmt(b.ethereum));
  }
  function applyLiveTimelocks(j, viaSource) {
    if (!j || typeof j !== "object" || !Array.isArray(j.operations)) return null;
    var by = {}, chainOf = {}, blk = {};
    j.operations.forEach(function (op) {
      var id = op && typeof op.opId === "string" ? op.opId.toLowerCase() : "", st = liveOpState(op);
      var ch = op && op.chain === "base" ? "base" : "ethereum";
      if (/^0x[0-9a-f]{64}$/.test(id) && st) { by[id] = st; chainOf[id] = ch; }
      var n = op && op.block ? op.block.number : null;
      if (typeof n === "number" && isFinite(n) && n > 0 && (!blk[ch] || n > blk[ch])) blk[ch] = Math.floor(n);
    });
    var updated = 0;
    $$("[data-ops]").forEach(function (b) {
      var ids = (b.getAttribute("data-ops") || "").toLowerCase().split(/\s+/).filter(Boolean);
      var sts = ids.map(function (i) { return by[i]; });
      if (!sts.length || sts.some(function (s) { return !s; })) return;     // every operation must have been re-read
      var before = b.getAttribute("data-opstate"), st = sts.every(function (s) { return s === sts[0]; }) ? sts[0] : "mixed";
      setOpState(b, st);
      updated++;
      var banner = b.closest(".poststatus"), clause = banner && $(".ps-clause", banner), bch = chainOf[ids[0]], bb = blk[bch];
      if (banner && st !== before) {
        OP_STATES.forEach(function (c) { banner.classList.toggle(c, c === st); });
        if (clause) clause.textContent = "(live re-check" + (bb ? " at " + (bch === "base" ? "Base " : "") + "block " + blkFmt(bb) : "") + ": " + OP_LABEL[st]
          + "; the finalized-block reading below is superseded)";
      }
    });
    if (updated) radarCounts();
    var any = !!(blk.ethereum || blk.base);
    if (updated && any) {
      $$("[data-live-line]").forEach(function (n) {
        n.textContent = "Live re-check at the latest " + blkLine(blk) + " via " + (viaSource || "the free /v1/briefs/live-timelocks") + ".";
      });
    }
    return any ? blk : null;
  }
  // Radar header counts follow the badges: executed operations are never counted as queued (re-derived after a live re-check).
  // M4: radar header counts follow the rows (one per radar.json item, by state). N5 (v4.3): executed rows are counted by their
  // operations so the line never reads as a total: "1 ready · 1 pending · Executed (2 ops)" (same text as build_site.radar_counts_text)
  var RADAR_ORDER = ["ready", "pending", "mixed", "unknown", "executed"];
  var RADAR_WORD = { ready: "window open", pending: "waiting", mixed: "mixed", unknown: "cancelled or unknown", executed: "executed" };
  function opsWord(n) { return n + (n === 1 ? " op" : " ops"); }
  function radarPart(s, rows, ops) {
    if (s === "executed") return "Executed (" + opsWord(ops) + ")";
    return rows + " " + RADAR_WORD[s] + (ops !== rows ? " (" + opsWord(ops) + ")" : "");
  }
  function radarCounts() {
    var out = $("[data-radar-counts]"); if (!out) return;
    var by = {}, ops = {};
    $$("#radar tr[data-radar-row]").forEach(function (tr) {
      var b = $("[data-ops]", tr), n = b ? (b.getAttribute("data-ops") || "").split(/\s+/).filter(Boolean).length : 0;
      var st = b ? b.getAttribute("data-opstate") : tr.getAttribute("data-radar-row");
      if (!RADAR_WORD[st]) st = "unknown";
      tr.setAttribute("data-radar-row", st); tr.classList.toggle("is-executed", st === "executed");
      by[st] = (by[st] || 0) + 1; ops[st] = (ops[st] || 0) + n;
    });
    out.textContent = RADAR_ORDER.filter(function (s) { return by[s]; }).map(function (s) { return radarPart(s, by[s], ops[s]); }).join(" · ");
    // the home radar strip repeats the same counts, so it follows every re-label (visitor clock, live re-check)
    $$("[data-radar-counts-mirror]").forEach(function (m) { m.textContent = out.textContent; });
  }
  // Item 6: a row still Waiting in the pinned snapshot turns Window open once its ETA has passed on the visitor's clock (no network);
  // the live re-check below then confirms Executed / Window open from the chain.
  function radarClockPass() {
    var now = Date.now() / 1000, changed = 0;
    $$("[data-opstate=\"pending\"][data-ops]").forEach(function (b) {
      var row = b.closest("tr, li, article, .poststatus") || b.parentNode, cd = row ? $(".countdown[data-eta]", row) : null;
      var eta = cd ? parseInt(cd.getAttribute("data-eta"), 10) : 0;
      if (eta > 1 && eta <= now) { b.textContent = OP_LABEL.ready; OP_STATES.forEach(function (c) { b.classList.toggle(c, c === "ready"); }); b.setAttribute("data-opstate", "ready"); changed++; }
    });
    if (changed) radarCounts();
  }
  function radarMulticallFallback() {
    var trs = $$("#radar tr[data-timelock]");
    if (!trs.length) return Promise.resolve(null);
    var byChain = {};
    trs.forEach(function (tr) {
      var ch = tr.getAttribute("data-chain") === "base" ? "base" : "ethereum";
      var tl = tr.getAttribute("data-timelock") || "", kind = tr.getAttribute("data-tl-kind") || "oz";
      var etas = (tr.getAttribute("data-op-etas") || "").split(",").map(function (x) { return parseInt(x, 10) || 0; });
      var b = $("[data-ops]", tr);
      if (!ADDR_RE.test(tl) || !b) return;
      var ids = (b.getAttribute("data-ops") || "").toLowerCase().split(/\s+/).filter(function (x) { return /^0x[0-9a-f]{64}$/.test(x); });
      if (!byChain[ch]) byChain[ch] = [];
      ids.forEach(function (opId, idx) {
        byChain[ch].push({ timelock: tl, kind: kind, opId: opId, eta: etas[idx] || 0 });
      });
    });
    var chains = Object.keys(byChain);
    if (!chains.length) return Promise.resolve(null);
    return Promise.all(chains.map(function (ch) {
      var list = byChain[ch];
      return rpcCall(ch, "eth_getBlockByNumber", ["latest", false]).then(function (blkRes) {
        var blkObj = blkRes && blkRes.result;
        if (!blkObj || typeof blkObj.number !== "string") return [];
        var bHex = blkObj.number, bNum = parseInt(bHex, 16), bTs = parseInt(blkObj.timestamp || "0x0", 16);
        if (!(bNum > 0)) return [];
        var calls = [], meta = [];
        list.forEach(function (item) {
          var arg = item.opId.slice(2);
          if (item.kind === "compound") {
            meta.push({ item: item, idx: calls.length, kind: "compound" });
            calls.push({ target: item.timelock, allowFailure: true, callData: "0xf2b06537" + arg });
          } else {
            meta.push({ item: item, idx: calls.length, kind: "oz" });
            calls.push({ target: item.timelock, allowFailure: true, callData: "0x2ab0f529" + arg });
            calls.push({ target: item.timelock, allowFailure: true, callData: "0x584b153e" + arg });
            calls.push({ target: item.timelock, allowFailure: true, callData: "0xd45c4435" + arg });
          }
        });
        return rpcCall(ch, "eth_call", [{ to: MULTICALL3_ADDR, data: encodeAggregate3(calls) }, bHex]).then(function (mcRes) {
          var dec = decodeAggregate3(mcRes && mcRes.result);
          if (!dec || dec.length !== calls.length) return [];
          var out = [];
          meta.forEach(function (m) {
            var live = null;
            if (m.kind === "compound") {
              var rQ = dec[m.idx];
              if (rQ && rQ.success && rQ.returnData.length >= 66) {
                var queued = !/^0+$/.test(rQ.returnData.slice(-64));
                var eta = m.item.eta;
                if (queued) {
                  var rdy = eta > 0 && bTs >= eta && bTs <= eta + 1209600;
                  live = { status: rdy ? "ready" : "pending", isOperationPending: true, isOperationDone: false };
                } else {
                  live = eta > 0 && bTs >= eta ? { status: "done", isOperationDone: true } : { status: "unset", isOperationPending: false, isOperationDone: false };
                }
              }
            } else {
              var rD = dec[m.idx], rP = dec[m.idx + 1], rT = dec[m.idx + 2];
              if (rD && rD.success && rP && rP.success && rD.returnData.length >= 66 && rP.returnData.length >= 66) {
                var isDone = !/^0+$/.test(rD.returnData.slice(-64));
                var isPend = !/^0+$/.test(rP.returnData.slice(-64));
                var ts = rT && rT.success && rT.returnData.length >= 66 ? parseInt(rT.returnData.slice(-64), 16) : 0;
                if (isDone) live = { status: "done", isOperationDone: true };
                else if (isPend) live = { status: ts > 1 && bTs >= ts ? "ready" : "pending", isOperationPending: true, isOperationDone: false };
                else live = { status: "unset", isOperationPending: false, isOperationDone: false };
              }
            }
            if (live) out.push({ opId: m.item.opId, chain: ch, live: live, block: { number: bNum } });
          });
          return out;
        });
      });
    })).then(function (arrs) {
      var allOps = [];
      arrs.forEach(function (a) { a.forEach(function (x) { allOps.push(x); }); });
      return allOps.length ? { operations: allOps } : null;
    }).catch(function () { return null; });
  }
  function initLiveTimelocks() {
    radarClockPass();
    var host = $("[data-live-timelocks]");
    if (!host || typeof fetch !== "function" || !$("[data-ops]")) { liveSettled(false, null); return; }
    var url = host.getAttribute("data-live-timelocks") || "";
    if (!LIVE_TL_RE.test(url)) { liveSettled(false, null); return; }
    $$("[data-live-status-text]").forEach(function (n) { n.textContent = "Checking live chain state…"; });
    $$("[data-live-status] .spinner").forEach(function (n) { n.hidden = false; });
    var ctl = typeof AbortController === "function" ? new AbortController() : null;
    var done = false, guard = setTimeout(function () {
      if (done) return;
      done = true; LIVE_FAILED = true;
      if (ctl) { try { ctl.abort(); } catch (e) { /* already settled */ } }
      liveSettled(false, null); freshness();
    }, 18000);   // Point 3: the cold /v1/briefs/live-timelocks brief takes ~16 s (18 reads on two chains)
    function settle(ok, blk) { if (done) return; done = true; clearTimeout(guard); liveSettled(ok, blk); freshness(); }
    function tryBrowserMulticall() {
      radarMulticallFallback().then(function (mc) {
        if (done) return;
        if (mc && Array.isArray(mc.operations) && mc.operations.length) {
          var blk = applyLiveTimelocks(mc, "Multicall3 RPC in your browser");
          LIVE_OK_AT = Math.floor(Date.now() / 1000); LIVE_FAILED = false; settle(true, blk);
        } else { LIVE_FAILED = true; settle(false, null); }
      });
    }
    var init = { cache: "no-store", headers: { Accept: "application/json" } };
    if (ctl) init.signal = ctl.signal;
    if (url.indexOf("?") < 0) url += "?caller_agent=" + (isInternalQa() ? "pacta-founder-qa" : "pacta-wtf-radar");
    fetch(url, init)
      .then(function (r) { if (done) return null; return r && r.status === 200 ? r.json() : null; })
      .then(function (j) {
        if (done) return;   // the fallback already showed the pinned snapshot: a late payload never changes a badge
        if (j && typeof j === "object" && Array.isArray(j.operations)) {
          var blk = applyLiveTimelocks(j); LIVE_OK_AT = Math.floor(Date.now() / 1000); LIVE_FAILED = false; settle(true, blk);
        } else { tryBrowserMulticall(); }
      }, function () { tryBrowserMulticall(); /* Worker unreachable: try direct Multicall3 RPC, else keep static state */ })
      .catch(function () { tryBrowserMulticall(); });
  }
  // V01: the hero form drives the full #pf-form checker (same validation, timeout and states) and scrolls to the result
  // /for-protocols/: live badge preview + copyable Markdown / HTML for the selected protocol (attributes and textContent only)
  function initBadgeWidget() {
    var w = $("[data-badge-widget]"); if (!w) return;
    var sel = $("[data-bw-select]", w), img = $("[data-bw-img]", w), base = w.getAttribute("data-base") || "https://pacta.wtf";
    if (!sel || !img) return;
    sel.addEventListener("change", function () {
      var slug = String(sel.value || ""); if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) return;
      var name = sel.options && sel.selectedIndex >= 0 && sel.options[sel.selectedIndex] ? sel.options[sel.selectedIndex].textContent : slug;
      img.setAttribute("src", "../badges/" + slug + ".svg");
      var pres = $$(".term pre", w);
      if (pres[0]) pres[0].textContent = "[![Pacta Control Plane](" + base + "/badges/" + slug + ".svg)](" + base + "/protocols/" + slug + "/)";
      if (pres[1]) pres[1].textContent = '<a href="' + base + "/protocols/" + slug + '/"><img src="' + base + "/badges/" + slug + '.svg" alt="Pacta Control Plane: ' + name + '" height="20"></a>';
    });
  }
  // ---- Website Edge v3: protocol scorecards (#scorecards) ------------------------------------------------------------------
  var SC_STATE = { g: "Strong", b: "Moderate", a: "Weak", n: "Not determined", u: "Uncompared" };
  var SC_GRADE = { delta: "Delta", recent_change: "Changed recently", docs_updated: "Docs updated", unresolved: "Unresolved", protective: "Protective", aligned: "Aligned", observed: "Observed" };
  var SC_VARIANT = { delta: "warning", recent_change: "info", docs_updated: "outline", unresolved: "outline", protective: "info", aligned: "neutral", observed: "outline" };
  var SC_LETTER = { g: "S", b: "M", a: "W", n: "—", u: "—" };
  var SC_RADIUS = { g: 1, b: 0.78, a: 0.56, n: 1, u: 1 };
  var SC_CHAIN = { ethereum: "Ethereum", base: "Base" };
  var SVG_NS = "http://www.w3.org/2000/svg";
  // the same geometry as tools/scorecard.py rosette_svg(): five 72-degree slices clockwise from 12 o'clock
  // the same geometry as tools/scorecard.py rosette_svg(): five 72-degree slices clockwise from 12 o'clock inside a hairline ring;
  // slice length is the colour-independent cue (strong 100 %, moderate 78 %, weak 56 %, hollow full slice when not determined)
  function rosette(fs, size, name, interactive) {
    if (typeof document.createElementNS !== "function") return null;
    var svg = document.createElementNS(SVG_NS, "svg"), c = size / 2, r = size / 2 - 1.5;
    svg.setAttribute("class", "rosette" + (interactive ? " rosette-i" : "")); svg.setAttribute("width", String(size)); svg.setAttribute("height", String(size));
    svg.setAttribute("viewBox", "0 0 " + size + " " + size); svg.setAttribute("role", "img");
    if (interactive) {   // one keyboard stop (>= 24 px) whose Tooltip lists the five factors; slices show their own on hover
      svg.setAttribute("tabindex", "0");
      svg.setAttribute("data-tip", fs.map(function (f) { return String(f.label) + ": " + SC_STATE[/^[gbanu]$/.test(f.state) ? f.state : "n"]; }).join("\n"));
    }
    svg.setAttribute("aria-label", (name ? name + " control-strength graphic: " : "Control-strength graphic: ")
      + fs.map(function (f) { return f.label + " " + String(SC_STATE[f.state] || "").toLowerCase(); }).join("; "));
    var ring = document.createElementNS(SVG_NS, "circle");
    ring.setAttribute("class", "r-ring"); ring.setAttribute("cx", c.toFixed(1)); ring.setAttribute("cy", c.toFixed(1)); ring.setAttribute("r", r.toFixed(1));
    svg.appendChild(ring);
    fs.forEach(function (f, i) {
      var st = /^[gbanu]$/.test(f.state) ? f.state : "n", rr = r * SC_RADIUS[st];
      var a0 = (-90 + 72 * i + 1.5) * Math.PI / 180, a1 = (-90 + 72 * (i + 1) - 1.5) * Math.PI / 180;
      var p = document.createElementNS(SVG_NS, "path"), lbl = String(f.label) + ": " + SC_STATE[st];
      p.setAttribute("class", "r-" + st);
      p.setAttribute("d", "M" + c.toFixed(1) + " " + c.toFixed(1) + "L" + (c + rr * Math.cos(a0)).toFixed(1) + " " + (c + rr * Math.sin(a0)).toFixed(1)
        + "A" + rr.toFixed(1) + " " + rr.toFixed(1) + " 0 0 1 " + (c + rr * Math.cos(a1)).toFixed(1) + " " + (c + rr * Math.sin(a1)).toFixed(1) + "Z");
      if (interactive) p.setAttribute("data-tip", lbl);
      if (interactive) { var t = document.createElementNS(SVG_NS, "title"); t.textContent = lbl; p.appendChild(t); }
      svg.appendChild(p);
    });
    return svg;
  }
  function gradePill(card) {
    var g = SC_GRADE[card.grade] ? card.grade : "observed";
    var w = el("span", {}, [el("span", { "class": "grade g-" + g, "data-slot": "badge", "data-variant": SC_VARIANT[g], text: SC_GRADE[g] })]);
    if (card.subPill) w.appendChild(el("span", { "class": "grade-sub", text: String(card.subPill) }));
    else if (card.reconciled) w.appendChild(el("span", { "class": "grade-sub", text: "Reconciled" }));
    return w;
  }
  function factorList(card) {
    var dl = el("dl", { "class": "factors" });
    (card.factors || []).forEach(function (f) {
      var st = /^[gbanu]$/.test(f.state) ? f.state : "n";
      var dd = el("dd", {}, [el("b", { text: SC_STATE[st] }), " · " + String(f.value || "")]);
      // a human caption (surface, chain, block) when the build supplies one; never a raw internal record id as visible prose
      if (f.evidenceCaption) dd.appendChild(el("small", { "class": "ev", "data-record-id": String(f.evidenceRecordId || ""), text: "Evidence: " + String(f.evidenceCaption) }));
      else if (f.evidence) dd.appendChild(el("small", { "class": "ev", text: "Evidence: " + String(f.evidence) }));
      dl.appendChild(el("div", { "data-factor": String(f.key), "data-state": st }, [
        el("dt", {}, [el("span", { "class": "fdot r-" + st, "aria-hidden": "true", text: SC_LETTER[st] }), String(f.label)]), dd]));
    });
    return dl;
  }
  // a drawer's live RPC re-read of the protocol's lead record, pinned to a fresh eth_blockNumber (same rules as the inspector)
  function scLive(box) {
    if (!box || box.getAttribute("data-live-ready")) return;
    box.setAttribute("data-live-ready", "1");
    var ch = box.getAttribute("data-probe-chain") === "base" ? "base" : "ethereum", target = box.getAttribute("data-probe-target") || "";
    var slot = box.getAttribute("data-probe-kind") === "eth_getStorageAt", sos = box.getAttribute("data-probe-sos") || "";
    var data = box.getAttribute("data-probe-data") || sos, sig = box.getAttribute("data-probe-sig") || "call";
    if (!ADDR_RE.test(target)) return;
    box.appendChild(liveVerifyBtn("Verify live on RPC", function () {
      return liveBlock(ch).then(function (b) {
        var call = slot ? rpcCall(ch, "eth_getStorageAt", [target, sos, b.hex]) : rpcCall(ch, "eth_call", [{ to: target, data: data }, b.hex]);
        return call.then(function (x) {
          return ["Live at block #" + b.n + " (" + b.hex + "): " + (slot ? "slot " + sos : sig), "Raw: " + String(x.result),
            "Decoded: " + decodeWord(x.result), hosts(b, x) + " · " + (b.ms + x.ms) + " ms"];
        });
      });
    }));
  }
  function fmtTvlUsd(v) {
    if (typeof v !== "number" || !isFinite(v) || v <= 0) return "";
    if (v >= 1e9) return "$" + (v < 10e9 ? (v / 1e9).toFixed(2) : (v / 1e9).toFixed(1)) + "B TVL";
    if (v >= 1e6) return "$" + (v < 100e6 ? (v / 1e6).toFixed(1) : Math.round(v / 1e6).toLocaleString("en-US")) + "M TVL";
    if (v >= 1e3) return "$" + Math.round(v / 1e3).toLocaleString("en-US") + "K TVL";
    return "$" + Math.round(v).toLocaleString("en-US") + " TVL";
  }
  var SC_RANK = { delta: 0, protective: 1, aligned: 2, observed: 3 };
  var SUB_RANK = { clear_weaker: 0, real_difference: 1, bookkeeping: 2 };
  function subRank(s) { return SUB_RANK[s] !== undefined ? SUB_RANK[s] : 3; }
  function scRows(card, prefix, ident) {
    var nets = (card.chains || []).map(function (c) { return SC_CHAIN[c] || c; }).join(" · ");
    var tvlVal = typeof card.tvlUsd === "number" && card.tvlUsd > 0 ? Math.round(card.tvlUsd) : -1;
    var tvlTxt = fmtTvlUsd(tvlVal);
    var subMeta = tvlTxt ? nets + " · " + tvlTxt : nets;
    var slug = String(card.slug), did = "sc-d-" + slug, pre = /^(\.\.\/)*$/.test(prefix || "") ? (prefix || "") : "";
    var tog = el("button", { "class": "sc-toggle", type: "button", "aria-expanded": "false", "aria-controls": did, text: String(card.name) });
    var idn = ident && own(ident, slug) ? ident[slug] : null;   // B8: the server's identity (icon, ticker) for the same cell
    var pidKids = [el("img", { "class": "pid-logo", src: idn ? pre + String(idn[0]) : protoIconSrc(slug), alt: "", width: "22", height: "22",
      loading: "lazy", decoding: "async" }), tog];
    if (idn && idn[1]) pidKids.push(el("span", { "class": "pid-tk mono", text: String(idn[1]) }));
    var ros = rosette(card.factors || [], 32, card.name, false);
    var eas = card.easAttested !== false;
    var row = el("tr", { "class": "sc-row", "data-slug": slug, "data-name": String(card.name || "").toLowerCase(),
      "data-grade": String(card.grade), "data-sub": String(card.deltaSubcategory || ""), "data-tvl": String(tvlVal), "data-eas": eas ? "1" : "0",
      "data-baskets": (card.baskets || []).join(" "), "data-search": String(card.search || "") }, [
      el("td", {}, [el("span", { "class": "pid" }, pidKids), el("span", { "class": "sc-chain", text: subMeta })]), el("td", {}, [gradePill(card)]),
      el("td", {}, ros ? [ros] : [String(SC_GRADE[card.grade] || "")]), el("td", { "class": "sc-find", text: String(card.summary_short || card.finding || "") }),
      el("td", { "class": "sc-chev" }, [el("span", { "class": "chev", "aria-hidden": "true" }, [svgIcon("m6 9 6 6 6-6")])])]);
    // an attested protocol's RPC-pinned records (rpcPinnedRecords) are named apart, never counted as attested checks (sc_drawer())
    var p = card.probe || {}, nr = card.rpcPinnedRecords || 0, n = card.records - nr;
    var noun = eas ? (n === 1 ? "attested check" : "attested checks") : (n === 1 ? "block-pinned check" : "block-pinned checks");
    var blk = nr ? card.attestedPinnedBlock : card.pinnedBlock;
    var rp = nr ? " · plus " + nr + " " + (nr === 1 ? "check" : "checks") + " RPC-pinned at block #" + num(card.rpcPinnedBlock) + " (not EAS-attested)" : "";
    var live = el("div", { "class": "sc-live", "data-probe-chain": String(p.chain || ""), "data-probe-target": String(p.target_contract || ""),
      "data-probe-kind": String(p.check_type || ""), "data-probe-sos": String(p.selector_or_slot || ""), "data-probe-data": String(p.repro_calldata || ""),
      "data-probe-sig": String(p.call_signature || "") });
    var big = rosette(card.factors || [], 72, card.name, true);
    var dr = el("div", { "class": "sc-dr" }, [
      el("div", { "class": "sc-ros" }, [big, el("span", { "class": "sc-meta", text: "Hover or focus a slice" })]),
      el("div", {}, [scEvidence(card), factorList(card)]),
      el("p", { "class": "sc-meta", text: (eas ? "Base EAS attested" : (card.evidence || {}).provenance === "rpc_pinned"
        ? "RPC-pinned, not EAS-attested" : "Observed, not EAS-attested") + " · " + n + " " + noun + " · pinned block #" + num(blk) + rp }),
      live]);
    if (p.target_contract) dr.appendChild(term(castCmd(p), "Reproduce on any archive node", "Copy the cast reproduction for " + String(card.name)));
    dr.appendChild(el("p", { "class": "links" }, [arrowLink({ href: pre + "protocols/" + slug + "/" }, "Full scorecard for " + String(card.name))]));
    var drawer = el("tr", { "class": "sc-drawer", id: did, hidden: "" }, [el("td", { colspan: "5" }, [dr])]);
    return [row, drawer];
  }
  function initScorecards() {
    var root = $("#scorecards"); if (!root) return;
    var body = $("[data-sc-body]", root), q = $("#sc-q", root), qclr = $("[data-sc-qclear]", root), bsel = $("[data-sc-basket]", root);
    var empty = $("[data-sc-empty]", root), more = $("[data-sc-all]", root);
    if (!body) return;
    var prefix = body.getAttribute("data-prefix") || "", filt = "all", bkt = "all", easOnly = false, sortMode = "tvl", hydrated = body.hasAttribute("data-full"), loading = null;
    function rows() { return $$("tr.sc-row", body); }
    function drawerOf(r) { return $("#" + "sc-d-" + r.getAttribute("data-slug")); }
    function setOpen(r, open) {
      var d = drawerOf(r), t = $(".sc-toggle", r); if (!d) return;
      d.hidden = !open; r.classList.toggle("open", open);
      if (t) t.setAttribute("aria-expanded", String(open));
      if (open) scLive($(".sc-live", d));
    }
    function closeAll() { rows().forEach(function (r) { setOpen(r, false); }); }
    function sortDomRows() {
      var rs = rows().slice();
      rs.sort(function (a, b) {
        var na = a.getAttribute("data-name") || "", nb = b.getAttribute("data-name") || "";
        if (sortMode === "az") return na < nb ? -1 : na > nb ? 1 : 0;
        var ga = SC_RANK[a.getAttribute("data-grade")] !== undefined ? SC_RANK[a.getAttribute("data-grade")] : 9;
        var gb = SC_RANK[b.getAttribute("data-grade")] !== undefined ? SC_RANK[b.getAttribute("data-grade")] : 9;
        if (ga !== gb) return ga - gb;
        var sa = subRank(a.getAttribute("data-sub")), sb = subRank(b.getAttribute("data-sub"));
        if (sa !== sb) return sa - sb;
        var ta = parseInt(a.getAttribute("data-tvl") || "-1", 10), tb = parseInt(b.getAttribute("data-tvl") || "-1", 10);
        if (ta !== tb) return tb - ta;
        return na < nb ? -1 : na > nb ? 1 : 0;
      });
      rs.forEach(function (r) {
        var d = drawerOf(r);
        r.remove();
        body.appendChild(r);
        if (d) { d.remove(); body.appendChild(d); }
      });
    }
    function apply() {
      var t = q ? String(q.value || "").trim().toLowerCase() : "", shown = 0;
      rows().forEach(function (r) {
        var g = r.getAttribute("data-grade"), bs = (r.getAttribute("data-baskets") || "").split(" ");
        var easOk = !easOnly || r.getAttribute("data-eas") === "1";
        var ok = easOk && (filt === "all" || g === filt) && (bkt === "all" || bs.indexOf(bkt) >= 0) && (!t || (r.getAttribute("data-search") || "").indexOf(t) >= 0);
        r.hidden = !ok; if (ok) shown++;
        if (!ok) setOpen(r, false);
      });
      if (shown === 0) closeAll();   // F02: zero matches never leave a stale drawer open
      if (empty) empty.hidden = shown !== 0;
      if (qclr) qclr.hidden = !(q && q.value);
      return shown;
    }
    function hydrate() {
      if (hydrated) return Promise.resolve(true);
      if (loading) return loading;
      if (typeof fetch !== "function") return Promise.resolve(false);
      loading = fetch(body.getAttribute("data-src") || "api/v1/scorecards.json").then(function (res) { return res.json(); }).then(function (d) {
        var cards = d && Array.isArray(d.protocols) ? d.protocols.slice() : [];
        if (!cards.length) return false;
        cards.sort(function (a, b) {
          var ga = SC_RANK[a.grade] !== undefined ? SC_RANK[a.grade] : 9, gb = SC_RANK[b.grade] !== undefined ? SC_RANK[b.grade] : 9;
          if (ga !== gb) return ga - gb;
          var sa = subRank(a.deltaSubcategory), sb = subRank(b.deltaSubcategory);
          if (sa !== sb) return sa - sb;
          var ta = typeof a.tvlUsd === "number" && a.tvlUsd > 0 ? a.tvlUsd : -1, tb = typeof b.tvlUsd === "number" && b.tvlUsd > 0 ? b.tvlUsd : -1;
          if (ta !== tb) return tb - ta;
          var na = String(a.name || "").toLowerCase(), nb = String(b.name || "").toLowerCase();
          return na < nb ? -1 : na > nb ? 1 : 0;
        });
        body.textContent = "";
        var ident = {};
        try { ident = JSON.parse(body.getAttribute("data-ident") || "{}") || {}; } catch (e) { ident = {}; }
        cards.forEach(function (c) { scRows(c, prefix, ident).forEach(function (n) { body.appendChild(n); }); });
        hydrated = true;
        if (more) more.hidden = true;
        return true;
      }).catch(function () { loading = null; return false; });
      return loading;
    }
    function then(fn) { return function () { var a = arguments; body.setAttribute("data-all", ""); hydrate().then(function () { fn.apply(null, a); }); }; }
    // U4: the whole row is the trigger (the name stays the focusable button); links inside the row keep their own behaviour
    body.addEventListener("click", function (ev) {
      var t = ev.target; if (!t || !t.closest) return;
      var r = t.closest("tr.sc-row"); if (!r || t.closest("a")) return;
      var d = drawerOf(r); if (!d) return;
      setOpen(r, d.hidden);
    });
    if (q) {
      q.addEventListener("focus", function () { hydrate(); });
      q.addEventListener("input", then(function () { apply(); }));
    }
    if (qclr) qclr.addEventListener("click", function () { if (q) { q.value = ""; q.focus(); } apply(); });
    if (bsel) bsel.addEventListener("change", then(function () { bkt = String(bsel.value || "all"); apply(); }));
    $$("[data-sc-f]", root).forEach(function (b) {
      b.addEventListener("click", then(function () {
        filt = b.getAttribute("data-sc-f") || "all";
        easOnly = false;
        $$("[data-sc-f]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        apply();
      }));
    });
    $$("[data-sc-sort]", root).forEach(function (b) {
      b.addEventListener("click", then(function () {
        var sm = b.getAttribute("data-sc-sort") || "tvl";
        $$("[data-sc-sort]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        if (sm === "gaps") {
          sortMode = "tvl"; filt = "delta"; easOnly = false;
          $$("[data-sc-f]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-sc-f") === "delta")); });
        } else if (sm === "eas") {
          sortMode = "tvl"; filt = "all"; easOnly = true;
          $$("[data-sc-f]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-sc-f") === "all")); });
        } else {
          sortMode = sm === "az" ? "az" : "tvl"; easOnly = false;
          if (filt === "delta" && sm === "tvl") {
            filt = "all";
            $$("[data-sc-f]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-sc-f") === "all")); });
          }
        }
        sortDomRows();
        apply();
      }));
    });
    if (more) more.addEventListener("click", then(function () { apply(); }));
    // v4.7: /scorecards/?grade=delta|protective|aligned|observed&q=…&basket=… (closed enums; q is plain text, at most 80 chars)
    var qs = {};
    String(location.search || "").replace(/^\?/, "").split("&").forEach(function (kv) {
      var i = kv.indexOf("="); if (i > 0) { try { qs[kv.slice(0, i)] = decodeURIComponent(kv.slice(i + 1).replace(/\+/g, " ")); } catch (e) { /* malformed */ } }
    });
    var g0 = GRADE_WORD[qs.grade] ? qs.grade : null, b0 = null;
    if (bsel && typeof qs.basket === "string") $$("option", bsel).forEach(function (o) { var v = o.getAttribute("value"); if (v && v !== "all" && v === qs.basket) b0 = v; });
    var q0 = typeof qs.q === "string" ? qs.q.slice(0, 80) : "";
    if (g0 || b0 || q0) {
      then(function () {
        if (g0) { filt = g0; $$("[data-sc-f]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-sc-f") === g0)); }); }
        if (b0) { bkt = b0; bsel.value = b0; }
        if (q0 && q) q.value = q0;
        apply();
      })();
    }
    var clr = empty && $("[data-sc-clear]", empty);
    if (clr) clr.addEventListener("click", function () {
      filt = "all"; bkt = "all"; easOnly = false; sortMode = "tvl"; if (q) q.value = ""; if (bsel) bsel.value = "all";
      $$("[data-sc-f]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-sc-f") === "all")); });
      $$("[data-sc-sort]", root).forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-sc-sort") === "tvl")); });
      sortDomRows();
      apply();
    });
  }
  // hero receipt strip: the pinned, attested receipt renders instantly (text only); the live check runs through the checker
  // V6: the hero examples load their pinned receipt into the proof card (text and attributes only) and run the live check
  // N1 (v4.3): a "Try:" click also fills the checker (#pf-form chain + address, any previous error cleared) and submits it at
  // once, so the verdict-first result renders in #pf-out right under the form. One click = one live check.
  var pfSelectFromChip = null, pfSelectedMeta = null;
  function tryReceipt(b) {
    var form = $("#pf-form"), a = b.getAttribute("data-pf-address") || "";
    if (!form || !ADDR_RE.test(a)) return;
    var ch = $('select[name="chain"]', form), ad = $('input[name="address"]', form), err = $("#pf-addr-error");
    var cVal = b.getAttribute("data-pf-chain") === "base" ? "base" : "ethereum";
    if (ch) ch.value = cVal;
    if (ad) { ad.value = a; ad.setAttribute("value", a); ad.removeAttribute("aria-invalid"); }   // property + attribute: DOM snapshots agree
    if (err) { err.textContent = ""; err.hidden = true; }
    if (typeof pfSelectFromChip === "function") pfSelectFromChip(b, cVal, a);
    form.dispatchEvent(new Event("submit", { cancelable: true }));
    // P2-2 (v4.4): bring the form into view (scroll-margin-top clears the sticky top bar), so the filled address and the result
    // card right under it are seen together
    if (form.scrollIntoView) { try { form.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) { /* old browsers */ } }
  }
  function initReceipts() {
    var card = $("[data-proof-card]"), chips = $$("[data-receipt]");
    chips.forEach(function (b) {
      b.addEventListener("click", function () {
        chips.forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        tryReceipt(b);
        if (!card) return;
        var set = function (sel, v) { var n = $(sel, card); if (n) n.textContent = v; };
        set("[data-pc-name]", b.getAttribute("data-r-name") || "");
        set("[data-pc-docs]", b.getAttribute("data-r-docs") || "");
        set("[data-pc-chain]", b.getAttribute("data-r-chain") || "");
        set("[data-pc-block]", (b.getAttribute("data-r-net") || "") + " #" + num(b.getAttribute("data-r-block") || 0));
        var uid = b.getAttribute("data-r-uid") || "", u = $("[data-pc-uid]", card);
        if (u && /^0x[0-9a-fA-F]{64}$/.test(uid)) {
          if (u.tagName === "A") { u.setAttribute("href", "https://base.easscan.org/attestation/view/" + uid); u.setAttribute("title", uid); }
          u.textContent = short(uid, 10, 6);
        }
        var h = $("[data-pc-href]", card), href = b.getAttribute("data-r-href") || "";
        if (h && /^(\.\.\/)*protocols\/[a-z0-9-]+\/$/.test(href)) h.setAttribute("href", href);
      });
    });
  }
  function initHeroCheck() {
    var f = $("[data-hero-check]"), pf = $("#pf-form"); if (!f || !pf) return;
    f.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var ch = $('select[name="chain"]', pf), ad = $('input[name="address"]', pf);
      if (ch) ch.value = ($('select[name="chain"]', f) || {}).value === "base" ? "base" : "ethereum";
      if (ad) ad.value = String(($('input[name="address"]', f) || {}).value || "").trim();
      pf.dispatchEvent(new Event("submit", { cancelable: true }));
      var hin = $('input[name="address"]', f);   // the checker validates synchronously: mirror its aria state onto the hero input
      if (hin && ad && ad.getAttribute("aria-invalid") === "true") { hin.setAttribute("aria-invalid", "true"); hin.setAttribute("aria-describedby", "pf-msg"); }
      else if (hin) { hin.removeAttribute("aria-invalid"); hin.removeAttribute("aria-describedby"); }
      var box = $(".pf"); if (box) { try { box.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) { /* old browsers */ } }
    });
  }
  function initRefresh() {
    $$("[data-radar-refresh]").forEach(function (b) { b.addEventListener("click", function () { initLiveTimelocks(); initAges(); }); });
  }

  // ---- first-party beacon hooks: b.js defines window.pactaBeacon (and applies DNT / https / redaction); without it
  //      nothing is sent. copy_mcp_url / copy_curl by what a copy button copies, copy_skill_md, primary CTAs. --------
  function initBeaconHooks() {
    document.addEventListener("click", function (ev) {
      var B = window.pactaBeacon, x = ev.target, c, a, q, t;
      if (typeof B !== "function" || !x || !x.closest) return;
      if ((c = x.closest(".copy"))) {
        q = c.getAttribute("data-copy");
        if (q === null) { t = c.closest(".term"); t = t && t.querySelector("pre"); q = t ? t.textContent : ""; }
        if (/\/mcp\b/.test(q)) B("copy_mcp_url"); else if (/^curl /.test(q)) B("copy_curl");
      } else if ((a = x.closest("a"))) {
        if (/SKILL\.md$/.test(a.getAttribute("href") || "")) B("copy_skill_md");
        else if (a.closest('a.primary,a[data-variant="default"],.memo-foot a,a[data-cta]')) B("cta_click");
      }
    }, true);
  }

  // ---- X Ads conversion measurement (pixel rjbqn): external queue in JS (0 'unsafe-inline' in script-src), host-gated
  //      so uwt.js loads ONLY on pacta.wtf and pacta.fractalneurons.com (staging / localhost keep window.__pactaTwqEvents
  //      in memory with zero network calls to X). Lead (tw-rjbqn-rjhie) dedupes once per page load; Purchase (tw-rjbqn-rjhif)
  //      fires only on non-canary, non-replay /v1/orders/verify 200 responses and dedupes orderId in browser storage.
  var X_PIXEL_ID = "rjbqn", X_LEAD_EVENT = "tw-rjbqn-rjhie", X_PURCHASE_EVENT = "tw-rjbqn-rjhif";
  var X_UWT_SRC = "https://static.ads-twitter.com/uwt.js", X_PURCHASE_KEY = "pacta-x-purchased";
  var xLeadSent = false, xPurchasedMem = {};
  function xIsProdHost() {
    var h = String((location && location.hostname) || "");
    return h === "pacta.wtf" || h === "pacta.fractalneurons.com";
  }
  function xCallTwq() {
    var a = Array.prototype.slice.call(arguments);
    if (typeof window.twq === "function") {
      var q = window.__pactaTwqEvents, n0 = Array.isArray(q) ? q.length : 0;
      window.twq.apply(window, a);
      if (Array.isArray(q) && q.length === n0) q.push(a);
    }
  }
  function initXPixel() {
    if (!Array.isArray(window.__pactaTwqEvents)) window.__pactaTwqEvents = [];
    if (!window.twq) {
      var s = function () {
        var a = Array.prototype.slice.call(arguments);
        window.__pactaTwqEvents.push(a);
        if (s.exe) s.exe.apply(s, a); else s.queue.push(a);
      };
      s.version = "1.1";
      s.queue = [];
      window.twq = s;
    }
    // /check/ never loads the X tag: an address pasted there (or carried in ?address=) reaches only the two public RPCs
    if ($("[data-nf]") || window.pactaRescued || $("[data-ck-page]")) return;
    xCallTwq("config", X_PIXEL_ID);
    if (xIsProdHost() && !isInternalQa() && !$('script[src="' + X_UWT_SRC + '"]')) {
      var sc = document.createElement("script");
      sc.async = true;
      sc.setAttribute("async", "");
      sc.setAttribute("src", X_UWT_SRC);
      var hd = document.head || $("head") || document.documentElement;
      if (hd) hd.appendChild(sc);
    }
  }
  function xTrackLead() {
    if (xLeadSent || isInternalQa()) return;
    xLeadSent = true;
    try { xCallTwq("event", X_LEAD_EVENT, {}); } catch (e) { /* ignore */ }
  }
  function xTrackPurchase(j, s, isReplay, txHash) {
    if (!j || j.internalCanary === true || j.qa_test === true || isReplay) return;
    var orderId = String(j.orderId || j.order_id || j.id || txHash || "").trim();
    if (!orderId || own(xPurchasedMem, orderId)) return;
    var seen = [];
    try {
      var raw = localStorage.getItem(X_PURCHASE_KEY);
      var parsed = raw ? JSON.parse(raw) : [];
      if (Array.isArray(parsed)) seen = parsed;
    } catch (e) { seen = []; }
    if (seen.indexOf(orderId) >= 0) return;
    xPurchasedMem[orderId] = 1;
    seen.push(orderId);
    if (seen.length > 50) seen = seen.slice(seen.length - 50);
    try { localStorage.setItem(X_PURCHASE_KEY, JSON.stringify(seen)); } catch (e) { /* storage disabled */ }
    try {
      xCallTwq("event", X_PURCHASE_EVENT, { value: Number(s.amount), currency: "USD", conversion_id: orderId });
    } catch (e) { /* ignore */ }
  }

  // ---- copy to clipboard (works on http(s) and file://) ---------------------------------------------
  function copyText(text) {
    function legacy() {
      return new Promise(function (resolve, reject) {
        var ta = el("textarea", { readonly: "", style: "position:fixed;top:-1000px;opacity:0" });
        ta.value = text; document.body.appendChild(ta); ta.select();
        try { document.execCommand("copy") ? resolve() : reject(); } catch (e) { reject(e); } finally { ta.remove(); }
      });
    }
    // the async Clipboard API can be refused (permissions, embedded contexts): fall back to the selection copy
    if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text).then(null, legacy);
    return legacy();
  }

  function flash(btn, ok) {
    var s = $("span", btn) || btn;
    if (!btn.hasAttribute("data-label")) btn.setAttribute("data-label", s.textContent);
    clearTimeout(btn._t);
    btn.classList.toggle("done", ok);
    s.textContent = ok ? "Copied" : "Press Ctrl+C";
    btn._t = setTimeout(function () { s.textContent = btn.getAttribute("data-label"); btn.classList.remove("done"); }, 1600);
  }
  function initCopy() {
    document.addEventListener("click", function (ev) {
      var b = ev.target && ev.target.closest ? ev.target.closest("[data-copy],[data-copy-from],[data-copy-term]") : null;
      if (!b) return;
      ev.preventDefault(); ev.stopPropagation();
      var src = b.hasAttribute("data-copy-term") ? $("pre", b.closest(".term")) : $("#" + b.getAttribute("data-copy-from"));
      var text = b.hasAttribute("data-copy") ? b.getAttribute("data-copy") : (src ? src.textContent : "");
      if (b.hasAttribute("data-copy-prefix")) text = b.getAttribute("data-copy-prefix") + "\n" + text;   // e.g. "To: <address>" + the brief
      copyText(text).then(function () {
        flash(b, true);
        toast("Copied to clipboard");
        var st = $("#req-status"); if (st && b.closest("#req-form, .req-side")) st.textContent = "Copied. Paste it into an email to " + REQ_TO + " from any mail app.";
      }, function () { flash(b, false); toast("Copy failed: select the text and press Ctrl+C"); });
    });
  }

  // ---- data -------------------------------------------------------------------------------------------
  var DATA = null, BYID = {};
  function loadData() {
    return fetch(document.documentElement.getAttribute("data-api") || "api/v1/index.json")
      .then(function (r) { return r.json(); })
      .then(function (d) { DATA = d; d.entries.forEach(function (e) { BYID[e.id] = e; }); return d; });
  }

  // ---- homepage hydration (V04): the static page ships a curated sample; the full record set comes from /api/v1/index.json on
  //      interaction (search, filter, basket, Show all, a #r- link, Open in inspector). Mirrors index_rows() in build_site.py.
  var EXPL = { ethereum: ["Etherscan", "https://etherscan.io"], base: ["Basescan", "https://basescan.org"] };
  var CHAIN_LABEL = { ethereum: "Ethereum Mainnet (chain id 1)", base: "Base Mainnet (chain id 8453)" };
  function ensureData() { return DATA ? Promise.resolve(DATA) : loadData(); }
  function sortedEntries(d) {
    return d.entries.map(function (e, i) { return [e, i]; }).sort(function (x, y) {
      var a = x[0], b = y[0], pa = a.protocol.toLowerCase(), pb = b.protocol.toLowerCase();
      return (b.sprint - a.sprint) || (pa < pb ? -1 : pa > pb ? 1 : 0) || (x[1] - y[1]);
    }).map(function (x) { return x[0]; });
  }
  function explorerLink(e) {
    var x = EXPL[chainOf(e)];
    return arrowLink({ href: x[1] + "/block/" + e.block_number, target: "_blank", rel: "noopener" }, x[0], "up-right");
  }
  function searchText(e) {
    return ["protocol", "category", "surface", "target_contract", "target_label", "onchain_observed", "classification", "sprint"]
      .map(function (k) { return e[k] === undefined || e[k] === null ? "" : String(e[k]); }).join(" ").toLowerCase();
  }
  function indexRow(e) {
    var proofEl = e.base_eas_uid ? arrowLink({ href: "https://base.easscan.org/attestation/view/" + e.base_eas_uid, target: "_blank", rel: "noopener" }, "EAS", "up-right")
      : el("span", { "class": "muted", text: "Hash-pinned" });
    var row = el("tr", { "data-class": e.classification, "class": "rec", "data-id": e.id, "data-search": searchText(e) }, [
      el("td", {}, [el("b", { "class": "ell", text: e.protocol }), el("span", { "class": "sub ell", text: e.category })]),
      el("td", { "class": "hide-s" }, [el("span", { "class": "ell", text: e.target_label }), el("span", { "class": "sub" }, hexref(e.target_contract))]),
      el("td", {}, [recBadge(e)]),
      el("td", { "class": "hide-m num nowrap" }, [secs(e.observed_delay_seconds) + " ", el("span", { "class": "muted", text: "/ " + secs(e.documented_delay_seconds) })]),
      el("td", { "class": "hide-m nowrap" }, [el("span", { "class": "num", text: "S" + e.sprint + " · #" + num(e.block_number) }), el("span", { "class": "sub" }, [proofEl])]),
      el("td", { "class": "x" }, [el("a", { "class": "inspect-btn", href: "#r-" + e.id, "aria-expanded": "false", "aria-controls": "r-" + e.id, text: "Details" })])]);
    var repo = "https://github.com/Fractal-Neurons/pacta/blob/main/";
    var kv = el("dl", { "class": "kv" }, [
      el("dt", { text: "Pinned block" }), el("dd", {}, [CHAIN_LABEL[chainOf(e)] + " ", el("span", { "class": "num", text: "#" + num(e.block_number) }), " · ", explorerLink(e), " · "].concat(hexref(e.block_hash, 8, 6))),
      el("dt", { text: "Delay" }), el("dd", {}, [delayCmp(e)]),
      el("dt", { text: "Summary" }), el("dd", {}, [arrowLink({ href: repo + e.summary_doc, target: "_blank", rel: "noopener" }, "Attested summary document", "up-right")]),
      el("dt", { text: "SHA-256" }), el("dd", {}, hexref(e.summary_sha256, 10, 6)),
      el("dt", { text: "Proof" }), el("dd", {}, [proof(e)])]);
    var drawer = el("tr", { "class": "drawer", id: "r-" + e.id }, [el("td", { colspan: "6" }, [el("div", { "class": "drawer-in" }, [
      el("div", {}, [el("p", { "class": "drawer-title", text: e.surface }), el("span", { "class": "label", text: "On-chain observation" }),
        el("p", { "class": "obs-text" }, prose(e.onchain_observed || "")),
        el("p", { "class": "obs-text" }, [el("span", { "class": "label", text: "Documented" }), el("br")].concat(prose(e.documented_reference || ""))),
        el("p", { "class": "obs-text" }, [el("button", { "class": "linkish", type: "button", "data-inspect": e.id, text: "Open in inspector ↑" })])]),
      el("div", {}, [kv, term(castCmd(e))])])])]);
    return [row, drawer];
  }

  // ---- record rendering (mirrors sheet() in tools/build_site.py) -------------------------------------
  var CLS = { parameter_delta: ["delta", "Parameter delta"], protective_delta: ["protect", "Protective delta"], aligned_baseline: ["", "Aligned baseline"] };
  function badge(c, text, extra) { var k = CLS[c] || CLS.aligned_baseline; return el("span", { "class": ("badge " + (extra || k[0])).trim(), text: text || k[1] }); }
  // a record of a protocol whose comparison does not establish a documented breach (index.json scorecard_status_overrides, from
  // tools/scorecard_corrections.json) shows the neutral status, never "Parameter delta"
  function recBadge(e) {
    // a record a later reading supersedes (index.json superseded_records): its label ("Superseded" / "Closed on chain"), never its old class
    var sup = DATA && DATA.superseded_records ? DATA.superseded_records[e.id] : null;
    if (sup) return el("span", { "class": "badge plain", "data-superseded-by": String(sup.by || ""), text: String(sup.label || "Superseded") });
    var o = DATA && DATA.scorecard_status_overrides ? DATA.scorecard_status_overrides[e.id] : null;
    return o && (o.status === "unresolved" || o.status === "recent_change" || o.status === "docs_updated")
      ? el("span", { "class": "badge " + o.status, text: String(o.label || (o.status === "unresolved" ? "Unresolved" : "Changed recently")) })
      : badge(e.classification);
  }
  // Exact compact duration: 0 -> 0s, 1 -> 1s, 86400 -> 1d, 129600 -> 1d 12h (mirrors secs() in tools/build_site.py)
  function secs(s) {
    if (s === null || s === undefined) return "—";
    var parts = []; s = Math.floor(s);
    [["d", 86400], ["h", 3600], ["m", 60], ["s", 1]].forEach(function (u) {
      if (s >= u[1]) { parts.push(Math.floor(s / u[1]) + u[0]); s = s % u[1]; }
    });
    return parts.join(" ") || "0s";
  }
  function copyBtn(v, label) {
    return el("button", { "class": "copy", "data-slot": "button", "data-variant": "ghost", "data-size": "sm", type: "button", "data-copy": v,
      "aria-label": "Copy " + String(v) }, [el("span", { text: label || "Copy" })]);
  }
  function hexref(v, a, b) { return [el("span", { "class": "addr", title: v, text: short(v, a || 6, b || 4) }), copyBtn(v)]; }
  function delayCmp(e) {
    var o = e.observed_delay_seconds, d = e.documented_delay_seconds;
    if ((o === null || o === undefined) && (d === null || d === undefined)) return el("span", { "class": "muted", text: "No timelock delay in this record" });
    var warn = o !== null && o !== undefined && d !== null && d !== undefined && o !== d;
    return el("span", { "class": "cmp" }, [
      el("span", { "class": "chip obs" + (warn ? " warn" : "") }, [el("i", { text: "Observed" }), el("b", { text: secs(o) })]),
      el("span", { "class": "vs", text: "vs" }),
      el("span", { "class": "chip" }, [el("i", { text: "Docs" }), el("b", { text: secs(d) })])]);
  }
  function multisig(text) {
    var seen = []; (text.match(/\b\d+-of-\d+\b/g) || []).forEach(function (x) { if (seen.indexOf(x) < 0) seen.push(x); });
    return seen.length ? seen.join(" · ") : null;
  }
  function proxyAdmin(text) {
    var m = text.match(/ProxyAdmin \((0x[0-9a-fA-F]{40})\)/) || text.match(/admin\(\) = [A-Za-z ]*\((0x[0-9a-fA-F]{40})\)/);
    return m ? m[1] : null;
  }
  // Runnable as-is: full signature + every argument (call_signature / call_args in /api/v1/index.json).
  // A record's chain (index.json records without one are Ethereum Mainnet); the RPC variable is never taken from the feed.
  function chainOf(e) { return e && e.chain === "base" ? "base" : "ethereum"; }
  function castCmd(e) {
    var rpc = '--rpc-url "' + (chainOf(e) === "base" ? "$BASE_RPC_URL" : "$ETH_RPC_URL") + '"';
    var first = e.check_type === "eth_getStorageAt"
      ? "cast storage " + e.target_contract + " \\\n  " + e.selector_or_slot + " \\\n  --block " + e.block_number + " " + rpc
      : "cast call " + e.target_contract + ' \\\n  "' + (e.call_signature || e.selector_or_slot) + '"' +
        (e.call_args && e.call_args.length ? " " + e.call_args.join(" ") : "") + " \\\n  --block " + e.block_number + " " + rpc;
    return first + "\ncast block " + e.block_number + " --field hash " + rpc + "\n# expect " + e.block_hash;
  }
  function term(cmd, title, what) {
    var b = el("button", { "class": "copy", "data-slot": "button", "data-variant": "ghost", "data-size": "sm", type: "button", "data-copy-term": "",
      "aria-label": what || ("Copy command: " + (title || "command")) }, [el("span", { text: "Copy" })]);
    return el("div", { "class": "term" }, [el("div", { "class": "term-h" }, [el("span", { text: title || "Reproduce on any archive node" }), b]),
      el("pre", { text: cmd })]);
  }
  function proof(e) {
    if (e.base_eas_uid) return arrowLink({ href: "https://base.easscan.org/attestation/view/" + e.base_eas_uid, target: "_blank", rel: "noopener" }, "Base EAS attestation " + short(e.base_eas_uid, 6, 4), "up-right");
    return el("span", { text: "Pending Base EAS batch attestation · pinned by block hash and summary SHA-256" });
  }
  // 32-byte hashes in prose are shortened with the full value in a tooltip (mirrors prose() in build_site.py)
  function prose(text) {
    var out = [], last = 0, re = /0x[0-9a-fA-F]{64}(?![0-9a-fA-F])/g, m;
    while ((m = re.exec(text))) {
      out.push(text.slice(last, m.index));
      out.push(el("span", { "class": "hx", title: m[0], text: short(m[0], 8, 6) }));
      last = m.index + m[0].length;
    }
    out.push(text.slice(last));
    return out;
  }
  // "What differs" (mirrors tools/control_diff.py for one record): Safe thresholds paired by k (then n), timelock delays compared;
  // a flagged record with no structured pair lists its surface with the first observed / documented sentence. Text only.
  function thresholds(t) {
    var out = [], re = /\b(\d{1,2})\s*-?\s*of\s*-?\s*(\d{1,2})\b/gi, m;
    while ((m = re.exec(t || ""))) { var k = +m[1], n = +m[2], key = k + "-of-" + n; if (k <= n && out.indexOf(key) < 0) out.push(key); }
    return out;
  }
  function fmtDelay(s) {
    if (typeof s !== "number") return null;
    if (s === 0) return "0 s (no delay)";
    var u = [["d", 86400], ["h", 3600], ["min", 60]];
    for (var i = 0; i < u.length; i++) if (s % u[i][1] === 0) return (s / u[i][1]) + " " + u[i][0];
    return s + " s";
  }
  // visible text of a quoted documentation excerpt: Markdown bold (**x**) and inline TeX ($5/9$) markers removed (mirrors build_site.plain)
  function plainText(t) {
    return String(t || "").replace(/\*\*([^*\n]+)\*\*|__([^_\n]+)__/g, function (m, a, b) { return a || b; })
      .replace(/\$([0-9][0-9\/.,+\- ]*)\$/g, "$1").replace(/\s*\(record\s+[a-z0-9_-]+\)/g, "");
  }
  function firstSentence(t) {
    t = plainText(t).replace(/\s+/g, " ").trim();
    // the first '.' or ';' followed by a space (or the end); a ';' inside parentheses never ends the sentence (mirrors control_diff.py)
    // ...and never inside an open quotation ('…' / "…"; an apostrophe inside a word is not a quote; mirrors control_diff.py)
    var Q = { "'": "'", '"': '"', "\u2018": "\u2019", "\u201c": "\u201d" };
    for (var i = 0, d = 0, q = null; i < t.length; i++) {
      var c = t.charAt(i), pv = i ? t.charAt(i - 1) : " ", nx = i + 1 < t.length ? t.charAt(i + 1) : " ";
      if (q) { if (c === Q[q] && !(c === "'" && /[A-Za-z0-9]/.test(nx))) q = null; continue; }
      if (Q[c] && !/[A-Za-z0-9]/.test(pv) && nx !== " ") { q = c; continue; }
      if (c === "(") d++; else if (c === ")") d--;
      if (i > 0 && (c === "." || (c === ";" && d <= 0)) && (i + 1 === t.length || t.charAt(i + 1) === " ")) { t = t.slice(0, i + 1); break; }
    }
    return t.length <= 220 ? t : t.slice(0, 219).replace(/\s+$/, "") + "…";
  }
  function whatDiffers(e) {
    if (e.classification !== "parameter_delta" && e.classification !== "protective_delta") return null;
    var changed = [], matched = [], paired = false, obs = thresholds(e.onchain_observed), doc = thresholds(e.documented_reference);
    doc.forEach(function (d) {
      // only a protective record lists a matching parameter as "matched" (mirrors tools/control_diff.py)
      if (obs.indexOf(d) >= 0) { if (e.classification === "protective_delta") matched.push([e.surface || e.target_label || "Safe threshold", d]); return; }
      var dk = d.split("-of-"), o = obs.filter(function (x) { return x.split("-of-")[0] === dk[0] && doc.indexOf(x) < 0; })[0]
        || obs.filter(function (x) { return x.split("-of-")[1] === dk[1] && doc.indexOf(x) < 0; })[0];
      if (o) { changed.push([e.surface || e.target_label || "Safe threshold", o, d]); paired = true; }
    });
    var od = fmtDelay(e.observed_delay_seconds), dd = fmtDelay(e.documented_delay_seconds);
    var dl = e.surface || e.target_label || "Timelock delay";   // the record's own scope, never reduced to the bare generic label
    if (od && dd) { if (e.observed_delay_seconds === e.documented_delay_seconds) { if (e.classification === "protective_delta") matched.push([dl, od]); } else { changed.push([dl, od, dd]); paired = true; } }
    if (!paired) changed.push([e.surface || e.id, firstSentence(e.onchain_observed), firstSentence(e.documented_reference)]);
    return { changed: changed, matched: matched };
  }
  function whatDiffersBox(e) {
    var wd = whatDiffers(e); if (!wd) return null;
    var co = DATA && DATA.scorecard_wording_overrides ? DATA.scorecard_wording_overrides[e.id] : null;
    if (co) {   // a declarative correction: its headline and pinned block lead, its scope follows; no generic per-parameter lines
      var cb = el("div", { "class": "whatdiffers" + (co.unresolved || co.docsUpdated ? " unresolved" : co.recentChange ? " recent_change" : ""), "data-what-differs": "" },
        [el("h2", { "class": "wd-h", text: co.unresolved ? "Verification scope" : co.docsUpdated ? "Docs updated" : co.recentChange ? "Changed recently" : "What differs" })]);
      if (co.headline) cb.appendChild(el("p", { "class": "wd-lead", "data-wd-headline": "" }, [el("strong", { text: String(co.headline) }), " ",
        el("span", { "class": "wd-block mono", text: "(#" + num(co.pinnedBlock) + ")" })]));
      if (co.scope) cb.appendChild(el("p", { "class": "wd-scope", "data-wd-scope": "", text: String(co.scope) }));
      if (wd.matched.length) {
        cb.appendChild(el("p", { "class": "wd-l", text: "Matched" }));
        var cm = el("ul", { "class": "wd-matched" });
        wd.matched.forEach(function (m) { cm.appendChild(el("li", { "data-wd-matched": "", text: m[0] + ": " + m[1] })); });
        cb.appendChild(cm);
      }
      return cb;
    }
    var box = el("div", { "class": "whatdiffers", "data-what-differs": "" }, [el("h2", { "class": "wd-h", text: "What differs" }),
      el("p", { "class": "wd-l", text: "Changed / discrepant" })]);
    var ul = el("ul", { "class": "wd-changed" });
    wd.changed.forEach(function (c) {
      ul.appendChild(el("li", { "data-wd-changed": "" }, [el("b", { text: c[0] }), ": ", el("span", { "class": "obs", text: c[1] }), " observed vs ",
        el("span", { "class": "doc", text: c[2] }), " documented"]));
    });
    box.appendChild(ul);
    if (wd.matched.length) {
      box.appendChild(el("p", { "class": "wd-l", text: "Matched" }));
      var um = el("ul", { "class": "wd-matched" });
      wd.matched.forEach(function (m) { um.appendChild(el("li", { "data-wd-matched": "", text: m[0] + ": " + m[1] })); });
      box.appendChild(um);
    }
    return box;
  }
  function renderSheet(e) {
    var panel = $("#insp-panel"); if (!panel || !e) return;
    var obs = e.onchain_observed || "", ms = multisig(obs), pa = proxyAdmin(obs);
    var repo = "https://github.com/Fractal-Neurons/pacta/blob/main/";
    var rows = [
      ["Category", [e.category]],
      ["Target contract", [e.target_label + " · "].concat(hexref(e.target_contract))],
      ["Timelock delay", [delayCmp(e)]]];
    if (ms) rows.push(["Safe quorum", [el("span", { "class": "mono", text: ms })]]);
    if (pa) rows.push(["EIP-1967 ProxyAdmin", hexref(pa)]);
    rows.push(["Pinned block", [chainOf(e) === "base" ? "Base " : "", el("span", { "class": "num", text: "#" + num(e.block_number) }), " ",
      badge(null, "Scanner-pinned (L1 finalized)", "final")]]);
    rows.push(["Canonical block hash", hexref(e.block_hash, 8, 6)]);
    rows.push(["Proof", [proof(e)]]);
    rows.push(["Summary", [arrowLink({ href: repo + e.summary_doc, target: "_blank", rel: "noopener" }, e.summary_doc.split("/").pop(), "up-right"), " · SHA-256 "].concat(hexref(e.summary_sha256, 8, 4))]);
    var dl = el("dl", { "class": "kv" });
    rows.forEach(function (r) { dl.appendChild(el("dt", { text: r[0] })); dl.appendChild(el("dd", {}, r[1])); });
    panel.textContent = "";
    panel.appendChild(el("div", { "class": "sheet-h" }, [el("h3", { text: e.protocol }), recBadge(e)]));
    panel.appendChild(el("p", { "class": "sheet-sub", text: e.surface }));
    var wdb = whatDiffersBox(e); if (wdb) panel.appendChild(wdb);
    panel.appendChild(dl);
    panel.appendChild(el("p", { "class": "obs-text" }, prose(obs)));
    panel.appendChild(term(castCmd(e)));
    panel.appendChild(el("p", { "class": "pf-section", text: "Pinned documentation comparison above; replay the same read live:" }));
    panel.appendChild(liveVerifyBtn("Verify live on RPC", function () {
      var ch = chainOf(e), slot = e.check_type === "eth_getStorageAt";
      return liveBlock(ch).then(function (b) {
        var call = slot ? rpcCall(ch, "eth_getStorageAt", [e.target_contract, e.selector_or_slot, b.hex])
          : rpcCall(ch, "eth_call", [{ to: e.target_contract, data: e.repro_calldata || e.selector_or_slot }, b.hex]);
        return call.then(function (x) {
          return ["Live at block #" + b.n + " (" + b.hex + "): " + (slot ? "slot " + e.selector_or_slot : (e.call_signature || "call")),
            "Raw: " + String(x.result), "Decoded: " + decodeWord(x.result), hosts(b, x) + " · " + (b.ms + x.ms) + " ms"];
        });
      });
    }));
  }

  // ---- inspector workbench ---------------------------------------------------------------------------
  function initInspector() {
    var list = $("#insp-list"); if (!list) return;
    var q = $("#insp-q"), count = $("#insp-count"), filt = "all", hydrated = false, bkt = "all";
    var bRules = {};
    $$("[data-insp-basket]").forEach(function (b) {
      var k = b.getAttribute("data-insp-basket"), rx = b.getAttribute("data-basket-re");
      try { bRules[k] = { re: rx ? new RegExp(rx, "i") : null, chain: b.getAttribute("data-basket-chain") }; } catch (e) { /* skip */ }
    });
    function inBasket(e) {
      if (bkt === "all") return true;
      var r = bRules[bkt]; if (!r || !e) return false;
      return !!((r.re && r.re.test(e.category || "")) || (r.chain && chainOf(e) === r.chain));
    }
    var links = $$("a[data-id]", list);
    function inspItem(e) {
      var dc = (CLS[e.classification] || CLS.aligned_baseline)[0];
      return el("li", {}, [el("a", { href: "#r-" + e.id, "data-id": e.id, "data-class": e.classification }, [
        el("span", { "class": ("dot " + dc).trim() }), el("span", { "class": "p", text: e.protocol }), el("span", { "class": "sp", text: "S" + e.sprint }),
        el("span", { "class": "s", text: e.surface })])]);
    }
    function hydrate() {
      if (hydrated) return Promise.resolve();
      return ensureData().then(function (d) {
        if (hydrated) return;
        hydrated = true;
        var cur = links.filter(function (a) { return a.getAttribute("aria-current") === "true"; })[0];
        var curId = cur ? cur.getAttribute("data-id") : null;
        list.textContent = "";
        sortedEntries(d).forEach(function (e) { list.appendChild(inspItem(e)); });
        links = $$("a[data-id]", list);
        links.forEach(function (a) { a.setAttribute("aria-current", String(a.getAttribute("data-id") === curId)); });
        $$("[data-insp-all]").forEach(function (b) { b.hidden = true; });
      });
    }
    function select(id, scroll) {
      var e = BYID[id]; if (!e) return false;
      links.forEach(function (a) { a.setAttribute("aria-current", String(a.getAttribute("data-id") === id)); });
      renderSheet(e);
      if (scroll) $("#inspector").scrollIntoView({ behavior: "smooth", block: "start" });
      return true;
    }
    var panel = $("#insp-panel"), empty = null;
    function clearFilters() {
      if (q) q.value = ""; filt = "all"; bkt = "all";
      $$("[data-insp-basket]").forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-insp-basket") === "all")); });
      $$(".bench-filter button").forEach(function (o) { o.setAttribute("aria-pressed", String(o.getAttribute("data-f") === "all")); });
      apply();
    }
    function showEmpty(on) {
      if (!panel) return;
      if (on && !empty) {
        empty = el("div", { "class": "insp-empty", "data-insp-empty": "" }, [el("p", { text: "No record matches these filters." })]);
        var btn = el("button", { type: "button", "class": "btn sm", "data-insp-clear": "", text: "Clear filters" });
        btn.addEventListener("click", clearFilters);
        empty.appendChild(btn);
        panel.parentNode.appendChild(empty);
      }
      if (empty) empty.hidden = !on;
      panel.hidden = !!on;
    }
    function apply() {
      var t = (q && q.value || "").trim().toLowerCase(), shown = 0;
      links.forEach(function (a) {
        var e = BYID[a.getAttribute("data-id")];
        var hay = e ? JSON.stringify(e).toLowerCase() : a.textContent.toLowerCase();
        var ok = (filt === "all" || a.getAttribute("data-class") === filt) && (!t || hay.indexOf(t) >= 0) && inBasket(e);
        a.parentNode.hidden = !ok; if (ok) shown++;
      });
      if (count) count.textContent = shown + " of " + links.length + " records";
      var vis = links.filter(function (a) { return !a.parentNode.hidden; });
      showEmpty(vis.length === 0);
      var cur = links.filter(function (a) { return a.getAttribute("aria-current") === "true"; })[0];
      if (vis.length && (!cur || cur.parentNode.hidden)) select(vis[0].getAttribute("data-id"), false);
    }
    list.addEventListener("click", function (ev) {
      var a = ev.target.closest("a[data-id]"); if (!a || !DATA) return;   // without data, the link opens the index drawer
      ev.preventDefault(); select(a.getAttribute("data-id"), false);
    });
    list.addEventListener("keydown", function (ev) {
      if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
      var vis = links.filter(function (a) { return !a.parentNode.hidden; }), i = vis.indexOf(document.activeElement);
      if (i < 0) return; ev.preventDefault();
      var n = vis[Math.max(0, Math.min(vis.length - 1, i + (ev.key === "ArrowDown" ? 1 : -1)))]; n.focus(); select(n.getAttribute("data-id"), false);
    });
    function hydrated_(fn) { return function () { var self = this, args = arguments; hydrate().then(function () { fn.apply(self, args); }, function () { fn.apply(self, args); }); }; }
    if (q) {
      q.addEventListener("focus", function () { hydrate().catch(function () { /* the sample keeps working */ }); });
      q.addEventListener("input", hydrated_(function () {
        apply();
        var first = links.filter(function (a) { return !a.parentNode.hidden; })[0];
        if (first && q.value.trim()) select(first.getAttribute("data-id"), false);
      }));
    }
    $$(".bench-filter button").forEach(function (b) {
      b.addEventListener("click", hydrated_(function () {
        filt = b.getAttribute("data-f");
        $$(".bench-filter button").forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        apply();
      }));
    });
    $$("[data-insp-all]").forEach(function (b) { b.addEventListener("click", hydrated_(function () { apply(); })); });
    $$("[data-insp-basket]").forEach(function (b) {
      b.addEventListener("click", hydrated_(function () {
        bkt = b.getAttribute("data-insp-basket") || "all";
        $$("[data-insp-basket]").forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        apply();
      }));
    });
    document.addEventListener("click", function (ev) {
      var b = ev.target.closest("[data-inspect]"); if (!b || !DATA) return;
      ev.preventDefault(); select(b.getAttribute("data-inspect"), true);
    });
  }

  // ---- public index: filter + inline drawers ---------------------------------------------------------
  function initIndex() {
    var tbody = $("#matrix tbody"), rows = $$("#matrix tbody tr.rec"); if (!rows.length || !tbody) return;
    var q = $("#matrix-q"), count = $("#matrix-count"), cls = "all", hydrated = false;
    function hydrate() {
      if (hydrated) return Promise.resolve();
      return ensureData().then(function (d) {
        if (hydrated) return;
        hydrated = true;
        tbody.textContent = "";
        sortedEntries(d).forEach(function (e) { indexRow(e).forEach(function (n) { tbody.appendChild(n); }); });
        rows = $$("#matrix tbody tr.rec");
        $$("[data-ix-all]").forEach(function (b) { b.hidden = true; });
      });
    }
    function drawer(r) { return document.getElementById("r-" + r.getAttribute("data-id")); }
    function toggle(r, open) {
      var d = drawer(r); if (!d) return;
      open = open === undefined ? !d.classList.contains("open") : open;
      d.classList.toggle("open", open); r.classList.toggle("open", open);
      var b = $(".inspect-btn", r); if (b) { b.setAttribute("aria-expanded", String(open)); b.textContent = open ? "Close" : "Details"; }
    }
    function apply() {
      var t = (q && q.value || "").trim().toLowerCase(), shown = 0;
      rows.forEach(function (r) {
        var ok = (cls === "all" || r.getAttribute("data-class") === cls) && (!t || r.getAttribute("data-search").indexOf(t) >= 0);
        r.hidden = !ok; if (!ok) toggle(r, false); else shown++;
      });
      if (count) count.textContent = shown + " of " + rows.length + " records shown";
    }
    tbody.addEventListener("click", function (ev) {
      var r = ev.target.closest("tr.rec"); if (!r) return;
      if (ev.target.closest("a:not(.inspect-btn),button")) return;
      ev.preventDefault(); toggle(r);
    });
    function after(fn) { return function () { var a = arguments; hydrate().then(function () { fn.apply(null, a); }, function () { fn.apply(null, a); }); }; }
    if (q) q.addEventListener("input", after(apply));
    $$("#index .seg button").forEach(function (b) {
      b.addEventListener("click", after(function () {
        cls = b.getAttribute("data-class");
        $$("#index .seg button").forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        apply();
      }));
    });
    $$("[data-ix-all]").forEach(function (b) { b.addEventListener("click", after(apply)); });
    function openRow(id, smooth) {
      var r = rows.filter(function (x) { return x.getAttribute("data-id") === id; })[0];   // no selector parsing
      if (r) { r.hidden = false; toggle(r, true); r.scrollIntoView(smooth ? { behavior: "smooth", block: "center" } : { block: "center" }); return; }
      if (hydrated) return;
      hydrate().then(function () { if (rows.some(function (x) { return x.getAttribute("data-id") === id; })) openRow(id, smooth); }, function () { /* sample only */ });
    }
    function openFromHash() {
      var m = location.hash.match(/^#r-(.+)$/); if (!m) return;
      var id = m[1];
      try { id = decodeURIComponent(id); } catch (e) { /* keep the raw fragment */ }
      openRow(id, false);
    }
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest("a[data-open]"); if (!a) return;
      ev.preventDefault();
      openRow(a.getAttribute("data-open"), true);
    });
    window.addEventListener("hashchange", openFromHash);
    openFromHash();
    apply();
  }

  // ---- request builder: brief + GitHub intake + Gmail compose + copy ---------------------------------
  // Tracks: dossier (default), the free doc-update queue, high-throughput API SLA (a retired alerts tier opens the default). The
  // public data itself is free for everyone, so nothing here gates access. GitHub dropdown strings must match
  // .github/ISSUE_TEMPLATE/request-scan.yml. Paid tracks settle by Option A (commercial invoice, default) or Option B
  // (direct on-chain USDC to the Pacta treasury, an EOA).
  var REQ_TO = "pacta@dri.network";
  var SPONSOR_POOL_ADDRESS = "";
  var TRACK = {
    community: ["Free doc-update & post-fix queue (unscheduled)", "Free doc-update & post-fix queue (unscheduled)",
                "Pacta free doc-update queue request", ""],
    clearance: ["Custom Control-Plane Dossier (by arrangement)",
                "Custom Control-Plane Dossier (by arrangement)",
                "Pacta custom dossier request", "by arrangement"],
    api_sla: ["Enterprise / High-Throughput API SLA (priced on scope)",
              "Enterprise / High-Throughput API SLA (priced on scope)",
              "Pacta enterprise API SLA request", "the scoped amount (quoted on the invoice)"]
  };
  var SETTLE = {
    invoice: ["Option A — formal commercial invoice (PDF) & counterparty settlement (no upfront transfer; invoice on scope confirmation)",
              "Option A: formal commercial invoice (PDF) and counterparty settlement"],
    direct: ["Option B — direct on-chain USDC settlement", "Option B: direct on-chain USDC settlement"]
  };
  var TX_RE = /^0x[0-9a-fA-F]{64}$/;
  function own(o, k) { return typeof k === "string" && Object.prototype.hasOwnProperty.call(o, k); }
  // ---- URL prefill (/request/?tier=…&protocol=…&forum=…&settlement=…, also /?…#request): closed enums and sanitised
  //      text only, written with .value / .checked, never as markup. PREFILL-BEGIN
  var BAD_CHARS = /[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g;
  function cleanText(v, max) { return String(v || "").replace(BAD_CHARS, "").replace(/\s+/g, " ").trim().slice(0, max); }
  function cleanForum(v) {
    var s = String(v || "").trim(), u;
    if (!s || s.length > 300 || /[\u0000-\u0020\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/.test(s)) return "";
    try { u = new URL(s); } catch (e) { return ""; }
    return u.protocol === "https:" && !u.username && !u.password && u.hostname ? s : "";
  }
  function readPrefill(search) {
    var q, out = {};
    try { q = new URLSearchParams(search || ""); } catch (e) { return out; }
    var t = q.get("tier"), st = q.get("settlement"), p = cleanText(q.get("protocol"), 80), f = cleanForum(q.get("forum"));
    if (t === "rapid-500") t = "community";
    if (own(TRACK, t)) out.tier = t;
    if (own(SETTLE, st)) out.settlement = st;
    if (p) out.protocol = p;
    if (f) out.forum = f;
    return out;
  }
  // PREFILL-END
  function initRequest() {
    var form = $("#req-form"); if (!form) return;
    var out = $("#req-brief"), gh = $("#req-gh"), gm = $("#req-gmail"), st = $("#req-status"), pay = $("#req-pay");
    var txField = $("#req-tx-field"), txHint = $("#req-tx-hint"), txIn = $("#req-tx"), sum = $("#req-pay-sum"), direct = $("#req-direct");
    var done = $("#req-done"), send = $("#req-send"), api = form.getAttribute("data-api") || "";
    var treasury = form.getAttribute("data-treasury") || "";
    function val(n) { var x = form.elements[n]; return x ? String(x.value || "").trim() : ""; }
    function tier() { var x = $('input[name="tier"]:checked', form); return x && own(TRACK, x.value) ? x.value : "clearance"; }
    function settlement() { var x = $('input[name="settlement"]:checked', document); return x && own(SETTLE, x.value) ? x.value : "invoice"; }
    var combo = initCombo(form, function () { update(); });
    function protocols() { return combo.values().map(function (x) { return x.name; }); }
    function fieldErr(inputId, errId, text) {
      var inp = $("#" + inputId), m = $("#" + errId);
      if (m) { m.textContent = text || ""; m.hidden = !text; }
      if (inp) { if (text) inp.setAttribute("aria-invalid", "true"); else inp.removeAttribute("aria-invalid"); }
    }
    function update() {
      if (!out) return;
      var t = tier(), paid = t !== "community", s = settlement(), dir = paid && s === "direct";
      var ps = protocols(), org = val("org"), scope = val("scope"), contact = val("contact");
      var forum = val("forum"), tx = dir ? val("tx") : "", txOk = !tx || TX_RE.test(tx);
      var subj = TRACK[t][2] + (org ? " — " + org : "");
      var lines = ["Subject: " + subj, "",
        "Track: " + TRACK[t][0],
        "Organization: " + (org || "(not given)"),
        "Protocols in scope: " + (ps.length ? ps.join(", ") : "(none selected)")];
      if (scope) lines.push("Scope:", scope);
      if (forum) lines.push("Forum proposal: " + forum);
      if (paid) {
        lines.push("Settlement: " + SETTLE[s][0]);
        if (dir) {
          lines.push("Payment: " + (tx ? tx + (txOk ? "" : "  (check: not a 0x-prefixed 32-byte transaction hash)")
                                       : "not yet sent; please confirm scope first") + " — " + TRACK[t][3] +
                     " in USDC to the Pacta treasury (direct settlement EOA) " + treasury + " on Base or Ethereum");
        }
      }
      lines.push("Contact: " + (contact || "(not given)"));
      lines.push("", "Source: https://pacta.wtf/request/");   // Item 16: canonical, never a staging or local URL
      out.textContent = lines.join("\n");
      if (pay) pay.hidden = !paid;
      // the free queue (updated docs, a re-check after a fix) asks nothing about the caller: no role, no purpose
      ["requester_role", "caller_purpose"].forEach(function (n) { var x = form.elements[n], f = x && x.closest(".field"); if (f) f.hidden = !paid; });
      if (sum) sum.textContent = paid ? TRACK[t][0].replace(/ \((.*)\)$/, " · $1") : "";
      if (direct) direct.hidden = !dir;
      if (txField) txField.hidden = !dir;
      if (txIn) { if (txOk) txIn.removeAttribute("aria-invalid"); else txIn.setAttribute("aria-invalid", "true"); }
      if (txHint) txHint.textContent = txOk ? "A 66-character hash starting with 0x." : "That does not look like a transaction hash (0x + 64 hex characters).";
      var title = "[Pacta Scope] " + (org || (ps.length ? ps.slice(0, 3).join(", ") : TRACK[t][2].replace(/^Pacta | request$/g, "")));
      var p = new URLSearchParams({ template: "request-scan.yml", title: title });
      p.set("repo_or_portfolio_url", forum || scope.split(/\s+/).filter(function (w) { return /^https?:\/\//.test(w); })[0] || "");
      p.set("commitments_and_addresses", ["Protocols: " + (ps.join(", ") || "-"), scope].filter(Boolean).join("\n"));
      p.set("package_tier", TRACK[t][1]);
      if (paid) p.set("settlement_preference", SETTLE[s][1]);
      if (forum) p.set("forum_proposal_url", forum);
      if (dir && tx && txOk) p.set("payment_tx_hash", tx);
      p.set("contact_channel", contact);
      if (gh) gh.href = "https://github.com/Fractal-Neurons/pacta/issues/new?" + p.toString();
      if (gm) gm.href = "https://mail.google.com/mail/?view=cm&fs=1&to=" + encodeURIComponent(REQ_TO) + "&su=" + encodeURIComponent(subj) +
        "&body=" + encodeURIComponent(lines.slice(2).join("\n"));
    }
    // the request body, or null with every problem shown next to its field
    function payload() {
      var t = tier(), sel = combo.values(), org = val("org"), scope = val("scope"), forum = val("forum"), contact = val("contact"), ok = true;
      var subj = "";
      if (sel.length) {
        var parts = [], i;
        for (i = 0; i < sel.length; i++) {
          var next = (sel[i].slug || cleanSubject(sel[i].name).toLowerCase());
          if ((parts.concat([next]).join(", ") + (i < sel.length - 1 ? " and " + (sel.length - i - 1) + " more" : "")).length > 120) break;
          parts.push(next);
        }
        subj = parts.join(", ") + (parts.length < sel.length ? " and " + (sel.length - parts.length) + " more" : "");
      } else subj = cleanSubject(org).slice(0, 120);
      if (subj.length < 2) { fieldErr("req-proto-q", "req-proto-err", "Choose at least one protocol, or name your organization."); ok = false; }
      else fieldErr("req-proto-q", "req-proto-err", "");
      if (org && /[@<>]/.test(org)) { fieldErr("req-org", "req-org-err", "Keep contact details and markup out of the organization name."); ok = false; }
      else fieldErr("req-org", "req-org-err", "");
      if (PII_RE.test(scope)) { fieldErr("req-scope", "req-scope-err", "Remove emails, @handles, IP addresses or HTML from Scope; put a contact in Contact."); ok = false; }
      else fieldErr("req-scope", "req-scope-err", "");
      var cleanForumUrl = forum ? cleanForum(forum) : "";
      if (forum && (!cleanForumUrl || cleanForumUrl.length > 200)) { fieldErr("req-forum", "req-forum-err", "Use a public https:// link of up to 200 characters."); ok = false; }
      else fieldErr("req-forum", "req-forum-err", "");
      var c = contact.replace(/^github:/i, "");
      if (contact && (JUNK_CONTACT.test(contact) || contact.length > 120 || !(EMAIL_RE.test(c) || TG_RE.test(c) || GH_RE.test(c)))) {
        fieldErr("req-contact", "req-contact-err", "Use a work email, a @telegram handle or a GitHub username, or leave it empty."); ok = false;
      } else fieldErr("req-contact", "req-contact-err", "");
      if (!ok) return null;
      var cap = cutWords(TRACK[t][0] + (scope ? ": " + scope.replace(BAD_CHARS, "") : "."), 280);
      var body = { caller_agent: "pacta-web", requester_role: val("requester_role"), caller_purpose: val("caller_purpose"),
        request_type: val("request_type"), target_subject: subj, requested_capability: cap, urgency_track: URGENCY[t] };
      Object.keys(REQ_ENUMS).forEach(function (k) { if (REQ_ENUMS[k].indexOf(body[k]) < 0) body[k] = REQ_ENUMS[k][k === "requester_role" ? 5 : k === "caller_purpose" ? 6 : 0]; });
      if (t === "community") { delete body.requester_role; delete body.caller_purpose; }   // both optional in the API; the free queue never asks
      if (cleanForumUrl) body.forum_proposal_url = cleanForumUrl;
      if (contact) body.contact_handle = contact;
      return body;
    }
    function busy(on) {
      if (!send) return;
      send.disabled = on; send.setAttribute("aria-busy", String(on));
      var sp = $(".spinner", send), l = $("[data-req-label]", send);
      if (sp) sp.hidden = !on; if (l) l.textContent = on ? "Sending…" : "Send request";
    }
    function status(t, bad) { if (st) { st.textContent = t; st.style.color = bad ? "var(--destructive)" : ""; } }
    function showDone(j) {
      if (!done) return;
      var set = function (sel, v) { var n = $(sel, done); if (n) n.textContent = v; };
      var up = j.status === "upvoted_existing";
      set("[data-req-id]", String(j.request_id));
      set("[data-req-st]", up ? "Added your vote to an existing request" : "Queued");
      set("[data-req-votes]", typeof j.demand_votes === "number" ? String(j.demand_votes) : "1");
      set("[data-req-done-title]", up ? "Request recorded" : "Request received");
      set("[data-req-done-text]", up ? "Someone asked for the same scope; your request was added to it." : "Your request is in the queue.");
      // the receipt's resolutions_url (the Worker's POST /v1/requests/resolutions; the default when it is absent) and the JSON body that
      // reads this request's answer, as text: a link would send a GET, which the Worker answers 405
      var ra = $("[data-req-res]", done), rb = $("[data-req-body]", done), ru = String(j.resolutions_url || "https://api.pacta.wtf/v1/requests/resolutions"), rid = String(j.request_id);
      if (ra && rb && /^https:\/\/[^\s"<>?#]+$/.test(ru) && /^REQ-\d{4}-[0-9a-f]{8}$/.test(rid)) { ra.textContent = "POST " + ru; rb.textContent = '{"request_id":"' + rid + '"}'; }
      var fr = $("[data-req-fast-row]", done), fa = $("[data-req-fast]", done), fu = String(j.fast_track_url || "");
      if (fr && fa && /^https:\/\/[^\s"<>]+$/.test(fu)) { fa.setAttribute("href", fu); fr.hidden = false; } else if (fr) fr.hidden = true;
      form.hidden = true; done.hidden = false;
      try { done.focus(); } catch (e) { /* focus is best effort */ }
    }
    form.addEventListener("submit", function (e) {
      e.preventDefault();   // no navigation, no inline handler (CSP-safe)
      status("", false);
      var body = payload();
      if (!body) { status("Fix the highlighted fields, then send again.", true); var f = $('[aria-invalid="true"]', form); if (f) f.focus(); return; }
      if (!REQ_API_RE.test(api) || typeof fetch !== "function") { status("This browser cannot send the form; open a GitHub issue or copy the brief instead.", true); return; }
      busy(true);
      var init = { method: "POST", headers: { "Content-Type": "application/json", Accept: "application/json" }, body: JSON.stringify(body) };
      try { if (typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout === "function") init.signal = AbortSignal.timeout(15000); } catch (x) { /* none */ }
      fetch(api, init).then(function (res) { return res.json().then(function (j) { return { status: res.status, j: j }; }, function () { return { status: res.status, j: {} }; }); })
        .then(function (x) {
          busy(false);
          var j = x.j || {};
          var stored = !body.contact_handle || contactSaved(j);
          if (x.status === 200 && /^REQ-\d{4}-[A-Za-z0-9]+$/.test(String(j.request_id || "")) && stored) { showDone(j); return; }
          if (x.status === 503 || (x.status === 200 && !stored)) status(NOT_SAVED_TXT, true);   // P3-CONTACT-03: not confirmed saved
          else if (x.status === 429) status("Too many requests from this network (HTTP 429). Wait a few minutes, or open a GitHub issue.", true);
          else status("The API answered HTTP " + x.status + (j.detail ? ": " + String(j.detail) : j.error ? ": " + String(j.error) : "") + ". Fix the form, or open a GitHub issue.", true);
        }, function () { busy(false); status("Could not reach the API. Open a GitHub issue or copy the brief instead.", true); });
    });
    var again = done && $("[data-req-again]", done);
    if (again) again.addEventListener("click", function () { done.hidden = true; form.hidden = false; status("", false); var f = $('input[name="tier"]:checked', form); if (f) f.focus(); });
    function pick(name, v) {
      var r = $$('input[name="' + name + '"]').filter(function (x) { return x.value === v; })[0];
      if (r) r.checked = true;
      return !!r;
    }
    function preselect(t) { if (pick("tier", t)) update(); }
    function prefill(o) {
      if (o.tier) pick("tier", o.tier);
      if (o.settlement) pick("settlement", o.settlement);
      if (o.protocol) {
        var orgIn = form.elements.org, hit = combo.select(o.protocol);
        if (orgIn && !String(orgIn.value || "").trim()) {
          var v = combo.values(); orgIn.value = hit && v.length ? v[v.length - 1].name : o.protocol;
        }
      }
      if (o.forum && form.elements.forum) form.elements.forum.value = o.forum;
    }
    form.addEventListener("input", update);
    form.addEventListener("change", update);
    document.addEventListener("change", function (ev) { if (ev.target && ev.target.getAttribute && ev.target.getAttribute("name") === "settlement" && !form.contains(ev.target)) update(); });
    if (gh) gh.addEventListener("click", function () { status("Opened in a new tab. If nothing appeared, use Copy brief.", false); });
    if (gm) gm.addEventListener("click", function () { status("Opened in a new tab. If nothing appeared, use Copy brief.", false); });
    document.addEventListener("click", function (ev) {
      var a = ev.target && ev.target.closest ? ev.target.closest("a[data-tier]") : null; if (!a) return;
      if ((a.getAttribute("href") || "").charAt(0) === "#") { preselect(a.getAttribute("data-tier")); }
    });
    prefill(readPrefill(location.search));
    update();
  }

  // ---- Option B v2: one product per page (/scan/, /webhook/, /seal/). ONE primary action: a 1-click browser-wallet transfer of the
  //      exact Base USDC amount (transfer only, never an approval), or, without a browser wallet, the manual transfer drawer; then
  //      POST /v1/orders/verify. The order is frozen once validated and every control locks until it settles. Everything returned
  //      is written as text. The payee, token, chain and amounts are constants here; the page's data-* never decide where money goes.
  var CO_TREASURY = "0x4348DF1BEFAffcbA248B5118B1b782B1B2bdEd14", CO_USDC = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", CO_CHAIN = "0x2105";
  var CO_SKU = {
    "wallet-report-9": { atomic: 9000000, amount: "9.00", route: "scan", label: "Full Wallet & Safe Exposure Report", needTarget: true, needContact: false }
  };   // mirrors the Worker's ORDER_SKUS: wallet-report-9 is the one product sold (the retired SKUs are refused there)
  // legacy ?tier= links: webhook-49 / wallet-guard-49 forward to /watch/ (the free sign-up by email; no paid webhook is sold), instant-19 to the
  // $9 report on /scan/, seal-99 to /seal/ (the free re-check page; nothing else is sold)
  var CO_TIER = { "wallet-9": "wallet-report-9", "wallet-guard-49": "radar-watch-free", "instant-19": "wallet-report-9", "webhook-49": "radar-watch-free", "seal-99": "seal" };
  // the Worker's order codes (POST /v1/orders/verify, OpenAPI): CO_RETRY are polled with the same frozen order; the rest are final
  var CO_ERR = {
    tx_already_used: "This transaction hash already unlocked another order.",
    insufficient_amount: "The transfer is below the price. Send the exact amount shown, to the treasury shown.",
    tx_failed: "That transaction failed on Base.",
    providers_disagree: "Two Base RPC providers disagree about this transaction. Wait a minute, then press Verify again.",
    tx_not_found: "Base has not indexed this transaction yet. Wait a minute, then press Verify again with the same hash.",
    tx_not_confirmed: "The transaction is not confirmed on Base yet. Wait a minute, then press Verify again with the same hash.",
    order_rpc_unavailable: "Base RPC providers did not answer. Press Verify again in a minute with the same hash.",
    report_unavailable: "Your payment is recorded; the order is not finished yet. Press Verify again with the same hash.",
    order_not_recorded: "Your payment is recorded; the order is not finished yet. Press Verify again with the same hash.",
    order_not_settled: "Your payment is recorded; the order is not finished yet. Press Verify again with the same hash.",
    orders_unavailable: "Checkout verification is unavailable right now. Keep the transaction hash and send it through the request form.",
    invalid_order: "The verifier refused the request. Check the fields above.",
    rate_limited: "Too many attempts. Wait a minute, then try again."
  };
  var CO_RETRY = /^(tx_not_found|tx_not_confirmed|order_rpc_unavailable|report_unavailable|order_not_recorded|order_not_settled|payment_in_progress)$/;
  var CO_ADDR = /^0x[0-9a-fA-F]{40}$/;
  function coSkuFrom(search) {   // ?tier=instant-19|webhook-49|seal-99 (or the SKU itself): a closed enum, never markup
    var q, t, s;
    try { q = new URLSearchParams(search || ""); } catch (e) { return ""; }
    t = q.get("tier"); s = q.get("sku");
    return own(CO_TIER, t) ? CO_TIER[t] : own(CO_SKU, s) ? s : own(CO_SKU, t) ? t : "";
  }
  function coPad(hex) { return ("0000000000000000000000000000000000000000000000000000000000000000" + hex).slice(-64); }
  // ERC-20 transfer(address,uint256): selector 0xa9059cbb, the treasury, the exact amount (6 decimals). Never approve().
  function coTransferData(atomic) { return "0xa9059cbb" + coPad(CO_TREASURY.slice(2).toLowerCase()) + coPad(Number(atomic).toString(16)); }
  function coContactOk(v) {   // a webhook must be https; anything else is a handle or an email
    if (!v) return true;
    if (/^[a-z][a-z0-9+.-]*:/i.test(v)) { try { var u = new URL(v); return u.protocol === "https:" && !u.username && !u.password && !!u.hostname; } catch (e) { return false; } }
    return v.length <= 200;
  }
  var CO_MOBILE_UA = /Android|iPhone|iPad|iPod|Mobile/i;
  function coHasInjectedWallet() { return !!(window.ethereum && typeof window.ethereum.request === "function"); }
  function coIsMobileNoWallet() {
    var ua = (typeof navigator === "object" && navigator && navigator.userAgent) || (window.navigator && window.navigator.userAgent) || "";
    return !coHasInjectedWallet() && CO_MOBILE_UA.test(String(ua));
  }
  function coCanonicalPath(pathname, route) {
    var p = String(pathname || "");
    if (BASE && p.indexOf(BASE + "/") === 0) p = p.slice(BASE.length);
    p = p.replace(/^\/website-test(?=\/)/, "");
    if (p && p.slice(-1) !== "/") p += "/";
    return /^\/(?:scan|seal|webhook)\/$/.test(p) ? p : "/" + route + "/";
  }
  function coDeepLinkPair(pathname, route, rawSearch, chainVal, addrVal) {
    var s0 = String(rawSearch || "").replace(BAD_CHARS, ""), qs = "";
    if (s0 && s0.charAt(0) !== "?") s0 = "?" + s0;
    if (CO_ADDR.test(String(addrVal || ""))) {
      try {
        var q = new URLSearchParams(s0), ch = chainVal === "base" ? "base" : "ethereum";
        if (q.get("address") === addrVal && (q.get("chain") || ch) === ch && q.has("chain")) qs = s0;
        else { q.set("chain", ch); q.set("address", addrVal); qs = "?" + q.toString(); }
      } catch (e) { qs = s0; }
    } else {
      qs = s0;
    }
    var canon = coCanonicalPath(pathname, route) + qs;
    return {
      canon: canon,
      metamask: "https://metamask.app.link/dapp/pacta.wtf" + canon,
      coinbase: "https://go.cb-wallet.com/dapp?cb_url=" + encodeURIComponent("https://pacta.wtf" + canon)
    };
  }
  function initCheckout() {
    var form = $("#co-form"); if (!form) return;
    var k = form.getAttribute("data-sku"); if (!own(CO_SKU, k)) return;
    var s = CO_SKU[k], api = form.getAttribute("data-api") || "", st = $("#co-status"), res = $("#co-result"), btn = $("#co-verify"), wal = $("#co-wallet");
    var drawer = $("#co-manual"), spin = btn ? $(".spinner", btn) : null, busy = false, report = null, pfF = $("#pf-form");
    // /scan/: the free live checker above the order is the scanner; its chain and address are the order's target
    function fld(n) {
      var x = form.elements[n];
      if (x) return x;
      if (pfF && n === "target_address") return $('input[name="address"]', pfF);
      if (pfF && n === "target_chain") return $('select[name="chain"]', pfF);
      return null;
    }
    function val(n) { var x = fld(n); return x ? String(x.value || "").trim() : ""; }
    // /webhook/: one visible field (a timelock / Safe address or an indexed protocol) feeds the two order fields the verifier reads
    var watch = $("#co-watch", form), watchHint = $("[data-co-watch-hint]", form), watchTip = watchHint ? watchHint.textContent : "";
    function syncWatch() {
      var v = String(watch.value || "").trim(), t = fld("target_address"), d = fld("protocol_or_docs");
      if (/^0x/i.test(v)) { if (t) t.value = v; if (d) d.value = ""; }
      else { if (t) t.value = ""; if (d) d.value = cleanText(v, 80); }
      $$("[data-co-pick]", form).forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
      if (watchHint) watchHint.textContent = watchTip;
    }
    if (watch) watch.addEventListener("input", syncWatch);
    function err(inp, errId, text) {
      var m = $("#" + errId);
      if (m) { m.textContent = text || ""; m.hidden = !text; }
      if (inp) { if (text) inp.setAttribute("aria-invalid", "true"); else inp.removeAttribute("aria-invalid"); }
    }
    function status(text, bad) { if (st) { st.textContent = text || ""; if (bad) st.setAttribute("data-bad", ""); else st.removeAttribute("data-bad"); } }
    function lockables() {   // Pay, Verify, every order field, the scanner's fields and the example chips
      return [btn, wal].concat($$("input, select, textarea", form)).concat(pfF ? $$("input, select, button", pfF) : []).concat($$("[data-receipt], [data-co-pick]"));
    }
    function setBusy(on) {   // one payment or verification at a time: everything above stays locked until it settles
      busy = on;
      lockables().forEach(function (x) { if (x) x.disabled = on; });
      if (btn) { if (on) btn.setAttribute("aria-busy", "true"); else btn.removeAttribute("aria-busy"); }
      if (spin) spin.hidden = !on;
    }
    function clearResult() { if (res) res.hidden = true; report = null; }
    function validate(needTx) {
      var t = val("target_address"), d = val("protocol_or_docs"), c = val("webhook_or_contact"), tx = val("tx_hash"), ok = true;
      var tErr = t ? (CO_ADDR.test(t) ? "" : "Enter a 0x address: 0x followed by 40 hexadecimal characters.")
                   : s.needTarget ? "Enter the contract or Safe address." : (d ? "" : "Pick a protocol, or enter a timelock or Safe address.");
      var cErr = c ? (coContactOk(c) ? "" : "Use an https:// webhook URL, an email or a @handle.") : s.needContact ? s.contactMissing : "";
      var xErr = needTx ? (TX_RE.test(tx) ? "" : (tx ? "A Base transaction hash is 0x followed by 64 hexadecimal characters." : "Paste the Base transaction hash of your payment.")) : "";
      var tIn = watch || fld("target_address"), cIn = fld("webhook_or_contact"), xIn = fld("tx_hash");
      err(tIn, "co-target-err", tErr); err(cIn, "co-contact-err", cErr); err(xIn, "co-tx-err", xErr);
      [[tIn, tErr], [cIn, cErr], [xIn, xErr]].some(function (p) { if (p[1]) { if (p[0] && p[0].focus) p[0].focus(); ok = false; return true; } return false; });
      return ok;
    }
    function body() {   // the order as validated; empty optional fields are left out (the API refuses an empty target_address)
      var o = { sku: k, tx_hash: val("tx_hash"), chain: "base", target_chain: val("target_chain") === "base" ? "base" : "ethereum" };
      var t = val("target_address"), d = cleanText(val("protocol_or_docs"), 200), c = cleanText(val("webhook_or_contact"), 200);
      if (t) o.target_address = t;
      if (d) o.protocol_or_docs = d;
      if (c) o.webhook_or_contact = c;
      return o;
    }
    function coError(code, http) {
      var c = /^[a-z0-9_]{1,40}$/.test(code || "") ? code : "";
      return CO_ERR[c] || (http === 404 && !c ? "The verifier is not available yet. Keep the transaction hash and send it through the request form."
        : "Not verified (HTTP " + http + (c ? ", " + c : "") + "). Keep the transaction hash and try again.");
    }
    function row(sel, kids) { var d = $(sel, res); if (!d) return; d.textContent = ""; [].concat(kids).forEach(function (x) { d.appendChild(typeof x === "string" ? document.createTextNode(x) : x); }); }
    function render(j, b, isReplay) {
      var order = j.order_id || j.orderId || j.id || "", stx = String(j.status || "verified");
      report = j;
      row("[data-co-r-order]", String(order || "—").slice(0, 80));
      row("[data-co-r-sku]", s.label + " · " + s.amount + " USDC");
      row("[data-co-r-pay]", [arrowLink({ href: "https://basescan.org/tx/" + b.tx_hash, target: "_blank", rel: "noopener" }, "tx " + short(b.tx_hash, 6, 4), "up-right")]);
      row("[data-co-r-status]", stx.slice(0, 60));
      var pre = $("#co-json"); if (pre) pre.textContent = JSON.stringify(j, null, 2);
      if (res) { res.hidden = false; if (res.focus) res.focus(); }
      status("Verified. Your result is below.");
      xTrackPurchase(j, s, isReplay, b.tx_hash);
    }
    function verify(retries) {
      if (busy || !validate(true)) return;
      var order = body();   // frozen before the fetch: retries resend exactly this order
      setBusy(true); clearResult(); attempt(order, retries);
    }
    function attempt(b, retries) {   // stays busy across the confirmation retries; unlocks only once the order is settled
      var ctl = typeof AbortController === "function" ? new AbortController() : null, guard = 0;
      status("Checking the payment on Base…");
      if (ctl) guard = setTimeout(function () { ctl.abort(); }, 75000);
      var opts = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(b) };
      if (ctl) opts.signal = ctl.signal;
      fetch(api, opts).then(function (r) {
        var replay = !!(r.headers && typeof r.headers.get === "function" && r.headers.get("Pacta-Idempotent-Replay") === "true");
        return r.text().then(function (t) { var j = null; try { j = JSON.parse(t); } catch (e) { j = null; } return { s: r.status, j: j, replay: replay }; });
      }).then(function (x) {
        clearTimeout(guard);
        if (x.s === 200 && x.j && typeof x.j === "object") { setBusy(false); render(x.j, b, x.replay); return; }
        var code = x.j && typeof x.j.error === "string" ? x.j.error : "";
        if (retries > 0 && (x.s === 202 || x.s === 425 || CO_RETRY.test(code))) {
          status("Waiting for Base to confirm the transaction…");
          setTimeout(function () { attempt(b, retries - 1); }, 4000);
          return;
        }
        setBusy(false); status(coError(code, x.s), true);
      }).catch(function () {
        clearTimeout(guard); setBusy(false);
        status("Could not reach the verifier. Your payment is safe: keep the transaction hash and try again, or send it through the request form.", true);
      });
    }
    function pay(eth) {
      if (busy || !validate(false)) return;
      var order = body(), from = "";   // frozen now: the hash the wallet returns is added, nothing else changes
      setBusy(true);   // locked BEFORE the first wallet request: a second click can never open a second transfer
      status("Confirm the transfer of exactly " + s.amount + " USDC on Base in your wallet…");
      eth.request({ method: "eth_requestAccounts" }).then(function (a) {
        from = a && a[0] ? String(a[0]) : "";
        if (!CO_ADDR.test(from)) throw new Error("no account");
        return eth.request({ method: "eth_chainId" });
      }).then(function (c) {
        if (String(c).toLowerCase() === CO_CHAIN) return c;
        return eth.request({ method: "wallet_switchEthereumChain", params: [{ chainId: CO_CHAIN }] }).then(function () { return eth.request({ method: "eth_chainId" }); });
      }).then(function (c) {
        if (String(c).toLowerCase() !== CO_CHAIN) throw new Error("wrong chain");
        return eth.request({ method: "eth_sendTransaction", params: [{ from: from, to: CO_USDC, value: "0x0", data: coTransferData(s.atomic) }] });
      }).then(function (h) {
        if (!TX_RE.test(String(h || ""))) throw new Error("no hash");
        var t = fld("tx_hash"); if (t) t.value = String(h);
        status("Transfer sent. Waiting for Base to confirm…");
        order.tx_hash = String(h);
        clearResult(); attempt(order, 15);   // still locked: the order frozen at Pay is verified
      }).catch(function (e) {
        var code = e && e.code;
        setBusy(false);
        status(code === 4001 ? "Cancelled in the wallet. Nothing was sent."
          : code === 4902 ? "Add Base (chain 8453) to your wallet, or pay with the manual transfer below."
          : "The wallet did not send the transfer. You can pay with the manual transfer below.", true);
      });
    }
    function manual() {   // no browser wallet: the order is checked first, then the manual transfer drawer opens with what to send
      if (busy || !validate(false)) return;
      if (drawer) { drawer.setAttribute("open", ""); try { drawer.scrollIntoView({ block: "nearest" }); } catch (e) { /* old browsers */ } }
      status("No browser wallet here. Send exactly " + s.amount + " USDC on Base to the address below, then paste the transaction hash.");
      var t = fld("tx_hash"); if (t && t.focus) t.focus();
    }
    if (wal) wal.addEventListener("click", function () {
      if (!busy) xTrackLead();
      var eth = window.ethereum;
      if (eth && typeof eth.request === "function") pay(eth); else manual();
    });
    if (drawer) {
      drawer.addEventListener("toggle", function () { if (drawer.open || drawer.hasAttribute("open")) xTrackLead(); });
      var sumEl = $("summary", drawer);
      if (sumEl) sumEl.addEventListener("click", function () { if (!drawer.hasAttribute("open")) xTrackLead(); });
    }
    form.addEventListener("submit", function (ev) { ev.preventDefault(); verify(5); });
    // /webhook/: quick picks fill the chain, the timelock or Safe (when the protocol has one) and the protocol name
    $$("[data-co-pick]", form).forEach(function (b) {
      b.addEventListener("click", function () {
        if (busy) return;
        var ch = fld("target_chain"), t = fld("target_address"), d = fld("protocol_or_docs"), a = b.getAttribute("data-address") || "";
        if (ch) ch.value = b.getAttribute("data-chain") === "base" ? "base" : "ethereum";
        if (t) t.value = CO_ADDR.test(a) ? a : "";
        if (d) d.value = cleanText(b.getAttribute("data-protocol"), 80);
        if (watch) watch.value = cleanText(b.getAttribute("data-protocol"), 80);
        if (watchHint) watchHint.textContent = CO_ADDR.test(a)
          ? "Alerts watch its indexed controller " + short(a, 6, 4) + " on " + (b.getAttribute("data-chain") === "base" ? "Base" : "Ethereum") + "."
          : "Alerts cover the protocol's indexed timelocks and Safes.";
        $$("[data-co-pick]", form).forEach(function (o) { o.setAttribute("aria-pressed", String(o === b)); });
        err(watch || t, "co-target-err", "");
      });
    });
    // ?chain=ethereum|base&address=0x... prefill (when opened inside MetaMask or Coinbase Wallet via 1-tap mobile deep-link)
    try {
      var uq = new URLSearchParams(location.search || ""), uch = uq.get("chain"), uad = uq.get("address");
      var ch0 = fld("target_chain"), ad0 = fld("target_address");
      if (ch0 && (uch === "ethereum" || uch === "base")) ch0.value = uch;
      if (ad0 && !ad0.value && CO_ADDR.test(String(uad || ""))) { ad0.value = String(uad); ad0.setAttribute("value", String(uad)); }
      if (watch && !watch.value && CO_ADDR.test(String(uad || ""))) { watch.value = String(uad); watch.setAttribute("value", String(uad)); }
    } catch (e) { /* ignore malformed query */ }
    var dlBox = $("[data-co-deeplinks]", form), dlMm = $("[data-co-metamask]", form), dlCb = $("[data-co-coinbase]", form);
    function syncDeepLinks() {
      if (!dlBox) return;
      var pair = coDeepLinkPair(location.pathname, s.route, location.search, val("target_chain"), val("target_address"));
      if (dlMm) dlMm.setAttribute("href", pair.metamask);
      if (dlCb) dlCb.setAttribute("href", pair.coinbase);
      var show = coIsMobileNoWallet();
      dlBox.hidden = !show;
      if (show) form.setAttribute("data-mobile-webview", "true"); else form.removeAttribute("data-mobile-webview");
    }
    if (dlBox) {
      syncDeepLinks();
      if (dlMm) dlMm.addEventListener("click", xTrackLead);
      if (dlCb) dlCb.addEventListener("click", xTrackLead);
      var tCh = fld("target_chain"), tAd = fld("target_address");
      if (tCh) tCh.addEventListener("change", syncDeepLinks);
      if (tAd) { tAd.addEventListener("input", syncDeepLinks); tAd.addEventListener("change", syncDeepLinks); }
      if (watch) { watch.addEventListener("input", syncDeepLinks); watch.addEventListener("change", syncDeepLinks); }
      $$("[data-receipt], [data-co-pick]", document).forEach(function (b) { b.addEventListener("click", function () { setTimeout(syncDeepLinks, 0); }); });
    }
    // ?protocol=<slug> (the protocol pages' seal link): the indexed protocol's own contract and name, from the public catalog
    var pf = readPrefill(location.search);
    if (pf.protocol && !pfF) {
      var d0 = fld("protocol_or_docs"); if (d0 && !d0.value) d0.value = pf.protocol;
      if (watch && !watch.value) watch.value = pf.protocol;
      lookupData().then(function (d) {
        var hit = (d || []).filter(function (x) { return x.slug === pf.protocol; })[0], it = hit && hit.it;
        if (!it || busy) return;
        var a = (it.preflightArgs && it.preflightArgs.address) || it.primaryContract;
        var ch = fld("target_chain"), t = fld("target_address"), dd = fld("protocol_or_docs");
        if (ch && !val("target_address")) ch.value = it.chain === "base" ? "base" : "ethereum";
        if (t && !t.value && CO_ADDR.test(String(a || ""))) t.value = String(a);
        if (dd && dd.value === pf.protocol) dd.value = cleanText(it.name, 80);
        if (watch && watch.value === pf.protocol) watch.value = cleanText(it.name, 80);
        syncDeepLinks();
      });
    }
    var dl = $("[data-co-download]", form), pr = $("[data-co-print]", form);
    if (dl) dl.addEventListener("click", function () {
      if (!report || typeof Blob !== "function" || !URL.createObjectURL) return;
      var a = document.createElement("a"), u = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
      a.setAttribute("href", u); a.setAttribute("download", "pacta-" + k + ".json"); document.body.appendChild(a); a.click(); a.remove();
      setTimeout(function () { URL.revokeObjectURL(u); }, 1000);
    });
    if (pr) pr.addEventListener("click", function () {
      var h = document.documentElement; h.classList.add("co-print");
      try { window.print(); } finally { h.classList.remove("co-print"); }
    });
  }
  // /request/: ?tier=instant-19 | webhook-49 | seal-99 forwards to the product page (keeping a valid protocol=)
  function initLauncher() {
    var bar = $("[data-launcher]"), k = coSkuFrom(location.search); if (!bar || !k) return;
    var p = readPrefill(location.search), qs = p.protocol ? "?protocol=" + encodeURIComponent(p.protocol) : "";
    var a = $('a[data-sku="' + k + '"]', bar);
    var href = k === "seal" ? "../seal/" + qs   // legacy ?tier=seal-99: the free re-check page
      : a ? a.getAttribute("href") + qs
      : k === "wallet-report-9" ? "../scan/" + qs : "";
    if (!href) return;
    if (a) a.setAttribute("aria-current", "true");
    try { location.replace(href); } catch (e) { /* the highlighted product link stays */ }
  }

  // ---- /miniapp/: Farcaster Frame v2 / Coinbase Base App embedded control-plane check + 1-tap Base USDC upgrade ----
  function initMiniApp() {
    var root = $("#ma-root"); if (!root) return;
    var api = (root.getAttribute("data-api") || "").replace(/\/+$/, "");
    var badgeBase = root.getAttribute("data-badges") || "../badges/";
    var wPill = $("#ma-wallet-pill", root), cForm = $("#ma-check-form", root), cHid = $("#ma-chain", root), cAddr = $("#ma-address", root);
    var cSub = $("#ma-submit", root), cErr = $("#ma-addr-err", root), segBtns = $$("[data-ma-chain]", root), presets = $$("[data-ma-preset]", root);
    var vSec = $("#ma-verdict", root), vPill = $("#ma-v-pill", root), vTitle = $("#ma-v-title", root), vBadge = $("#ma-v-badge", root);
    var vSum = $("#ma-v-summary", root), vTarget = $("#ma-v-target", root), vCtrl = $("#ma-v-ctrl", root), vDelay = $("#ma-v-delay", root), vProv = $("#ma-v-prov", root);
    var provider = null, busy = false, checkSeq = 0;

    // 1. Lightweight Farcaster Mini-App / Frame v2 ready() handshake (zero external CDN script)
    window.__pactaMiniAppReady = true;
    try {
      if (window.parent && window.parent !== window && typeof window.parent.postMessage === "function") {
        window.parent.postMessage({ type: "fc:frame:ready", method: "ready", params: {} }, "*");
        window.parent.postMessage({ id: "pacta-fc-ready", type: "APPLY", path: ["actions", "ready"], argumentList: [{}] }, "*");
      }
    } catch (e) { /* standalone browser context */ }

    // 2. EIP-6963 / EIP-1193 / EIP-5792 Base wallet detection
    function setProvider(p, label) {
      if (!p || typeof p.request !== "function") return;
      provider = p;
      if (wPill) {
        wPill.textContent = label || (p.isCoinbaseWallet ? "Base / Coinbase Wallet Ready" : p.isMetaMask ? "MetaMask Ready" : "Embedded Wallet Ready");
        wPill.setAttribute("data-state", "ready");
      }
      if (typeof p.request === "function") {
        try {
          Promise.resolve(p.request({ method: "wallet_getCapabilities" })).then(function (caps) {
            if (caps && typeof caps === "object") root.setAttribute("data-eip5792", "true");
          }).catch(function () { /* standard EIP-1193 wallet */ });
        } catch (e) { /* ignore */ }
      }
    }
    window.addEventListener("eip6963:announceProvider", function (ev) {
      var d = ev && ev.detail;
      if (d && d.provider && (!provider || (d.info && /coinbase|base/i.test(d.info.name || "")))) {
        setProvider(d.provider, d.info && d.info.name ? d.info.name + " Ready" : "Base Wallet Ready");
      }
    });
    try { window.dispatchEvent(new Event("eip6963:requestProvider")); } catch (e) { /* synthetic DOM */ }
    if (!provider && window.ethereum && typeof window.ethereum.request === "function") setProvider(window.ethereum);
    if (!provider && wPill) { wPill.textContent = "Read-Only · Deep-Link Ready"; wPill.setAttribute("data-state", "readonly"); }

    function curChain() { return cHid && cHid.value === "ethereum" ? "ethereum" : "base"; }
    function setChain(ch) {
      var v = ch === "ethereum" ? "ethereum" : "base";
      if (cHid) cHid.value = v;
      segBtns.forEach(function (b) { b.setAttribute("aria-checked", String(b.getAttribute("data-ma-chain") === v)); });
    }
    segBtns.forEach(function (b) {
      b.addEventListener("click", function () { if (!busy) setChain(b.getAttribute("data-ma-chain")); });
    });

    // Optional ?chain=&address= URL prefill
    try {
      var q0 = new URLSearchParams(location.search || ""), qCh = q0.get("chain"), qAd = q0.get("address");
      if (qCh === "ethereum" || qCh === "base") setChain(qCh);
      if (cAddr && CO_ADDR.test(String(qAd || ""))) { cAddr.value = String(qAd); cAddr.setAttribute("value", String(qAd)); }
    } catch (e) { /* ignore */ }

    function showAddrErr(msg) {
      if (cErr) { cErr.textContent = msg || ""; cErr.hidden = !msg; }
      if (cAddr) { if (msg) cAddr.setAttribute("aria-invalid", "true"); else cAddr.removeAttribute("aria-invalid"); }
    }
    function fmtDelaySec(sec) {
      var n = Number(sec || 0);
      if (!n || n <= 0) return "0 s (no delay)";
      if (n % 86400 === 0) return (n / 86400) + "d (" + n + " s)";
      if (n % 3600 === 0) return (n / 3600) + "h (" + n + " s)";
      return n + " s";
    }
    function renderMaVerdict(ch, addr, pf, catIt) {
      var cls = catIt && catIt.classification;
      // a protocol the corrections registry marks Unresolved / Changed recently is never shown as a documentation difference
      var neutral = catIt && (catIt.scorecardStatus === "unresolved" || catIt.scorecardStatus === "recent_change" || catIt.scorecardStatus === "docs_updated");
      var status = !catIt ? "UNINDEXED" : neutral ? ({ unresolved: "UNRESOLVED", recent_change: "CHANGED RECENTLY", docs_updated: "DOCS UPDATED" })[catIt.scorecardStatus]
        : (cls === "parameter_delta" || cls === "mixed" ? "DOCUMENTATION DIFFERENCE" : "ALIGNED");
      var tone = status === "ALIGNED" ? "aligned" : status === "DOCUMENTATION DIFFERENCE" ? "delta" : "unindexed";
      if (vSec) vSec.setAttribute("data-ma-status", status);
      // Point 10: the visible pill is sentence case; data-ma-status keeps the machine code
      var MA_LABEL = { "UNINDEXED": "Unindexed", "UNRESOLVED": "Unresolved", "CHANGED RECENTLY": "Changed recently", "DOCS UPDATED": "Docs updated",
        "DOCUMENTATION DIFFERENCE": "Documentation difference", "ALIGNED": "Aligned" };
      if (vPill) { vPill.textContent = MA_LABEL[status] || status; vPill.setAttribute("data-tone", tone); }
      var chainLbl = ch === "base" ? "Base" : "Ethereum";
      if (vTitle) vTitle.textContent = (catIt && catIt.name ? catIt.name : short(addr, 6, 4)) + " · " + chainLbl;
      if (vBadge) {
        if (catIt && catIt.slug) {
          vBadge.setAttribute("src", badgeBase + catIt.slug + ".svg");
          vBadge.setAttribute("alt", "Pacta verification: " + status);
          vBadge.hidden = false;
        } else {
          vBadge.hidden = true;
        }
      }
      var ctl = (pf && (pf.controller || pf.controllerSummary)) || {};
      var ctlTxt = ctl.kind === "multisig_safe" && ctl.safeThreshold ? ctl.safeThreshold + "-of-" + ctl.safeOwnerCount + " Safe"
        : ctl.kind === "timelock" ? "Timelock" + (ctl.address ? " " + short(ctl.address, 6, 4) : "")
        : ctl.kind === "eoa" ? "EOA" + (ctl.address ? " " + short(ctl.address, 6, 4) : "")
        : pf && pf.verdict === "NO_CONTROLLER_FOUND" ? "No controller found"
        : pf && pf.verdict === "IMMUTABLE_NO_ADMIN" ? "No upgrade/admin slot" : (ctl.kind || "Contract");   // legacy / verified-source records only
      var dSec = ctl.timelockDelaySec != null ? ctl.timelockDelaySec : (pf && pf.timelockDelaySec != null ? pf.timelockDelaySec : null);
      var hScore = "";   // Ben 19:01Z: no numeric score or grade in the free public checker (paid answers only)
      if (vSum) {
        vSum.textContent = (pf && (pf.summary || pf.oneLineVerdict) ? humanSummary(pf.summary || pf.oneLineVerdict, 0)
          : "Block-pinned control-plane read completed.") + hScore;
      }
      if (vTarget) vTarget.textContent = ch + ":" + short(addr, 6, 4) + (pf && pf.block && pf.block.number ? " @ #" + pf.block.number : "");
      if (vCtrl) vCtrl.textContent = ctlTxt;
      if (vDelay) vDelay.textContent = dSec != null ? fmtDelaySec(dSec) : (pf && pf.verdict === "NO_CONTROLLER_FOUND" ? "Not determined (no controller found)"
        : pf && pf.verdict === "IMMUTABLE_NO_ADMIN" ? "Immutable" : "0 s (no timelock)");
      if (vProv) {
        vProv.textContent = "";
        if (catIt && catIt.slug) {
          vProv.appendChild(el("a", { href: "../protocols/" + catIt.slug + "/", text: "Published scorecard" }));
        } else {
          vProv.textContent = "Live RPC read (unindexed)";
        }
      }
    }

    // CP-03: one reset / status path. A new check (loading) and a failed one (HTTP error or network error) never keep a previous
    // contract's result: chain + address of THIS check, a neutral status, no catalog badge, unknown controller / delay, no provenance.
    function maResetResult(ch, a, phase) {
      var loading = phase === "checking";
      if (vSec) vSec.setAttribute("data-ma-status", loading ? "CHECKING" : "UNAVAILABLE");
      if (vPill) { vPill.textContent = loading ? "Checking\u2026" : "Check unavailable"; vPill.setAttribute("data-tone", "unindexed"); }
      if (vTitle) vTitle.textContent = short(a, 6, 4) + " \u00b7 " + (ch === "base" ? "Base" : "Ethereum");
      if (vBadge) { vBadge.hidden = true; vBadge.removeAttribute("src"); vBadge.removeAttribute("alt"); }
      if (vTarget) vTarget.textContent = ch + ":" + short(a, 6, 4);
      if (vCtrl) vCtrl.textContent = "\u2014";
      if (vDelay) vDelay.textContent = "\u2014";
      if (vProv) vProv.textContent = "\u2014";
    }

    function runMaCheck() {
      var a = String((cAddr && cAddr.value) || "").trim(), ch = curChain();
      if (!CO_ADDR.test(a)) {
        showAddrErr("Enter a 0x address: 0x followed by 40 hexadecimal characters.");
        if (cAddr && cAddr.focus) cAddr.focus();
        return;
      }
      showAddrErr("");
      var my = ++checkSeq;
      if (cSub) cSub.disabled = true;
      maResetResult(ch, a, "checking");
      if (vSum) vSum.textContent = "Reading " + short(a, 6, 4) + " on " + (ch === "base" ? "Base" : "Ethereum") + "…";
      if (typeof window.pactaBeacon === "function") { try { window.pactaBeacon("live_checker_submit"); } catch (e) { /* ignore */ } }
      xTrackLead();
      var pfUrl = api + "/v1/check/preflight?chain=" + ch + "&address=" + a + "&caller_agent=" + checkerCallerAgent();
      Promise.all([
        fetch(pfUrl, { headers: { Accept: "application/json" } }).then(function (r) { return r.json().then(function (b) { return { s: r.status, b: b }; }); }),
        lookupData().catch(function () { return []; })
      ]).then(function (pair) {
        if (my !== checkSeq) return;
        if (cSub) cSub.disabled = false;
        var res = pair[0], lk = pair[1] || [];
        var body = res.b || {}, pf = body.verdict ? body : (body.result && body.result.verdict ? body.result : null);
        if (res.s !== 200 || !pf) {
          maResetResult(ch, a, "unavailable");
          if (vSum) vSum.textContent = "Could not complete live check (HTTP " + res.s + "). Retry in a moment.";
          return;
        }
        var hit = lk.filter(function (x) {
          var pa = x.it && x.it.preflightArgs;
          return (pa && String(pa.address || "").toLowerCase() === a.toLowerCase()) || (pf.indexedProtocol && x.slug === pf.indexedProtocol.slug);
        })[0];
        var catIt = (hit && hit.it) || pf.indexedProtocol || null;
        renderMaVerdict(ch, a, pf, catIt);
      }).catch(function () {
        if (my !== checkSeq) return;
        if (cSub) cSub.disabled = false;
        maResetResult(ch, a, "unavailable");
        if (vSum) vSum.textContent = "Network error while reading the control plane. Check your connection and retry.";
      });
    }

    if (cForm) cForm.addEventListener("submit", function (ev) { ev.preventDefault(); if (!busy) runMaCheck(); });
    presets.forEach(function (b) {
      b.addEventListener("click", function () {
        if (busy) return;
        setChain(b.getAttribute("data-chain"));
        if (cAddr) cAddr.value = b.getAttribute("data-address") || "";
        runMaCheck();
      });
    });

    // 3. Deeper diligence: plain links (the $9 report on /scan/, the free re-check after a fix); the mini app sells nothing itself
  }
  // ---- live pre-flight checker (free API; runs only on an explicit submit / preset click) ---------------
  var ADDR_RE = /^0x[0-9a-fA-F]{40}$/;
  var SLOT_IMPL = "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc";
  var SLOT_BEACON = "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50";
  var SLOT_PROXIABLE = "0xc5f16f0fcc639fa48a6947836d9850f504798523bf8c9a3a87d5876cf622bcf7";
  /** A verdict summary for people: the API's "(see checksRun)" becomes a pointer to the list shown (or, without one, to the checks run). */
  function humanSummary(s, nChecks) {
    return String(s).replace(/\(see checksRun\)/g, nChecks > 0 ? "(see the list of checks below)" : "(see the list of checks run)")
      .replace(/\(see checksRun; /g, nChecks > 0 ? "(see the list of checks below; " : "(see the list of checks run; ");
  }
  // V7: amber is for warnings only; neutral and good verdicts get the neutral badge
  var VERDICT_VARIANT = { NO_CONTROLLER_FOUND: "neutral", IMMUTABLE_NO_ADMIN: "neutral", TIMELOCK_PROTECTED: "neutral", UNDEPLOYED_OR_EOA: "neutral", ZERO_DELAY_TIMELOCK_RISK: "warning",
    MULTISIG_NO_TIMELOCK: "warning", INSTANT_EOA_ADMIN_RISK: "warning", UNCLASSIFIED_CONTRACT_CONTROLLER: "warning" };
  function pfCasts(r) {
    var rpc = r.chain === "base" ? "$BASE_RPC_URL" : "$ETH_RPC_URL", b = " --block " + r.pinnedBlock + " --rpc-url " + rpc, c = [];
    c.push("cast block " + r.pinnedBlock + " --field hash --rpc-url " + rpc + (/^0x[0-9a-f]{64}$/.test(String(r.pinnedBlockHash || "")) ? "   # expect " + r.pinnedBlockHash : ""));
    c.push("cast code " + r.address + b);
    c.push("cast storage " + r.address + " " + (r.proxyType === "eip1822" ? SLOT_PROXIABLE : r.proxyType === "eip1967_beacon" ? SLOT_BEACON : SLOT_IMPL) + b);
    if (r.proxyType === "eip1967_beacon" && ADDR_RE.test(String(r.beacon || ""))) {
      c.push("cast call " + r.beacon + ' "implementation()(address)"' + b);
      c.push("cast call " + r.beacon + ' "owner()(address)"' + b);
    }
    c.push("cast call " + r.address + ' "owner()(address)"' + b);
    var k = r.controller || {};
    if (k.address && k.kind === "multisig_safe") {
      c.push("cast call " + k.address + ' "getThreshold()(uint256)"' + b);
      c.push("cast call " + k.address + ' "getOwners()(address[])"' + b);
    }
    if (k.address && k.kind === "timelock") c.push("cast call " + k.address + ' "getMinDelay()(uint256)"' + b);
    return c;
  }
  // Plain-English verdicts (the raw enum stays one click away, with the full JSON)
  // NO_CONTROLLER_FOUND (Worker 6c78f406): the RPC reads found no controller; never called immutable (IMMUTABLE_NO_ADMIN stays for
  // legacy / verified-source records only)
  var VERDICT_TEXT = { NO_CONTROLLER_FOUND: "No controller found by our checks", IMMUTABLE_NO_ADMIN: "No standard upgrade or admin authority detected",
    TIMELOCK_PROTECTED: "Changes wait behind a timelock",
    ZERO_DELAY_TIMELOCK_RISK: "Timelock with a zero delay: changes can land instantly", MULTISIG_NO_TIMELOCK: "A multisig can change it with no delay",
    INSTANT_EOA_ADMIN_RISK: "A single key can change it instantly", UNCLASSIFIED_CONTRACT_CONTROLLER: "Controller needs further review",
    UNDEPLOYED_OR_EOA: "No contract code at this address (EOA or not deployed)" };
  function verdictText(v) { return VERDICT_TEXT[v] || String(v); }
  // Ben 19:01Z: the free public checker shows no numeric score or grade, so its raw drawer is a public evidence projection
  // (block, controller, capability and catalog evidence kept; rating fields dropped). Paid answers are untouched.
  var RATING_KEYS = { riskScore: 1, grade: 1, riskGrade: 1, rating: 1, riskLevel: 1, portfolioRiskScore: 1 };
  function publicEvidence(v) {
    if (Array.isArray(v)) return v.map(publicEvidence);
    if (!v || typeof v !== "object") return v;
    var o = {};
    Object.keys(v).forEach(function (k) { if (!Object.prototype.hasOwnProperty.call(RATING_KEYS, k)) o[k] = publicEvidence(v[k]); });
    return o;
  }
  function rawDetails(r) {
    return el("details", { "class": "acc pf-raw", "data-slot": "accordion-item", "data-pf-raw": "" }, [
      el("summary", { "data-slot": "accordion-trigger", text: "Raw verdict and JSON" }),
      el("div", { "data-slot": "accordion-content" }, [el("p", {}, [el("code", { text: String(r.verdict) })]), el("pre", { "class": "pf-json", text: JSON.stringify(publicEvidence(r), null, 2) })])]);
  }
  // ---- one-click "Verify live on RPC": CORS public endpoints, first answer wins (fallback on error), latency in ms; text only
  var LIVE_RPCS = { ethereum: ["https://ethereum-rpc.publicnode.com", "https://eth.drpc.org"],
    base: ["https://base-rpc.publicnode.com", "https://mainnet.base.org"] };
  function rpcCall(chain, method, params) {
    var urls = LIVE_RPCS[chain === "base" ? "base" : "ethereum"], i = 0;
    function attempt() {
      var url = urls[i], t0 = Date.now();
      var opts = { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: method, params: params }) };
      if (typeof AbortSignal !== "undefined" && typeof AbortSignal.timeout === "function") { try { opts.signal = AbortSignal.timeout(8000); } catch (e) { /* none */ } }
      return fetch(url, opts).then(function (res) { return res.json(); }).then(function (j) {
        if (!j || j.error || j.result === undefined) throw new Error(j && j.error ? String(j.error.message || "rpc error") : "no result");
        return { result: j.result, ms: Date.now() - t0, rpc: url.replace(/^https:\/\//, "") };
      }).catch(function (e) { i++; if (i < urls.length) return attempt(); throw e; });
    }
    return attempt();
  }
  // every live read is pinned to one fresh block: eth_blockNumber first, then the read(s) at that exact hex block number
  var EIP1967_ADMIN_SLOT = "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103";
  function liveBlock(chain) {
    return rpcCall(chain, "eth_blockNumber", []).then(function (x) {
      var hx = String(x.result).toLowerCase();
      if (!/^0x[0-9a-f]{1,16}$/.test(hx)) throw new Error("bad eth_blockNumber");
      return { hex: hx, n: parseInt(hx, 16), rpc: x.rpc, ms: x.ms };
    });
  }
  function hosts(a, b) { return a.rpc === b.rpc ? a.rpc : a.rpc + " + " + b.rpc; }
  // first 32-byte ABI word as uint256 (decimal) and, when it is a left-padded 20-byte value, as an address
  function decodeWord(hex) {
    var h = String(hex || "").replace(/^0x/i, "").toLowerCase();
    if (!/^[0-9a-f]*$/.test(h)) return "not hex";
    if (!h.length) return "empty (0 bytes)";
    var w = h.length >= 64 ? h.slice(0, 64) : (new Array(65 - h.length).join("0") + h);
    var dec = typeof BigInt === "function" ? BigInt("0x" + w).toString() : (/^0{51}/.test(w) ? String(parseInt(w, 16)) : "n/a");
    var t = "uint256 " + dec;
    if (/^0{24}/.test(w) && !/^0{32}/.test(w)) t += " = address 0x" + w.slice(24);
    if (h.length > 64) t += " (first of " + Math.ceil(h.length / 64) + " words)";
    return t;
  }
  function liveVerifyBtn(label, job) {
    var wrap = el("div", { "class": "live-verify", "data-live-verify": "" });
    var btn = el("button", { type: "button", "class": "btn sm", "data-live-verify-btn": "", text: label });
    var res = el("p", { "class": "live-verify-out", "data-live-verify-out": "", "aria-live": "polite" });
    btn.addEventListener("click", function () {
      if (typeof fetch !== "function") { res.textContent = "This browser cannot call an RPC; use the cast commands."; return; }
      res.textContent = "Calling a public RPC…";
      job().then(function (t) {
        res.textContent = "";
        [].concat(t).forEach(function (line) { res.appendChild(el("span", { "class": "lv-line", text: String(line) })); });
      }, function (e) { res.textContent = "Live RPC check failed (" + String(e && e.message || e) + "); use the cast commands."; });
    });
    wrap.appendChild(btn); wrap.appendChild(res);
    return wrap;
  }
  function pfRow(k, v) { return el("div", {}, [el("dt", { text: k }), el("dd", {}, [v])]); }
  function pfAddr(v) { return ADDR_RE.test(String(v || "")) ? el("span", {}, hexref(v, 8, 6)) : "none"; }
  // confidence framing next to the score: coverage (indexed_verified / unindexed_bytecode_heuristic), confidence, method, limits
  function pfAssess(out, r) {
    var a = r && r.assessment; if (!a || typeof a !== "object") return;
    var cov = a.coverage === "indexed_verified" ? "Indexed & verified record" : "Unindexed: bytecode heuristic only";
    out.appendChild(el("p", { "class": "pf-assess", "data-pf-assess": "" }, [el("b", { text: "Confidence " + String(a.confidence || "n/a") }),
      " · " + cov + (a.method ? " · " + String(a.method) : "")]));
    if (Array.isArray(a.limits) && a.limits.length) out.appendChild(el("p", { "class": "pf-assess", text: "Limits: " + a.limits.map(String).join(" ") }));
  }
  // the catalog classification in the site's one vocabulary (/methodology/#docs-vs-chain); a protocol whose records are mixed is
  // Delta as soon as one changed parameter is a parameter_delta (a protocol is Delta if any of its records is Delta)
  var DVC = { parameter_delta: ["Delta", "warning"], protective_delta: ["Protective", "info"], aligned_baseline: ["Aligned", "neutral"],
    rpc_observed: ["Observed", "outline"] };
  function docsVsChain(m) {
    var c = String(m.classification || ""), wd = m.whatDiffers || {};
    if (Object.prototype.hasOwnProperty.call(DVC, c)) return DVC[c];
    if (Array.isArray(wd.changed) && wd.changed.some(function (x) { return x && x.classification === "parameter_delta"; })) return DVC.parameter_delta;
    return null;
  }
  // v4.5 G-P2-6: a Changed line stays <= 140 characters (the full quote is on the record page) and a threshold line names its Safe
  // when the record's own text does ("Matched: Security Council Safe threshold 3-of-5")
  var WD_MAX = 140;
  function clip(s, max) {
    s = String(s); if (s.length <= max) return s;
    var c = s.slice(0, max - 1), i = c.lastIndexOf(" ");
    return (i > max / 2 ? c.slice(0, i) : c).replace(/[\s,;:(]+$/, "") + "…";
  }
  function safeLabel(value, texts) {
    var v = String(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), name = "([A-Z][A-Za-z]+(?: [A-Z][A-Za-z]+){0,3})";
    var re = new RegExp(name + " (?:Safe |multisig )?" + v + "(?![0-9])|(?:^|[^0-9])" + v + " " + name);
    for (var i = 0; i < texts.length; i++) {
      var m = re.exec(String(texts[i] || "")), n = m ? String(m[1] || m[2] || "").replace(/ (Safe|Multisig|multisig)$/, "") : "";
      if (n && !/^(Safe|The|A|An|Multisig|Gnosis)$/.test(n)) return n;
    }
    return "";
  }
  function wdTexts(wd, rid) {
    var t = [];
    (wd.changed || []).forEach(function (c) { if (c && c.recordId === rid) t.push(c.parameter, c.observed, c.documented); });
    (wd.matched || []).forEach(function (c) { if (c && c.recordId === rid && c.parameter !== "Safe threshold") t.push(c.parameter); });
    return t;
  }
  function wdLine(kind, c, wd) {
    var lbl = c.parameter === "Safe threshold" ? safeLabel(kind === "Matched" ? c.value : c.documented, wdTexts(wd, c.recordId)) : "";
    var p = lbl ? lbl + " Safe threshold" : String(c.parameter);
    var line = kind === "Changed" ? "Changed: " + p + " " + String(c.observed) + " observed vs " + String(c.documented) + " documented"
      : "Matched: " + p + (lbl ? " " : ": ") + String(c.value);
    return kind === "Changed" && line.length > WD_MAX ? clip("Changed: " + p, WD_MAX) : clip(line, WD_MAX);
  }
  // R-V1 (v4.4): the indexed record answers "is this protocol's documentation accurate?", so it sits right under the metrics
  function pfMatch(out, m) {
    if (!m || typeof m !== "object" || !/^https:\/\/pacta\.wtf\/protocols\/[a-z0-9-]+\/$/.test(String(m.url || ""))) return;
    var dv = docsVsChain(m);
    var head = el("p", { "class": "pf-match-head" }, [el("b", { text: "Indexed by Pacta: " + String(m.name || m.slug) })]);
    if (dv) head.appendChild(el("span", { "data-slot": "badge", "data-variant": dv[1], "data-pf-dvc": "", text: "Docs vs chain: " + dv[0] }));
    var box = el("div", { "class": "pf-match", "data-pf-match": "" }, [head]);
    var wd = m.whatDiffers;
    if (wd && Array.isArray(wd.changed)) {
      wd.changed.forEach(function (c) { box.appendChild(el("p", { "data-pf-changed": "", text: wdLine("Changed", c, wd) })); });
      (wd.matched || []).forEach(function (c) { box.appendChild(el("p", { "data-pf-matched": "", text: wdLine("Matched", c, wd) })); });
    }
    box.appendChild(el("p", { "class": "pf-match-foot" }, [m.pinnedBlock ? "Record pinned at block " + num(m.pinnedBlock) + " · " : "",
      arrowLink({ href: siteUrl(m.url) }, "Full record")]));
    out.appendChild(box);
  }
  // live RPC unavailable for an indexed target: the Worker answers from the pinned catalog record (never a dead end)
  // live RPC unavailable for an indexed target: the Worker answers from the pinned catalog record (never a dead end)
  function pfFallback(out, b) {
    out.textContent = "";
    var card = el("div", { "data-slot": "card", "class": "pf-card", "data-pf-result": "" }, [
      el("div", { "class": "pf-verdict-row" }, [el("span", { "data-slot": "badge", "data-variant": "outline", text: "Pinned record" }),
        el("p", { "class": "pf-verdict-title pf-verdict", text: "Live RPC unavailable: showing the block-pinned record" })])]);
    pfAssess(card, b);
    card.appendChild(el("p", { text: String(b.summary || "") }));
    pfMatch(card, b.catalogMatch);
    scanWatchContract(out, card, b.chain || (b.catalogMatch && b.catalogMatch.chain), b.address, b.catalogMatch);
    appendWalletDepositPrompt(card);
    out.appendChild(card);
    notifyScanCheckComplete(b.chain || (b.catalogMatch && b.catalogMatch.chain), b.address);
  }
  // v4.4 (F3b): controller kinds in words, never a raw snake_case enum (the raw JSON stays one click away)
  var CTL_LABEL = { multisig_safe: "Safe multisig", timelock: "Timelock", eoa: "Single key (EOA)", contract: "Contract",
    access_control: "Role-based access control", none: "None" };
  function ctlLabel(kind) {
    var k = String(kind || "none");
    return Object.prototype.hasOwnProperty.call(CTL_LABEL, k) ? CTL_LABEL[k] : k.replace(/_/g, " ");
  }
  // U5 / R-V1 (v4.4): verdict, then score / confidence / coverage, then the indexed docs-vs-chain record (when the address is in the
  // catalog), one visible scope sentence, the summary and the facts; methodology and limits, cast commands and raw JSON are collapsed
  function pfRender(out, r) {
    out.textContent = "";
    var caps = r.capabilities || {}, k = r.controller || {}, v = String(r.verdict || ""), variant = VERDICT_VARIANT[v] || "warning";
    var capList = Object.keys(caps).filter(function (x) { return caps[x] === true; });
    var a = r.assessment && typeof r.assessment === "object" ? r.assessment : {};
    var ctl = ctlLabel(k.kind);
    if (typeof k.safeThreshold === "number") ctl += " (" + k.safeThreshold + "-of-" + (typeof k.safeOwnerCount === "number" ? k.safeOwnerCount : "?") + ")";
    if (typeof k.timelockDelaySec === "number") ctl += " (" + secs(k.timelockDelaySec) + " delay)";
    if (typeof k.roleAdminCount === "number") ctl += " (" + k.roleAdminCount + " DEFAULT_ADMIN_ROLE members)";
    var addr = ADDR_RE.test(String(r.address || "")) ? String(r.address) : "";
    var card = el("div", { "data-slot": "card", "class": "pf-card", "data-pf-result": "" });
    card.appendChild(el("p", { "class": "pf-section", text: "Live contract check · " + (r.chain === "base" ? "Base" : "Ethereum") + " · block " + num(r.pinnedBlock) }));
    card.appendChild(el("div", { "class": "pf-verdict-row" }, [el("span", { "data-slot": "badge", "data-variant": variant, "data-pf-badge": "", text: variant === "warning" ? "Warning" : "Result" }),
      el("p", { "class": "pf-verdict-title pf-verdict", "data-pf-verdict": "", text: verdictText(v) })]));
    card.appendChild(el("dl", { "class": "pf-metrics" }, [
      el("div", {}, [el("dt", { text: "Confidence" }), el("dd", { text: String(a.confidence || "n/a") })]),
      el("div", {}, [el("dt", { text: "Covers" }), el("dd", { text: "This address only" })])]));
    pfMatch(card, r.catalogMatch);
    card.appendChild(el("p", { "class": "pf-scope", "data-pf-scope": "", text: "The verdict covers only this one contract address"
      + (addr ? " (" + short(addr, 6, 4) + ")" : "") + ", not the whole protocol." }));
    // Part 6D-3: visitors read plain English, not the API field name (the API keeps "(see checksRun)")
    var nChecks = Array.isArray(r.checksRun) ? r.checksRun.filter(function (c) { return typeof c === "string" && c; }).length : 0;
    if (r.summary) card.appendChild(el("p", { "class": "s", text: humanSummary(r.summary, nChecks) }));
    card.appendChild(el("dl", { "class": "pf-dl" }, [
      pfRow("Chain / block", (r.chain === "base" ? "Base" : "Ethereum") + " · block " + num(r.pinnedBlock)),
      pfRow("Contract", pfAddr(r.address)),
      pfRow("Proxy", r.isProxy ? "yes" : "no"),
      pfRow("Implementation", pfAddr(r.implementation)),
      pfRow("Controller", ADDR_RE.test(String(k.address || "")) ? el("span", {}, [ctl + " ", pfAddr(k.address)]) : ctl),
      pfRow("Zero-delay upgrade", r.canUpgradeZeroDelay === true ? "yes" : r.canUpgradeZeroDelay === false ? "no" : "unknown"),
      pfRow("Capabilities", capList.length ? capList.map(function (x) { return String(x).replace(/_/g, " "); }).join(", ") : "none seen"),
      pfRow("Paused", r.paused === true ? "yes" : r.paused === false ? "no" : "n/a"),
      pfRow("Pinned block hash", /^0x[0-9a-f]{64}$/.test(String(r.pinnedBlockHash || "")) ? el("span", {}, hexref(r.pinnedBlockHash, 10, 6)) : "n/a"),
      pfRow("Checked at (UTC)", typeof r.checkedAt === "string" ? r.checkedAt : (typeof r.blockTimestamp === "number" ? new Date(r.blockTimestamp * 1000).toISOString() : "n/a"))]));
    var acc = el("div", { "data-slot": "accordion" }), lim = el("div", { "data-slot": "accordion-content" });
    pfAssess(lim, r);
    lim.appendChild(el("p", { "class": "pf-assess", text: "A protocol's Docs-vs-chain status is on its scorecard: a protocol can be Delta while one of its "
      + "contracts has no admin, and an Aligned protocol can still have a contract a multisig can change." }));
    lim.appendChild(el("p", { "class": "pf-assess" }, [arrowLink({ href: siteUrl("https://pacta.wtf/methodology/#live-checker") },
      "How the heuristic score differs from Docs vs chain")]));
    acc.appendChild(el("details", { "class": "acc pf-limits", "data-slot": "accordion-item", "data-pf-limits": "" },
      [el("summary", { "data-slot": "accordion-trigger", text: "Methodology & single-address scope limits" }), lim]));
    // the reads behind the verdict (checksRun: plain strings, in read order)
    var checks = Array.isArray(r.checksRun) ? r.checksRun.filter(function (c) { return typeof c === "string" && c; }) : [];
    if (checks.length)
      acc.appendChild(el("details", { "class": "acc pf-checks", "data-slot": "accordion-item", "data-pf-checks": String(checks.length) },
        [el("summary", { "data-slot": "accordion-trigger", text: "Checks run (" + checks.length + ")" }),
         el("div", { "data-slot": "accordion-content" }, [el("ul", { "class": "pf-checks-list" },
           checks.map(function (c) { return el("li", { text: c }); }))])]));
    if (r.isContract !== false && addr && /^\d+$/.test(String(r.pinnedBlock)))
      acc.appendChild(accItem("Reproduce with cast (pinned block)", [term(pfCasts(r).join("\n"), "Foundry cast", "Copy the cast commands for " + addr)]));
    acc.appendChild(rawDetails(r));
    card.appendChild(acc);
    if (/^\d+$/.test(String(r.pinnedBlock)))
      card.appendChild(liveVerifyBtn("Verify live on RPC", function () {
        var ch = r.chain === "base" ? "base" : "ethereum", want = String(r.pinnedBlockHash || "").toLowerCase();
        function fail(what) { return function (e) { return what + " failed (" + String(e && e.message || e) + ")"; }; }
        var pinned = rpcCall(ch, "eth_getBlockByNumber", ["0x" + Number(r.pinnedBlock).toString(16), false]).then(function (x) {
          var h = String(x.result && x.result.hash).toLowerCase();
          return "Pinned block #" + r.pinnedBlock + " hash " + h + (want ? (h === want ? " matches the pinned hash" : " differs from the pinned hash " + want) : "")
            + " · " + x.rpc + " · " + x.ms + " ms";
        }, fail("Pinned block check"));
        var live = !addr ? Promise.resolve("Live read skipped: no contract address") : liveBlock(ch).then(function (b) {
          return rpcCall(ch, "eth_getCode", [addr, b.hex]).then(function (c) {
            var bytes = Math.max(0, String(c.result).length - 2) / 2, ms = b.ms + c.ms;
            var head = "Live at block #" + b.n + " (" + b.hex + "): eth_getCode " + bytes + " bytes";
            if (!bytes) return [head + " (no contract code)", hosts(b, c) + " · " + ms + " ms"];
            var what = r.isProxy ? "EIP-1967 admin slot" : "owner()";
            var read = r.isProxy ? rpcCall(ch, "eth_getStorageAt", [addr, EIP1967_ADMIN_SLOT, b.hex])
              : rpcCall(ch, "eth_call", [{ to: addr, data: "0x8da5cb5b" }, b.hex]);
            return read.then(function (y) {
              return [head, what + ": " + String(y.result), "Decoded: " + decodeWord(y.result), hosts(b, y) + " · " + (ms + y.ms) + " ms"];
            }, function (e) { return [head, what + ": no answer (" + String(e && e.message || e) + ")", hosts(b, c) + " · " + ms + " ms"]; });
          });
        }, fail("Live block read"));
        return Promise.all([pinned, live]).then(function (x) { return [].concat(x[0], x[1]); });
      }));
    scanWatchContract(out, card, r.chain, r.address, r.catalogMatch);
    appendWalletDepositPrompt(card);
    out.appendChild(card);
    notifyScanCheckComplete(r.chain, r.address);
  }

  // ---- Multicall3 Wallet & Gnosis Safe Exposure Scanner (Worker /v1/check/wallet-exposure + browser-direct fallback) ----
  var MULTICALL3_ADDR = "0xcA11bde05977b3631167028862bE2a173976CA11";
  var WL_TOKENS = null, WL_LOADING = null, pfFocusForWallet = null;
  function walletTokensData() {
    if (WL_TOKENS) return Promise.resolve(WL_TOKENS);
    if (WL_LOADING) return WL_LOADING;
    if (typeof fetch !== "function") return Promise.resolve(null);
    var box = $(".pf[data-wallet-tokens]");
    var url = (box && box.getAttribute("data-wallet-tokens")) || (BASE + "/api/v1/wallet-tokens.json");
    WL_LOADING = fetch(url, { headers: { Accept: "application/json" } }).then(function (r) {
      if (!r.ok) throw new Error("wallet catalog HTTP " + r.status);
      return r.json();
    }).then(function (d) {
      WL_TOKENS = d && typeof d === "object" ? d : null;
      return WL_TOKENS;
    }).catch(function () { WL_LOADING = null; return null; });
    return WL_LOADING;
  }
  function u256Word(n) {
    var s = Number(n).toString(16);
    return ("0000000000000000000000000000000000000000000000000000000000000000" + s).slice(-64);
  }
  function encodeAggregate3(calls) {
    var heads = "", tails = "", off = calls.length * 32;
    for (var i = 0; i < calls.length; i++) {
      var c = calls[i], d = String(c.callData || "0x").slice(2).toLowerCase();
      var byteLen = d.length / 2, rem = d.length % 64;
      var padded = rem === 0 ? d : d + new Array(65 - rem).join("0");
      heads += u256Word(off);
      var tPad = ("000000000000000000000000" + String(c.target || "").slice(2).toLowerCase()).slice(-64);
      var elem = tPad + u256Word(c.allowFailure ? 1 : 0) + u256Word(96) + u256Word(byteLen) + padded;
      tails += elem;
      off += elem.length / 2;
    }
    return "0x82ad56cb" + u256Word(32) + u256Word(calls.length) + heads + tails;
  }
  function decodeAggregate3(rawHex) {
    if (typeof rawHex !== "string" || rawHex.indexOf("0x") !== 0 || rawHex.length < 130) return null;
    var h = rawHex.slice(2).toLowerCase();
    var arrOff = parseInt(h.slice(0, 64), 16);
    var arrStart = arrOff * 2;
    if (!(arrStart >= 0) || arrStart + 64 > h.length) return null;
    var len = parseInt(h.slice(arrStart, arrStart + 64), 16);
    var base = arrStart + 64;
    if (!(len >= 0 && len <= 1000) || base + len * 64 > h.length) return null;
    var out = [];
    for (var i = 0; i < len; i++) {
      var rel = parseInt(h.slice(base + i * 64, base + (i + 1) * 64), 16);
      var t = base + rel * 2;
      if (!(t >= 0) || t + 128 > h.length) return null;
      var success = !/^0+$/.test(h.slice(t, t + 64));
      var dOff = parseInt(h.slice(t + 64, t + 128), 16);
      var dStart = t + dOff * 2;
      if (!(dStart >= 0) || dStart + 64 > h.length) return null;
      var dLen = parseInt(h.slice(dStart, dStart + 64), 16);
      if (!(dLen >= 0) || dStart + 64 + dLen * 2 > h.length) return null;
      out.push({ success: success, returnData: "0x" + h.slice(dStart + 64, dStart + 64 + dLen * 2) });
    }
    return out;
  }
  function decodeOwnersArray(rawHex) {
    if (typeof rawHex !== "string" || rawHex.indexOf("0x") !== 0 || rawHex.length < 130) return null;
    var h = rawHex.slice(2).toLowerCase();
    var off = parseInt(h.slice(0, 64), 16) * 2;
    if (!(off >= 0) || off + 64 > h.length) return null;
    var len = parseInt(h.slice(off, off + 64), 16);
    if (!(len >= 1 && len <= 100) || off + 64 + len * 64 > h.length) return null;
    var owners = [];
    for (var i = 0; i < len; i++) {
      var w = h.slice(off + 64 + i * 64, off + 64 + (i + 1) * 64);
      if (!/^0{24}[0-9a-f]{40}$/.test(w)) return null;
      owners.push("0x" + w.slice(24));
    }
    return owners;
  }
  function decodeErc20Symbol(rawHex) {
    if (typeof rawHex !== "string" || rawHex.indexOf("0x") !== 0 || rawHex.length < 66) return null;
    var h = rawHex.slice(2), hexBytes = "";
    if (h.length === 64) {
      hexBytes = h.replace(/(?:00)+$/, "");
    } else if (h.length >= 128) {
      var off = parseInt(h.slice(0, 64), 16) * 2;
      if (!(off >= 0) || off + 64 > h.length) return null;
      var byteLen = parseInt(h.slice(off, off + 64), 16);
      if (!(byteLen >= 1 && byteLen <= 32) || off + 64 + byteLen * 2 > h.length) return null;
      hexBytes = h.slice(off + 64, off + 64 + byteLen * 2);
    } else return null;
    if (!hexBytes || hexBytes.length % 2 !== 0 || hexBytes.length > 64) return null;
    var out = "";
    for (var i = 0; i < hexBytes.length; i += 2) {
      var code = parseInt(hexBytes.slice(i, i + 2), 16);
      if (code === 0) break;
      if (code < 32 || code > 126) return null;
      out += String.fromCharCode(code);
    }
    var s = out.trim();
    return s.length >= 1 && s.length <= 28 ? s : null;
  }
  function formatTokenUnits(rawBig, decimals) {
    if (typeof BigInt !== "function") return String(rawBig);
    var b = BigInt(rawBig);
    if (decimals === 0) return b.toString();
    var p = "1" + new Array(decimals + 1).join("0");
    var base = BigInt(p), whole = b / base, rem = (b % base).toString();
    var frac = new Array(Math.max(0, decimals - rem.length) + 1).join("0") + rem;
    var keep = whole >= BigInt(1000) ? 2 : whole >= BigInt(1) ? 4 : 6;
    var trimmed = frac.slice(0, Math.min(decimals, keep)).replace(/0+$/, "");
    var wholeFmt = whole.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
    return trimmed ? wholeFmt + "." + trimmed : wholeFmt;
  }
  function verdictGradeFromScore(sc) {
    return sc <= 20 ? "A" : sc <= 40 ? "B" : sc <= 60 ? "C" : sc <= 80 ? "D" : "F";
  }
  // the gap evidence of a protocol whose lead finding is an RPC-pinned record of an EAS-attested protocol (wallet-tokens.json /
  // the Worker: gapEvidence): its own block, basis RPC-pinned, not EAS-attested; null for a Base-EAS-attested lead finding
  function wlRpcGapEvidence(x) {
    var g = x && x.gapEvidence;
    return g && typeof g === "object" && g.provenance === "rpc_pinned" && g.easAttested === false && /^\d+$/.test(String(g.blockNumber)) ? g : null;
  }
  function buildWalletExposureResult(wallet, custody, blocks, positions, protosMap, extra) {
    var rank = { DELTA: 0, OBSERVED: 1, PROTECTIVE: 2, ALIGNED: 3 };
    var allPos = positions.slice().sort(function (a, b) {
      var ra = rank[a.status] !== undefined ? rank[a.status] : 9, rb = rank[b.status] !== undefined ? rank[b.status] : 9;
      var da = typeof a.observedDelaySeconds === "number" ? a.observedDelaySeconds : 1e12;
      var db = typeof b.observedDelaySeconds === "number" ? b.observedDelaySeconds : 1e12;
      return (ra - rb) || (da - db) || String(a.slug).localeCompare(String(b.slug));
    });
    var alignedCount = 0, protectiveCount = 0, adverseGapCount = 0, observedCount = 0, delays = [], risks = [];
    allPos.forEach(function (p) {
      if (p.status === "ALIGNED") { alignedCount++; risks.push(p.observedDelaySeconds !== null && p.observedDelaySeconds >= 86400 ? 10 : 20); }
      else if (p.status === "PROTECTIVE") { protectiveCount++; risks.push(15); }
      else if (p.status === "DELTA") {
        adverseGapCount++;
        risks.push(p.observedDelaySeconds === 0 ? 85 : (p.observedDelaySeconds !== null && p.observedDelaySeconds < 86400 ? 75 : 65));
      } else { observedCount++; risks.push(45); }
      if (typeof p.observedDelaySeconds === "number") delays.push(p.observedDelaySeconds);
    });
    var total = allPos.length;
    var shortestSec = delays.length ? Math.min.apply(null, delays) : null;
    var maxR = risks.length ? Math.max.apply(null, risks) : 0;
    var avgR = risks.length ? risks.reduce(function (s, x) { return s + x; }, 0) / risks.length : 0;
    var riskScore = total === 0 ? 0 : Math.min(100, Math.round(maxR * 0.65 + avgR * 0.35 + (adverseGapCount >= 2 ? 8 : 0)));
    var grade = total === 0 ? "A" : verdictGradeFromScore(riskScore);
    var head = total === 0
      ? "No indexed DeFi positions detected in " + short(wallet, 6, 4) + " across Ethereum + Base Multicall3 scan"
      : "Found " + total + " active DeFi position" + (total === 1 ? "" : "s") + " in " + short(wallet, 6, 4)
        + " \u2014 " + (alignedCount + protectiveCount) + " ALIGNED, " + adverseGapCount + " FLAGGED"
        + (observedCount > 0 ? ", " + observedCount + " OBSERVED" : "");
    var flagged = allPos.filter(function (p) { return p.status === "DELTA" || p.status === "OBSERVED"; });
    var allBreakdowns = flagged.map(function (item) {
      var pr = (protosMap && protosMap[item.slug]) || {};
      // an RPC-pinned lead finding keeps its own block and no Base EAS receipt (the protocol's UID attests another record)
      var gev = item.status === "DELTA" ? wlRpcGapEvidence(pr) : null;
      var uid0 = gev ? null : (item.baseEasUids && item.baseEasUids[0]) || null;
      var b = {
        slug: item.slug,
        protocolName: item.protocolName,
        status: item.status,
        chain: item.chain,
        tokenAddress: item.tokenAddress,
        symbol: item.symbol,
        formattedBalance: item.formattedBalance,
        pinnedBlock: gev ? gev.blockNumber : item.pinnedBlock,
        documentedDelaySeconds: item.documentedDelaySeconds,
        observedDelaySeconds: item.observedDelaySeconds,
        controllerAddress: pr.controllerAddress || null,
        controllerKind: pr.controllerKind || null,
        baseEasUids: item.baseEasUids || [],
        easScanUrl: uid0 ? "https://base.easscan.org/attestation/view/" + uid0 : null,
        scorecardUrl: item.scorecardUrl,
        summaryShort: pr.summary_short || "",
        whatDiffers: pr.whatDiffers || { changed: [], matched: [] }
      };
      if (gev) b.gapEvidence = gev;
      return b;
    });
    var deltas = allBreakdowns.filter(function (b) { return b.status === "DELTA"; });
    var topGap = deltas.length > 0 ? deltas[0] : null;
    var byCtrl = {}, sharedCtrls = [];
    allPos.forEach(function (p) {
      var pr = (protosMap && protosMap[p.slug]) || {};
      var ca = pr.controllerAddress ? String(pr.controllerAddress).toLowerCase() : "";
      if (!ca) return;
      if (!byCtrl[ca]) byCtrl[ca] = { address: pr.controllerAddress, kind: pr.controllerKind || "controller", protocols: [] };
      if (byCtrl[ca].protocols.indexOf(p.protocolName) < 0) byCtrl[ca].protocols.push(p.protocolName);
    });
    Object.keys(byCtrl).forEach(function (k) { if (byCtrl[k].protocols.length >= 2) sharedCtrls.push(byCtrl[k]); });
    var out = {
      schema: "pacta.wallet_exposure.v1",
      tier: "free_full",
      wallet: wallet,
      address: wallet,
      custody: custody || { isSafe: false, chains: [], threshold: null, ownerCount: null },
      blocks: blocks || { ethereum: null, base: null },
      summary: {
        totalPositions: total,
        alignedCount: alignedCount,
        protectiveCount: protectiveCount,
        adverseGapCount: adverseGapCount,
        observedCount: observedCount,
        portfolioRiskScore: riskScore,
        grade: grade,
        shortestExitWindowSec: shortestSec,
        headline: head
      },
      positions: allPos,
      topAdverseGapPreview: topGap,
      allGapBreakdowns: allBreakdowns,
      sharedControllers: sharedCtrls,
      lockedFlaggedPositionsCount: 0
    };
    if (extra) { Object.keys(extra).forEach(function (k) { out[k] = extra[k]; }); }
    return out;
  }
  function multicallBatchedChain(chain, mcAddr, blkHex, calls) {
    if (!calls.length) return Promise.resolve([]);
    var CHUNK = 450, chunks = [];
    for (var i = 0; i < calls.length; i += CHUNK) chunks.push(calls.slice(i, i + CHUNK));
    return Promise.all(chunks.map(function (ch) {
      return rpcCall(chain, "eth_call", [{ to: mcAddr, data: encodeAggregate3(ch) }, blkHex]).then(function (r) {
        var dec = decodeAggregate3(String(r.result || ""));
        if (!dec || dec.length !== ch.length) return ch.map(function () { return { success: false, returnData: "0x" }; });
        return dec;
      }).catch(function () {
        return ch.map(function () { return { success: false, returnData: "0x" }; });
      });
    })).then(function (parts) {
      var flat = [];
      parts.forEach(function (p) { p.forEach(function (x) { flat.push(x); }); });
      return flat;
    });
  }
  function scanChainDirect(chain, wallet, wt) {
    var mcAddr = (wt && wt.multicall3) || MULTICALL3_ADDR;
    var candidates = (wt && wt[chain]) || [];
    var protos = (wt && wt.protocols) || {};
    var padW = ("000000000000000000000000" + wallet.slice(2).toLowerCase()).slice(-64);
    var balData = "0x70a08231" + padW;
    return liveBlock(chain).then(function (blk) {
      var p1Calls = [
        { target: wallet, allowFailure: true, callData: "0xe75235b8" },
        { target: wallet, allowFailure: true, callData: "0xa0e67e2b" }
      ];
      candidates.forEach(function (c) { p1Calls.push({ target: c[0], allowFailure: true, callData: balData }); });
      return multicallBatchedChain(chain, mcAddr, blk.hex, p1Calls).then(function (p1) {
        var thR = p1[0], owR = p1[1];
        var th = thR && thR.success && /^0x[0-9a-fA-F]{64}$/.test(thR.returnData) ? parseInt(thR.returnData.slice(2), 16) : null;
        var owners = owR && owR.success ? decodeOwnersArray(owR.returnData) : null;
        var isSafe = !!(th !== null && th >= 1 && th <= 50 && owners && owners.length >= th);
        var hits = [];
        for (var i = 0; i < candidates.length; i++) {
          var r = p1[2 + i];
          if (r && r.success && r.returnData.length === 66 && /^0x[0-9a-fA-F]{64}$/.test(r.returnData)) {
            var nonZero = !/^0x0+$/.test(r.returnData);
            if (nonZero) hits.push({ addr: candidates[i][0], slug: candidates[i][1], symHint: candidates[i][2] || "", rawHex: r.returnData });
          }
        }
        if (!hits.length) {
          return { chain: chain, block: { number: blk.n, hash: null }, safe: isSafe ? { threshold: th, ownerCount: owners.length } : null, positions: [] };
        }
        var p2Calls = [];
        hits.forEach(function (h) {
          p2Calls.push({ target: h.addr, allowFailure: true, callData: "0x95d89b41" });
          p2Calls.push({ target: h.addr, allowFailure: true, callData: "0x313ce567" });
        });
        return multicallBatchedChain(chain, mcAddr, blk.hex, p2Calls).then(function (p2) {
          var pos = [];
          for (var j = 0; j < hits.length; j++) {
            var h = hits[j], symR = p2[2 * j], decR = p2[2 * j + 1];
            if (!decR || !decR.success || !/^0x[0-9a-fA-F]{64}$/.test(decR.returnData)) continue;
            var dec = parseInt(decR.returnData.slice(2), 16);
            if (!(dec >= 0 && dec <= 36)) continue;
            var onSym = symR && symR.success ? decodeErc20Symbol(symR.returnData) : null;
            if (!onSym) continue;
            var pr = protos[h.slug];
            if (!pr) continue;
            var rawVal = typeof BigInt === "function" ? BigInt(h.rawHex) : h.rawHex;
            pos.push({
              chain: chain,
              chainId: chain === "base" ? 8453 : 1,
              tokenAddress: h.addr,
              symbol: h.symHint || onSym,
              onchainSymbol: onSym,
              decimals: dec,
              rawBalance: String(rawVal),
              formattedBalance: formatTokenUnits(rawVal, dec),
              slug: h.slug,
              protocolName: pr.name,
              status: pr.status,
              classification: pr.classification,
              easAttested: !!pr.easAttested,
              pinnedBlock: pr.pinnedBlock || null,
              observedDelaySeconds: typeof pr.observedDelaySeconds === "number" ? pr.observedDelaySeconds : null,
              documentedDelaySeconds: typeof pr.documentedDelaySeconds === "number" ? pr.documentedDelaySeconds : null,
              baseEasUids: pr.baseEasUids || [],
              scorecardUrl: "https://pacta.wtf/protocols/" + h.slug + "/"
            });
          }
          return { chain: chain, block: { number: blk.n, hash: null }, safe: isSafe ? { threshold: th, ownerCount: owners.length } : null, positions: pos };
        });
      });
    });
  }
  function browserDirectWalletScan(wallet) {
    return walletTokensData().then(function (wt) {
      if (!wt) throw new Error("wallet catalog unavailable");
      return Promise.all([scanChainDirect("ethereum", wallet, wt), scanChainDirect("base", wallet, wt)]).then(function (crs) {
        var blocks = { ethereum: null, base: null }, safeChains = [], primarySafe = null, allPos = [];
        crs.forEach(function (cr) {
          blocks[cr.chain] = cr.block;
          if (cr.safe) {
            safeChains.push(cr.chain);
            if (!primarySafe || cr.safe.threshold > primarySafe.threshold) primarySafe = cr.safe;
          }
          cr.positions.forEach(function (p) { allPos.push(p); });
        });
        var custody = {
          isSafe: safeChains.length > 0,
          chains: safeChains,
          threshold: primarySafe ? primarySafe.threshold : null,
          ownerCount: primarySafe ? primarySafe.ownerCount : null
        };
        return buildWalletExposureResult(wallet, custody, blocks, allPos, wt.protocols, { source: "browser_multicall3" });
      });
    });
  }
  function demoWalletExposure(mode, wt) {
    var d = wt && wt.demos && wt.demos[mode];
    if (!d) return null;
    var protos = wt.protocols || {};
    var pos = (d.holdings || []).map(function (h) {
      var pr = protos[h.slug] || {};
      return {
        chain: h.chain,
        chainId: h.chain === "base" ? 8453 : 1,
        tokenAddress: h.address,
        symbol: h.symbol,
        onchainSymbol: h.symbol,
        decimals: 18,
        rawBalance: "1",
        formattedBalance: h.formattedBalance,
        slug: h.slug,
        protocolName: pr.name || h.slug,
        status: pr.status || "OBSERVED",
        classification: pr.classification || "rpc_observed",
        easAttested: !!pr.easAttested,
        pinnedBlock: pr.pinnedBlock || null,
        observedDelaySeconds: typeof pr.observedDelaySeconds === "number" ? pr.observedDelaySeconds : null,
        documentedDelaySeconds: typeof pr.documentedDelaySeconds === "number" ? pr.documentedDelaySeconds : null,
        baseEasUids: pr.baseEasUids || [],
        scorecardUrl: "https://pacta.wtf/protocols/" + h.slug + "/"
      };
    });
    return buildWalletExposureResult(d.wallet, d.custody, d.blocks, pos, protos, { isDemo: true, demoMode: mode, demoLabel: d.label });
  }
  function appendWalletDepositPrompt(card) {
    if (!$(".pf[data-wallet-scanner]")) return;
    var bar = el("div", { "class": "wl-proto-prompt", "data-wallet-proto-prompt": "" }, [
      el("span", { text: "Hold deposits here? Paste your wallet or Safe 0x\u2026 to scan all held positions." })
    ]);
    var btn = el("button", { type: "button", "data-slot": "button", "data-variant": "outline", "data-size": "sm", "data-focus-wallet-scan": "", text: "Scan Wallet / Safe \u2191" });
    btn.addEventListener("click", function () {
      if (typeof pfFocusForWallet === "function") pfFocusForWallet();
    });
    bar.appendChild(btn);
    card.appendChild(bar);
  }
  function wlToneOf(st) {
    if (st === "DELTA") return { lbl: "Flagged", tone: "gap" };
    if (st === "UNRESOLVED" || st === "CHANGED RECENTLY" || st === "DOCS UPDATED") return { lbl: st.charAt(0) + st.slice(1).toLowerCase(), tone: "observed" };   // neutral, never a gap
    if (st === "PROTECTIVE") return { lbl: "Protective", tone: "protective" };
    if (st === "ALIGNED") return { lbl: "Aligned", tone: "aligned" };
    return { lbl: "Observed", tone: "observed" };
  }
  function walletExposureRender(out, r) {
    out.textContent = "";
    var sum = r.summary || {}, cust = r.custody || {}, blks = r.blocks || {}, pos = r.positions || [];
    var card = el("div", { "data-slot": "card", "class": "pf-card wl-res-card", "data-wallet-result": r.demoMode || "live" });

    var topRow = el("div", { "class": "wl-res-top" });
    var badges = el("div", { "class": "wl-badges" });
    if (cust.isSafe) {
      badges.appendChild(el("span", {
        "class": "pf-st-pill wl-safe-pill", "data-tone": "protective", "data-wallet-safe-badge": "",
        text: "Gnosis Safe " + cust.threshold + "-of-" + cust.ownerCount + " detected"
      }));
    } else {
      badges.appendChild(el("span", { "class": "pf-st-pill", "data-tone": "aligned", text: "Multicall3 Read-Only Scan" }));
    }
    var pinParts = [];
    if (blks.ethereum && blks.ethereum.number) pinParts.push("ETH #" + num(blks.ethereum.number));
    if (blks.base && blks.base.number) pinParts.push("Base #" + num(blks.base.number));
    if (pinParts.length) badges.appendChild(el("span", { "class": "wl-pin-meta mono", text: pinParts.join(" \u00b7 ") }));
    topRow.appendChild(badges);
    if (r.isDemo) {
      topRow.appendChild(el("span", { "class": "wl-demo-tag mono", text: "INSTANT DEMO \u00b7 PASTE YOUR 0x\u2026 ABOVE FOR LIVE SCAN" }));
    }
    card.appendChild(topRow);

    card.appendChild(el("h3", { "class": "wl-headline", "data-wallet-headline": "", text: String(sum.headline || "") }));

    var exitSec = sum.shortestExitWindowSec;
    var exitTxt = exitSec === null || exitSec === undefined ? "No timelock gap seen"
      : exitSec === 0 ? "0s (instant admin path)" : secs(exitSec);
    var metrics = el("dl", { "class": "pf-metrics wl-metrics" }, [
      el("div", {}, [el("dt", { text: "Positions checked" }), el("dd", { "data-wallet-checked": "", text: String(pos.length) })]),
      el("div", {}, [el("dt", { text: "Shortest Exit Window" }), el("dd", { "class": exitSec === 0 ? "wl-warn-txt" : "", "data-wallet-exit": "", text: exitTxt })]),
      el("div", {}, [el("dt", { text: "Held Breakdown" }), el("dd", { text: (Number(sum.alignedCount || 0) + Number(sum.protectiveCount || 0)) + " Aligned \u00b7 " + Number(sum.adverseGapCount || 0) + " Flagged" })])
    ]);
    card.appendChild(metrics);

    if (pos.length > 0) {
      var ul = el("ul", { "class": "wl-pos-list", "data-wallet-positions": "", "aria-label": "Detected DeFi positions" });
      pos.forEach(function (p) {
        var meta = wlToneOf(p.status), chLbl = p.chain === "base" ? "Base" : "Ethereum";
        var li = el("li", { "class": "wl-pos-pill", "data-pos-slug": p.slug, "data-pos-status": p.status }, [
          protoLogoImg(p.slug, "rc-logo", 18),
          el("a", { "class": "wl-pos-name", href: siteUrl(p.scorecardUrl || ("https://pacta.wtf/protocols/" + p.slug + "/")), text: p.protocolName }),
          el("span", { "class": "rc-sym", text: p.symbol + (p.formattedBalance ? " \u00b7 " + p.formattedBalance : "") }),
          el("span", { "class": "rc-chain", text: chLbl }),
          el("span", { "class": "pf-st-pill", "data-tone": meta.tone, text: meta.lbl })
        ]);
        ul.appendChild(li);
      });
      card.appendChild(ul);
    } else {
      var emptyRow = el("div", { "class": "wl-empty-row" }, [
        el("span", { text: "No balances detected across 883 indexed Ethereum & Base receipt tokens/vaults on this address." })
      ]);
      var tryDemo = el("button", { type: "button", "data-slot": "button", "data-variant": "outline", "data-size": "sm", text: "Preview Demo Treasury Safe" });
      tryDemo.addEventListener("click", function () {
        var dChip = $('[data-wallet-demo="demo_safe_eth_base"]');
        if (dChip) dChip.click();
      });
      emptyRow.appendChild(tryDemo);
      card.appendChild(emptyRow);
    }

    var tg = r.topAdverseGapPreview;
    if (tg) {
      var gapBox = el("div", { "class": "wl-top-gap", "data-wallet-top-gap": tg.slug });
      // an RPC-pinned lead finding: its own block and the RPC-pinned / not EAS-attested label, never the protocol's Base EAS receipt
      var gev = wlRpcGapEvidence(tg), chLbl = function (c) { return c === "base" ? "Base" : "Ethereum"; };
      var gapBlock = gev ? gev.blockNumber : tg.pinnedBlock;
      var gapHead = el("div", { "class": "wl-gap-head" }, [
        el("span", { "class": "wl-gap-k mono", text: "#1 HIGHEST-URGENCY HELD GAP \u00b7 FREE FULL BREAKDOWN" }),
        el("span", { "class": "wl-gap-links" }, [
          gapBlock ? el("span", { "class": "mono", text: chLbl(gev ? gev.chain : tg.chain) + " #" + num(gapBlock) }) : "",
          gev ? el("span", { "class": "pf-st-pill wl-gap-basis", "data-gap-basis": "rpc_pinned", text: "RPC-pinned \u00b7 not EAS-attested" })
            : tg.easScanUrl ? arrowLink({ href: tg.easScanUrl, target: "_blank", rel: "noopener" }, "Base EAS", "up-right") : "",
          arrowLink({ href: siteUrl(tg.scorecardUrl || ("https://pacta.wtf/protocols/" + tg.slug + "/")) }, "Scorecard")
        ])
      ]);
      gapBox.appendChild(gapHead);
      gapBox.appendChild(el("p", { "class": "wl-gap-title" }, [
        el("b", { text: tg.protocolName + " (" + tg.symbol + (tg.formattedBalance ? " \u00b7 " + tg.formattedBalance : "") + ")" }),
        tg.summaryShort ? " \u2014 " + tg.summaryShort : ""
      ]));
      var wd = tg.whatDiffers || {};
      if (Array.isArray(wd.changed) && wd.changed.length) {
        wd.changed.slice(0, 2).forEach(function (c) {
          gapBox.appendChild(el("p", { "class": "wl-gap-line wl-gap-changed", "data-pf-changed": "", text: wdLine("Changed", c, wd) }));
        });
      } else if (typeof tg.documentedDelaySeconds === "number" || typeof tg.observedDelaySeconds === "number") {
        gapBox.appendChild(el("p", { "class": "wl-gap-line wl-gap-changed", text: "Changed: Timelock delay " + (tg.observedDelaySeconds !== null ? secs(tg.observedDelaySeconds) : "unverified") + " observed vs " + (tg.documentedDelaySeconds !== null ? secs(tg.documentedDelaySeconds) : "documented") + " documented" }));
      }
      if (Array.isArray(wd.matched) && wd.matched.length) {
        gapBox.appendChild(el("p", { "class": "wl-gap-line wl-gap-matched", text: wdLine("Matched", wd.matched[0], wd) }));
        // the matched Base-EAS-attested record keeps its own block and receipt, on its own line (never the RPC finding's proof)
        var ar = gev && gev.attestedRecord;
        if (ar && ar.recordId === wd.matched[0].recordId && /^0x[0-9a-fA-F]{64}$/.test(String(ar.baseEasUid || "")) && /^\d+$/.test(String(ar.blockNumber))) {
          gapBox.appendChild(el("p", { "class": "wl-gap-line wl-gap-matched wl-gap-ev", "data-gap-matched-record": String(ar.recordId) }, [
            "Matched record: " + chLbl(ar.chain) + " #" + num(ar.blockNumber) + " \u00b7 ",
            el("span", { "class": "wl-gap-links" }, [arrowLink({ href: "https://base.easscan.org/attestation/view/" + ar.baseEasUid, target: "_blank", rel: "noopener" }, "Base EAS", "up-right")])]));
        }
      }
      card.appendChild(gapBox);
    }

    var lockedN = Number(r.lockedFlaggedPositionsCount || 0);
    if (lockedN > 0 || pos.length >= 2) {
      var lockTxt = lockedN > 0
        ? "+ " + lockedN + " additional held position gap" + (lockedN === 1 ? "" : "s") + ", Cross-Position Signer Contagion Matrix & SHA-256 digest of the report"
        : "Cross-Position Signer Contagion Matrix, Safe Signing Latency vs. Timelock Exit Check & SHA-256 digest of the report";
      var lockRow = el("div", { "class": "wl-locked-row", "data-wallet-locked": "" }, [
        el("span", { "class": "wl-lock-copy", text: lockTxt })
      ]);
      var unlockBtn = el("button", { type: "button", "data-slot": "button", "data-variant": "default", "data-size": "sm", "data-wl-unlock-jump": "", text: "Unlock Full Report ($9 USDC) \u2193" });
      unlockBtn.addEventListener("click", function () {
        var openCo = $("#scan-open-co");
        if (openCo) openCo.click();
      });
      lockRow.appendChild(unlockBtn);
      card.appendChild(lockRow);
    }


    scanWatchWallet(out, card, r, pos, (cust.chains && cust.chains.indexOf("base") >= 0) ? "base" : (pos[0] && pos[0].chain === "base" ? "base" : "ethereum"));

    if (Number(sum.adverseGapCount || 0) > 0 || Number(sum.observedCount || 0) > 0) {
      var b2b = el("div", { "class": "wl-inline-b2b", "data-wallet-b2b": "" }, [
        el("span", { text: "Curate or maintain one of these vaults? " }),
        arrowLink({ href: siteUrl("https://pacta.wtf/request/?tier=community") }, "Free re-check after a fix"),
        el("span", { text: " \u00b7 " }),
        arrowLink({ href: siteUrl("https://pacta.wtf/curators/") }, "Curator Exposure Matrix")
      ]);
      card.appendChild(b2b);
    }

    out.appendChild(card);
    var prefChain = (cust.chains && cust.chains.indexOf("base") >= 0) ? "base" : (pos[0] && pos[0].chain === "base" ? "base" : "ethereum");
    notifyScanCheckComplete(prefChain, r.wallet);
  }
  var PROTO_SVG_SLUGS = { "drakewell-usddw": 1, "wintermute-confidential-wbtc-ethereum": 1 };
  // Item 20: a ticker slot shows a token symbol, never a product word ("Lista", "Liquid"): these protocols show exactly this ticker
  var PROTO_TICKER_FIXED = { "3f": "", "lista-lending": "LISTA", "ether-fi-liquid-veda-boringvault": "ETHFI", "usdt0": "USDT0", "concentrator": "CTR",
    "autofinance": "TOKE", "team-finance": "TEAM", "harvest-finance": "FARM", "gmx-governor-trajectory": "GMX", "stake-dao": "SDT" };
  var PROTO_EXTRA_SYMS = {
    "augur": "REP", "autofinance": "TOKE", "baseline-protocol": "B", "bedrock-unibtc": "BR", "bedrock-unieth": "BR",
    "concrete": "CT", "curve-dex-ethereum": "CRV", "debridge": "DBR", "defi-saver": "DFS", "dexfi-aggregator": "GDEX",
    "dolomite": "DOLO", "dxsale": "DX", "equilibria": "EQB", "ethena-usdtb": "ENA", "ether-fi-liquid-veda-boringvault": "ETHFI",
    "exactly": "EXA", "falcon-finance-usdf-susdf": "FF", "frax-ether-sfrxeth": "FRAX", "frax-usd-frxusd": "FRAX", "glif": "GLF",
    "gravity-by-galxe-bridge": "G", "hyperlane": "HYPER", "infinifi": "INFI", "kelp-dao-rseth": "KERNEL", "lombard-lbtc": "BARD",
    "mantle-liquid-staking-meth-cmeth": "COOK", "meta-pool-eth": "MPDAO", "metamorpho-re7-weth-vs-re7-usdt": "MORPHO",
    "morpheusai": "MOR", "multichain": "MULTI", "pancakeswap-amm-v3": "CAKE", "polygon-bridge": "POL", "quickswap-v4": "QUICK",
    "sierra-protocol": "SIERRA", "sonic-gateway": "S", "superform-v2-base": "UP", "sushiswap-v3": "SUSHI", "synfutures-v3": "F",
    "wormhole-core-ntt": "W"
  };
  var FEATURED_COMBO_SLUGS = [
    "inverse-finance-firm", "moonwell-lending-base", "stader-labs-ethx", "ethena-usde-susde",
    "fluid-instadapp", "curve-finance-crvusd", "sonic-gateway", "usual-money-usd0-usd0",
    "cian-yield-layer", "lagoon", "aave-v3-gho", "lido-steth-dual-governance",
    "pendle-finance-v2", "morpho-blue-core", "spark-sky", "uniswap-v4",
    "circle-usdc", "pancakeswap-amm-v3"
  ];
  function protoIconSrc(slug) {
    return BASE + "/assets/protocols/" + slug + (PROTO_SVG_SLUGS[slug] ? ".svg" : ".webp");
  }
  function protoLogoImg(slug, cls, sz, explicitSrc) {
    var src = explicitSrc || protoIconSrc(slug);
    var img = el("img", { "class": cls, src: src, alt: "", width: String(sz), height: String(sz) });
    img.addEventListener("error", function () {
      var cur = img.getAttribute("src") || "";
      if (/\.webp$/.test(cur)) img.setAttribute("src", cur.slice(0, -5) + ".svg");
    });
    return img;
  }
  function chainBadgeSvg(chain, sz) {
    var ns = "http://www.w3.org/2000/svg", s = document.createElementNS(ns, "svg"), c = document.createElementNS(ns, "circle");
    s.setAttribute("viewBox", "0 0 16 16"); s.setAttribute("width", String(sz || 14)); s.setAttribute("height", String(sz || 14));
    s.setAttribute("aria-hidden", "true");
    c.setAttribute("cx", "8"); c.setAttribute("cy", "8"); c.setAttribute("r", "8");
    if (chain === "base") {
      s.setAttribute("class", "ch-ico ch-base"); c.setAttribute("fill", "#0052FF"); s.appendChild(c);
      var pb = document.createElementNS(ns, "path");
      pb.setAttribute("d", "M8.15 12.4A4.4 4.4 0 1 0 3.76 8.5h5.19v-1H3.76A4.4 4.4 0 0 1 8.15 3.6a4.4 4.4 0 0 1 0 8.8Z");
      pb.setAttribute("fill", "#fff"); s.appendChild(pb);
    } else {
      s.setAttribute("class", "ch-ico ch-eth"); c.setAttribute("fill", "#627EEA"); s.appendChild(c);
      [["M8 2.5 4.6 8.1 8 6.55l3.4 1.55L8 2.5Z", "0.9"], ["M8 6.55 4.6 8.1 8 10.15l3.4-2.05L8 6.55Z", "0.65"],
       ["M8 10.9 4.6 8.85 8 13.5l3.4-4.65L8 10.9Z", "0.9"]].forEach(function (pair) {
        var pe = document.createElementNS(ns, "path");
        pe.setAttribute("d", pair[0]); pe.setAttribute("fill", "#fff"); pe.setAttribute("fill-opacity", pair[1]);
        s.appendChild(pe);
      });
    }
    return s;
  }
  function protoTickerText(x) {
    if (Object.prototype.hasOwnProperty.call(PROTO_TICKER_FIXED, x.slug)) return PROTO_TICKER_FIXED[x.slug];   // "" = no token ticker
    var it = x.it || {}, raw = (it.tokens || []).slice(), ex = PROTO_EXTRA_SYMS[x.slug];
    if (ex) raw.unshift(ex);
    var seen = {}, clean = [], nmLow = String(it.name || "").toLowerCase();
    raw.forEach(function (t) {
      var s = String(t || "").trim();
      if (!s || /\s/.test(s) || s.length > 10) return;
      if (s.toLowerCase() === nmLow && s.length > 5) return;
      if (/^[A-Z][a-z]{2,}/.test(s)) return;   // a chain / product word ("Polygon", "Zircuit", "BaseBridge") is never a ticker
      var k = s.toUpperCase();
      if (!seen[k]) { seen[k] = 1; clean.push(s); }
    });
    return clean.slice(0, 2).join(" \u00b7 ");
  }
  function protoStatusMeta(x) {
    var g = x.card && x.card.grade ? x.card.grade : "", cl = (x.it && x.it.classification) || "";
    // Unresolved / Changed recently (the corrections registry): neutral, never a GAP, whatever the attested classification
    var ns = (g === "unresolved" || g === "recent_change" || g === "docs_updated") ? g : (x.it && x.it.scorecardStatus) || "";
    if (ns === "unresolved" || ns === "recent_change" || ns === "docs_updated")
      return { label: ({ unresolved: "Unresolved", recent_change: "Changed recently", docs_updated: "Docs updated" })[ns], tone: "observed", rank: 3 };
    if (g === "delta" || cl === "parameter_delta" || cl === "mixed") return { label: "Delta", tone: "gap", rank: 0 };
    if (g === "protective" || cl === "protective_delta") return { label: "Protective", tone: "protective", rank: 1 };
    if (g === "aligned" || cl === "aligned_baseline") return { label: "Aligned", tone: "aligned", rank: 2 };
    return { label: "Observed", tone: "observed", rank: 3 };
  }
  function comboSearch(data, q, maxN) {
    var protos = (data || []).filter(function (x) {
      return x.it && x.it.kind === "protocol" && x.it.preflightArgs && ADDR_RE.test(String(x.it.preflightArgs.address || ""));
    });
    q = String(q || "").trim().toLowerCase().slice(0, 80);
    if (!q) {
      var byS = {};
      protos.forEach(function (x) { byS[x.slug] = x; });
      var feat = [];
      FEATURED_COMBO_SLUGS.forEach(function (s) { if (byS[s]) feat.push(byS[s]); });
      return feat.length ? feat : protos.slice(0, maxN || 18);
    }
    var qSlug = q.replace(/\s+/g, "-");
    var scored = [];
    protos.forEach(function (x) {
      var toks = x.comboTokens || x.tokens || [], words = x.name.split(/[^a-z0-9.]+/).filter(Boolean), r = -1;
      var shortToks = toks.filter(function (t) { return !/\s/.test(t); });
      if (/^0x[0-9a-f]{2,}$/.test(q)) {
        if (x.addrs.indexOf(q) >= 0) r = 0;
        else if (x.addrs.some(function (a) { return a.indexOf(q) === 0; })) r = 2;
      } else if (shortToks.indexOf(q) >= 0 || x.name === q || x.slug === q || words[0] === q) {
        r = 0;
      } else if (x.name.indexOf(q) === 0 || shortToks.some(function (t) { return t.indexOf(q) === 0; })) {
        r = 1;
      } else if (words.some(function (w) { return w.indexOf(q) === 0; }) || toks.some(function (t) { return t.indexOf(q) === 0; })) {
        r = 2;
      } else if (x.slug.indexOf(qSlug) >= 0 || x.name.indexOf(q) >= 0
                 || (q.length >= 2 && ((x.catLow && x.catLow.indexOf(q) >= 0) || (x.chainLow && x.chainLow.indexOf(q) === 0)))
                 || (q.length >= 3 && x.search && x.search.indexOf(q) >= 0)) {
        r = 3;
      }
      if (r >= 0) scored.push({ x: x, r: r, feat: FEATURED_COMBO_SLUGS.indexOf(x.slug) >= 0 ? 0 : 1, sr: protoStatusMeta(x).rank });
    });
    scored.sort(function (a, b) {
      return a.r - b.r || a.feat - b.feat || a.sr - b.sr || (a.x.name < b.x.name ? -1 : a.x.name > b.x.name ? 1 : 0);
    });
    return scored.slice(0, maxN || 25).map(function (m) { return m.x; });
  }
  function renderComboOption(x, idPrefix, idx) {
    var it = x.it, pa = it.preflightArgs || {}, ch = pa.chain === "base" ? "base" : "ethereum";
    var sym = protoTickerText(x), st = protoStatusMeta(x);
    var ava = el("span", { "class": "pf-opt-ava" }, [
      protoLogoImg(x.slug, "pf-opt-logo", 28),
      el("span", { "class": "pf-opt-ch" }, [chainBadgeSvg(ch, 12)])
    ]);
    var topKids = [el("span", { "class": "pf-opt-name", text: it.name })];
    if (sym) topKids.push(el("span", { "class": "pf-opt-sym", text: sym }));
    var subTxt = (ch === "base" ? "Base" : "Ethereum") + " \u00b7 "
      + (x.card && x.card.summary_short ? String(x.card.summary_short) : String(it.category || it.targetLabel || ""));
    var main = el("span", { "class": "pf-opt-main" }, [
      el("span", { "class": "pf-opt-top" }, topKids),
      el("span", { "class": "pf-opt-sub", text: subTxt })
    ]);
    var right = el("span", { "class": "pf-opt-right" }, [
      el("span", { "class": "pf-st-pill", "data-tone": st.tone, text: st.label }),
      el("span", { "class": "pf-opt-addr", text: short(String(pa.address || ""), 6, 4) })
    ]);
    return el("div", {
      "class": "pf-opt", role: "option", id: idPrefix + "-" + idx,
      "aria-selected": "false", "data-pf-opt": x.slug
    }, [ava, main, right]);
  }

  // U3/A3: noValidate form; 0x + 40 hex validated on blur and submit; the error is a visible message the input points to
  // (aria-invalid + aria-describedby); the button is disabled with a spinner while the check runs
  function initPreflight() {
    var box = $(".pf"), form = $("#pf-form"), out = $("#pf-out");
    if (!box || !form || !out) return;
    var api = box.getAttribute("data-api") || "", chainSel = $('select[name="chain"]', form), addr = $('input[name="address"]', form);
    if (!chainSel || !addr || !/^https:\/\//.test(api)) return;
    var err = $("#pf-addr-error"), btn = $("#pf-submit"), spin = btn ? $(".spinner", btn) : null, lbl = btn ? $("[data-pf-label]", btn) : null;
    var combo = $("[data-pf-combo]", form), listbox = $("#pf-listbox"), selChip = $("#pf-sel-chip");
    var clearBtn = $("#pf-combo-clear"), toggleBtn = $("#pf-combo-toggle"), toggleLbl = toggleBtn ? $(".pf-toggle-lbl", toggleBtn) : null;
    var chainIco = $("[data-pf-chain-ico]", form);
    var idleLbl = lbl && lbl.textContent ? lbl.textContent : "Check protocol";
    var help = addr.getAttribute("aria-describedby") || "pf-help";
    var seq = 0, ctl = null, timer = null, PF_TIMEOUT_MS = 10000;
    var comboHits = [], comboOpts = [], activeOpt = -1;

    function syncChainIcon() {
      if (!chainIco) return;
      chainIco.textContent = "";
      chainIco.appendChild(chainBadgeSvg(chainSel.value === "base" ? "base" : "ethereum", 14));
    }
    chainSel.addEventListener("change", syncChainIcon);
    syncChainIcon();

    function applySelectedOverlay(meta) {
      pfSelectedMeta = meta || null;
      if (!selChip) return;
      if (!meta) {
        selChip.hidden = true; selChip.textContent = "";
        if (toggleLbl) toggleLbl.textContent = "Protocols";
        var hasV = !!val();
        if (clearBtn) clearBtn.hidden = !hasV;
        if (combo) combo.setAttribute("data-has-clear", hasV ? "1" : "0");
        return;
      }
      selChip.textContent = "";
      var ava = el("span", { "class": "pf-sel-ava" }, [
        protoLogoImg(meta.slug, "pf-sel-logo", 24, meta.icon || ""),
        el("span", { "class": "pf-sel-ch" }, [chainBadgeSvg(meta.chain, 11)])
      ]);
      selChip.appendChild(ava);
      selChip.appendChild(el("span", { "class": "pf-sel-name", "data-pf-sel-name": "", text: meta.name }));
      if (meta.sym) selChip.appendChild(el("span", { "class": "pf-sel-sym", text: meta.sym }));
      selChip.appendChild(el("span", { "class": "pf-sel-addr", text: short(meta.address, 6, 4) }));
      selChip.hidden = false;
      if (clearBtn) clearBtn.hidden = false;
      if (combo) combo.setAttribute("data-has-clear", "1");
      if (toggleLbl) toggleLbl.textContent = "Switch";
    }
    pfSelectFromChip = function (b, ch, a) {
      var slug = b.getAttribute("data-pf-slug") || "";
      if (!slug) { applySelectedOverlay(null); syncChainIcon(); return; }
      syncChainIcon();
      closeCombo();
      applySelectedOverlay({
        slug: slug,
        name: b.getAttribute("data-pf-disp") || b.getAttribute("data-r-name") || slug,
        sym: b.getAttribute("data-pf-sym") || "",
        chain: ch,
        address: a,
        icon: b.getAttribute("data-pf-icon") || (b.querySelector("img") ? b.querySelector("img").getAttribute("src") || "" : "")   // Home chips: the chip's own icon
      });
    };

    function setActiveOpt(i) {
      activeOpt = i;
      comboOpts.forEach(function (o, k) { o.setAttribute("aria-selected", String(k === i)); });
      if (comboOpts[i]) {
        addr.setAttribute("aria-activedescendant", comboOpts[i].id);
        if (comboOpts[i].scrollIntoView) { try { comboOpts[i].scrollIntoView({ block: "nearest" }); } catch (e) { /* ignore */ } }
      } else {
        addr.removeAttribute("aria-activedescendant");
      }
    }
    function closeCombo() {
      if (!listbox || listbox.hidden) return;
      listbox.hidden = true;
      addr.setAttribute("aria-expanded", "false");
      addr.removeAttribute("aria-activedescendant");
      if (combo) combo.removeAttribute("data-open");
      activeOpt = -1;
    }
    function selectComboItem(x) {
      if (!x || !x.it || !x.it.preflightArgs) return;
      var pa = x.it.preflightArgs, a = String(pa.address || ""), ch = pa.chain === "base" ? "base" : "ethereum";
      if (!ADDR_RE.test(a)) return;
      chainSel.value = ch;
      syncChainIcon();
      addr.value = a; addr.setAttribute("value", a);
      invalid("");
      closeCombo();
      applySelectedOverlay({ slug: x.slug, name: x.it.name, sym: protoTickerText(x), chain: ch, address: a });
      syncScanUpgradeTarget(ch, a);
      run();
    }
    function renderCombo(data, queryOverride) {
      if (!listbox) return;
      var q = queryOverride !== undefined ? queryOverride : (pfSelectedMeta ? "" : val());
      listbox.textContent = ""; comboHits = []; comboOpts = []; activeOpt = -1;
      if (!data) {
        listbox.appendChild(el("p", { "class": "pf-dd-empty", text: "Protocol catalog unavailable offline. Paste any 0x\u2026 contract address above." }));
        return;
      }
      var hits = comboSearch(data, q, q ? 25 : 18);
      comboHits = hits;
      var totalProtos = data.filter(function (x) { return x.it && x.it.kind === "protocol"; }).length;
      listbox.appendChild(el("div", { "class": "pf-dd-head" }, [
        el("span", { text: q ? "Matching protocols & tokens (" + hits.length + ")" : "Featured gaps & top protocols" }),
        el("span", { text: totalProtos + " indexed" })
      ]));
      if (!hits.length) {
        listbox.appendChild(el("p", { "class": "pf-dd-empty", "data-pf-dd-empty": "", text: "No indexed protocol or ticker matches \u201c" + q.slice(0, 40) + "\u201d. Paste any 0x\u2026 contract address to run a live check." }));
      } else {
        hits.forEach(function (x, k) {
          var row = renderComboOption(x, "pf-opt", k);
          row.addEventListener("mousedown", function (ev) { ev.preventDefault(); selectComboItem(x); });
          row.addEventListener("click", function () { selectComboItem(x); });
          listbox.appendChild(row);
          comboOpts.push(row);
        });
      }
      listbox.appendChild(el("div", { "class": "pf-dd-foot" }, [
        el("span", { text: q ? "\u2191\u2193 navigate \u00b7 Enter to check live \u00b7 Esc close" : "Type to search all " + totalProtos + "+ protocols & token symbols (AAVE, stETH, WELL, USDC\u2026)" }),
        el("span", { text: "or paste 0x\u2026" })
      ]));
      setActiveOpt(q && hits.length ? 0 : -1);
    }
    function openCombo(queryOverride) {
      if (!listbox || addr.disabled) return;
      if (typeof window !== "undefined" && window.innerWidth && window.innerWidth < 640 && window.innerHeight && addr.getBoundingClientRect) {
        try {
          var rect = addr.getBoundingClientRect();
          if (rect && rect.bottom > window.innerHeight * 0.52) {
            var scTarget = (box.closest && box.closest("#free-check")) || form;
            if (scTarget && scTarget.scrollIntoView) scTarget.scrollIntoView({ behavior: "smooth", block: "start" });
          }
        } catch (e) { /* ignore */ }
      }
      listbox.hidden = false;
      addr.setAttribute("aria-expanded", "true");
      if (combo) combo.setAttribute("data-open", "1");
      if (LK) { renderCombo(LK, queryOverride); return; }
      listbox.textContent = "";
      listbox.appendChild(el("p", { "class": "pf-dd-empty", text: "Loading indexed protocols\u2026" }));
      lookupData().then(function (d) { if (!listbox.hidden) renderCombo(d, queryOverride); });
    }
    var sampleCard = $("[data-pf-sample]", out);
    if (sampleCard) {
      sampleCard.addEventListener("click", function () {
        var slug = sampleCard.getAttribute("data-pf-sample-slug") || "moonwell-lending-base";
        var chip = $('[data-receipt][data-pf-slug="' + slug + '"]');
        if (chip) chip.click();
      });
    }

    function busy(on) {
      if (!btn) return;
      btn.disabled = on; btn.setAttribute("aria-busy", String(on));
      if (spin) spin.hidden = !on;
      if (lbl) lbl.textContent = on ? "Checking…" : idleLbl;
    }
    function invalid(text) {
      if (text) {
        if (err) { err.textContent = text; err.hidden = false; }
        addr.setAttribute("aria-invalid", "true"); addr.setAttribute("aria-describedby", "pf-addr-error");
      } else {
        if (err) { err.textContent = ""; err.hidden = true; }
        addr.removeAttribute("aria-invalid"); addr.setAttribute("aria-describedby", help);
      }
    }
    function problem(a) {
      if (!a) return "Enter a contract address, or select a protocol above.";
      if (!/^0x/i.test(a)) return "A contract address starts with 0x.";
      if (!ADDR_RE.test(a)) return "Enter 0x followed by 40 hexadecimal characters (" + Math.max(0, a.length - 2) + " entered).";
      return "";
    }
    function val() { return String(addr.value || "").trim(); }
    function msg(t, kind) {
      out.textContent = "";
      var p = el("p", { "class": "pf-msg", id: "pf-msg", role: "status" }, [el("span", { text: t })]);
      if (kind) p.setAttribute("data-pf-state", kind);
      if (kind === "loading") p.insertBefore(el("span", { "class": "spinner", "aria-hidden": "true" }), p.firstChild);
      out.appendChild(p);
      if (kind && kind !== "loading") {
        var retry = el("button", { type: "button", "data-slot": "button", "data-variant": "outline", "data-size": "sm", "data-pf-retry": "", text: "Retry" });
        retry.addEventListener("click", function () { run(); });
        p.appendChild(retry);
      }
    }
    // v4.7 W3: only an address-shaped entry (0x…) is validated as an address; a name is looked up in the catalog instead
    function isName(a) { return !!a && !/^0x/i.test(a); }

    if (selChip) {
      selChip.addEventListener("click", function () {
        applySelectedOverlay(null);
        addr.value = ""; addr.setAttribute("value", "");
        if (combo) combo.setAttribute("data-is-hex", "0");
        syncScanUpgradeTarget();
        addr.focus();
        openCombo("");
      });
    }
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        applySelectedOverlay(null);
        addr.value = ""; addr.setAttribute("value", "");
        invalid("");
        if (combo) combo.setAttribute("data-is-hex", "0");
        syncScanUpgradeTarget();
        addr.focus();
        openCombo("");
      });
    }
    if (toggleBtn) {
      toggleBtn.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
      toggleBtn.addEventListener("click", function () {
        if (listbox && !listbox.hidden) { closeCombo(); return; }
        if (pfSelectedMeta) {
          applySelectedOverlay(null);
          addr.value = ""; addr.setAttribute("value", "");
          if (combo) combo.setAttribute("data-is-hex", "0");
        }
        addr.focus();
        openCombo(pfSelectedMeta ? "" : val());
      });
    }
    addr.addEventListener("focus", function () {
      if (!pfSelectedMeta && !ADDR_RE.test(val())) openCombo(val());
    });
    addr.addEventListener("click", function () {
      if (!pfSelectedMeta && listbox && listbox.hidden && !ADDR_RE.test(val())) openCombo(val());
    });
    addr.addEventListener("blur", function () {
      var a = val();
      invalid(a && !isName(a) ? problem(a) : "");
    });
    addr.addEventListener("keydown", function (ev) {
      if (!listbox) return;
      if (ev.key === "Tab") { closeCombo(); return; }   // WATCH-FOCUS-01: no preventDefault; the list is hidden before focus moves on
      if (ev.key === "ArrowDown") {
        ev.preventDefault();
        if (listbox.hidden) { openCombo(pfSelectedMeta ? "" : val()); return; }
        if (comboOpts.length) setActiveOpt((activeOpt + 1) % comboOpts.length);
      } else if (ev.key === "ArrowUp") {
        ev.preventDefault();
        if (listbox.hidden) { openCombo(pfSelectedMeta ? "" : val()); return; }
        if (comboOpts.length) setActiveOpt((activeOpt - 1 + comboOpts.length) % comboOpts.length);
      } else if (ev.key === "Escape" && !listbox.hidden) {
        ev.preventDefault(); ev.stopPropagation(); closeCombo();
      } else if (ev.key === "Enter" && !listbox.hidden && comboHits.length && (activeOpt >= 0 || isName(val()))) {
        ev.preventDefault();
        selectComboItem(comboHits[activeOpt >= 0 ? activeOpt : 0]);
      }
    });
    // R2: a press on the submit button must not move it before the click lands (phones: the suggestions above it would
    // collapse, or the field's blur message would appear, between mousedown and click, so the first tap missed). Keep focus in
    // the field and the suggestions open through the press; the submit handler (run) picks or closes them.
    if (btn) btn.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
    document.addEventListener("mousedown", function (ev) {
      if (listbox && !listbox.hidden && combo && !combo.contains(ev.target) && !(btn && btn.contains(ev.target))) closeCombo();
    });
    // WATCH-FOCUS-01: focus leaving the scanner combobox (Tab past its buttons, Shift+Tab, a click elsewhere) closes the list, so it never
    // covers the next focused control. A press inside the list keeps focus in the field (rows already do), so a pick still lands.
    if (listbox) listbox.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
    if (combo) combo.addEventListener("focusout", function (ev) {
      var to = ev.relatedTarget;
      if (to && combo.contains(to)) return;
      if (to) { closeCombo(); return; }
      setTimeout(function () { if (!combo.contains(document.activeElement)) closeCombo(); }, 0);
    });

    addr.addEventListener("input", function () {
      var a = val();
      if (pfSelectedMeta && a.toLowerCase() !== String(pfSelectedMeta.address || "").toLowerCase()) applySelectedOverlay(null);
      if (combo) combo.setAttribute("data-is-hex", /^0x/i.test(a) ? "1" : "0");
      var showClr = !!a || !!pfSelectedMeta;
      if (clearBtn) clearBtn.hidden = !showClr;
      if (combo) combo.setAttribute("data-has-clear", showClr ? "1" : "0");
      if (addr.getAttribute("aria-invalid") === "true") invalid(a && !isName(a) ? problem(a) : "");
      if (ADDR_RE.test(a)) { closeCombo(); return; }
      if (!a && out.hasAttribute("data-pf-names")) { out.textContent = ""; out.removeAttribute("data-pf-names"); }
      openCombo(a);
    });
    function lookupNames(a) {
      var my = ++seq;
      if (ctl) { try { ctl.abort(); } catch (e) { /* settled */ } ctl = null; }
      busy(false); invalid("");
      out.textContent = "";   // R2: a new name query never shows the previous verdict while the catalog loads
      lookupData().then(function (d) {
        if (my !== seq) return;
        out.textContent = ""; out.setAttribute("data-pf-names", "");
        if (!d) { msg("The protocol catalog could not be loaded. Enter a 0x… contract address instead.", "http"); return; }
        var hits = lkFind(d, a, 5);
        if (!hits.length) {
          out.appendChild(el("p", { "class": "pf-msg", role: "status", "data-pf-nomatch": "" }, ["No indexed protocol or token matches \u201c" + a.slice(0, 40)
            + "\u201d. Enter a 0x\u2026 contract address to check any contract."]));
          return;
        }
        var ul = el("ul", { "class": "pf-matches", "aria-label": "Indexed protocols matching " + a.slice(0, 40) });
        hits.forEach(function (x) {
          var pa = x.it.preflightArgs || {}, brief = x.it.kind === "brief";
          var run_ = el("button", { type: "button", "data-slot": "button", "data-variant": "outline", "data-size": "sm", "data-pf-run": x.slug, text: "Run live check" });
          run_.addEventListener("click", function () {
            if (!ADDR_RE.test(String(pa.address || ""))) return;
            var cVal = pa.chain === "base" ? "base" : "ethereum";
            chainSel.value = cVal; syncChainIcon();
            addr.value = pa.address; addr.setAttribute("value", pa.address);
            applySelectedOverlay({ slug: x.slug, name: x.it.name, sym: protoTickerText(x), chain: cVal, address: pa.address });
            run();
          });
          ul.appendChild(el("li", { "data-pf-match-item": x.slug }, [
            el("span", { "class": "pm-n" }, [x.it.name, el("small", { text: lkSub(x) })]),
            arrowLink({ href: siteUrl(x.it.url), "data-slot": "button", "data-variant": "default", "data-size": "sm" }, brief ? "Open brief" : "Open scorecard"),
            run_]));
        });
        out.appendChild(el("p", { "class": "pf-msg", role: "status", text: hits.length + (hits.length === 1 ? " indexed match" : " indexed matches") + " for \u201c" + a.slice(0, 40) + "\u201d" }));
        out.appendChild(ul);
      });
    }
    function runSinglePreflight(ch, a, my) {
      var opts = { headers: { Accept: "application/json" } }, timedOut = false;
      if (typeof AbortController === "function") {
        ctl = new AbortController(); opts.signal = ctl.signal;
        var mine = ctl;
        timer = setTimeout(function () { timedOut = true; try { mine.abort(); } catch (e) { /* settled */ } }, PF_TIMEOUT_MS);
      }
      busy(true);
      var who = pfSelectedMeta && pfSelectedMeta.address.toLowerCase() === a.toLowerCase()
        ? pfSelectedMeta.name + " (" + short(a, 6, 4) + ")"
        : short(a, 6, 4);
      msg("Checking " + who + " on " + (ch === "base" ? "Base" : "Ethereum") + " at the latest block…", "loading");
      // internal house checker tag (non-personal): keeps website demo calls excluded from outside counts; no location, no personal data
      fetch(api + "/v1/check/preflight?chain=" + ch + "&address=" + a + "&caller_agent=" + checkerCallerAgent(), opts)
        .then(function (res) { return res.json().then(function (b) { return { status: res.status, body: b }; }); })
        .then(function (x) {
          if (my !== seq) return;
          if (timer) { clearTimeout(timer); timer = null; }
          busy(false);
          var b = x.body || {}, r = b.verdict ? b : (b.result && b.result.verdict ? b.result : null);
          if (x.status === 200 && b.source === "pinned_catalog_fallback") pfFallback(out, b);
          else if (x.status === 200 && r) pfRender(out, r);
          else if (x.status === 429) msg("Rate limited: HTTP 429" + (b.error ? " (" + String(b.error) + ")" : "") + (b.detail ? ": " + String(b.detail) : "") + ". Wait a minute, then retry.", "ratelimit");
          else if (x.status === 400) { out.textContent = ""; invalid("The API rejected this address" + (b.detail ? ": " + String(b.detail) : ".")); }
          else msg("The API answered HTTP " + x.status + (b.error ? " (" + String(b.error) + ")" : "") + (b.detail ? ": " + String(b.detail) : "."), "http");
        })
        .catch(function () {
          if (my !== seq) return;
          if (timer) { clearTimeout(timer); timer = null; }
          busy(false);
          if (timedOut) msg("The check timed out after " + (PF_TIMEOUT_MS / 1000) + " s. The address is kept; retry, or use the cURL quickstart.", "timeout");
          else msg("Network error: could not reach the API. Retry, or use the cURL quickstart.", "network");
        });
    }
    function runWalletScan(a, my) {
      var opts = { headers: { Accept: "application/json" } }, timedOut = false;
      if (typeof AbortController === "function") {
        ctl = new AbortController(); opts.signal = ctl.signal;
        var mine = ctl;
        timer = setTimeout(function () { timedOut = true; try { mine.abort(); } catch (e) { /* settled */ } }, PF_TIMEOUT_MS);
      }
      busy(true);
      msg("Scanning " + short(a, 6, 4) + " across Ethereum & Base via Multicall3…", "loading");
      function fallbackMulticall() {
        return browserDirectWalletScan(a).then(function (res) {
          if (my !== seq) return;
          if (timer) { clearTimeout(timer); timer = null; }
          busy(false);
          walletExposureRender(out, res);
        });
      }
      fetch(api + "/v1/check/wallet-exposure?address=" + a + "&chain=all&caller_agent=" + checkerCallerAgent(), opts)
        .then(function (res) {
          if (res.status === 404 || res.status === 501 || res.status === 502 || res.status === 503) {
            return { fallback: true };
          }
          return res.json().then(function (b) { return { status: res.status, body: b }; }).catch(function () { return { fallback: true }; });
        })
        .then(function (x) {
          if (my !== seq) return;
          if (x && x.fallback) return fallbackMulticall();
          if (timer) { clearTimeout(timer); timer = null; }
          busy(false);
          var b = (x && x.body) || {};
          if (x.status === 200 && b.schema === "pacta.wallet_exposure.v1") walletExposureRender(out, b);
          else if (x.status === 429) msg("Rate limited: HTTP 429" + (b.error ? " (" + String(b.error) + ")" : "") + ". Wait a minute, then retry.", "ratelimit");
          else if (x.status === 400) { out.textContent = ""; invalid("The API rejected this address" + (b.detail ? ": " + String(b.detail) : ".")); }
          else return fallbackMulticall();
        })
        .catch(function () {
          if (my !== seq) return;
          fallbackMulticall().catch(function () {
            if (my !== seq) return;
            if (timer) { clearTimeout(timer); timer = null; }
            busy(false);
            if (timedOut) msg("The wallet scan timed out after " + (PF_TIMEOUT_MS / 1000) + " s. Retry, or try an instant demo chip above.", "timeout");
            else msg("Network error: could not reach RPC or API endpoints. Retry, or try an instant demo chip above.", "network");
          });
        });
    }
    var walletScanner = box.getAttribute("data-wallet-scanner") === "1";
    pfFocusForWallet = function () {
      applySelectedOverlay(null);
      addr.value = ""; addr.setAttribute("value", "");
      invalid("");
      if (combo) combo.setAttribute("data-is-hex", "0");
      closeCombo();
      syncScanUpgradeTarget();
      addr.focus();
      if (box.scrollIntoView) { try { box.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) { /* ignore */ } }
    };
    $$("[data-wallet-demo]", box).forEach(function (dBtn) {
      dBtn.addEventListener("click", function () {
        var mode = dBtn.getAttribute("data-wallet-demo") || "", dAddr = dBtn.getAttribute("data-demo-addr") || "";
        if (!mode) return;
        var my = ++seq;
        if (ctl) { try { ctl.abort(); } catch (e) { /* settled */ } ctl = null; }
        if (timer) { clearTimeout(timer); timer = null; }
        applySelectedOverlay(null);
        closeCombo();
        invalid("");
        out.removeAttribute("data-pf-names");
        if (ADDR_RE.test(dAddr)) {
          addr.value = dAddr; addr.setAttribute("value", dAddr);
          if (combo) combo.setAttribute("data-is-hex", "1");
          if (clearBtn) clearBtn.hidden = false;
          if (combo) combo.setAttribute("data-has-clear", "1");
        }
        $$("[data-wallet-demo]", box).forEach(function (o) { o.setAttribute("aria-pressed", String(o === dBtn)); });
        $$("[data-receipt]", box).forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
        if (typeof window.pactaBeacon === "function") { try { window.pactaBeacon("live_checker_submit", "demo:" + mode); } catch (e) { /* ignore */ } }
        xTrackLead();
        busy(true);
        walletTokensData().then(function (wt) {
          if (my !== seq) return;
          busy(false);
          var res = demoWalletExposure(mode, wt);
          if (!res) { msg("Demo portfolio data unavailable.", "http"); return; }
          walletExposureRender(out, res);
        }).catch(function () {
          if (my !== seq) return;
          busy(false);
          msg("Demo portfolio data could not be loaded.", "network");
        });
      });
    });
    function run() {
      // Every submit (valid or not) supersedes the previous one: bump seq and abort any in-flight request BEFORE the
      // input checks, so a stale response can never overwrite a later validation message.
      var my = ++seq;
      if (ctl) { try { ctl.abort(); } catch (e) { /* already settled */ } ctl = null; }
      if (timer) { clearTimeout(timer); timer = null; }
      var a = val(), ch = chainSel.value === "base" ? "base" : "ethereum", p = problem(a);
      if (isName(a)) {
        if (listbox && !listbox.hidden && comboHits.length) { selectComboItem(comboHits[activeOpt >= 0 ? activeOpt : 0]); return; }
        if (a.length >= 2) lookupNames(a);
        else { invalid("Type a protocol or token name, pick from the dropdown, or paste a 0x\u2026 contract address."); busy(false); out.textContent = ""; out.removeAttribute("data-pf-names"); addr.focus(); }
        return;
      }
      closeCombo();
      if (p) { invalid(p); busy(false); out.textContent = ""; addr.focus(); return; }
      out.removeAttribute("data-pf-names");
      invalid("");
      $$("[data-wallet-demo]", box).forEach(function (o) { o.setAttribute("aria-pressed", "false"); });
      if (typeof fetch !== "function") { msg("This browser cannot call the API; use the cURL quickstart.", "http"); return; }
      // First-party beacon hook (docs/b.js); optional: the checker works the same without it.
      if (typeof window.pactaBeacon === "function") { try { window.pactaBeacon("live_checker_submit"); } catch (e) { /* ignore */ } }
      xTrackLead();
      var selectedIsThis = !!(pfSelectedMeta && pfSelectedMeta.address.toLowerCase() === a.toLowerCase());
      if (!walletScanner || selectedIsThis) {
        runSinglePreflight(ch, a, my);
        return;
      }
      busy(true);
      msg("Resolving " + short(a, 6, 4) + "…", "loading");
      lookupData().catch(function () { return null; }).then(function (d) {
        if (my !== seq) return;
        var low = a.toLowerCase();
        var hitProto = (d || []).filter(function (x) {
          return x.it && x.it.kind === "protocol" && x.addrs && x.addrs.indexOf(low) >= 0;
        })[0];
        if (hitProto) {
          var pa = hitProto.it.preflightArgs || {};
          var pCh = pa.chain === "base" || hitProto.it.chain === "base" ? "base" : "ethereum";
          chainSel.value = pCh; syncChainIcon();
          applySelectedOverlay({ slug: hitProto.slug, name: hitProto.it.name, sym: protoTickerText(hitProto), chain: pCh, address: a });
          runSinglePreflight(pCh, a, my);
        } else {
          runWalletScan(a, my);
        }
      });
    }
    form.addEventListener("submit", function (ev) { ev.preventDefault(); run(); });
    // "Try:" examples ([data-receipt][data-pf-address]) fill this form and submit it from initReceipts (N1)
  }

  function initSealCombo() {
    var wrap = $("[data-seal-combo]"), inp = $("#co-target"), chainSel = $("#co-chain"), docsInp = $("#co-docs");
    var listbox = $("#co-target-listbox"), tog = wrap ? $("[data-seal-toggle]", wrap) : null;
    if (!wrap || !inp || !listbox) return;
    var hits = [], opts = [], active = -1;
    function setAct(i) {
      active = i;
      opts.forEach(function (o, k) { o.setAttribute("aria-selected", String(k === i)); });
    }
    function close() {
      if (listbox.hidden) return;
      listbox.hidden = true; inp.setAttribute("aria-expanded", "false"); wrap.removeAttribute("data-open"); active = -1;
    }
    function pick(x) {
      var pa = (x && x.it && x.it.preflightArgs) || {}, a = String(pa.address || "");
      if (!ADDR_RE.test(a)) return;
      if (chainSel) { chainSel.value = pa.chain === "base" ? "base" : "ethereum"; chainSel.dispatchEvent(new Event("change")); }
      inp.value = a; inp.setAttribute("value", a); inp.dispatchEvent(new Event("change"));
      if (docsInp && !String(docsInp.value || "").trim()) { docsInp.value = x.it.name; docsInp.setAttribute("value", x.it.name); }
      close();
    }
    function render(data) {
      var q = String(inp.value || "").trim();
      if (ADDR_RE.test(q)) q = "";
      listbox.textContent = ""; hits = []; opts = []; active = -1;
      if (!data) return;
      hits = comboSearch(data, q, q ? 20 : 14);
      hits.forEach(function (x, k) {
        var row = renderComboOption(x, "co-opt", k);
        row.addEventListener("mousedown", function (ev) { ev.preventDefault(); pick(x); });
        row.addEventListener("click", function () { pick(x); });
        listbox.appendChild(row); opts.push(row);
      });
      setAct(q && hits.length ? 0 : -1);
    }
    function open() {
      if (inp.disabled) return;
      listbox.hidden = false; inp.setAttribute("aria-expanded", "true"); wrap.setAttribute("data-open", "1");
      if (LK) { render(LK); return; }
      lookupData().then(function (d) { if (!listbox.hidden) render(d); });
    }
    if (tog) {
      tog.addEventListener("mousedown", function (ev) { ev.preventDefault(); });
      tog.addEventListener("click", function () { if (!listbox.hidden) close(); else { inp.focus(); open(); } });
    }
    inp.addEventListener("focus", function () { if (!ADDR_RE.test(String(inp.value || "").trim())) open(); });
    inp.addEventListener("input", function () {
      var v = String(inp.value || "").trim();
      if (ADDR_RE.test(v)) close(); else open();
    });
    inp.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && !listbox.hidden) { ev.preventDefault(); close(); }
      else if (ev.key === "ArrowDown") { ev.preventDefault(); if (listbox.hidden) open(); else if (opts.length) setAct((active + 1) % opts.length); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); if (listbox.hidden) open(); else if (opts.length) setAct((active - 1 + opts.length) % opts.length); }
      else if (ev.key === "Enter" && !listbox.hidden && hits.length && active >= 0) { ev.preventDefault(); pick(hits[active]); }
    });
    document.addEventListener("mousedown", function (ev) { if (!listbox.hidden && !wrap.contains(ev.target)) close(); });
  }

  // /protocols/: two independent, combinable filter groups (Status x Chain) intersected with the text search; "Clear all" resets
  // the three; 0 matches renders a one-click recovery prompt. Rows are only shown / hidden; every label is textContent.
  function initProtocolFilter() {
    var root = $("[data-pfilter-root]"), q = $("#proto-q"), count = $("#proto-count");
    if (!root || !q) return;
    var rows = $$("#proto-table tbody tr"), sBtns = $$("[data-pfilter-status]", root), cBtns = $$("[data-pfilter-chain]", root);
    var clear = $("#proto-clear"), active = $("#proto-active"), empty = $("#proto-empty"), st = "all", chn = "all", bkt = "all";
    var bBtns = $$("[data-pfilter-basket]", root);
    function label(btns, attr, v) {
      var b = btns.filter(function (x) { return x.getAttribute(attr) === v; })[0];
      var n = b && $(".num", b);
      return b ? String(b.textContent).slice(0, b.textContent.length - (n ? n.textContent.length : 0)).trim() : v;
    }
    function words() { return q.value.toLowerCase().split(" ").filter(Boolean); }
    function apply() {
      var w = words(), shown = 0;
      rows.forEach(function (tr) {
        var hay = tr.getAttribute("data-psearch") || "", ch = (tr.getAttribute("data-pchains") || "").split(" ");
        var bks = (tr.getAttribute("data-pbaskets") || "").split(" ");
        var ok = (st === "all" || tr.getAttribute("data-ptier") === st) && (chn === "all" || ch.indexOf(chn) >= 0) && (bkt === "all" || bks.indexOf(bkt) >= 0)
          && w.every(function (x) { return hay.indexOf(x) >= 0; });
        tr.hidden = !ok;
        if (ok) shown++;
      });
      sBtns.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-pfilter-status") === st)); });
      cBtns.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-pfilter-chain") === chn)); });
      bBtns.forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-pfilter-basket") === bkt)); });
      if (count) count.textContent = shown + " of " + rows.length + " protocols shown";
      var parts = [];
      if (st !== "all") parts.push("Docs vs chain: " + label(sBtns, "data-pfilter-status", st));
      if (chn !== "all") parts.push("Chain: " + label(cBtns, "data-pfilter-chain", chn));
      if (bkt !== "all") parts.push("Basket: " + label(bBtns, "data-pfilter-basket", bkt));
      if (q.value.trim()) parts.push("Search: “" + q.value.trim() + "”");
      if (active) active.textContent = parts.length ? "Active filters · " + parts.join(" · ") : "";
      if (clear) clear.hidden = !parts.length;
      if (empty) {
        empty.textContent = "";
        empty.hidden = shown !== 0;
        if (!shown) {
          var who = (chn !== "all" ? label(cBtns, "data-pfilter-chain", chn) + " " : "") + (st !== "all" ? label(sBtns, "data-pfilter-status", st) + " " : "") + "protocols";
          empty.appendChild(el("span", { text: "No " + who + (q.value.trim() ? " match “" + q.value.trim() + "”" : " match these filters") + " —" }));
          if (chn !== "all") empty.appendChild(el("button", { type: "button", "class": "linkish", "data-precover": "chain", text: "Switch to All chains" }));
          if (st !== "all") empty.appendChild(el("button", { type: "button", "class": "linkish", "data-precover": "status", text: "All statuses" }));
          if (q.value.trim()) empty.appendChild(el("button", { type: "button", "class": "linkish", "data-precover": "search", text: "Clear search" }));
        }
      }
    }
    function reset(what) {
      if (what === "chain" || what === "all") chn = "all";
      if (what === "status" || what === "all") st = "all";
      if (what === "search" || what === "all") q.value = "";
      if (what === "basket" || what === "all") bkt = "all";
      apply();
    }
    sBtns.forEach(function (b) { b.addEventListener("click", function () { st = b.getAttribute("data-pfilter-status") || "all"; apply(); }); });
    cBtns.forEach(function (b) { b.addEventListener("click", function () { chn = b.getAttribute("data-pfilter-chain") || "all"; apply(); }); });
    bBtns.forEach(function (b) { b.addEventListener("click", function () { bkt = b.getAttribute("data-pfilter-basket") || "all"; apply(); }); });
    if (clear) clear.addEventListener("click", function () { reset("all"); });
    if (empty) empty.addEventListener("click", function (ev) {
      var t = ev.target && ev.target.closest ? ev.target.closest("[data-precover]") : null;
      if (t) reset(t.getAttribute("data-precover"));
    });
    q.addEventListener("input", apply);
    apply();
  }

  // pinned-snapshot ages: fills the empty [data-age="<unix ts>"] next to every observed UTC timestamp with "(Xh Ym ago)"
  function initAges() {
    var now = Math.floor(Date.now() / 1000);
    $$("[data-age]").forEach(function (n) {
      var t = parseInt(n.getAttribute("data-age"), 10);
      n.textContent = t && t <= now + 300 ? " (" + fmt(Math.max(0, now - t)) + " ago)" : "";
    });
    freshness();
  }
  // Freshness honesty: "Last live re-check" shows when the free live re-check last succeeded (never the word "failed"); when it is unavailable, or older
  // than 15 minutes, the visible fallback says the page is showing the pinned historical snapshot.
  var LIVE_OK_AT = 0, LIVE_FAILED = false, STALE_S = 15 * 60;
  function freshness() {
    var now = Math.floor(Date.now() / 1000), stale = LIVE_FAILED || !LIVE_OK_AT || now - LIVE_OK_AT > STALE_S;
    $$("[data-last-recheck]").forEach(function (n) {
      var utcHm = LIVE_OK_AT ? new Date(LIVE_OK_AT * 1000).toISOString().slice(11, 16) + " UTC" : "";
      n.textContent = LIVE_OK_AT ? "Last live re-check: " + utcHm + " (" + fmt(Math.max(0, now - LIVE_OK_AT)) + " ago)" : (LIVE_FAILED ? "Showing pinned snapshot" : "Last live re-check: not yet");
    });
    $$("[data-snapshot-fallback]").forEach(function (n) { n.hidden = !stale; });
  }

  var THEME_KEY = "pacta-theme";
  function themePref() {
    var t = null; try { t = localStorage.getItem(THEME_KEY); } catch (e) { /* private mode */ }
    if (t === "slate") t = "dark";
    if (t === "paper") t = "light";
    return t === "light" || t === "dark" ? t : "system";
  }

  function systemDark() { try { return window.matchMedia("(prefers-color-scheme: dark)").matches; } catch (e) { return false; } }

  // ---- R4: hamburger Sheet below 768 px (dialog: focus moves in, Tab is trapped, Escape / overlay / link closes) -------------
  function initSheet() {
    var sheet = $("#nav-sheet"), openBtn = $("[data-sheet-open]"); if (!sheet || !openBtn) return;
    var last = null;
    function focusables() { return $$("a[href],button:not([disabled])", sheet); }
    function open() {
      last = document.activeElement; sheet.hidden = false; document.body.classList.add("sheet-open");
      openBtn.setAttribute("aria-expanded", "true");
      var f = $('[data-slot="button"][data-sheet-close]', sheet) || focusables()[0]; if (f) f.focus();
    }
    function close() {
      if (sheet.hidden) return;
      sheet.hidden = true; document.body.classList.remove("sheet-open"); openBtn.setAttribute("aria-expanded", "false");
      if (last && last.focus) last.focus();
    }
    openBtn.addEventListener("click", open);
    sheet.addEventListener("click", function (ev) {
      var t = ev.target && ev.target.closest ? ev.target : null; if (!t) return;
      if (t.closest("[data-sheet-close]") || t.closest("a[href]")) close();
    });
    sheet.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape") { ev.preventDefault(); close(); return; }
      if (ev.key !== "Tab") return;
      var f = focusables(); if (!f.length) return;
      if (ev.shiftKey && document.activeElement === f[0]) { ev.preventDefault(); f[f.length - 1].focus(); }
      else if (!ev.shiftKey && document.activeElement === f[f.length - 1]) { ev.preventDefault(); f[0].focus(); }
    });
    window.addEventListener("resize", function () { if (window.innerWidth >= 1024) close(); });   // v4.7: the Sheet serves < 1024 px
  }

  // ---- Tabs (MCP / cURL / Python): roving tabindex, arrow keys, Home / End; panels hidden only once JavaScript runs ---------
  function initTabs() {
    $$("[data-tabs]").forEach(function (root) {
      var tabs = $$('[role="tab"]', root);
      function select(t, focus) {
        tabs.forEach(function (x) {
          var on = x === t, p = document.getElementById(x.getAttribute("aria-controls") || "");
          x.setAttribute("aria-selected", String(on)); x.setAttribute("tabindex", on ? "0" : "-1");
          if (p) {
            if (on) { p.removeAttribute("data-inactive"); p.removeAttribute("inert"); p.removeAttribute("aria-hidden"); }
            else { p.setAttribute("data-inactive", ""); p.setAttribute("inert", ""); p.setAttribute("aria-hidden", "true"); }
          }
        });
        if (focus) t.focus();
      }
      var cur = tabs.filter(function (t) { return t.getAttribute("aria-selected") === "true"; })[0] || tabs[0];
      if (cur) select(cur, false);   // v4.7.1: the build's inactive panels get inert + aria-hidden as soon as JavaScript runs
      tabs.forEach(function (t, i) {
        t._select = function (focus) { select(t, focus); };
        t.addEventListener("click", function () { select(t, false); });
        t.addEventListener("keydown", function (ev) {
          var j = ev.key === "ArrowRight" ? i + 1 : ev.key === "ArrowLeft" ? i - 1 : ev.key === "Home" ? 0 : ev.key === "End" ? tabs.length - 1 : null;
          if (j === null) return;
          ev.preventDefault(); select(tabs[(j + tabs.length) % tabs.length], true);
        });
      });
    });
  }

  function openTab(id, scroll) {
    var t = id ? document.getElementById(id) : null;
    if (!t || t.getAttribute("role") !== "tab" || typeof t._select !== "function") return false;
    t._select(false);
    if (scroll && t.scrollIntoView) { try { t.scrollIntoView({ block: "center" }); } catch (e) { /* old browsers */ } }
    return true;
  }
  function initTabLinks() {
    $$("[data-tab-open]").forEach(function (a) {
      a.addEventListener("click", function (ev) { if (openTab(a.getAttribute("data-tab-open"), true)) { ev.preventDefault(); document.getElementById(a.getAttribute("data-tab-open")).focus(); } });
    });
    var h = String(location.hash || "").slice(1);
    if (/^[a-z0-9-]{1,40}$/.test(h)) openTab(h, false);
  }
  // v4.7 W4: a #fragment inside a collapsed <details> (the /bounties/ Wave 1 archive) opens it, so old links still land
  function initDetailsHash() {
    function go() {
      var h = String(location.hash || "").slice(1);
      if (!/^[A-Za-z0-9_-]{1,60}$/.test(h)) return;
      var t = document.getElementById(h); if (!t || !t.closest) return;
      var d = t.closest("details"), opened = false;
      while (d) { if (!d.open) { d.open = true; opened = true; } d = d.parentElement && d.parentElement.closest ? d.parentElement.closest("details") : null; }
      if (opened && t.scrollIntoView) { try { t.scrollIntoView({ block: "start" }); } catch (e) { /* old browsers */ } }
    }
    go();
    window.addEventListener("hashchange", go);
  }

  // ---- v4.7 W3: one search over protocols, tokens, briefs and 0x addresses (lookup.json + scorecards.json, fetched on first use) --
  var LK = null, LK_LOADING = null;
  function lookupData() {
    if (LK) return Promise.resolve(LK);
    if (LK_LOADING) return LK_LOADING;
    if (typeof fetch !== "function") return Promise.resolve(null);
    var root = BASE + "/", j = function (u) { return fetch(u, { headers: { Accept: "application/json" } }).then(function (r) { return r.json(); }); };
    LK_LOADING = Promise.all([j(root + "api/v1/lookup.json"), j(root + "api/v1/scorecards.json").catch(function () { return null; })]).then(function (x) {
      var items = x[0] && Array.isArray(x[0].items) ? x[0].items : [], cards = {};
      ((x[1] && x[1].protocols) || []).forEach(function (c) { if (c && c.slug) cards[c.slug] = c; });
      LK = items.filter(function (it) { return it && typeof it.slug === "string" && typeof it.name === "string"; }).map(function (it) {
        var c = cards[it.slug] || null, addrs = [it.primaryContract, it.controllerAddress].concat(it.aliasAddresses || []).concat(it.relatedContracts || [])
          .map(function (a) { return typeof a === "string" ? a : (a && typeof a.address === "string" ? a.address : ""); })
          .filter(function (a) { return ADDR_RE.test(a); }).map(function (a) { return a.toLowerCase(); });
        var baseToks = (it.tokens || []).map(function (t) { return String(t).toLowerCase(); });
        var cToks = PROTO_EXTRA_SYMS[it.slug] ? [PROTO_EXTRA_SYMS[it.slug].toLowerCase()].concat(baseToks) : baseToks;
        return { it: it, card: c, name: it.name.toLowerCase(), slug: it.slug, tokens: baseToks, comboTokens: cToks,
          catLow: String(it.category || "").toLowerCase(), chainLow: String(it.chain || "").toLowerCase(),
          addrs: addrs, search: c ? String(c.search || "").toLowerCase() : "" };
      });
      return LK;
    }).catch(function () { LK_LOADING = null; return null; });
    return LK_LOADING;
  }
  // rank: name / token prefix (0), word prefix (1), slug or name substring (2), contract address (3); -1 = no match
  function lkRank(x, q) {
    if (!q) return -1;
    if (/^0x[0-9a-f]{4,}$/.test(q)) {
      if (x.addrs.indexOf(q) >= 0) return 0;
      return x.addrs.some(function (a) { return a.indexOf(q) === 0; }) || x.search.indexOf(q) >= 0 ? 3 : -1;
    }
    if (x.name.indexOf(q) === 0 || x.tokens.indexOf(q) >= 0) return 0;
    if (x.tokens.some(function (t) { return t.indexOf(q) === 0; }) || x.name.split(/[^a-z0-9.]+/).some(function (w) { return w.indexOf(q) === 0; })) return 1;
    if (x.slug.indexOf(q.replace(/\s+/g, "-")) >= 0 || x.name.indexOf(q) >= 0) return 2;
    return x.search && q.length >= 3 && x.search.indexOf(q) >= 0 ? 2 : -1;
  }
  function lkFind(data, q, n) {
    q = String(q || "").trim().toLowerCase().slice(0, 80);
    return (data || []).map(function (x) { return { x: x, r: lkRank(x, q) }; }).filter(function (m) { return m.r >= 0; })
      .sort(function (a, b) { return a.r - b.r || (a.x.it.kind === "brief") - (b.x.it.kind === "brief") || (a.x.name < b.x.name ? -1 : a.x.name > b.x.name ? 1 : 0); })
      .slice(0, n).map(function (m) { return m.x; });
  }
  var GRADE_WORD = { delta: "Delta", recent_change: "Changed recently", docs_updated: "Docs updated", unresolved: "Unresolved", protective: "Protective", aligned: "Aligned", observed: "Observed" };
  function lkSub(x) {
    var it = x.it, ch = it.chain === "base" ? "Base" : "Ethereum";
    if (it.kind === "brief") return "Brief · " + ch + " · " + String(it.category || "");
    return [x.card && GRADE_WORD[x.card.grade] ? GRADE_WORD[x.card.grade] : "", ch, x.card ? String(x.card.summary_short || "") : String(it.targetLabel || "")]
      .filter(Boolean).join(" · ");
  }
  function initCmdk() {
    var openers = $$("[data-cmdk-open]"); if (!openers.length) return;
    var plat = (navigator && (navigator.platform || navigator.userAgent)) || "";
    if (/Mac|iPhone|iPad/.test(plat)) $$("[data-cmdk-kbd]").forEach(function (k) { k.textContent = "\u2318K"; });
    var dlg = null, input = null, list = null, foot = null, opts = [], active = -1, last = null, q = "";
    function setActive(i) {
      active = i;
      opts.forEach(function (o, k) { o.setAttribute("aria-selected", String(k === i)); });
      if (input) { if (opts[i]) input.setAttribute("aria-activedescendant", opts[i].id); else input.removeAttribute("aria-activedescendant"); }
      if (opts[i] && opts[i].scrollIntoView) { try { opts[i].scrollIntoView({ block: "nearest" }); } catch (e) { /* ignore */ } }
    }
    function render(data) {
      list.textContent = ""; opts = [];
      if (!q) { foot.textContent = "Type a protocol, a token (LBTC, ETHx, USDC, USDe, GHO), a brief or a 0x address."; setActive(-1); return; }
      if (!data) { foot.textContent = "Search is unavailable offline. Open the scorecards page instead."; setActive(-1); return; }
      var hits = lkFind(data, q, 8);
      hits.forEach(function (x, k) {
        var a = el("a", { href: siteUrl(x.it.url), role: "option", id: "cmdk-o-" + k, "aria-selected": "false", "data-cmdk-item": x.slug }, [
          el("span", { "class": "cmdk-t", text: x.it.name }), el("span", { "class": "cmdk-s", text: lkSub(x) })]);
        list.appendChild(a); opts.push(a);
      });
      foot.textContent = hits.length ? hits.length + (hits.length === 1 ? " match" : " matches") + " · \u2191 \u2193 to move · Enter to open · Esc to close"
        : "No indexed protocol, token or brief matches. Try a contract address on the homepage checker.";
      setActive(hits.length ? 0 : -1);
    }
    function refresh() {
      q = String(input.value || "").trim().toLowerCase();
      if (LK) { render(LK); return; }
      list.textContent = ""; opts = []; setActive(-1);
      foot.textContent = q ? "Loading the protocol catalog…" : "Type a protocol, a token (LBTC, ETHx, USDC, USDe, GHO), a brief or a 0x address.";
      lookupData().then(function (d) { if (dlg && !dlg.hidden) render(d); });
    }
    function build() {
      input = el("input", { type: "text", id: "cmdk-q", role: "combobox", "aria-expanded": "true", "aria-controls": "cmdk-list", "aria-autocomplete": "list",
        "aria-label": "Search protocols, tokens, briefs or 0x addresses", placeholder: "Search protocols, tokens or 0x…", autocomplete: "off", spellcheck: "false" });
      var closeBtn = el("button", { type: "button", "data-slot": "button", "data-variant": "ghost", "data-size": "sm", "data-cmdk-close": "", "aria-label": "Close search", text: "Esc" });
      list = el("div", { "class": "cmdk-list", id: "cmdk-list", role: "listbox", "aria-label": "Results" });
      foot = el("p", { "class": "cmdk-foot", role: "status" });
      var panel = el("div", { "class": "cmdk-panel" }, [el("div", { "class": "cmdk-head" }, [svgIcon("m21 21-4.3-4.3M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14z"), input, closeBtn]), list, foot]);
      dlg = el("div", { "class": "cmdk", role: "dialog", "aria-modal": "true", "aria-label": "Search Pacta", hidden: "", "data-cmdk": "" }, [panel]);
      document.body.appendChild(dlg);
      dlg.addEventListener("mousedown", function (ev) { if (ev.target === dlg) close(); });
      closeBtn.addEventListener("click", function () { close(); });
      input.addEventListener("input", refresh);
      dlg.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape") { ev.preventDefault(); close(); }
        else if (ev.key === "ArrowDown" && opts.length) { ev.preventDefault(); setActive((active + 1) % opts.length); }
        else if (ev.key === "ArrowUp" && opts.length) { ev.preventDefault(); setActive((active - 1 + opts.length) % opts.length); }
        else if (ev.key === "Enter" && ev.target === input && opts[active]) { ev.preventDefault(); location.href = opts[active].getAttribute("href"); }
        else if (ev.key === "Tab") {   // focus stays inside the dialog
          var f = [input, closeBtn].concat(opts), i = f.indexOf(document.activeElement);
          ev.preventDefault(); f[(i + (ev.shiftKey ? -1 : 1) + f.length) % f.length].focus();
        }
      });
    }
    function open() {
      if (!dlg) build();
      if (!dlg.hidden) { input.focus(); return; }
      last = document.activeElement; dlg.hidden = false; document.body.classList.add("cmdk-open");
      openers.forEach(function (b) { b.setAttribute("aria-expanded", "true"); });
      input.value = ""; refresh(); input.focus();
    }
    function close() {
      if (!dlg || dlg.hidden) return;
      dlg.hidden = true; document.body.classList.remove("cmdk-open");
      openers.forEach(function (b) { b.setAttribute("aria-expanded", "false"); });
      if (last && last.focus) last.focus();
    }
    openers.forEach(function (b) { b.setAttribute("aria-expanded", "false"); b.addEventListener("click", function () { open(); }); });
    document.addEventListener("keydown", function (ev) {
      var t = ev.target || {}, tag = String(t.tagName || "").toLowerCase(), typing = tag === "input" || tag === "textarea" || tag === "select" || t.isContentEditable;
      if ((ev.metaKey || ev.ctrlKey) && !ev.altKey && String(ev.key).toLowerCase() === "k") { ev.preventDefault(); if (dlg && !dlg.hidden) close(); else open(); }
      else if (ev.key === "/" && !typing && !ev.metaKey && !ev.ctrlKey && !ev.altKey) { ev.preventDefault(); open(); }
    });
    window.pactaCmdk = { open: open, close: close };   // harness / QA hook (no data, no state outside this dialog)
  }

  // ---- Tooltip: any [data-tip] (rosette slices) shows its label on hover and on keyboard focus (A1) ---------------------------
  function initTooltips() {
    var tip = null;
    function show(t) {
      var label = t.getAttribute("data-tip"); if (!label) return;
      if (!tip) { tip = el("div", { "class": "tip", role: "tooltip", id: "pacta-tip" }); document.body.appendChild(tip); }
      tip.textContent = label; tip.hidden = false;
      var r = t.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
      var left = Math.max(8, Math.min(document.documentElement.clientWidth - w - 8, r.left + r.width / 2 - w / 2));
      var top = r.top - h - 8 < 8 ? r.bottom + 8 : r.top - h - 8;
      tip.style.left = Math.round(left + window.scrollX) + "px"; tip.style.top = Math.round(top + window.scrollY) + "px";
      t.setAttribute("aria-describedby", "pacta-tip");
    }
    function hide(t) { if (tip) tip.hidden = true; if (t && t.removeAttribute) t.removeAttribute("aria-describedby"); }
    function tgt(ev) { return ev.target && ev.target.closest ? ev.target.closest("[data-tip]") : null; }
    document.addEventListener("mouseover", function (ev) { var t = tgt(ev); if (t) show(t); });
    document.addEventListener("mouseout", function (ev) { var t = tgt(ev); if (t) hide(t); });
    document.addEventListener("focusin", function (ev) { var t = tgt(ev); if (t) show(t); });
    document.addEventListener("focusout", function (ev) { var t = tgt(ev); if (t) hide(t); });
    document.addEventListener("keydown", function (ev) { if (ev.key === "Escape") hide(null); });
  }

  // ---- A4: "Copied" is announced through the aria-live toaster (Sonner-style toast) ------------------------------------------
  function toast(text) {
    var host = $("#toaster"); if (!host) return;
    host.textContent = "";
    host.appendChild(el("div", { "data-slot": "toast" }, [text]));
    clearTimeout(host._t);
    host._t = setTimeout(function () { host.textContent = ""; }, 2400);
  }

  function svgIcon(d) {
    if (typeof document.createElementNS !== "function") return el("span", {});
    var s = document.createElementNS(SVG_NS, "svg");
    [["class", "i"], ["viewBox", "0 0 24 24"], ["aria-hidden", "true"]].forEach(function (a) { s.setAttribute(a[0], a[1]); });
    var p = document.createElementNS(SVG_NS, "path"); p.setAttribute("d", d); s.appendChild(p);
    return s;
  }

  function scEvidence(card) {
    var ev = card.evidence || {}, eas = card.easAttested !== false;
    return el("div", { "class": "sc-ev" }, [
      el("p", { "class": "sc-full" }, [el("b", { text: "Docs say: " }), plainText(ev.documented)]),
      // 4 Dec 2026: EAS provenance and the documentation comparison are separate (mirrors ev_chain_label() in build_site.py):
      // evidence provenance "rpc_pinned" is set only on a record that compares the documentation
      el("p", { "class": "sc-full" }, [el("b", { text: ev.provenance === "rpc_pinned" ? "Chain says (RPC-pinned, not EAS-attested): "
        : eas ? "Chain says: " : "Chain (pinned; docs not compared): " }), plainText(ev.observed || card.finding)])]);
  }

  // T1: the radar's state badges stay skeletons until the live re-check settles (success, failure or timeout), then appear once
  function liveSettled(ok, blk) {
    $$("[data-live-pending]").forEach(function (n) { n.removeAttribute("data-live-pending"); });
    if (ok && blk) {   // v4.4 (F5): the footer pill and the "Next:" line follow the live read (v4.6: one block per chain)
      $$("[data-prov-pill]").forEach(function (n) { n.textContent = "Live-checked · " + blkPill(blk); n.setAttribute("data-live", "1"); });
      $$(".livebar .lb-asof").forEach(function (n) { n.hidden = true; });
    }
    $$("[data-live-status]").forEach(function (n) {
      var t = $("[data-live-status-text]", n), sp = $(".spinner", n); if (sp) sp.hidden = true;
      // N5 (v4.3): the radar header cites one block (the finalized read); the live block number goes on the provenance line
      if (t) t.textContent = ok ? "Live state confirmed" + (blk ? " at the latest block" : "") : "Live check unavailable: showing the pinned snapshot";
    });
  }

  function accItem(title, kids) {
    return el("details", { "class": "acc", "data-slot": "accordion-item" }, [el("summary", { "data-slot": "accordion-trigger", text: title }),
      el("div", { "data-slot": "accordion-content" }, kids)]);
  }

  // U6: the exact POST /v1/requests wire schema (the Worker rejects unknown keys): closed enums, bounded plain text, no PII outside
  // contact_handle. urgency_track follows the chosen track.
  var REQ_ENUMS = {
    requester_role: ["protocol_team", "risk_curator_analyst", "institutional_allocator", "defi_developer", "security_researcher", "individual_user", "autonomous_agent"],
    caller_purpose: ["collateral_due_diligence", "governance_monitoring", "security_audit", "pre_trade_safety", "yield_allocation", "integration_testing", "general_research"],
    request_type: ["doc_or_data_discrepancy", "missing_protocol", "missing_check_surface", "unsupported_chain", "mcp_or_api_feature"]
  };
  var URGENCY = { community: "community_queue_free", clearance: "issuer_urgent_review", api_sla: "api_high_volume_sla" };
  var REQ_API_RE = /^https:\/\/(?:api\.pacta\.wtf|pacta\.fractalneurons\.com|pacta-x402\.pacta\.workers\.dev)\/v1\/requests$/;
  var EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/, TG_RE = /^@[A-Za-z0-9_]{3,32}$/, GH_RE = /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$/;
  var PII_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|(^|[\s(])@[A-Za-z0-9_]{2,}|\b\d{1,3}(?:\.\d{1,3}){3}\b|<[^>]*>/;
  var JUNK_CONTACT = /^(none|n\/?a|na|-+|null|user@example\.com|test@test\.com|email@example\.com)$/i;
  // P3-CONTACT-03: a submission that carries a contact (email / handle) is "received" only when the answer says that contact was
  // stored: a request_id, has_contact_opt_in === true, persisted === true and no "NOT stored" note. Otherwise (a 2xx without those
  // flags, as a Worker whose private store failed answers, or a 503 contact_storage_unavailable) the form keeps every entry and shows
  // no receipt. The line says the save could not be confirmed, not that nothing was saved: a Worker whose store write timed out
  // cannot know, and that write may still land (CONTACT-TIMEOUT-01). The published contact address only; no new promise.
  var NOT_SAVED_TXT = "We could not confirm whether your submission was saved. Your entries are still here \u2014 please try again, or write to pacta@dri.network.";
  function contactSaved(j) {
    return !!j && typeof j.request_id === "string" && j.has_contact_opt_in === true && j.persisted === true && !/NOT stored/i.test(String(j.note || ""));
  }

  function cleanSubject(v) { return String(v || "").replace(/[:@<>]/g, " ").replace(BAD_CHARS, "").replace(/\s+/g, " ").trim(); }

  function cutWords(s, max) {
    s = String(s || "").replace(/\s+/g, " ").trim();
    if (s.length <= max) return s;
    var c = s.slice(0, max - 1), i = c.lastIndexOf(" ");
    return (i > 20 ? c.slice(0, i) : c).replace(/[\s,;:.(-]+$/, "") + "…";
  }

  // Command + Popover combobox (multi-select) for the protocols in scope: type to filter, arrows / Enter to toggle, chips to remove.
  // opts (the /watch/ picker): q / list ids, max (a pick past it calls onLimit and adds nothing), raw(text) (a pasted or entered
  // 0x address; true when it was taken). add(name, value) adds a chip that is not in the list (a <chain>:0x<40 hex> target).
  function initCombo(form, onChange, opts) {
    opts = opts || {};
    var root = $("[data-combo]", form), none = { values: function () { return []; }, select: function () { return false; }, input: null };
    if (!root) return none;
    var input = $(opts.q || "#req-proto-q", root), list = $(opts.list || "#req-proto-list", root), chips = $("[data-combo-chips]", root);
    if (!input || !list || !chips) return none;
    var emptyLi = $('[data-slot="command-empty"]', list), items = $$('[role="option"]', list), active = -1, selected = [];
    function visible() { return $$('[role="option"]', list).filter(function (i) { return !i.hidden; }); }   // in ranked (DOM) order
    function setActive(i) {
      var v = visible(); items.forEach(function (x) { x.removeAttribute("data-active"); }); active = i;
      if (i >= 0 && v[i]) {
        v[i].setAttribute("data-active", "true"); input.setAttribute("aria-activedescendant", v[i].id);
        try { v[i].scrollIntoView({ block: "nearest" }); } catch (e) { /* old browsers */ }
      } else input.removeAttribute("aria-activedescendant");
    }
    function render() {
      chips.textContent = "";
      selected.forEach(function (it) {
        var name = it.getAttribute("data-name") || "";
        var x = el("button", { type: "button", "aria-label": "Remove " + name }, [svgIcon("M18 6 6 18M6 6l12 12")]);
        x.addEventListener("click", function () { toggle(it); input.focus(); });
        chips.appendChild(el("span", { "class": "chip-x" }, [el("span", { text: name }), x]));
      });
      items.forEach(function (it) { it.setAttribute("aria-selected", String(selected.indexOf(it) >= 0)); });
      onChange();
    }
    function toggle(it) {
      var i = selected.indexOf(it);
      if (i >= 0) selected.splice(i, 1);
      else if (opts.max && selected.length >= opts.max) { if (opts.onLimit) opts.onLimit(); return false; }
      else selected.push(it);
      render();
      return true;
    }
    function raw() { return !!(opts.raw && opts.raw(String(input.value || "").trim())); }
    function open() { list.hidden = false; input.setAttribute("aria-expanded", "true"); }
    function close() { list.hidden = true; input.setAttribute("aria-expanded", "false"); setActive(-1); }
    // v4.5 G-P2-3: rank 0 = name or slug starts with the query, 1 = a word of the name does, 2 = substring, 3 = a contract address
    function rank(it, t) {
      var nm = String(it.getAttribute("data-name") || "").toLowerCase(), sl = String(it.getAttribute("data-slug") || "");
      if (nm.indexOf(t) === 0 || sl.indexOf(t) === 0) return 0;
      if ((" " + nm.replace(/[^a-z0-9]+/g, " ")).indexOf(" " + t) >= 0) return 1;
      if (nm.indexOf(t) >= 0 || sl.indexOf(t) >= 0) return 2;
      if (/^0x[0-9a-f]{4,40}$/.test(t) && (" " + String(it.getAttribute("data-q") || "")).indexOf(" " + t) >= 0) return 3;
      return -1;
    }
    function filter() {
      var t = String(input.value || "").trim().toLowerCase(), n = 0, order = [];
      items.forEach(function (it, i) {
        var r = t ? rank(it, t) : 0;
        it.hidden = r < 0; if (r >= 0) { n++; order.push([r, i, it]); }
      });
      order.sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; });
      order.forEach(function (x) { x[2].remove(); list.appendChild(x[2]); });
      if (emptyLi) emptyLi.hidden = n !== 0;
      setActive(n ? 0 : -1);
    }
    input.addEventListener("focus", function () { filter(); open(); });
    input.addEventListener("input", function () { if (raw()) { input.value = ""; filter(); close(); return; } filter(); open(); });
    input.addEventListener("keydown", function (ev) {
      var v = visible();
      if (ev.key === "ArrowDown") { ev.preventDefault(); open(); setActive(Math.min(v.length - 1, active + 1)); }
      else if (ev.key === "ArrowUp") { ev.preventDefault(); setActive(Math.max(0, active - 1)); }
      else if (ev.key === "Enter") { ev.preventDefault(); if (raw()) { input.value = ""; filter(); close(); } else if (!list.hidden && v[active]) toggle(v[active]); }
      else if (ev.key === "Escape") { if (!list.hidden) { ev.preventDefault(); close(); } }
      else if (ev.key === "Backspace" && !input.value && selected.length) toggle(selected[selected.length - 1]);
      else if (ev.key === "Tab") { close(); }   // SC-FOCUS-02: no preventDefault; the list is hidden before Tab / Shift+Tab moves focus on
    });
    list.addEventListener("mousedown", function (ev) { ev.preventDefault(); });   // keep focus in the input
    list.addEventListener("click", function (ev) {
      var it = ev.target && ev.target.closest ? ev.target.closest('[role="option"]') : null; if (!it) return;
      toggle(it); input.value = ""; filter(); close();   // G-P2-3: a mouse pick closes the list (aria-expanded="false") and clears the query
    });
    document.addEventListener("click", function (ev) { if (!root.contains(ev.target)) close(); });
    // SC-FOCUS-02: focus leaving the combobox (from the input or a chip Remove button) closes the list, so it never covers the next field
    root.addEventListener("focusout", function (ev) {
      if (ev.relatedTarget && !root.contains(ev.relatedTarget)) close();
      else setTimeout(function () { if (!root.contains(document.activeElement)) close(); }, 0);
    });
    return {
      input: input,
      values: function () { return selected.map(function (it) { return { name: it.getAttribute("data-name") || "", slug: it.getAttribute("data-slug") || "" }; }); },
      select: function (v) {
        var low = String(v).toLowerCase();
        var it = items.filter(function (x) { return x.getAttribute("data-slug") === v || String(x.getAttribute("data-name") || "").toLowerCase() === low; })[0];
        if (it && selected.indexOf(it) < 0) return toggle(it);
        return !!it;
      },
      toggleSlug: function (v) {
        var it = items.filter(function (x) { return x.getAttribute("data-slug") === v; })[0];
        return it ? toggle(it) : false;
      },
      add: function (name, value) {   // a target that is not in the list; the same value twice is one chip
        if (selected.some(function (x) { return x.getAttribute("data-slug") === value; })) return true;
        return toggle(el("li", { "data-name": name, "data-slug": value, title: value }));
      },
      items: items
    };
  }

  // ---- /watch/ (Ask 1 #watch-signup, Ask 2 #fund-check) and the inline /scan/ watch card --------------------------------------
  // All three file ONE POST /v1/requests through submitWatchOrPledge: the Worker's closed enums, a lowercase colon-free subject with a
  // fresh 6-hex nonce (every submission is its own request), the email as the only contact. Nothing is paid; the receipt says only that.
  var WATCH_MAX = 10;
  var WATCH_EMAIL_RE = /^[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,24}$/;   // worker.mjs CONTACT_RES[0]
  var WATCH_TXT = {
    emailErr: "Enter a valid email address. Watch alerts are sent by email only.",
    timeout: "We could not confirm delivery in time. Your entries are still here: try again, or email pacta@dri.network directly.",
    notStored: NOT_SAVED_TXT,
    pledgeEmailErr: "Enter a valid email address. We reply about pledges by email only.",
    watchDone: "Sign-up received — nothing charged. A person at Pacta will confirm your watch list by email within 24 hours.",
    pledgeDone: "Pledge received — nothing charged. We will reply by email to agree the scope before sending any Safe deposit address.",
    badge: "Received · Nothing charged",
    heading: "Get notified when this contract's implementation, Safe signers or timelock queue changes",
    promise: "When one changes, a person at Pacta emails you, normally within 24 hours. We confirm your sign-up by email within 24 hours.",
    privacy: "Your email is used only for these alerts, never shared, and removed on request."
  };
  // public text a pledge target may not carry (the Worker refuses personal data, links with logins, markup and 64-hex secrets)
  var PLEDGE_BAD_RE = /@|<|>|[0-9a-fA-F]{64}|::|(?:^|[^0-9.])\d{1,3}(?:\.\d{1,3}){3}(?:$|[^0-9.])|[A-Za-z0-9-]\.[A-Za-z]{2,24}:\d{1,5}|javascript\s*:|[\u0000-\u001f\u007f]/i;
  function watchEmail(v) {   // the trimmed email, or "" (placeholder domains, @handles, GitHub handles and URLs never pass)
    var e = String(v || "").trim(), lc = e.toLowerCase();
    if (!e || e.length > 120 || !WATCH_EMAIL_RE.test(e) || JUNK_CONTACT.test(e)) return "";
    if (/(?:^|[@.])example\.(?:com|org|net)$/.test(lc) || /@(?:test|localhost)(?:\.|$)/.test(lc)) return "";
    return e;
  }
  function watchNonce() {   // 6 lowercase hex: crypto.getRandomValues, else Math.random
    var h = "", c = typeof crypto !== "undefined" && crypto && typeof crypto.getRandomValues === "function" ? crypto : null;
    try { if (c) { var b = c.getRandomValues(new Uint8Array(3)); for (var i = 0; i < b.length; i++) h += (b[i] < 16 ? "0" : "") + b[i].toString(16); } } catch (e) { h = ""; }
    while (h.length < 6) h += Math.floor(Math.random() * 16).toString(16);
    return h.slice(0, 6);
  }
  function watchStub(v) {   // [a-z0-9-] only (the Worker allows ":" solely in a bare <chain>:0x<40 hex>); an address keeps 0x + 8 hex
    var t = String(v || "").toLowerCase(), m = /^(ethereum|base):(0x[0-9a-f]{40})$/.exec(t);
    if (m) t = m[1] + "-" + m[2].slice(0, 10);
    else if (/^0x[0-9a-f]{40}$/.test(t)) t = t.slice(0, 10);
    t = t.replace(/[^a-z0-9]+/g, "-").replace(/^-+/, "").slice(0, 100).replace(/-+$/, "");
    return t.length >= 2 ? t : "target";
  }
  function watchCapability(targets) {   // "WATCH watchlist - a, b, c" within 280 characters (the rest as "+N more")
    var head = "WATCH watchlist - ", parts = [];
    for (var i = 0; i < targets.length; i++) {
      var more = targets.length - i - 1;
      if ((head + parts.concat([targets[i]]).join(", ") + (more ? " +" + more + " more" : "")).length > 280) break;
      parts.push(targets[i]);
    }
    var left = targets.length - parts.length;
    return head + parts.join(", ") + (left ? " +" + left + " more" : "");
  }
  var WATCH_POST_TIMEOUT_MS = 30000;
  function submitWatchOrPledge(kind, api, o) {
    if (!REQ_API_RE.test(String(api || "")) || typeof fetch !== "function") return Promise.reject(new Error("unavailable"));
    var body = kind === "pledge" ? {
      caller_agent: "pacta-web",
      request_type: "missing_check_surface", target_subject: "pledge-" + watchStub(o.target) + "-" + watchNonce(),
      requested_capability: ("PLEDGE pool check " + o.amount + " USDC - " + String(o.target).replace(/watch\s*list/gi, "watch list")).slice(0, 280),
      urgency_track: "active_due_diligence", contact_handle: o.email
    } : {
      caller_agent: "pacta-web",
      request_type: "mcp_or_api_feature", target_subject: "watch-" + watchStub(o.targets[0]) + "-" + watchNonce(),
      requested_capability: watchCapability(o.targets), urgency_track: "community_queue_free", contact_handle: o.email
    };
    // WATCH-TIMEOUT-03: a bounded request. Past WATCH_POST_TIMEOUT_MS the request is aborted and the caller gets {timeout: true}: the
    // form unlocks with its entries kept and says delivery could not be confirmed. Nothing is resent automatically (it may have landed).
    var ctl = typeof AbortController === "function" ? new AbortController() : null, tmr = null, late = false;
    var req = fetch(api, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body), signal: ctl ? ctl.signal : undefined }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        j = j || {};
        var two = r.status >= 200 && r.status < 300;
        if (two && contactSaved(j)) return { ok: true, status: r.status };
        return two || r.status === 503 ? { ok: false, status: r.status, notStored: true } : { ok: false, status: r.status };   // P3-CONTACT-03
      });
    });
    var deadline = new Promise(function (resolve) {
      tmr = setTimeout(function () {
        late = true;
        if (ctl) { try { ctl.abort(); } catch (e) { /* ignore */ } }
        resolve({ ok: false, status: 0, timeout: true });
      }, WATCH_POST_TIMEOUT_MS);
    });
    return Promise.race([req, deadline]).then(function (r) { clearTimeout(tmr); return r; }, function (e) {
      clearTimeout(tmr);
      if (late) return { ok: false, status: 0, timeout: true };
      throw e;
    });
  }
  // busy / status / receipt for one watch or pledge form ([data-w-submit] [data-w-lbl] [data-w-status])
  function watchFormUi(form, idle) {
    var btn = $("[data-w-submit]", form), lbl = $("[data-w-lbl]", form), spin = btn ? $(".spinner", btn) : null, st = $("[data-w-status]", form);
    var ui = {
      busy: function (on) {
        if (btn) { btn.disabled = on; if (on) btn.setAttribute("aria-busy", "true"); else btn.removeAttribute("aria-busy"); }
        if (spin) spin.hidden = !on;
        if (lbl) lbl.textContent = on ? "Sending…" : idle;
      },
      status: function (t) { if (st) { st.textContent = t || ""; st.hidden = !t; if (t) st.setAttribute("data-bad", ""); else st.removeAttribute("data-bad"); } },
      fail: function (r) {
        ui.busy(false);
        ui.status(r && r.timeout ? WATCH_TXT.timeout
          : r && (r.notStored || r.status === 503) ? WATCH_TXT.notStored     // the form, its chips and entries stay; no receipt
          : r && r.status === 429 ? "Too many requests. Wait a few minutes, then try again."
          : r && r.status ? "Could not send (HTTP " + r.status + "). Try again, or email pacta@dri.network."
          : "Network error. Try again, or email pacta@dri.network.");
      },
      done: function (doneEl, msgEl, text) {
        ui.busy(false);
        if (msgEl) msgEl.textContent = text;
        form.hidden = true;
        if (doneEl) { doneEl.hidden = false; if (doneEl.focus) { try { doneEl.focus(); } catch (e) { /* ignore */ } } }
      }
    };
    return ui;
  }
  function fieldErr(inp, m, text) {
    if (m) { m.textContent = text || ""; m.hidden = !text; }
    if (inp) { if (text) inp.setAttribute("aria-invalid", "true"); else inp.removeAttribute("aria-invalid"); }
  }
  // /watch/ Ask 1: 1..10 targets (catalog protocols, quick picks, ?protocol= / ?address=&chain=, a pasted 0x address) + an email
  function initWatch() {
    var form = $("#watch-form"); if (!form) return;
    var api = form.getAttribute("data-api") || "", ui = watchFormUi(form, "Watch by email");
    var chainSel = $("#watch-chain", form), emailIn = $("#watch-email", form), countEl = $("[data-watch-count]", form);
    var pErr = $("#watch-proto-err", form), eErr = $("#watch-email-err", form);
    var combo = initCombo(form, sync, {
      q: "#watch-q", list: "#watch-list", max: WATCH_MAX,
      onLimit: function () { fieldErr(combo.input, pErr, "You can watch up to 10 protocols. Remove one to add another."); },
      raw: function (t) { return CO_ADDR.test(t) ? addAddress(t, chainSel && chainSel.value === "base" ? "base" : "ethereum", false) || true : false; }
    });
    if (!combo.input) return;
    function addAddress(a, ch, anyChain) {   // an indexed contract selects its protocol; any other address is a <chain>:0x<40 hex> chip
      var low = a.toLowerCase();
      var hit = combo.items.filter(function (o) {
        return (" " + (o.getAttribute("data-q") || "") + " ").indexOf(" " + low + " ") >= 0 && (anyChain || o.getAttribute("data-chain") === ch);
      })[0];
      if (hit) return combo.select(hit.getAttribute("data-slug"));
      return combo.add(ch + ":" + short(low, 6, 4), ch + ":" + low);
    }
    function sync() {
      var vals = combo.values();
      if (countEl) countEl.textContent = "Selected: " + vals.length + " / " + WATCH_MAX;
      $$("[data-watch-pick]", form).forEach(function (b) {
        b.setAttribute("aria-pressed", String(vals.some(function (v) { return v.slug === b.getAttribute("data-slug"); })));
      });
      fieldErr(combo.input, pErr, "");
    }
    $$("[data-watch-pick]", form).forEach(function (b) {
      b.addEventListener("click", function () { combo.toggleSlug(b.getAttribute("data-slug")); });
    });
    try {   // ?protocol=a,b (up to 10 catalog slugs) and ?address=0x…&chain=ethereum|base (from /scan/, old /webhook/ links)
      var q = new URLSearchParams(window.location.search || ""), qc = String(q.get("chain") || "").toLowerCase(), qa = String(q.get("address") || "").trim();
      String(q.get("protocol") || "").split(",").slice(0, WATCH_MAX).forEach(function (sl) {
        sl = sl.trim().toLowerCase();
        if (/^[a-z0-9-]{2,80}$/.test(sl)) combo.toggleSlug(sl);
      });
      var known = qc === "base" || qc === "ethereum";
      if (known && chainSel) chainSel.value = qc;
      if (CO_ADDR.test(qa)) addAddress(qa, qc === "base" ? "base" : "ethereum", !known);
    } catch (e) { /* no prefill */ }
    sync();
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      ui.status("");
      var vals = combo.values(), email = watchEmail(emailIn && emailIn.value);
      var pBad = !vals.length ? "Pick at least one protocol to watch (up to 10)." : vals.length > WATCH_MAX ? "You can watch up to 10 protocols. Remove one to add another." : "";
      var eBad = email ? "" : WATCH_TXT.emailErr;
      fieldErr(combo.input, pErr, pBad); fieldErr(emailIn, eErr, eBad);
      if (pBad || eBad) { var f = eBad && !pBad ? emailIn : combo.input; if (f && f.focus) f.focus(); return; }
      ui.busy(true);
      submitWatchOrPledge("watch", api, { targets: vals.map(function (v) { return v.slug; }), email: email }).then(function (r) {
        if (r.ok) ui.done($("[data-watch-done]"), $("[data-watch-done-msg]"), WATCH_TXT.watchDone); else ui.fail(r);
      }, function () { ui.fail(null); });
    });
  }
  // /watch/ Ask 2: a pool pledge (protocol or contract, 25..500 USDC, an email); nothing is paid on the page
  function initPledge() {
    var form = $("#pledge-form"); if (!form) return;
    var api = form.getAttribute("data-api") || "", ui = watchFormUi(form, "Send pledge");
    var tIn = $("#pledge-target", form), aIn = $("#pledge-amount", form), eIn = $("#pledge-email", form);
    var tErr = $("#pledge-target-err", form), aErr = $("#pledge-amount-err", form), eErr = $("#pledge-email-err", form);
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      ui.status("");
      var t = String(tIn ? tIn.value : "").replace(/\s+/g, " ").trim(), aRaw = String(aIn ? aIn.value : "").trim(), amt = Number(aRaw);
      var email = watchEmail(eIn && eIn.value);
      var tBad = t.length < 2 || t.length > 100 ? "Enter a protocol name or a 0x contract address (2 to 100 characters)."
        : PLEDGE_BAD_RE.test(t) || (/^0x[0-9a-f]*$/i.test(t) && !CO_ADDR.test(t))
          ? "Enter a protocol name or a full 0x contract address only (no email, @handle, login link or key)." : "";
      var aBad = !/^\d{1,3}$/.test(aRaw) ? "Enter a whole amount from 25 to 500 USDC."
        : amt < 25 ? "The smallest pledge is 25 USDC." : amt > 500 ? "The largest pledge is 500 USDC (the pool limit)." : "";
      var eBad = email ? "" : WATCH_TXT.pledgeEmailErr;
      fieldErr(tIn, tErr, tBad); fieldErr(aIn, aErr, aBad); fieldErr(eIn, eErr, eBad);
      if (tBad || aBad || eBad) { var f = tBad ? tIn : aBad ? aIn : eIn; if (f && f.focus) f.focus(); return; }
      ui.busy(true);
      submitWatchOrPledge("pledge", api, { target: t, amount: String(amt), email: email }).then(function (r) {
        if (r.ok) ui.done($("[data-pledge-done]"), $("[data-pledge-done-msg]"), WATCH_TXT.pledgeDone); else ui.fail(r);
      }, function () { ui.fail(null); });
    });
  }
  // /webhook/ (folded into /watch/): forward with the query and hash kept (a closed target, never page data)
  function initRedirectWatch() {
    var t = document.body && document.body.getAttribute("data-redirect-watch");
    if (t !== "../watch/") return;
    try { location.replace(t + (location.search || "") + (location.hash || "")); } catch (e) { /* the meta refresh and the link stay */ }
  }
  // /scan/: every result in #pf-out (a contract check, the pinned-record fallback, a wallet / Safe scan) ends with the same email prompt.
  // targets: up to 10 catalog slugs, or one <chain>:0x<40 hex>; names: what is watched, in words.
  var scanWatchSeq = 0;
  function scanWatchCard(targets, names) {
    var box = $(".pf"), api = ((box && box.getAttribute("data-api")) || "https://api.pacta.wtf").replace(/\/+$/, "") + "/v1/requests";
    var id = "pfw-" + (++scanWatchSeq), isAddr = targets.length === 1 && /^(?:ethereum|base):0x[0-9a-f]{40}$/.test(targets[0]);
    var more = isAddr ? "?chain=" + targets[0].split(":")[0] + "&address=" + targets[0].split(":")[1] : "?protocol=" + targets.join(",");
    var emailIn = el("input", { id: id + "-email", name: "email", type: "email", maxlength: "120", placeholder: "you@company.org", autocomplete: "email",
      "aria-label": "Email for watch alerts", "aria-describedby": id + "-privacy " + id + "-err" });
    var errEl = el("p", { "class": "form-message", id: id + "-err", "data-slot": "form-message", hidden: "" });
    var btn = el("button", { type: "submit", "data-slot": "button", "data-variant": "default", "data-size": "default", "data-w-submit": "" },
      [el("span", { "class": "spinner", "aria-hidden": "true", hidden: "" }), el("span", { "data-w-lbl": "", text: "Watch by email" })]);
    var form = el("form", { "class": "pfw-form", novalidate: "", autocomplete: "off" }, [
      el("div", { "class": "pfw-row" }, [emailIn, btn]), errEl,
      el("p", { "class": "pfw-privacy", id: id + "-privacy", text: WATCH_TXT.privacy }),
      el("p", { "class": "req-status", role: "status", "aria-live": "polite", "data-w-status": "", hidden: "" })]);
    var doneMsg = el("p", { "data-w-done-msg": "" });
    var done = el("div", { "class": "wp-done", "data-w-done": "", hidden: "", tabindex: "-1" },
      [el("span", { "data-slot": "badge", "data-variant": "success", text: WATCH_TXT.badge }), doneMsg]);
    var ui = watchFormUi(form, "Watch by email");
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      ui.status("");
      var email = watchEmail(emailIn.value);
      fieldErr(emailIn, errEl, email ? "" : WATCH_TXT.emailErr);
      if (!email) { if (emailIn.focus) emailIn.focus(); return; }
      ui.busy(true);
      submitWatchOrPledge("watch", api, { targets: targets, email: email }).then(function (r) {
        if (r.ok) ui.done(done, doneMsg, WATCH_TXT.watchDone); else ui.fail(r);
      }, function () { ui.fail(null); });
    });
    var what = names.length > 3 ? names.slice(0, 3).join(", ") + " and " + (names.length - 3) + " more" : names.join(", ");
    return el("div", { "class": "pf-watch-inline", "data-slot": "card", "data-scan-inline-watch": "", "data-watch-targets": targets.join(",") }, [
      el("h3", { "class": "pfw-h", text: WATCH_TXT.heading }),
      el("p", { "class": "pfw-what", "data-scan-watch-what": "", text: "We will watch: " + what + "." }),
      el("p", { "class": "pfw-promise", text: WATCH_TXT.promise }),
      form, done,
      el("p", { "class": "pfw-more" }, [arrowLink({ href: "../watch/" + more, "data-cta": "scan_watch_more" }, "Pick up to 10 protocols or fund a check on /watch/")])
    ]);
  }
  function scanWatchFor(out) { return !!(out && out.id === "pf-out" && $(".pf[data-wallet-scanner]")); }
  function scanWatchContract(out, card, chain, address, m) {   // the indexed protocol when the catalog matched it, else <chain>:0x<40 hex>
    if (!scanWatchFor(out)) return;
    var slug = m && typeof m === "object" ? String(m.slug || (/\/protocols\/([a-z0-9-]+)\/$/.exec(String(m.url || "")) || [])[1] || "") : "";
    if (/^[a-z0-9-]{2,80}$/.test(slug)) { card.appendChild(scanWatchCard([slug], [String(m.name || slug)])); return; }
    var a = String(address || "");
    if (ADDR_RE.test(a)) {
      var ch = chain === "base" ? "base" : "ethereum";
      card.appendChild(scanWatchCard([ch + ":" + a.toLowerCase()], [(ch === "base" ? "Base" : "Ethereum") + " contract " + short(a, 6, 4)]));
    }
  }
  function scanWatchWallet(out, card, r, pos, chain) {   // up to 10 held indexed protocols, else the wallet / Safe itself
    if (!scanWatchFor(out)) return;
    var seen = {}, slugs = [], names = [];
    (pos || []).forEach(function (p) {
      var sl = String(p && p.slug || "");
      if (slugs.length < WATCH_MAX && /^[a-z0-9-]{2,80}$/.test(sl) && !seen[sl]) { seen[sl] = 1; slugs.push(sl); names.push(String(p.protocolName || sl)); }
    });
    if (slugs.length) { card.appendChild(scanWatchCard(slugs, names)); return; }
    var w = String(r && r.wallet || "");
    if (ADDR_RE.test(w)) card.appendChild(scanWatchCard([chain + ":" + w.toLowerCase()], [(chain === "base" ? "Base" : "Ethereum") + " address " + short(w, 6, 4)]));
  }

  function syncScanUpgradeTarget(chOverride, addrOverride) {
    var pfChain = $("#pf-chain"), pfAddr = $("#pf-address"), pill = $("#co-sync-pill"), sealLink = $("#scan-to-seal");
    var guardLink = $("#scan-to-guard"), x402Cmd = $("#scan-x402-cmd");
    var ch = (chOverride || (pfChain && pfChain.value) || "ethereum") === "base" ? "base" : "ethereum";
    var a = String(addrOverride || (pfAddr && pfAddr.value) || "").trim();
    if (pill) {
      var pName = pfSelectedMeta && String(pfSelectedMeta.address || "").toLowerCase() === a.toLowerCase() ? pfSelectedMeta.name + " · " : "";
      pill.textContent = ADDR_RE.test(a)
        ? "Target synced: " + pName + (ch === "base" ? "Base" : "Ethereum") + " · " + short(a, 6, 4)
        : "Target: paste any 0x… wallet, Safe or contract in the scanner above";
    }
    if (sealLink) {
      // the re-check after a fix is free: the scan bar opens the free track (with the scanned target)
      sealLink.setAttribute("href", ADDR_RE.test(a) ? "../request/?tier=community&chain=" + ch + "&address=" + a : "../request/?tier=community");
    }
    if (guardLink) {
      guardLink.setAttribute("href", ADDR_RE.test(a) ? "../watch/?chain=" + ch + "&address=" + a : "../watch/");
    }
    if (x402Cmd) {
      var box = $(".pf"), apiBase = (box && box.getAttribute("data-api")) || "https://api.pacta.wtf";
      var targetStr = ADDR_RE.test(a) ? a : "0x\u2026";
      x402Cmd.textContent = 'curl -s -X POST ' + apiBase + '/v1/x402/wallet-exposure -H "Content-Type: application/json" -d \'{"address":"' + targetStr + '","chain":"all"}\'';
    }
    var wpTarget = $("#watch-pilot-target");
    if (wpTarget && ADDR_RE.test(a)) {
      var pSlug = pfSelectedMeta && String(pfSelectedMeta.address || "").toLowerCase() === a.toLowerCase() ? pfSelectedMeta.slug : "";
      wpTarget.value = pSlug || (ch + ":" + a);
    }
  }

  function notifyScanCheckComplete(chain, address) {
    var up = $("#scan-upgrade"), revBtn = $("#scan-reveal-btn");
    if (!up) return;
    up.hidden = false;
    up.setAttribute("data-scan-revealed", "after-check");
    if (revBtn) revBtn.setAttribute("aria-expanded", "true");
    syncScanUpgradeTarget(chain, address);
  }

  function initScanFunnel() {
    var up = $("#scan-upgrade"), coCard = $("#co-card"), revBtn = $("#scan-reveal-btn"), openBtn = $("#scan-open-co");
    var pfChain = $("#pf-chain"), pfAddr = $("#pf-address");
    var q = {};
    try {
      var sp = new URLSearchParams(window.location.search || "");
      sp.forEach(function (v, k) { q[k] = v; });
    } catch (e) { /* ignore */ }
    // /seal/?protocol=...: the free re-check and dossier buttons carry the protocol into /request/
    var pf = readPrefill(window.location.search || "");
    if (pf.protocol) {
      var freeBtn = $("[data-seal-community-link]"), dosBtn = $("[data-seal-dossier-link]");
      if (freeBtn) freeBtn.setAttribute("href", "../request/?tier=community&protocol=" + encodeURIComponent(pf.protocol));
      if (dosBtn) dosBtn.setAttribute("href", "../request/?tier=clearance&protocol=" + encodeURIComponent(pf.protocol));
    }
    // On /seal/?chain=...&address=... (forwarded from /scan/), pre-fill #co-chain and #co-target if not ?protocol=...
    if (!up && !q.protocol && ADDR_RE.test(String(q.address || ""))) {
      var sealCh = $("#co-chain"), sealT = $("#co-target");
      if (sealCh && (q.chain === "base" || q.chain === "ethereum")) sealCh.value = q.chain;
      if (sealT && !sealT.value) { sealT.value = q.address; sealT.setAttribute("value", q.address); }
      return;
    }
    if (!up) return;
    if (pfChain) pfChain.addEventListener("change", function () { syncScanUpgradeTarget(); });
    if (pfAddr) pfAddr.addEventListener("input", function () { syncScanUpgradeTarget(); });
    syncScanUpgradeTarget();
    function openCheckout() {
      up.hidden = false;
      if (coCard) coCard.hidden = false;
      if (revBtn) revBtn.setAttribute("aria-expanded", "true");
      if (openBtn) openBtn.setAttribute("aria-expanded", "true");
      syncScanUpgradeTarget();
    }
    if (revBtn) {
      revBtn.addEventListener("click", function () {
        up.hidden = false;
        up.setAttribute("data-scan-revealed", "manual-toggle");
        revBtn.setAttribute("aria-expanded", "true");
        syncScanUpgradeTarget();
        if (up.scrollIntoView) { try { up.scrollIntoView({ behavior: "smooth", block: "start" }); } catch (e) { /* ignore */ } }
      });
    }
    if (openBtn) {
      openBtn.addEventListener("click", function () {
        openCheckout();
        if (coCard && coCard.scrollIntoView) { try { coCard.scrollIntoView({ behavior: "smooth", block: "nearest" }); } catch (e) { /* ignore */ } }
      });
    }
    if (q.unlock === "1" || q.unlock === "true" || q.tier === "wallet-9") {
      openCheckout();
    }
    function hashOpen() {
      if (String(window.location.hash || "") !== "#checkout") return;
      openCheckout();
      var tgt = coCard || up;
      if (tgt && tgt.scrollIntoView) { try { tgt.scrollIntoView({ block: "start" }); } catch (e) { /* ignore */ } }
    }
    hashOpen();
    if (typeof window.addEventListener === "function") window.addEventListener("hashchange", hashOpen);
    pinCheckout();
    // MV10-05: the whole /scan/ section carries id="checkout", so the browser's own fragment scroll, scroll restoration on reload,
    // web fonts and the prefilled free check rendering above the card can all land after hashOpen(). A #checkout entry (direct,
    // reload, prefilled, the Home $9 CTA) therefore keeps #co-card in view while the page settles: re-applied after two frames,
    // on load, when fonts are ready and on layout changes, and dropped at the first wheel, touch, key or pointer input or after 5 s.
    function pinCheckout() {
      if (String(window.location.hash || "") !== "#checkout" || !coCard || typeof window.addEventListener !== "function") return;
      try { if (window.history && "scrollRestoration" in window.history) window.history.scrollRestoration = "manual"; } catch (e) { /* ignore */ }
      var stop = false, t0 = Date.now(), ro = null;
      var quit = function () { stop = true; if (ro) { try { ro.disconnect(); } catch (e) { /* ignore */ } } };
      ["wheel", "touchstart", "keydown", "pointerdown"].forEach(function (ev) { window.addEventListener(ev, quit, { passive: true, once: true }); });
      var again = function () {
        if (stop || Date.now() - t0 > 5000 || String(window.location.hash || "") !== "#checkout" || coCard.hidden || !coCard.getBoundingClientRect) return;
        var top = coCard.getBoundingClientRect().top;
        if (top < 0 || top > 300) { try { coCard.scrollIntoView({ block: "start" }); } catch (e) { /* ignore */ } }
      };
      if (typeof window.requestAnimationFrame === "function") window.requestAnimationFrame(function () { window.requestAnimationFrame(again); });
      window.addEventListener("load", function () { again(); setTimeout(again, 60); setTimeout(again, 400); setTimeout(again, 1200); });
      try { if (document.fonts && document.fonts.ready) document.fonts.ready.then(again, function () { /* ignore */ }); } catch (e) { /* ignore */ }
      if (typeof ResizeObserver === "function") {
        try { ro = new ResizeObserver(again); ro.observe(document.body); setTimeout(quit, 5000); } catch (e) { ro = null; }
      }
    }
  }

  // ---- /check/: "Who controls this contract?" (single page; reads the chain from the visitor's browser) ----
  // Two independent public RPCs per chain; every read is pinned to one block whose hash both providers agree on. A read that
  // times out or errors shows "could not read (<reason>)"; a read the two providers answer differently shows "providers disagree,
  // could not read". Nothing is guessed, rated or scored: the result lists chain facts with the block they were read at.
  var CK_RPCS = { ethereum: ["https://ethereum-rpc.publicnode.com", "https://eth.drpc.org"],
    base: ["https://mainnet.base.org", "https://base-rpc.publicnode.com"] };
  var CK_CHAIN = { ethereum: "Ethereum", base: "Base" };
  var CK_DISAGREE = "providers disagree, could not read";
  var CK_ABSENT = "not exposed on this contract (or reverted)";
  var CK_ND = "not determined";
  var CK_NO_ROLES = "uses role-based AccessControl; role holders could not be read without event logs";
  var CK_NO_MINT = "no standard mint getter or selector detected; custom mint logic not ruled out";
  var CK_TIMEOUT_MS = 8000, CK_LIMIT = 10, CK_WINDOW_MS = 60000, CK_INFLIGHT = 4, CK_MAX_CONTROLLERS = 12, CK_MAX_MEMBERS = 5;
  var CK_ADDR_RE = /^0x[0-9a-fA-F]{40}$/;
  var CK_ZERO = "0x0000000000000000000000000000000000000000";
  var CK_SLOTS = [
    ["impl1967", "0x360894a13ba1a3210667c828492db98dca3e2076cc3735a920a3ca505d382bbc", "EIP-1967 implementation slot"],
    ["admin1967", "0xb53127684a568b3173ae13b9f8a6016e243e63b6e8ee1178d6a717850b5d6103", "EIP-1967 admin slot"],
    ["beacon1967", "0xa3f0ad74e5423aebfd80d3ef4346578335a9a72aeaee59ff6cb3582b35133d50", "EIP-1967 beacon slot"],
    ["proxiable1822", "0xc5f16f0fcc639fa48a6947836d9850f504798523bf8c9a3a87d5876cf622bcf7", "EIP-1822 PROXIABLE slot"],
    ["implZos", "0x7050c9e0f4ca769c69bd3a8ef740bc37934f8e2c036e5a723fd8ee048ed3f8c3", "ZeppelinOS implementation slot"],
    ["adminZos", "0x10d6a54a4754c8869d6886b5f5d7fbfa5b4522237ea5c60d11bc4e7a1ff9390b", "ZeppelinOS admin slot"]];
  var CK_GUARD_SLOT = "0x4a204f620c8c5ccdca3fd54d003badd85ba500436a431f0cbda4f558c93c34c8";
  var CK_ROLE = { admin: "0x0000000000000000000000000000000000000000000000000000000000000000",
    pauser: "0x65d7a28e3265b37a6474929f336521b332c1681b933f6cb9f3376673440d862a",
    minter: "0x9f2df0fed2c77648de5860a4cc508cd0818c85b8b8a1ab4ceeef8d981c8956a6",
    proposer: "0xb09aa5aeb3702cfd50b6b62bc4532604938f21248a27a1d5ca736082b6819cc1",
    executor: "0xd8aa0f3194971a2a116679f7c2090f6939c8d4e01a2a8d7e41d55e5351469e63" };
  var CK_ROLE_NAME = { admin: "DEFAULT_ADMIN_ROLE", pauser: "PAUSER_ROLE", minter: "MINTER_ROLE", proposer: "PROPOSER_ROLE", executor: "EXECUTOR_ROLE" };
  // [key, signature (for cast), 4-byte selector]
  var CK_GET = [
    ["owner", "owner()(address)", "0x8da5cb5b"], ["admin", "admin()(address)", "0xf851a440"], ["authority", "authority()(address)", "0xbf7e214f"],
    ["governance", "governance()(address)", "0x5aa6e675"], ["governor", "governor()(address)", "0x0c340a24"], ["timelock", "timelock()(address)", "0xd33219b4"],
    ["pendingAdmin", "pendingAdmin()(address)", "0x26782247"], ["comptrollerImplementation", "comptrollerImplementation()(address)", "0xbb82aa5e"],
    ["defaultAdmin", "defaultAdmin()(address)", "0x84ef8ffc"], ["defaultAdminDelay", "defaultAdminDelay()(uint48)", "0xcc8463c8"],
    ["paused", "paused()(bool)", "0x5c975abb"], ["pauser", "pauser()(address)", "0x9fd0506d"],
    ["totalSupply", "totalSupply()(uint256)", "0x18160ddd"], ["decimals", "decimals()(uint8)", "0x313ce567"], ["symbol", "symbol()(string)", "0x95d89b41"],
    ["cap", "cap()(uint256)", "0x355274ea"], ["maxSupply", "maxSupply()(uint256)", "0xd5abeb01"],
    ["minter", "minter()(address)", "0x07546172"], ["masterMinter", "masterMinter()(address)", "0x35d99f35"]];
  // probes run on the target and on every controller contract (Safe quorum, legacy multisig, timelock delay)
  var CK_CTRL = [
    ["getThreshold", "getThreshold()(uint256)", "0xe75235b8"], ["getOwners", "getOwners()(address[])", "0xa0e67e2b"],
    ["required", "required()(uint256)", "0xdc8452cd"], ["getMinDelay", "getMinDelay()(uint256)", "0xf27a0c92"],
    ["isOperation", "isOperation(bytes32)(bool) 0x0000000000000000000000000000000000000000000000000000000000000000",
      "0x31d507500000000000000000000000000000000000000000000000000000000000000000"],
    ["delay", "delay()(uint256)", "0x6a42b8f8"], ["owner", "owner()(address)", "0x8da5cb5b"], ["implementation", "implementation()(address)", "0x5c60da1b"]];
  var CK_PUSH4 = [["mint(address,uint256)", "40c10f19", "mint"], ["mint(uint256)", "a0712d68", "mint"], ["issue(uint256)", "cc872b66", "mint"],
    ["pause()", "8456cb59", "pause"], ["grantRole(bytes32,address)", "2f2ff15d", "roles"]];

  function ckErr(reason, rpcLevel) { var e = new Error(reason); e.ckReason = reason; e.ckRpc = !!rpcLevel; return e; }
  var CK_INVALID = "invalid response";
  // a JSON-RPC error object -> an error that keeps its code and message (the message is never displayed: provider text)
  function ckRpcErr(je) {
    var code = je && typeof je.code === "number" && isFinite(je.code) ? je.code : null, msg = je && typeof je.message === "string" ? je.message : "";
    var limited = code === -32005 || /rate.?limit|too many requests|quota|capacity|throttl/i.test(msg);
    var e = ckErr(limited ? "RPC rate limit" : "RPC error" + (code !== null ? " " + code : ""), true);
    e.ckCode = code; e.ckMsg = msg.slice(0, 200);
    return e;
  }
  // the only error that may move the pin from "finalized" to "latest": a provider that positively says the tag is not supported
  // Missing block data ("not found", "unknown block number", "header not found") is a read failure, never a reason for "latest".
  function ckTagUnsupported(e) {
    if (!e || !e.ckRpc || e.ckCode === null || e.ckCode === undefined) return false;
    if (!(e.ckCode === -32602 || e.ckCode === -32601 || e.ckCode === -32000 || e.ckCode === -32001)) return false;
    var m = String(e.ckMsg || "");
    if (/not found|missing|header|block ?number|unavailable|not available|not ready|pruned|rate.?limit|too many|quota|capacity|internal|timeout|busy/i.test(m)) return false;
    var tagRejected = /\b(?:invalid|unsupported|unknown|unrecogni[sz]ed|not supported|bad)\b[\s\S]{0,24}\bblock ?tag\b|\bblock ?tag\b[\s\S]{0,24}\b(?:invalid|unsupported|unknown|unrecogni[sz]ed|not supported)\b/i.test(m);
    var finalizedRejected = /finali[sz]ed/i.test(m) && /\b(?:invalid argument|invalid params?|invalid|unsupported|unknown|unrecogni[sz]ed|not supported|cannot unmarshal)\b/i.test(m);
    return tagRejected || finalizedRejected;
  }
  function ckWhy(e) { var r = e && e.ckReason ? e.ckReason : "unexpected response"; return r === CK_DISAGREE ? CK_DISAGREE : "could not read (" + r + ")"; }
  // at most CK_INFLIGHT requests in flight per provider, so a check never bursts a public endpoint
  var ckQueues = {};
  function ckSlot(url, job) {
    var q = ckQueues[url] || (ckQueues[url] = { n: 0, wait: [] });
    return new Promise(function (resolve, reject) {
      function go() {
        q.n++;
        job().then(function (v) { done(); resolve(v); }, function (e) { done(); reject(e); });
      }
      function done() { q.n--; var nx = q.wait.shift(); if (nx) nx(); }
      if (q.n < CK_INFLIGHT) go(); else q.wait.push(go);
    });
  }
  // one JSON-RPC request to one provider, bounded by CK_TIMEOUT_MS; any error is reported, never replaced by a value
  function ckPost(url, method, params) {
    return ckSlot(url, function () {
      return new Promise(function (resolve, reject) {
        var ctl = typeof AbortController === "function" ? new AbortController() : null, over = false;
        var opts = { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: method, params: params }) };
        if (ctl) opts.signal = ctl.signal;
        var timer = setTimeout(function () {
          over = true; if (ctl) { try { ctl.abort(); } catch (e) { /* ignore */ } } reject(ckErr("RPC timeout"));
        }, CK_TIMEOUT_MS);
        var stop = function () { try { clearTimeout(timer); } catch (e) { /* ignore */ } };
        fetch(url, opts).then(function (res) {
          if (!res || (typeof res.status === "number" && res.status !== 200)) throw ckErr(res && res.status === 429 ? "RPC rate limit" : "RPC HTTP " + (res && res.status));
          return res.json();
        }).then(function (j) {
          if (j && typeof j === "object" && j.error) throw ckRpcErr(j.error);
          if (!j || typeof j !== "object" || !Object.prototype.hasOwnProperty.call(j, "result")) throw ckErr(CK_INVALID);
          stop(); if (!over) resolve(j.result);
        }).catch(function (e) {
          stop(); if (!over) reject(e && e.ckReason ? e : ckErr(e && e.name === "AbortError" ? "RPC timeout" : "RPC unreachable"));
        });
      });
    });
  }
  function ckCanon(v) { return typeof v === "string" ? "s:" + v.toLowerCase() : "j:" + String(JSON.stringify(v === undefined ? null : v)); }
  // result shapes: a malformed answer is "could not read (invalid response)", never an empty or absent value
  var CK_VALID = {
    eth_getCode: function (r) { return typeof r === "string" && /^0x(?:[0-9a-fA-F]{2})*$/.test(r); },
    eth_getStorageAt: function (r) { return typeof r === "string" && /^0x[0-9a-fA-F]{64}$/.test(r); },
    eth_call: function (r) { return typeof r === "string" && /^0x(?:[0-9a-fA-F]{2})*$/.test(r); }
  };
  // the same request to both providers of the chain: both must answer validly, and answer the same
  function ckDual(chain, method, params) {
    var valid = CK_VALID[method] || function () { return true; };
    return Promise.all(CK_RPCS[chain].map(function (u) {
      return ckPost(u, method, params).then(function (r) { return { ok: true, r: r }; }, function (e) { return { ok: false, e: e }; });
    })).then(function (x) {
      if (!x[0].ok) throw x[0].e;
      if (!x[1].ok) throw x[1].e;
      // two different results are a disagreement, even when one of them is malformed; an identical malformed result is invalid
      if (ckCanon(x[0].r) !== ckCanon(x[1].r)) throw ckErr(CK_DISAGREE);
      if (!valid(x[0].r)) throw ckErr(CK_INVALID);
      return x[0].r;
    });
  }
  // a block quantity: canonical hex (no leading zeros), a safe integer
  function ckQty(q) {
    if (typeof q !== "string" || !/^0x(?:0|[1-9a-fA-F][0-9a-fA-F]{0,13})$/.test(q)) return null;
    var n = parseInt(q, 16);
    return n <= 9007199254740991 ? n : null;
  }
  // two block answers: one valid and one not (or two different invalid ones) is a disagreement; the same invalid answer from both
  // is "no block" (null) or "invalid response"
  function ckBlockPair(a, b) {
    var va = ckBlockOk(a), vb = ckBlockOk(b);
    if (va && vb) return;
    if (va !== vb || ckCanon(a) !== ckCanon(b)) throw ckErr(CK_DISAGREE);
    throw ckErr(a === null || a === undefined ? "RPC returned no block" : CK_INVALID);
  }
  function ckBlockOk(b) { return !!b && typeof b === "object" && ckQty(b.number) !== null && typeof b.hash === "string" && /^0x[0-9a-fA-F]{64}$/.test(b.hash); }
  // pin: the "finalized" block (or "latest", labelled, only when a provider does not serve the finalized tag), at the lower of the
  // two providers' heights, with the block hash equal on both
  function ckPin(chain) {
    var urls = CK_RPCS[chain];
    function tagged(tag) {
      return Promise.all(urls.map(function (u) {
        return ckPost(u, "eth_getBlockByNumber", [tag, false]).then(function (b) { return { ok: true, b: b }; }, function (e) { return { ok: false, e: e }; });
      }));
    }
    return tagged("finalized").then(function (x) {
      var bad = x.filter(function (y) { return !y.ok; });
      // "latest" only when every failing provider positively says the finalized tag is unsupported; any other error fails closed
      var other = bad.filter(function (y) { return !ckTagUnsupported(y.e); });
      if (other.length) throw other[0].e;
      if (bad.length) return tagged("latest").then(function (z) { return { tag: "latest", x: z }; });
      return { tag: "finalized", x: x };
    }).then(function (t) {
      t.x.forEach(function (y) { if (!y.ok) throw y.e; });
      ckBlockPair(t.x[0].b, t.x[1].b);
      var nA = ckQty(t.x[0].b.number), nB = ckQty(t.x[1].b.number), n = Math.min(nA, nB), hex = "0x" + n.toString(16);
      var same = nA === nB ? Promise.resolve(t.x.map(function (y) { return y.b; }))
        : Promise.all(urls.map(function (u) { return ckPost(u, "eth_getBlockByNumber", [hex, false]); }));
      return same.then(function (bs) {
        ckBlockPair(bs[0], bs[1]);
        var b0 = ckQty(bs[0].number), b1 = ckQty(bs[1].number);
        // the hash is used only for the requested height, and only when both providers return that height with the same hash
        if (b0 !== b1) throw ckErr(CK_DISAGREE);
        if (b0 !== n) throw ckErr("RPC block number mismatch");
        if (bs[0].hash.toLowerCase() !== bs[1].hash.toLowerCase()) throw ckErr(CK_DISAGREE);
        return { n: n, hex: hex, hash: bs[0].hash.toLowerCase(), tag: t.tag };
      });
    });
  }
  function ckSettle(p) { return p.then(function (v) { return { ok: true, v: v }; }, function (e) { return { ok: false, why: ckWhy(e) }; }); }
  function ckWord(h, i) { return h.slice(i * 64, (i + 1) * 64); }
  function ckHex(hex) {   // 0x + whole bytes of hex -> lower-case body, else null
    return typeof hex === "string" && /^0x(?:[0-9a-fA-F]{2})*$/.test(hex) ? hex.slice(2).toLowerCase() : null;
  }
  function ckAddrOf(hex) {   // a left-padded 20-byte word -> lower-case 0x address; non-zero padding is malformed (null)
    var h = ckHex(hex);
    if (h === null || h.length < 64) return null;
    var w = ckWord(h, 0);
    return /^0{24}[0-9a-f]{40}$/.test(w) ? "0x" + w.slice(24) : null;
  }
  function ckUint(hex) {
    var h = ckHex(hex);
    if (h === null || h.length < 64) return null;
    return typeof BigInt === "function" ? BigInt("0x" + ckWord(h, 0)) : null;
  }
  function ckBool(hex) {
    var u = ckUint(hex);
    return u === null ? null : (u === BigInt(0) ? false : u === BigInt(1) ? true : null);
  }
  function ckStr(hex) {   // ABI string, or a bytes32 symbol (older tokens); null when the ABI encoding is malformed
    var h = ckHex(hex), b = "";
    if (h === null) return null;
    if (h.length === 64) b = h.replace(/(?:00)+$/, "");
    else if (h.length >= 128) {
      // canonical ABI only: offset 0x20, exact length, zero right padding
      if (ckWord(h, 0) !== "0000000000000000000000000000000000000000000000000000000000000020") return null;
      var l = ckUint("0x" + h.slice(64, 128)), len = l !== null && l <= BigInt(h.length / 2) ? Number(l) * 2 : -1;
      if (len < 0 || len > 128) return null;
      var padded = Math.ceil(len / 64) * 64;
      if (h.length !== 128 + padded || !/^0*$/.test(h.slice(128 + len, 128 + padded))) return null;
      b = h.slice(128, 128 + len);
    } else return null;
    // well-formed but not printable ASCII (e.g. a UTF-8 symbol): shown as no symbol rather than as unreadable
    var s = "";
    for (var i = 0; i < b.length; i += 2) { var c = parseInt(b.slice(i, i + 2), 16); if (c < 32 || c > 126) return ""; s += String.fromCharCode(c); }
    return s;
  }
  // strict ABI decoding for /check/ (the shared decoders used by other pages stay as they are): offsets in bounds and
  // 32-byte aligned, success a canonical bool, lengths bounded; any violation -> null ("could not read (invalid response)")
  function ckIdx(h, at) {   // a uint256 word at hex position at, used as a byte offset / length -> hex chars, or -1
    if (at < 0 || at + 64 > h.length) return -1;
    var v = ckUint("0x" + h.slice(at, at + 64));
    return v !== null && v <= BigInt(h.length / 2) ? Number(v) * 2 : -1;
  }
  function ckAgg3(raw, want) {
    var h = ckHex(raw);
    if (h === null || h.length < 128) return null;
    var arr = ckIdx(h, 0);
    if (arr !== 64) return null;   // canonical: the array starts right after its 0x20 offset word
    var cnt = ckUint("0x" + h.slice(arr, arr + 64)), base = arr + 64;
    if (cnt === null || cnt !== BigInt(want) || base + want * 64 > h.length) return null;
    var out = [], next = want * 64;   // canonical ABI: tuples follow the heads back to back, each bytes field at offset 0x40
    for (var i = 0; i < want; i++) {
      var rel = ckIdx(h, base + i * 64), t = base + rel;
      if (rel !== next || t + 192 > h.length) return null;
      var sw = h.slice(t, t + 64);
      if (!/^0{63}[01]$/.test(sw)) return null;
      if (ckIdx(h, t + 64) !== 128) return null;
      var d = t + 128, dl = ckIdx(h, d), padded = Math.ceil(dl / 64) * 64;
      if (dl < 0 || d + 64 + padded > h.length || !/^0*$/.test(h.slice(d + 64 + dl, d + 64 + padded))) return null;   // zero right padding only
      out.push({ success: sw.slice(-1) === "1", returnData: "0x" + h.slice(d + 64, d + 64 + dl) });
      next = rel + 192 + padded;
    }
    return base + next === h.length ? out : null;
  }
  function ckOwnersOf(raw) {   // getOwners() -> lower-case addresses, else null (malformed)
    var h = ckHex(raw);
    if (h === null || h.length < 128) return null;
    var off = ckIdx(h, 0);
    if (off !== 64 || off + 64 > h.length) return null;
    var n = ckUint("0x" + h.slice(off, off + 64));
    if (n === null || n < BigInt(1) || n > BigInt(100) || off + 64 + Number(n) * 64 !== h.length) return null;
    var owners = [];
    for (var i = 0; i < Number(n); i++) {
      var w = h.slice(off + 64 + i * 64, off + 128 + i * 64);
      if (!/^0{24}[0-9a-f]{40}$/.test(w)) return null;
      owners.push("0x" + w.slice(24));
    }
    return owners;
  }
  // Multicall3.aggregate3 at the pinned block: each probe yields {ok, data} (allowFailure: a revert never fails the batch)
  function ckMulti(chain, pin, calls) {
    if (!calls.length) return Promise.resolve([]);
    var data = encodeAggregate3(calls.map(function (c) { return { target: c.to, allowFailure: true, callData: c.data }; }));
    return ckSettle(ckDual(chain, "eth_call", [{ to: MULTICALL3_ADDR, data: data }, pin.hex])).then(function (r) {
      if (!r.ok) return calls.map(function () { return { ok: false, why: r.why }; });
      var out = r.v === "0x" ? null : ckAgg3(r.v, calls.length);
      if (!out) return calls.map(function () { return { ok: false, why: "could not read (" + (r.v === "0x" ? "Multicall3 returned no data" : CK_INVALID) + ")" }; });
      return out.map(function (o) { return { ok: true, success: o.success, data: o.returnData }; });
    });
  }
  function ckCode(chain, pin, a) { return ckSettle(ckDual(chain, "eth_getCode", [a, pin.hex])); }
  function ckStorage(chain, pin, a, slot) { return ckSettle(ckDual(chain, "eth_getStorageAt", [a, slot, pin.hex])); }
  // PUSH4 <selector> in the runtime bytecode (opcode walk, so PUSH data is never read as opcodes)
  function ckPush4(code) {
    var h = String(code || "").replace(/^0x/, "").toLowerCase(), found = {};
    for (var i = 0; i < h.length;) {
      var op = parseInt(h.slice(i, i + 2), 16);
      if (op === 0x63) found[h.slice(i + 2, i + 10)] = true;
      i += 2 + (op >= 0x60 && op <= 0x7f ? (op - 0x5f) * 2 : 0);
    }
    return CK_PUSH4.filter(function (s) { return found[s[1]]; });
  }
  function ckCodeKind(code) {   // code is validated (0x + whole bytes) by ckDual before it gets here
    var h = String(code).toLowerCase();
    if (h === "0x") return { kind: "none" };
    if (/^0xef0100[0-9a-f]{40}$/.test(h)) return { kind: "7702", to: "0x" + h.slice(8) };
    return { kind: "contract", bytes: (h.length - 2) / 2 };
  }
  // one Multicall3 batch of the controller probes over many addresses; returns {addr: {key: {ok, success, data}}}
  function ckProbe(chain, pin, addrs, list) {
    var calls = [];
    addrs.forEach(function (a) { list.forEach(function (g) { calls.push({ a: a, k: g[0], to: a, data: g[2] }); }); });
    return ckMulti(chain, pin, calls).then(function (rs) {
      var out = {};
      calls.forEach(function (c, i) { (out[c.a] = out[c.a] || {})[c.k] = rs[i]; });
      return out;
    });
  }
  // a probe result -> {ok:true, v} | {ok:false, why[, absent]}: a revert or an empty return is "not exposed" (absent); a
  // non-empty return that does not decode is "could not read (invalid response)", never absent
  function ckVal(r, dec) {
    if (!r) return { ok: false, why: CK_ABSENT, absent: true };
    if (!r.ok) return { ok: false, why: r.why };
    if (!r.success || !r.data || r.data === "0x") return { ok: false, why: CK_ABSENT, absent: true };
    var v = dec(r.data);
    return v === null || v === undefined ? { ok: false, why: "could not read (" + CK_INVALID + ")" } : { ok: true, v: v };
  }
  // the full read for one address; every fact carries the one pinned block
  function ckRun(chain, target) {
    var rep = { chain: chain, address: target.toLowerCase(), cast: [] };
    return ckPin(chain).then(function (pin) {
      rep.pin = pin;
      var a = rep.address;
      var tCalls = CK_GET.map(function (g) { return { k: g[0], to: a, data: g[2] }; })
        .concat(["admin", "pauser", "minter", "proposer", "executor"].map(function (r) { return { k: "roleCount_" + r, to: a, data: "0xca15c873" + CK_ROLE[r].slice(2) }; }))
        .concat(CK_CTRL.filter(function (g) { return g[0] !== "owner"; }).map(function (g) { return { k: g[0], to: a, data: g[2] }; }));
      return Promise.all([ckCode(chain, pin, a), Promise.all(CK_SLOTS.map(function (s) { return ckStorage(chain, pin, a, s[1]); })),
        ckMulti(chain, pin, tCalls), ckStorage(chain, pin, a, CK_GUARD_SLOT)]).then(function (x) {
        rep.code = x[0];
        rep.slots = {}; CK_SLOTS.forEach(function (s, i) { rep.slots[s[0]] = x[1][i]; });
        rep.t = {}; tCalls.forEach(function (c, i) { rep.t[c.k] = x[2][i]; });
        rep.guard = x[3];
        if (!rep.code.ok) return rep;
        rep.kind = ckCodeKind(rep.code.v);
        if (rep.kind.kind !== "contract") return rep;
        return ckSecond(chain, pin, rep);
      });
    });
  }
  function ckSlotAddr(rep, key) { var s = rep.slots[key]; if (!s || !s.ok) return null; var ad = ckAddrOf(s.v); return ad && ad !== CK_ZERO ? ad : null; }
  function ckSecond(chain, pin, rep) {
    var t = rep.t, a = rep.address;
    var impl = ckSlotAddr(rep, "impl1967") || ckSlotAddr(rep, "implZos") || ckSlotAddr(rep, "proxiable1822");
    var cImpl = ckVal(t.comptrollerImplementation, ckAddrOf);
    if (!impl && cImpl.ok && cImpl.v !== CK_ZERO) impl = cImpl.v;
    rep.impl = impl;
    rep.adminAddr = ckSlotAddr(rep, "admin1967") || ckSlotAddr(rep, "adminZos");
    rep.beacon = ckSlotAddr(rep, "beacon1967");
    var members = [];   // enumerable roles: getRoleMember(role, i) for i < min(count, CK_MAX_MEMBERS)
    ["admin", "pauser", "minter", "proposer", "executor"].forEach(function (r) {
      var c = ckVal(t["roleCount_" + r], ckUint);
      if (c.ok) for (var i = 0; i < Math.min(Number(c.v), CK_MAX_MEMBERS); i++) {
        members.push({ r: r, k: "member_" + r + "_" + i, to: a, data: "0x9010d07c" + CK_ROLE[r].slice(2) + u256Word(i) });
      }
    });
    var hops = [], hopAddrs = [rep.adminAddr, rep.beacon].filter(Boolean);
    return Promise.all([impl ? ckCode(chain, pin, impl) : Promise.resolve(null), ckMulti(chain, pin, members),
      ckProbe(chain, pin, hopAddrs, CK_CTRL)]).then(function (x) {
      rep.implCode = x[0];
      rep.members = {}; members.forEach(function (m, i) {
        var ad = ckVal(x[1][i], ckAddrOf); (rep.members[m.r] = rep.members[m.r] || []).push(ad);
      });
      rep.hop = x[2];
      if (rep.beacon) {
        var bi = ckVal((rep.hop[rep.beacon] || {}).implementation, ckAddrOf);
        rep.beaconImpl = bi;
        if (bi.ok && bi.v !== CK_ZERO) hops.push(ckCode(chain, pin, bi.v).then(function (c) { rep.beaconImplCode = c; }));
      }
      return Promise.all(hops);
    }).then(function () { return ckControllers(chain, pin, rep); });
  }
  // every distinct controller address found above: code + Safe / multisig / timelock probes + the Safe guard slot
  function ckControllers(chain, pin, rep) {
    var t = rep.t, seen = {}, list = [];
    function add(v) { if (v && v.ok && typeof v.v === "string" && v.v !== CK_ZERO && v.v !== rep.address && !seen[v.v] && list.length < CK_MAX_CONTROLLERS) { seen[v.v] = 1; list.push(v.v); } }
    ["owner", "admin", "authority", "governance", "governor", "timelock", "pendingAdmin", "defaultAdmin", "pauser", "minter", "masterMinter"]
      .forEach(function (k) { add(ckVal(t[k], ckAddrOf)); });
    Object.keys(rep.members).forEach(function (r) { rep.members[r].forEach(add); });
    if (rep.adminAddr) { add({ ok: true, v: rep.adminAddr }); add(ckVal((rep.hop[rep.adminAddr] || {}).owner, ckAddrOf)); }
    if (rep.beacon) add(ckVal((rep.hop[rep.beacon] || {}).owner, ckAddrOf));
    rep.ctrlList = list;
    return Promise.all([Promise.all(list.map(function (c) { return ckCode(chain, pin, c); })), ckProbe(chain, pin, list, CK_CTRL),
      Promise.all(list.map(function (c) { return ckStorage(chain, pin, c, CK_GUARD_SLOT); }))]).then(function (x) {
      rep.ctrl = {};
      list.forEach(function (c, i) { rep.ctrl[c] = { code: x[0][i], p: x[1][c] || {}, guard: x[2][i] }; });
      // roles of a TimelockController controller (proposer / executor counts when enumerable)
      var tl = list.filter(function (c) { return ckVal(rep.ctrl[c].p.getMinDelay, ckUint).ok; });
      var calls = [];
      tl.forEach(function (c) { ["proposer", "executor"].forEach(function (r) { calls.push({ c: c, r: r, to: c, data: "0xca15c873" + CK_ROLE[r].slice(2) }); }); });
      return ckMulti(chain, pin, calls).then(function (rs) {
        calls.forEach(function (cl, i) { rep.ctrl[cl.c]["roleCount_" + cl.r] = rs[i]; });
        return rep;
      });
    });
  }

  // ---- rendering (text only; every value via textContent) ----
  function ckNum(v) { return typeof v === "bigint" ? v.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",") : num(v); }
  function ckDuration(s) {
    var n = Number(s), parts = [];
    [["day", 86400], ["hour", 3600], ["minute", 60], ["second", 1]].forEach(function (u) {
      var q = Math.floor(n / u[1]); if (q > 0 && parts.length < 2) { parts.push(q + " " + u[0] + (q === 1 ? "" : "s")); n -= q * u[1]; }
    });
    var b = BigInt(s);
    return ckNum(b) + (b === BigInt(1) ? " second" : " seconds") + (parts.length && b !== BigInt(1) ? " (" + parts.join(" ") + ")" : "");
  }
  function ckUnits(v, dec) {   // a raw integer with its token decimals: 1234500 / 6 -> "1.2345"
    if (dec === null || dec === undefined || dec > 36) return ckNum(v);
    var p = BigInt(10) ** BigInt(dec), w = v / p, f = (v % p).toString();
    f = (new Array(dec + 1).join("0") + f).slice(-dec).replace(/0+$/, "");
    return ckNum(w) + (f ? "." + f : "");
  }
  function ckAddrNode(v) { return el("span", { "class": "ck-a" }, hexref(v, 6, 4)); }
  // a short description of an address from its probes c ({code, p, guard, roleCount_*}); depth bounds owner() hops
  function ckWhat(rep, a, c, depth) {
    c = c || (rep.ctrl && rep.ctrl[a]);
    depth = depth || 0;
    if (!c) return [ckAddrNode(a)];
    if (!c.code.ok) return [ckAddrNode(a), " · code " + c.code.why];
    var k = ckCodeKind(c.code.v);
    if (k.kind === "none") return [ckAddrNode(a), " · externally owned account (no contract code)"];
    if (k.kind === "7702") return [ckAddrNode(a), " · EIP-7702 delegated account (delegates to ", ckAddrNode(k.to), ")"];
    // a probe that failed to read (transport error, disagreement, malformed answer) is shown; it never counts as "not exposed"
    var typed = [["getThreshold", ckUint], ["getOwners", ckOwnersOf], ["required", ckUint], ["getMinDelay", ckUint], ["isOperation", ckBool],
      ["delay", ckUint], ["owner", ckAddrOf], ["implementation", ckAddrOf]];
    var failed = typed.map(function (g) { return [g[0], ckVal(c.p[g[0]], g[1])]; }).filter(function (x) { return !x[1].ok && !x[1].absent; })[0];
    if (failed) return ["contract (", ckAddrNode(a), ") · " + failed[0] + "() " + failed[1].why];
    var th = ckVal(c.p.getThreshold, ckUint), owv = ckVal(c.p.getOwners, ckOwnersOf), ow = owv.ok ? owv.v : null;
    if (th.ok && ow) {
      var g = c.guard && c.guard.ok ? ckAddrOf(c.guard.v) : null;
      var gTxt = !c.guard ? "Safe guard " + CK_ND : !c.guard.ok ? "Safe guard " + c.guard.why
        : g === null ? "Safe guard slot holds a value that is not an address: " + c.guard.v.toLowerCase()
        : g !== CK_ZERO ? el("span", {}, ["Safe guard ", ckAddrNode(g)]) : "no Safe guard";
      return [String(th.v) + "-of-" + ow.length + " Safe multisig (", ckAddrNode(a), ") · " + ow.length + " owners · ", gTxt];
    }
    var md = ckVal(c.p.getMinDelay, ckUint);
    if (md.ok) {
      var rc = function (r) { var x = ckVal(c["roleCount_" + r], ckUint); return x.ok ? String(x.v) : x.absent ? CK_ND : x.why; };
      return ["TimelockController (", ckAddrNode(a), ") · minimum delay " + ckDuration(md.v) + " · proposers: " + rc("proposer") + " · executors: " + rc("executor")];
    }
    if (!md.ok && !md.absent) return ["contract (", ckAddrNode(a), ") · getMinDelay() " + md.why];
    var dl = ckVal(c.p.delay, ckUint);
    if (dl.ok) return ["Timelock (", ckAddrNode(a), ") · delay() " + ckDuration(dl.v)];
    if (!dl.absent) return ["contract (", ckAddrNode(a), ") · delay() " + dl.why];
    var rq = ckVal(c.p.required, ckUint);
    if (rq.ok) return ["Multisig wallet (", ckAddrNode(a), ") · required() = " + String(rq.v) + " confirmations"];
    if (!rq.absent) return ["contract (", ckAddrNode(a), ") · required() " + rq.why];
    var o = ckVal(c.p.owner, ckAddrOf);
    if (!o.ok && !o.absent) return ["contract (", ckAddrNode(a), ") · owner() " + o.why];
    if (o.ok && o.v !== CK_ZERO && o.v !== a && rep.ctrl && rep.ctrl[o.v] && depth < 3) return ["contract (", ckAddrNode(a), ") whose owner() is "].concat(ckWhat(rep, o.v, null, depth + 1));
    if (o.ok) return ["contract (", ckAddrNode(a), ") whose owner() is ", o.v === CK_ZERO ? "the zero address" : ckAddrNode(o.v)];
    return ["contract (", ckAddrNode(a), ") · no Safe, multisig or timelock getter exposed"];
  }
  function ckRowsDl(rows) {
    return el("dl", { "class": "ck-dl" }, rows.map(function (r) {
      return el("div", { "data-ck-row": r[0] }, [el("dt", { text: r[0] }), el("dd", {}, [].concat(r[1]))]);
    }));
  }
  function ckAddrFact(r) {   // an address getter result -> nodes
    if (!r.ok) return r.why;
    return r.v === CK_ZERO ? "0x0000…0000 (the zero address: none set)" : [ckAddrNode(r.v)];
  }
  function ckSection(id, title, pinTxt, rows, extra) {
    return el("section", { "class": "ck-sec", "data-ck-sec": id, "aria-labelledby": "ck-h-" + id }, [
      el("h3", { id: "ck-h-" + id, text: title }), el("p", { "class": "ck-pin muted", text: pinTxt }), ckRowsDl(rows)].concat(extra || []));
  }
  function ckRoleRow(rep, role) {   // enumerable holders, else "not determined" when the contract uses AccessControl
    var c = ckVal(rep.t["roleCount_" + role], ckUint);
    if (c.ok) {
      var m = (rep.members[role] || []);
      if (!m.length) return "0 holders";
      var kids = [String(c.v) + (c.v === BigInt(1) ? " holder: " : " holders: ")];
      m.forEach(function (x, i) { if (i) kids.push(", "); kids = kids.concat(x.ok ? ckWhat(rep, x.v) : [x.why]); });
      if (Number(c.v) > m.length) kids.push(" (first " + m.length + " shown)");
      return kids;
    }
    if (!c.absent) return c.why;
    return rep.sel.roles ? CK_ND : null;
  }
  // pause / mint holders: an enumerable role lists them; otherwise, wherever a pause or mint / supply path was observed (or code
  // could not be read), the holders are "not determined". A pauser() / minter() / masterMinter() getter names one address; it
  // does not show that no other holder exists.
  function ckPowerRow(rep, role, label, path) {
    var c = ckVal(rep.t["roleCount_" + role], ckUint);
    if (c.ok || !c.absent) return [[CK_ROLE_NAME[role] + " holders", ckRoleRow(rep, role)]];
    if (rep.unread) return [[label, rep.unread]];
    return path ? [[label, CK_ND]] : [];
  }
  function ckRender(out, rep) {
    var ch = CK_CHAIN[rep.chain], pin = rep.pin;
    var pinTxt = ch + " · block #" + num(pin.n) + " (" + pin.hash + ")" + (pin.tag === "finalized" ? " · finalized" : " · latest (a provider did not serve the finalized tag)");
    var host = CK_RPCS[rep.chain].map(function (u) { return u.replace(/^https:\/\//, ""); });
    var cast = [], rpcFlag = " --rpc-url " + CK_RPCS[rep.chain][0];
    cast.push("cast block " + pin.n + " --field hash" + rpcFlag + "\n# expect " + pin.hash);
    var card = el("div", { "class": "ck-result", "data-slot": "card", "data-ck-result": "", "data-ck-chain": rep.chain, "data-ck-address": rep.address });
    card.appendChild(el("h2", { "class": "ck-title", tabindex: "-1" }, ["Who controls ", el("span", { "class": "ck-a" }, hexref(rep.address, 8, 6)), " on " + ch]));
    card.appendChild(el("p", { "class": "ck-pin", "data-ck-pin": "", text: pinTxt }));
    card.appendChild(el("p", { "class": "muted ck-src", text: "Read from " + host[0] + " and " + host[1] + ": both returned this block hash and every value below." }));
    var sections = [];
    // 1. contract code
    if (!rep.code.ok) {
      sections.push(ckSection("code", "Contract code", pinTxt, [["eth_getCode", rep.code.why]]));
    } else if (rep.kind.kind === "none") {
      sections.push(ckSection("code", "Contract code", pinTxt, [["eth_getCode", "No contract code at this address on " + ch + " at block #" + num(pin.n) + " (externally owned account or not deployed)."]]));
      cast.push("cast code " + rep.address + " --block " + pin.n + rpcFlag);
    } else if (rep.kind.kind === "7702") {
      sections.push(ckSection("code", "Contract code", pinTxt, [["eth_getCode", ["EIP-7702 delegated account: an externally owned account whose code delegates to ", ckAddrNode(rep.kind.to), " (23 bytes)."]]]));
      cast.push("cast code " + rep.address + " --block " + pin.n + rpcFlag);
    }
    if (rep.code.ok && rep.kind.kind === "contract") {
      cast.push("cast code " + rep.address + " --block " + pin.n + rpcFlag);
      rep.ctrl = rep.ctrl || {};
      var t = rep.t;
      // what the address itself is (a Safe, a timelock, a multisig or another contract), from the same probes
      var selfKids = ckWhat(rep, rep.address, { code: rep.code, p: t, guard: rep.guard, roleCount_proposer: t.roleCount_proposer,
        roleCount_executor: t.roleCount_executor });
      sections.push(ckSection("code", "Contract code", pinTxt, [["eth_getCode", num(rep.kind.bytes) + " bytes of contract code"], ["This address", selfKids]]));
      // selectors in the target (and implementation) bytecode
      var codes = [rep.code.v, rep.implCode && rep.implCode.ok ? rep.implCode.v : "", rep.beaconImplCode && rep.beaconImplCode.ok ? rep.beaconImplCode.v : ""];
      var sel = {}; rep.sel = sel;
      codes.forEach(function (c) { ckPush4(c).forEach(function (s) { (sel[s[2]] = sel[s[2]] || []); if (sel[s[2]].indexOf(s[0]) < 0) sel[s[2]].push(s[0]); }); });
      var implUnread = !!(rep.impl && rep.implCode && !rep.implCode.ok);
      var unread = implUnread ? "implementation code " + rep.implCode.why : null;
      if (!unread) CK_SLOTS.forEach(function (s) {
        if (unread || ["impl1967", "implZos", "proxiable1822", "beacon1967"].indexOf(s[0]) < 0) return;
        var r = rep.slots[s[0]];
        if (!r.ok) unread = s[2] + " " + r.why;
        else if (!/^0x0{64}$/i.test(r.v) && !ckAddrOf(r.v)) unread = s[2] + " holds a value that is not an address";
      });
      var cImp0 = ckVal(t.comptrollerImplementation, ckAddrOf);
      if (!unread && !cImp0.ok && !cImp0.absent) unread = "comptrollerImplementation() " + cImp0.why;
      if (!unread && rep.beacon) {
        var bImpl = rep.beaconImpl;
        if (!bImpl || !bImpl.ok) unread = "beacon implementation() " + (bImpl ? bImpl.why : CK_ABSENT);
        else if (bImpl.v === CK_ZERO) unread = "beacon implementation() is the zero address";
        else if (!rep.beaconImplCode || !rep.beaconImplCode.ok) unread = "beacon implementation code " + (rep.beaconImplCode ? rep.beaconImplCode.why : "could not read");
      }
      rep.unread = unread;
      // 2. upgrades
      var up = [], slotRead = function (k) { return rep.slots[k]; };
      var slotErr = CK_SLOTS.filter(function (s) { return !rep.slots[s[0]].ok; });
      CK_SLOTS.forEach(function (s) { if (rep.slots[s[0]].ok && ckSlotAddr(rep, s[0])) cast.push("cast storage " + rep.address + " " + s[1] + " --block " + pin.n + rpcFlag); });
      var kinds = CK_SLOTS.filter(function (s) { return ckSlotAddr(rep, s[0]); }).map(function (s) { return s[2]; });
      var cImpl = ckVal(t.comptrollerImplementation, ckAddrOf);
      if (cImpl.ok && cImpl.v !== CK_ZERO) kinds.push("comptrollerImplementation() (Compound Unitroller)");
      var selfImpl = ckVal(t.implementation, ckAddrOf);   // an upgrade beacon answers implementation() itself
      // a slot that could not be read is shown as such and never treated as empty
      var slotDown = function (k) { return !rep.slots[k].ok; };
      var slotIsOdd = function (k) { return slotOdd.some(function (s) { return s[0] === k; }); };
      if (!selfImpl.ok && !selfImpl.absent) up.push(["implementation()", selfImpl.why]);
      if (!cImpl.ok && !cImpl.absent) up.push(["comptrollerImplementation()", cImpl.why]);
      var slotOdd = CK_SLOTS.filter(function (s) { var r = rep.slots[s[0]]; return r.ok && !/^0x0{64}$/i.test(r.v) && !ckAddrOf(r.v); });
      slotOdd.forEach(function (s) { up.push([s[2], "holds a value that is not an address: " + rep.slots[s[0]].v.toLowerCase()]); });
      if (kinds.length) up.push(["Upgrade proxy", "Yes: " + kinds.join("; ") + " set"]);
      else if (selfImpl.ok && selfImpl.v !== CK_ZERO) {
        up.push(["Upgrade proxy", slotErr.length || slotOdd.length ? "Not every proxy slot could be read (see below); implementation() on this address returned an address"
          : "No proxy slot is set; implementation() on this address returned an address (the shape of an upgrade beacon)"]);
        up.push(["implementation()", [ckAddrNode(selfImpl.v)]]);
        cast.push('cast call ' + rep.address + ' "implementation()(address)" --block ' + pin.n + rpcFlag);
      }
      else if (!slotErr.length && !slotOdd.length) up.push(["Upgrade proxy", "No standard proxy slot is set (EIP-1967, EIP-1822, ZeppelinOS) and no beacon; custom upgrade logic not ruled out"]);
      slotErr.forEach(function (s) { up.push([s[2], rep.slots[s[0]].why]); });
      if (rep.impl) up.push(["Implementation", [ckAddrNode(rep.impl)].concat(implUnread ? [" · code " + rep.implCode.why] : [])]);
      if (rep.beacon) {
        up.push(["Beacon", [ckAddrNode(rep.beacon)]]);
        up.push(["Beacon implementation()", rep.beaconImpl && rep.beaconImpl.ok ? [ckAddrNode(rep.beaconImpl.v)] : (rep.beaconImpl ? rep.beaconImpl.why : CK_ABSENT)]);
        var bo = ckVal((rep.hop[rep.beacon] || {}).owner, ckAddrOf);
        up.push(["Beacon owner()", bo.ok ? (bo.v === CK_ZERO ? ckAddrFact(bo) : ckWhat(rep, bo.v)) : bo.why]);
        if (bo.ok) cast.push('cast call ' + rep.beacon + ' "owner()(address)" --block ' + pin.n + rpcFlag);
      }
      if (rep.adminAddr) {
        up.push(["Upgrade admin", ckWhat(rep, rep.adminAddr)]);
        var ao = ckVal((rep.hop[rep.adminAddr] || {}).owner, ckAddrOf);
        if (ao.ok) cast.push('cast call ' + rep.adminAddr + ' "owner()(address)" --block ' + pin.n + rpcFlag);
      } else if (slotDown("admin1967") || slotDown("adminZos")) {
        up.push(["Upgrade admin", (slotDown("admin1967") ? rep.slots.admin1967 : rep.slots.adminZos).why]);
      } else if (slotIsOdd("admin1967") || slotIsOdd("adminZos")) {
        up.push(["Upgrade admin", CK_ND + ": the admin slot holds a value that is not an address"]);
      } else if (selfImpl.ok && selfImpl.v !== CK_ZERO && !kinds.length) {
        up.push(["Who can upgrade", CK_ND + " from getter reads alone: owner() and implementation() returned addresses, and reads do not show whether owner() can change implementation()"]);
      } else if (rep.impl && !rep.beacon && !slotDown("beacon1967")) {
        up.push(["Upgrade admin", "The admin slots (EIP-1967, ZeppelinOS) are empty. Who can authorize upgrades: " + CK_ND + " from slot and getter reads alone (it may sit in the implementation's own code)"]);
      } else if (rep.beacon) {
        up.push(["Upgrade admin", "This proxy takes its code from the beacon above. Who can change the beacon's implementation(): " + CK_ND + " from getter reads alone (see Beacon owner())"]);
      }
      sections.push(ckSection("upgrades", "Upgrades", pinTxt, up));
      // 3. owner and roles
      var own = [], also = [];
      [["owner", "owner()"], ["admin", "admin()"]].forEach(function (g) {
        var v = ckVal(t[g[0]], ckAddrOf); own.push([g[1], v.ok && v.v !== CK_ZERO ? ckWhat(rep, v.v) : ckAddrFact(v)]);
      });
      [["authority", "authority()"], ["governance", "governance()"], ["governor", "governor()"], ["timelock", "timelock()"], ["pendingAdmin", "pendingAdmin()"], ["defaultAdmin", "defaultAdmin()"]]
        .forEach(function (g) {
          var v = ckVal(t[g[0]], ckAddrOf);
          if (v.ok) own.push([g[1], v.v !== CK_ZERO ? ckWhat(rep, v.v) : ckAddrFact(v)]);
          else if (!v.absent) own.push([g[1], v.why]); else also.push(g[1]);
        });
      var dad = ckVal(t.defaultAdminDelay, ckUint);
      if (dad.ok) own.push(["defaultAdminDelay()", ckDuration(dad.v)]); else if (!dad.absent) own.push(["defaultAdminDelay()", dad.why]);
      var adminRole = ckRoleRow(rep, "admin");
      if (adminRole !== null) own.push(["DEFAULT_ADMIN_ROLE holders", adminRole]);
      if (rep.sel.roles && !ckVal(t.roleCount_admin, ckUint).ok) own.push(["Roles", CK_NO_ROLES]);
      sections.push(ckSection("owner", "Owner and roles", pinTxt, own,
        also.length ? [el("p", { "class": "muted ck-also", text: "Also checked, not exposed on this contract (or reverted): " + also.join(", ") + "." })] : []));
      // 4. pausing
      var pz = [], pv = ckVal(t.paused, ckBool), pr = ckVal(t.pauser, ckAddrOf);
      pz.push(["paused()", pv.ok ? (pv.v ? "true: the contract is paused" : "false: not paused") : pv.why]);
      pz.push(["pauser()", pr.ok && pr.v !== CK_ZERO ? ckWhat(rep, pr.v) : ckAddrFact(pr)]);
      pz = pz.concat(ckPowerRow(rep, "pauser", "Pause role holders", !!sel.pause || pv.ok || (pr.ok && pr.v !== CK_ZERO)));
      pz.push(["pause() in bytecode", sel.pause ? "selector observed in bytecode: pause()" : unread || "no pause() selector observed"]);
      sections.push(ckSection("pause", "Pausing", pinTxt, pz));
      // 5. supply
      var sp = [], ts = ckVal(t.totalSupply, ckUint), dc = ckVal(t.decimals, ckUint), sy = ckVal(t.symbol, ckStr);
      var dec = dc.ok && dc.v <= BigInt(36) ? Number(dc.v) : null, sym = sy.ok && sy.v ? " " + sy.v : "";
      var symNote = sy.ok ? (sy.v ? "; symbol() " + sy.v : "") : !sy.absent ? "; symbol() " + sy.why : "";
      var amount = function (v) {   // a token amount only when decimals() is known; otherwise raw integer units, labelled as such
        if (dec !== null) return ckUnits(v, dec) + sym + " (raw " + ckNum(v) + ", " + dec + " decimals" + (sy.ok || sy.absent ? "" : symNote) + ")";
        return "raw " + ckNum(v) + " (decimals() " + (dc.ok ? String(dc.v) + " > 36" : dc.why) + "; token amount " + CK_ND + symNote + ")";
      };
      sp.push(["totalSupply()", ts.ok ? amount(ts.v) : ts.why]);
      [["cap", "cap()"], ["maxSupply", "maxSupply()"]].forEach(function (g) {
        var v = ckVal(t[g[0]], ckUint);
        if (v.ok) sp.push([g[1], amount(v.v)]); else if (g[0] === "cap" || !v.absent) sp.push([g[1], v.why]);
      });
      var mn = ckVal(t.minter, ckAddrOf), mm = ckVal(t.masterMinter, ckAddrOf);
      sp.push(["minter()", mn.ok && mn.v !== CK_ZERO ? ckWhat(rep, mn.v) : ckAddrFact(mn)]);
      if (mm.ok) sp.push(["masterMinter()", mm.v !== CK_ZERO ? ckWhat(rep, mm.v) : ckAddrFact(mm)]); else if (!mm.absent) sp.push(["masterMinter()", mm.why]);
      sp = sp.concat(ckPowerRow(rep, "minter", "Mint role holders", !!sel.mint || ts.ok || (mn.ok && mn.v !== CK_ZERO) || (mm.ok && mm.v !== CK_ZERO)));
      sp.push(["Mint functions in bytecode", sel.mint ? "selector observed in bytecode: " + sel.mint.join(", ") + (unread ? " (" + unread + ")" : "") : unread || "none of mint(address,uint256), mint(uint256), issue(uint256) observed"]);
      // CK-07: a selector in the bytes or a getter answer is an observation, not a proven mint path
      var why = [];
      if (sel.mint) why.push("a mint selector was observed in the bytecode");
      if (mn.ok && mn.v !== CK_ZERO) why.push("minter() returned an address");
      if (mm.ok && mm.v !== CK_ZERO) why.push("masterMinter() returned an address");
      var mc = ckVal(t.roleCount_minter, ckUint); if (mc.ok && mc.v > BigInt(0)) why.push("MINTER_ROLE has holders");
      // an unread implementation / proxy slot / comptroller leads: the observations alone cannot settle anything
      sp.push(["Can supply grow?", unread ? unread + (why.length ? " (observed: " + why.join("; ") + ")" : "")
        : why.length ? CK_ND + " from static bytecode and getter reads alone. Observed: " + why.join("; ") + "."
        : !ts.ok && !ts.absent ? ts.why : CK_NO_MINT]);
      sections.push(ckSection("supply", "Supply", pinTxt, sp));
      // getter casts (only values shown above)
      CK_GET.forEach(function (g) { if (ckVal(t[g[0]], function (d) { return d; }).ok) cast.push('cast call ' + rep.address + ' "' + g[1] + '" --block ' + pin.n + rpcFlag); });
      (rep.ctrlList || []).forEach(function (c) {
        var p = rep.ctrl[c] && rep.ctrl[c].p || {};
        if (ckVal(p.getThreshold, ckUint).ok) cast.push('cast call ' + c + ' "getThreshold()(uint256)" --block ' + pin.n + rpcFlag);
        if (ckVal(p.getMinDelay, ckUint).ok) cast.push('cast call ' + c + ' "getMinDelay()(uint256)" --block ' + pin.n + rpcFlag);
      });
      ["getThreshold", "getMinDelay"].forEach(function (k) {
        if (ckVal(t[k], ckUint).ok) cast.push('cast call ' + rep.address + ' "' + k + '()(uint256)" --block ' + pin.n + rpcFlag);
      });
    }
    sections.forEach(function (s) { card.appendChild(s); });
    card.appendChild(term(cast.join("\n"), "Reproduce with Foundry cast (" + ch + ", block #" + pin.n + ")", "Copy the cast commands"));
    card.appendChild(ckWatchCta(rep.chain, rep.address));
    out.textContent = "";
    out.appendChild(card);
  }
  function ckWatchCta(chain, address) {
    var q = "chain=" + encodeURIComponent(chain) + "&address=" + encodeURIComponent(address);
    return el("div", { "class": "ck-cta", "data-ck-cta": "" }, [
      el("a", { href: "../watch/?" + q, "data-slot": "button", "data-variant": "default", "data-size": "default", "data-ck-watch": "", text: "Tell me when this changes" }),
      el("span", { "class": "muted", text: "Opens the Pacta Watch sign-up with this address filled in." })]);
  }
  function ckFail(out, chain, address, why) {
    var card = el("div", { "class": "ck-result", "data-slot": "card", "data-ck-result": "", "data-ck-chain": chain, "data-ck-address": address.toLowerCase() }, [
      el("h2", { "class": "ck-title", tabindex: "-1" }, ["Who controls ", el("span", { "class": "ck-a" }, hexref(address.toLowerCase(), 8, 6)), " on " + CK_CHAIN[chain]]),
      el("p", { "class": "ck-pin", "data-ck-fail": "", text: "Block: " + why }),
      el("p", { "class": "muted", text: "No fact is shown without a block both providers agree on. Try again in a moment." }),
      ckWatchCta(chain, address.toLowerCase())]);
    out.textContent = ""; out.appendChild(card);
  }
  function initContractCheck() {
    var form = $("#ck-form"); if (!form) return;
    var inp = $("#ck-address", form), chainSel = $("#ck-chain", form), btn = $("[data-ck-submit]", form), spin = btn ? $(".spinner", btn) : null;
    var out = $("#ck-out"), status = $("#ck-status"), err = $("#ck-address-err"), runs = [], busy = false;
    function rpcNote() {
      var ch = chainSel && chainSel.value === "base" ? "base" : "ethereum";
      $$("[data-ck-rpcs]").forEach(function (p) { p.hidden = p.getAttribute("data-ck-rpcs") !== ch; });
    }
    function setErr(t) {
      if (!err) return;
      err.textContent = t; err.hidden = !t;
      if (t) inp.setAttribute("aria-invalid", "true"); else inp.removeAttribute("aria-invalid");
    }
    function check() {
      var a = String(inp.value || "").trim(), ch = chainSel && chainSel.value === "base" ? "base" : "ethereum";
      if (!CK_ADDR_RE.test(a)) { setErr("Enter a contract or token address: 0x followed by 40 hexadecimal characters."); if (inp.focus) inp.focus(); return; }
      setErr("");
      if (busy) return;
      var now = Date.now();
      runs = runs.filter(function (x) { return now - x < CK_WINDOW_MS; });
      if (runs.length >= CK_LIMIT) {
        var wait = Math.max(1, Math.ceil((CK_WINDOW_MS - (now - runs[0])) / 1000));
        status.hidden = false;
        status.textContent = "Up to " + CK_LIMIT + " checks a minute, so the public RPCs stay usable for everyone. Try again in " + wait + " seconds.";
        status.setAttribute("data-ck-throttled", "");
        return;
      }
      runs.push(now); busy = true;
      status.removeAttribute("data-ck-throttled");
      btn.disabled = true; btn.setAttribute("aria-busy", "true"); if (spin) spin.hidden = false;
      status.hidden = false; status.textContent = "Reading " + CK_CHAIN[ch] + " from two public RPCs…";
      var finish = function () { busy = false; btn.disabled = false; btn.removeAttribute("aria-busy"); if (spin) spin.hidden = true; };
      ckRun(ch, a).then(function (rep) {
        if (!rep.pin) throw ckErr("RPC error");
        ckRender(out, rep);
        status.textContent = "Done: " + CK_CHAIN[ch] + " block #" + num(rep.pin.n) + ".";
        finish();
      }).catch(function (e) {
        ckFail(out, ch, a, ckWhy(e));
        status.textContent = ckWhy(e) + ".";
        finish();
      });
    }
    form.addEventListener("submit", function (ev) { ev.preventDefault(); check(); });
    if (chainSel) chainSel.addEventListener("change", rpcNote);
    $$("[data-ck-example]").forEach(function (b) {
      b.addEventListener("click", function () {
        if (chainSel) chainSel.value = b.getAttribute("data-chain") === "base" ? "base" : "ethereum";
        inp.value = b.getAttribute("data-address") || ""; rpcNote(); check();
      });
    });
    rpcNote();
    try {   // ?chain=ethereum|base&address=0x… (a shared link): prefilled and read once
      var q = new URLSearchParams(window.location.search || ""), qc = String(q.get("chain") || "").toLowerCase(), qa = String(q.get("address") || "").trim();
      if (qc === "base" || qc === "ethereum") { if (chainSel) chainSel.value = qc; rpcNote(); }
      if (qa) { inp.value = qa; check(); }
    } catch (e) { /* no prefill */ }
  }

  document.addEventListener("DOMContentLoaded", function () {
    // v4.3: every feature starts on its own, so one that throws can never leave a later one (the "Try:" examples, the
    // checker, the radar) unbound; the error is re-thrown asynchronously, so it still reaches the console
    [initRedirectWatch, initTheme, initInternalQaBadge, initXPixel, initSheet, initTabs, initTabLinks, initDetailsHash, initCmdk, initTooltips, initCopy, initBeaconHooks, tick, initIndex, initRequest, initLauncher, initWatch, initPledge, initCheckout, initScanFunnel, initSealCombo, initMiniApp, initInspector, initPreflight,
     initLiveTimelocks, initProtocolFilter, initAges, initRefresh, initHeroCheck, initBadgeWidget, initScorecards, initReceipts, initContractCheck].forEach(function (f) {
      try { f(); } catch (e) { setTimeout(function () { throw e; }, 0); }
    });
    setInterval(tick, 30000);
    setInterval(initAges, 60000);
    if ($("#insp-list")) loadData().catch(function () { /* static sheet and drawer links keep working */ });
  });
})();
