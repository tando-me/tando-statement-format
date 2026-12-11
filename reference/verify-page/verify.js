/* Reference verify page for the Tando Statement Format (tsf/1).
 * Checks any issuer's statements: SPEC.md section 12.
 * Every value from a token or an issuer is inserted with textContent, never as HTML.
 */
(function () {
  "use strict";

  var C = window.TsfCrypto;
  var $ = function (id) { return document.getElementById(id); };
  var KNOWN_URL = "known-issuers.json";
  var FETCH_MS = 10000, CHECK_MS = 900, MAX_BYTES = 65536;

  // Local testing only (localhost): ?fixtures=<base path> reads an issuer's
  // files from <base><issuer>/.well-known/statements.json and <base><issuer>/status.json
  // and simulates the owner check; ?known=<url> replaces the known issuers list.
  var FIXTURES = null;
  if (/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname)) {
    var q = new URLSearchParams(location.search);
    FIXTURES = q.get("fixtures");
    if (q.get("known")) KNOWN_URL = q.get("known");
  }

  var state = { seq: 0, token: null, header: null, issuer: null, record: null, file: null, known: false };

  // ------------------------------------------------------------ format

  function refuse(code, text) { var e = new Error(text); e.code = code; return e; }

  function b64urlToBytes(s) {
    if (!/^[A-Za-z0-9_-]+$/.test(s) || s.length % 4 === 1) throw refuse("malformed", "not base64url");
    s = s.replace(/-/g, "+").replace(/_/g, "/");
    while (s.length % 4) s += "=";
    var bin = atob(s), out = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
    return out;
  }
  function hex(b) { var h = ""; for (var i = 0; i < b.length; i++) h += (b[i] < 16 ? "0" : "") + b[i].toString(16); return h; }
  function unhex(h) { var o = new Uint8Array(h.length / 2); for (var i = 0; i < o.length; i++) o[i] = parseInt(h.substr(i * 2, 2), 16); return o; }
  function ascii(s) { return new TextEncoder().encode(s); }
  function concat(a, b) { var o = new Uint8Array(a.length + b.length); o.set(a); o.set(b, a.length); return o; }
  function tagged(tag, data) { var t = C.sha256(ascii(tag)); return C.sha256(concat(concat(t, t), data)); }

  // SPEC section 4: objects, printable-ASCII strings, integers 0..2^53-1. Nothing else.
  function canonical(v) {
    if (typeof v === "number") {
      if (!Number.isSafeInteger(v) || v < 0) throw refuse("not-canonical", "number not allowed");
      return String(v);
    }
    if (typeof v === "string") {
      if (!/^[\x20-\x7e]*$/.test(v)) throw refuse("not-canonical", "non-ASCII string");
      return JSON.stringify(v);
    }
    if (v && typeof v === "object" && !Array.isArray(v)) {
      return "{" + Object.keys(v).sort().map(function (k) { return JSON.stringify(k) + ":" + canonical(v[k]); }).join(",") + "}";
    }
    throw refuse("not-canonical", "value not allowed");
  }

  var HEX64 = /^[0-9a-f]{64}$/, DAY = /^\d{4}-\d{2}-\d{2}$/, INSTANT = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/;
  var RULES = {
    format: null,
    issuer: /^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$/,
    keyId: /^[A-Za-z0-9._-]{1,32}$/,
    statementNo: /^[A-Z0-9-]{1,40}$/,
    account: HEX64, periodStart: DAY, periodEnd: DAY,
    utcOffset: /^[+-](0\d|1[0-4]):[0-5]\d$/,
    issuedAt: INSTANT, count: "int", satsIn: "int", satsOut: "int", merkleRoot: HEX64
  };
  function validDay(s) { var d = new Date(s + "T00:00:00Z"); return !isNaN(d) && d.toISOString().slice(0, 10) === s; }

  function parseToken(token) {
    if (typeof token !== "string" || token.length > 4096) throw refuse("malformed", "too long");
    var parts = token.split(".");
    if (parts.length !== 2) throw refuse("malformed", "two parts expected");
    var bytes = b64urlToBytes(parts[0]), sig = b64urlToBytes(parts[1]);
    if (sig.length !== 64) throw refuse("malformed", "signature length");
    var text = "";
    for (var i = 0; i < bytes.length; i++) { if (bytes[i] > 0x7e) throw refuse("malformed", "not ASCII"); text += String.fromCharCode(bytes[i]); }
    var h;
    try { h = JSON.parse(text); } catch (e) { throw refuse("malformed", "not JSON"); }
    if (!h || typeof h !== "object" || Array.isArray(h)) throw refuse("malformed", "not an object");
    if (h.format !== "tsf/1") throw refuse("unsupported-format", String(h.format));
    if (canonical(h) !== text) throw refuse("not-canonical", "bytes not canonical");
    Object.keys(h).forEach(function (k) { if (!(k in RULES) && k !== "fiat") throw refuse("invalid-field", "unknown field " + k); });
    Object.keys(RULES).forEach(function (k) {
      var r = RULES[k];
      if (!(k in h)) throw refuse("invalid-field", "missing " + k);
      if (r === "int") { if (typeof h[k] !== "number") throw refuse("invalid-field", k); }
      else if (r && !(typeof h[k] === "string" && r.test(h[k]))) throw refuse("invalid-field", k);
    });
    if (!validDay(h.periodStart) || !validDay(h.periodEnd) || h.periodStart > h.periodEnd) throw refuse("invalid-field", "period");
    if ("fiat" in h) {
      var cur = Object.keys(h.fiat);
      if (!cur.length) throw refuse("invalid-field", "fiat");
      cur.forEach(function (c) {
        var t = h.fiat[c];
        if (!/^[A-Z]{3}$/.test(c) || typeof t !== "object" || Object.keys(t).sort().join() !== "in,out") throw refuse("invalid-field", "fiat." + c);
      });
    }
    return { header: h, bytes: bytes, sig: sig };
  }

  // ------------------------------------------------------------ issuer

  // Stops reading at the limit, so an oversized answer is never held in memory.
  function readCapped(r) {
    if (!r.body || !r.body.getReader) return r.text().then(function (t) { if (t.length > MAX_BYTES) throw new Error("too large"); return t; });
    var reader = r.body.getReader(), buf = new Uint8Array(0);
    return (function pump() {
      return reader.read().then(function (x) {
        if (x.done) return new TextDecoder().decode(buf);
        if (buf.length + x.value.length > MAX_BYTES) { reader.cancel(); throw new Error("too large"); }
        buf = concat(buf, x.value);
        return pump();
      });
    })();
  }

  // SPEC 3.2 and 10.3: an issuer's files and routes answer without redirects.
  // redirect:"error" fails the fetch, so another host can never answer for the issuer.
  function fetchJson(url, opts) {
    var ctl = new AbortController(), timer = setTimeout(function () { ctl.abort(); }, FETCH_MS);
    opts = Object.assign({ cache: "no-store", credentials: "omit", referrerPolicy: "no-referrer", redirect: "error", signal: ctl.signal }, opts || {});
    return fetch(url, opts).then(function (r) {
      return readCapped(r).then(function (t) {
        clearTimeout(timer);
        var j = null; try { j = JSON.parse(t); } catch (e) { j = null; }
        return { status: r.status, ok: r.ok, json: j };
      }, function (e) { clearTimeout(timer); throw e; });
    }, function (e) { clearTimeout(timer); throw e; });
  }

  function issuerUrl(issuer) {
    return FIXTURES ? FIXTURES + issuer + "/.well-known/statements.json" : "https://" + issuer + "/.well-known/statements.json";
  }

  function loadIssuer(header) {
    return fetchJson(issuerUrl(header.issuer)).then(function (r) {
      var j = r.json;
      if (!r.ok || !j || j.issuer !== header.issuer || !Array.isArray(j.keys) || !Array.isArray(j.formats) || j.formats.indexOf("tsf/1") < 0) throw new Error("bad statements.json");
      if (!FIXTURES && !/^https:\/\//.test(j.api || "")) throw new Error("bad api");
      return j;
    });
  }

  var known = null;
  function loadKnown() {
    if (known) return Promise.resolve(known);
    return fetchJson(KNOWN_URL).then(function (r) { known = (r.json && Array.isArray(r.json.issuers)) ? r.json.issuers : []; return known; },
                                     function () { known = []; return known; });
  }

  function checkSeal(parsed, issuer) {
    var key = issuer.keys.filter(function (k) { return k && k.keyId === parsed.header.keyId && HEX64.test(k.publicKey || ""); })[0];
    if (!key) return "no-key";
    try { return C.schnorr.verify(parsed.sig, tagged("TSF/1 header", parsed.bytes), unhex(key.publicKey)) ? "ok" : "bad-signature"; }
    catch (e) { return "bad-signature"; }
  }

  function checkStatus(token, issuer) {
    var p = FIXTURES
      ? fetchJson(FIXTURES + state.header.issuer + "/status.json")
      : fetchJson(issuer.api + "/status", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token: token }) });
    return p.then(function (r) {
      if (r.status === 429) return { kind: "limited" };
      var j = r.json;
      if (r.ok && j && (j.status === "issued" || j.status === "revoked" || j.status === "unknown")) return { kind: j.status, record: j };
      return { kind: "offline" };
    }, function () { return { kind: "offline" }; });
  }

  // ------------------------------------------------------------ view helpers

  function show(id, on) { $(id).hidden = !on; }
  function stepState(n, s) {
    var el = $("s" + n);
    el.classList.remove("done", "stopped");
    if (s === "done" || s === "stopped") el.classList.add(s);
    el.setAttribute("aria-disabled", s === "off" ? "true" : "false");
  }
  function mark(id, kind, text) {
    var m = $("m-" + id);
    m.className = "mark" + (kind ? " " + kind : "");
    m.textContent = kind === "ok" ? "✓" : kind === "bad" ? "×" : kind === "warn" ? "!" : { seal: "1", record: "2", file: "3" }[id];
    $("t-" + id).textContent = text;
  }
  function note(id, kind, title, text) {
    var el = $(id);
    el.className = "note " + kind;
    $(id + "t").textContent = title; $(id + "x").textContent = text ? " " + text : "";
    el.hidden = false;
  }
  function pace(p) { return Promise.all([p, new Promise(function (r) { setTimeout(r, CHECK_MS); })]).then(function (x) { return x[0]; }); }

  function btc(sats) { return (Math.floor(sats / 1e8)) + "." + String(sats % 1e8).padStart(8, "0") + " BTC"; }
  function money(minor, cur) {
    var digits = 2;
    try { digits = new Intl.NumberFormat("en", { style: "currency", currency: cur }).resolvedOptions().maximumFractionDigits; } catch (e) { digits = 2; }
    return cur + " " + (minor / Math.pow(10, digits)).toLocaleString("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }
  function localTime(iso, off) {
    var sign = off[0] === "+" ? 1 : -1, mins = sign * (Number(off.slice(1, 3)) * 60 + Number(off.slice(4, 6)));
    var d = new Date(Date.parse(iso) + mins * 60000).toISOString();
    return d.slice(0, 10) + " " + d.slice(11, 16) + " (UTC" + off + ")";
  }

  function renderCard(h, issuer) {
    $("c-name").textContent = typeof issuer.name === "string" ? issuer.name.slice(0, 60) : h.issuer;
    $("c-domain").textContent = h.issuer;
    var isKnown = known.some(function (k) { return k && k.issuer === h.issuer; });
    state.known = isKnown;
    $("c-known").textContent = isKnown ? "This page knows this issuer" : "This page does not know this issuer";
    $("c-known").className = "known " + (isKnown ? "yes" : "no");
    $("c-no").textContent = h.statementNo;
    $("c-account").textContent = h.account.match(/.{4}/g).join(" ");
    $("c-period").textContent = h.periodStart + " to " + h.periodEnd;
    $("c-issued").textContent = localTime(h.issuedAt, h.utcOffset);
    $("c-count").textContent = String(h.count);
    $("c-in").textContent = btc(h.satsIn);
    $("c-out").textContent = btc(h.satsOut);
    var fiat = h.fiat ? Object.keys(h.fiat).sort().map(function (c) {
      return "Received " + money(h.fiat[c].in, c) + ", paid out " + money(h.fiat[c].out, c);
    }).join("; ") : "";
    $("c-fiat").textContent = fiat;
    show("c-fiat", !!fiat); show("c-fiat-label", !!fiat);
    show("card", true); show("s3intro", false);
  }

  // ------------------------------------------------------------ journey

  function reset() {
    stopOwner();
    [2, 3, 4, 5].forEach(function (n) { stepState(n, "off"); });
    ["seal", "record", "file"].forEach(function (c) { mark(c, "", "Not checked yet."); });
    ["r2", "card", "matchAsk", "mismatch", "ownerAdvance", "ownerOff", "ownerOn", "ownerWait", "ownerResult", "final", "finalKnown", "fileAgain", "err1"].forEach(function (id) { show(id, false); });
    show("ownerButtons", true);
    show("s3intro", true);
    state.record = null; state.issuer = null;
  }

  var MESSAGES = {
    "malformed": "This is not a Bitcoin Account Statement in a format this page can check.",
    "unsupported-format": "This statement uses a newer format than this page knows. Try the verify page printed on the statement.",
    "not-canonical": "This statement's sealed details have been tampered with. Do not rely on it.",
    "invalid-field": "This statement's sealed details are not valid. Do not rely on it."
  };

  function load(token, source) {
    var seq = ++state.seq, current = function () { return seq === state.seq; };
    reset();
    var parsed;
    try { parsed = parseToken(token); } catch (e) {
      $("err1").textContent = MESSAGES[e.code] || MESSAGES.malformed;
      show("err1", true);
      return;
    }
    state.token = token; state.header = parsed.header;
    stepState(1, "done"); stepState(2, "current");
    mark("seal", "busy", "Fetching the issuer's published keys from " + parsed.header.issuer + "…");
    pace(Promise.all([loadIssuer(parsed.header), loadKnown()])).then(function (both) {
      if (!current()) return;
      var issuer = both[0];
      state.issuer = issuer;
      var seal = checkSeal(parsed, issuer);
      if (seal !== "ok") {
        stepState(2, "stopped");
        if (seal === "no-key") {
          mark("seal", "warn", "Sealed with a key " + parsed.header.issuer + " does not publish.");
          note("r2", "warn", "Cannot be checked.", "Do not rely on this statement until the issuer confirms it.");
        } else {
          mark("seal", "bad", "The digital seal does not match the statement's details.");
          note("r2", "bad", "Not genuine.", "The details were changed after sealing, or the statement was not issued by " + parsed.header.issuer + ". Do not rely on it.");
        }
        return;
      }
      mark("seal", "ok", "The details carry " + parsed.header.issuer + "'s digital seal and have not been changed.");
      mark("record", "busy", "Asking " + parsed.header.issuer + "…");
      return pace(checkStatus(token, issuer)).then(function (s) {
        if (!current()) return;
        state.record = s.record || null;
        if (s.kind !== "issued") {
          stepState(2, "stopped");
          var map = {
            revoked: ["bad", "The issuer has withdrawn this statement.", "Withdrawn by the issuer" + (s.record && s.record.revokedAt ? " on " + s.record.revokedAt.slice(0, 10) : "") + ".", "Do not rely on it."],
            unknown: ["bad", "The issuer has no record of issuing this statement.", "Not issued by " + parsed.header.issuer + ".", "Do not rely on it."],
            limited: ["warn", "Not confirmed: too many checks from this connection.", "Try again shortly.", "Wait a few minutes and reload the page."],
            offline: ["warn", "Not confirmed: the issuer could not be reached.", "Could not reach the issuer.", "Check your connection and reload. Do not rely on the statement until this check passes."]
          }[s.kind];
          mark("record", map[0], map[1]); note("r2", map[0], map[2], map[3]);
          return;
        }
        mark("record", "ok", "The issuer issued this statement and has not withdrawn it.");
        renderCard(parsed.header, issuer);
        mark("file", "busy", "Comparing the file with the issuer's record…");
        return pace(Promise.resolve()).then(function () {
          if (!current()) return;
          fileResult();
          stepState(2, "done"); stepState(3, "current");
          show("matchAsk", true);
        });
      });
    }, function () {
      if (!current()) return;
      stepState(2, "stopped");
      mark("seal", "warn", "Not checked: " + parsed.header.issuer + "'s published keys could not be loaded.");
      note("r2", "warn", "Could not reach the issuer.", "Check your connection and reload. Do not rely on the statement until this check passes.");
    });
  }

  function fileResult() {
    var f = state.file, rec = state.record;
    if (!f || f.token !== state.token) {
      mark("file", "", "Not checked: the statement was opened from its link, not the file.");
      show("fileAgain", true);
      return;
    }
    show("fileAgain", false);
    if (rec && HEX64.test(rec.documentSha256 || "")) {
      var same = rec.documentSha256 === f.hash;
      mark("file", same ? "ok" : "warn", same
        ? "This is the exact file the issuer sent. It has not been changed."
        : "This file is not identical to the one the issuer sent. It may have been edited or saved again. Compare the details carefully, and ask the account owner for the original file.");
    } else {
      mark("file", "", "The issuer's record has no file fingerprint to compare with.");
    }
  }

  function readPdf(file) {
    if (!file) return;
    file.arrayBuffer().then(function (buf) {
      var bytes = new Uint8Array(buf);
      var hashP = (window.crypto && crypto.subtle) ? crypto.subtle.digest("SHA-256", buf).then(function (d) { return hex(new Uint8Array(d)); })
                                                    : Promise.resolve(hex(C.sha256(bytes)));
      return hashP.then(function (h) {
        var text = new TextDecoder("latin1").decode(bytes);
        var m = /TSF1 ([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)/.exec(text);
        state.file = { hash: h, token: m ? m[1] : null };
        if (!m) { reset(); $("err1").textContent = "This PDF is not a Bitcoin Account Statement in a format this page can check."; show("err1", true); return; }
        if (m[1] === state.token && state.record) { fileResult(); return; }
        if (history.replaceState) history.replaceState(null, "", "#" + m[1]);
        load(m[1], "pdf");
      });
    }).catch(function () { $("err1").textContent = "That file could not be read."; show("err1", true); });
  }

  // SPEC 11.4: two well-formed instants, standing now, for at most 30 days.
  // Anything else is ignored, as if the issuer had sent none.
  function advanceConfirmation(rec) {
    var c = rec && rec.ownerConfirmation;
    if (!c || typeof c !== "object" || !INSTANT.test(c.confirmedAt || "") || !INSTANT.test(c.expiresAt || "")) return null;
    var from = Date.parse(c.confirmedAt), to = Date.parse(c.expiresAt), now = Date.now();
    if (isNaN(from) || isNaN(to) || from > now || to <= now || to - from > 30 * 86400000) return null;
    return { on: c.confirmedAt.slice(0, 10), until: c.expiresAt.slice(0, 10) };
  }

  // ------------------------------------------------------------ step 3

  $("match").addEventListener("click", function () {
    show("mismatch", false); show("matchAsk", false);
    stepState(3, "done"); stepState(4, "current");
    var offered = state.issuer && state.issuer.ownerCheck === true;
    var adv = advanceConfirmation(state.record);
    if (adv) $("ownerAdvance").textContent = "The account owner confirmed this statement on " + adv.on + ". They did this in advance, in the issuer's app, and it stands until " + adv.until + ". It does not show that the person who gave you the statement is the owner.";
    show("ownerAdvance", !!adv);
    show("ownerOff", !offered); show("ownerOn", offered);
  });
  $("nomatch").addEventListener("click", function () {
    stopOwner();
    show("mismatch", true); stepState(3, "stopped");
    [4, 5].forEach(function (n) { stepState(n, "off"); });
    show("ownerAdvance", false); show("ownerOff", false); show("ownerOn", false); show("final", false); show("finalKnown", false);
  });

  // ------------------------------------------------------------ step 4

  var poll = null;
  function stopOwner() { if (poll) { clearInterval(poll); poll = null; } $("ownerStart").disabled = false; }
  function ownerNote(kind, text) { var el = $("ownerResult"); el.className = "note " + kind; el.textContent = text; el.hidden = false; }

  function finish(owner) {
    stepState(4, "done"); stepState(5, "done");
    var fileOk = $("m-file").classList.contains("ok");
    var issuer = state.header.issuer;
    var what = "It carries " + issuer + "'s digital seal" + (fileOk ? ", the file is unchanged," : "") + " and it matches what " + issuer + " recorded";
    // SPEC 12.2: the result names the domain and is never a bare "Verified".
    // SPEC 12.2: "owner confirmed" is for the live check only; a confirmation
    // in advance is always reported with its date.
    var adv = advanceConfirmation(state.record);
    var head = owner ? ", owner confirmed." : adv ? ", confirmed by the account owner on " + adv.on + "." : ".";
    var tail = owner ? ". The person who approved the request on " + owner + " controls the account it belongs to."
      : adv ? ". The account owner confirmed it in advance on " + adv.on + ". That the person who gave you the statement is the owner was not checked."
      : ". The account owner was not confirmed.";
    note("final", "ok", "Genuine statement from " + issuer + head, what + tail);
    var k = $("finalKnown");
    k.className = "note " + (state.known ? "ok" : "warn");
    k.textContent = state.known
      ? "This page knows " + issuer + " as an issuer."
      : "This page does not know " + issuer + ". The checks show who sealed the statement, not whether that issuer is a real company. Check the address is the company you expect, spelled exactly.";
    k.hidden = false;
  }

  $("ownerContinue").addEventListener("click", function () { finish(null); });
  $("ownerSkip").addEventListener("click", function () { stopOwner(); show("ownerWait", false); finish(null); });

  function startOwner() {
    if (FIXTURES) {
      var t0 = Date.now();
      return Promise.resolve({ checkId: "fixture", matchNumber: 42, expiresAt: new Date(t0 + 60000).toISOString(), notified: true,
        _poll: function () { return Promise.resolve(Date.now() - t0 > 5000 ? { status: "approved", approvedAt: new Date().toISOString() } : { status: "pending" }); } });
    }
    var api = state.issuer.api;
    return fetchJson(api + "/owner-check", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token: state.token }) })
      .then(function (r) {
        var j = r.json;
        if (!r.ok || !j || typeof j.checkId !== "string" || j.checkId.length > 64 || !Number.isInteger(j.matchNumber)) {
          throw new Error((j && j.error && typeof j.error.message === "string") ? j.error.message.slice(0, 200) : "The owner check could not be started.");
        }
        j._poll = function () { return fetchJson(api + "/owner-check/" + encodeURIComponent(j.checkId)).then(function (x) { return x.json || {}; }, function () { return {}; }); };
        return j;
      });
  }

  $("ownerStart").addEventListener("click", function () {
    $("ownerStart").disabled = true; show("ownerResult", false);
    startOwner().then(function (c) {
      $("matchNum").textContent = String(c.matchNumber);
      $("ownerHint").textContent = c.notified ? "Ask them to open the request from " + state.issuer.name + " and choose this number."
                                               : "The request could not be delivered. Ask them to open the " + state.issuer.name + " app, where it will appear.";
      show("ownerWait", true);
      var expires = Date.parse(c.expiresAt);
      poll = setInterval(function () {
        var left = Math.max(0, Math.round((expires - Date.now()) / 1000));
        $("ownerCountdown").textContent = "Waiting for the owner… " + left + "s";
        c._poll().then(function (s) {
          if (!poll) return;
          if (s.status === "approved") {
            stopOwner(); show("ownerWait", false);
            var when = typeof s.approvedAt === "string" ? s.approvedAt.slice(0, 16).replace("T", " ") + " UTC" : "just now";
            ownerNote("ok", "The account owner approved the request.");
            show("ownerButtons", false);
            finish(when);
          } else if (s.status === "denied") { stopOwner(); show("ownerWait", false); ownerNote("warn", "The account owner declined the request."); }
          else if (s.status === "wrong-number") { stopOwner(); show("ownerWait", false); ownerNote("warn", "A different number was chosen. Start the check again."); }
          else if (s.status === "expired" || left === 0) { stopOwner(); show("ownerWait", false); ownerNote("warn", "No approval within 60 seconds. Start the check again."); }
        });
      }, 2000);
    }, function (e) { stopOwner(); ownerNote("bad", e.message); });
  });

  // ------------------------------------------------------------ input

  var drop = $("drop");
  drop.addEventListener("click", function () { $("file").click(); });
  drop.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("file").click(); } });
  ["dragenter", "dragover"].forEach(function (ev) { drop.addEventListener(ev, function (e) { e.preventDefault(); drop.classList.add("drag"); }); });
  drop.addEventListener("dragleave", function () { drop.classList.remove("drag"); });
  drop.addEventListener("drop", function (e) { e.preventDefault(); drop.classList.remove("drag"); readPdf(e.dataTransfer.files[0]); });
  $("file").addEventListener("change", function (e) { readPdf(e.target.files[0]); e.target.value = ""; });
  $("chooseFile").addEventListener("click", function () { $("file").click(); });

  if (!C || !C.schnorr) { $("err1").textContent = "The checker did not load. Reload the page."; show("err1", true); return; }
  reset();
  if (location.hash.length > 1) load(location.hash.slice(1), "link");
})();
