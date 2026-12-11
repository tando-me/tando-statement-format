/* The checks of the reference verify page that need no network and no page:
 * SPEC.md sections 4, 7, 8, 9.1 and 11.4. Kept apart from verify.js so the
 * test vectors can be run against the same code the page runs (test/run-vectors.js).
 */
var TsfCore = (function () {
  "use strict";

  var C = TsfCrypto;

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
        if (typeof t.in !== "number" || typeof t.out !== "number") throw refuse("invalid-field", "fiat." + c + " totals");
      });
    }
    return { header: h, bytes: bytes, sig: sig };
  }

  function checkSeal(parsed, issuer) {
    if (!issuer || issuer.issuer !== parsed.header.issuer || !Array.isArray(issuer.keys)) return "no-key";
    var key = issuer.keys.filter(function (k) { return k && k.keyId === parsed.header.keyId && wellFormedKey(k); })[0];
    if (!key) return "no-key";
    try { if (!C.schnorr.verify(parsed.sig, tagged("TSF/1 header", parsed.bytes), unhex(key.publicKey))) return "bad-signature"; }
    catch (e) { return "bad-signature"; }
    // SPEC 13.3: a leaked key's seal proves nothing alone. The caller decides
    // whether it can ask the issuer's record instead.
    if (key.status === "compromised") return "key-compromised";
    var issued = parsed.header.issuedAt.slice(0, 10);
    if (issued < key.validFrom || issued > (key.retiredAt || "9999-12-31")) return "key-dates";
    return "ok";
  }

  function wellFormedKey(k) {
    function day(v) { return typeof v === "string" && DAY.test(v) && validDay(v); }
    return typeof k.publicKey === "string" && HEX64.test(k.publicKey) &&
      ["current", "retired", "compromised"].indexOf(k.status) >= 0 && day(k.validFrom) &&
      ("retiredAt" in k ? day(k.retiredAt) : k.status === "current");
  }

  // SPEC 11.4: two well-formed instants, standing now, for at most 30 days.
  // Anything else is ignored, as if the issuer had sent none.
  function advanceConfirmation(rec, now) {
    var c = rec && rec.ownerConfirmation;
    if (!c || typeof c !== "object" || !INSTANT.test(c.confirmedAt || "") || !INSTANT.test(c.expiresAt || "")) return null;
    var from = Date.parse(c.confirmedAt), to = Date.parse(c.expiresAt);
    if (isNaN(from) || isNaN(to) || from > now || to <= now || to - from > 30 * 86400000) return null;
    return { on: c.confirmedAt.slice(0, 10), until: c.expiresAt.slice(0, 10) };
  }

  return { parseToken: parseToken, checkSeal: checkSeal, advanceConfirmation: advanceConfirmation, concat: concat, hex: hex, HEX64: HEX64 };
})();
