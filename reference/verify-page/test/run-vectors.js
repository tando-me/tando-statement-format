#!/usr/bin/env node
/* Runs test-vectors/tsf1.json against the code the reference page runs.
 *
 *   node reference/verify-page/test/run-vectors.js
 *
 * Node 18+, no dependencies. The two scripts are loaded the way a browser
 * loads them: as plain scripts sharing one global scope.
 */
"use strict";

var fs = require("fs"), path = require("path"), vm = require("vm");

var page = path.join(__dirname, ".."), root = path.join(page, "..", "..");
var scope = vm.createContext({ TextEncoder: TextEncoder, TextDecoder: TextDecoder, atob: atob });
["vendor/noble-bip340.js", "core.js"].forEach(function (f) {
  vm.runInContext(fs.readFileSync(path.join(page, f), "utf8"), scope, { filename: f });
});
var Core = scope.TsfCore;

var v = JSON.parse(fs.readFileSync(path.join(root, "test-vectors/tsf1.json"), "utf8"));
var issuer = JSON.parse(fs.readFileSync(path.join(root, v.issuerKeys.statementsJson), "utf8"));

function verify(token) {
  var parsed;
  try { parsed = Core.parseToken(token); } catch (e) { return e.code || "threw: " + e.message; }
  return Core.checkSeal(parsed, issuer);
}

var cases = [["sample statement", verify(v.token), "ok"], ["retired key", verify(v.retiredKeyToken.token), "ok"]];
v.negative.forEach(function (n) { cases.push([n.name, verify(n.token), n.expect]); });

var oc = v.ownerConfirmationCases, now = Date.parse(oc.now);
oc.cases.forEach(function (c) {
  var got = Core.advanceConfirmation({ ownerConfirmation: c.ownerConfirmation }, now) ? "shown" : "ignored";
  cases.push(["confirmation in advance: " + c.name, got, c.expect]);
});

var failed = 0;
cases.forEach(function (c) {
  var ok = c[1] === c[2];
  if (!ok) failed++;
  console.log((ok ? "ok   " : "FAIL ") + c[0] + ": " + c[1] + (ok ? "" : " (expected " + c[2] + ")"));
});
process.exit(failed ? 1 : 0);
