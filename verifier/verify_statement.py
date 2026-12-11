#!/usr/bin/env python3
"""Offline checker for Tando Statement Format (tsf/1) statements.
Python 3.9+ standard library only. Written from SPEC.md, not from the issuing
code in tools/, so the two agreeing on the test vectors is evidence that the
spec says what it means.

  python3 -I verifier/verify_statement.py --vectors test-vectors/tsf1.json
  python3 -I verifier/verify_statement.py <token, verify URL or PDF> <statements.json path or URL> [rows.json]

What this proves: the statement's details carry the issuer's digital seal,
and (given the printed rows) that the rows on the page are the rows that were
sealed. What it cannot prove offline: that the issuer still stands behind the
statement (not withdrawn), and that a PDF is the original file. Those need
the issuer's status API, which a verify page calls.
"""

import base64
import datetime
import hashlib
import json
import re
import sys
import urllib.request

# ------------------------------------------------------- BIP-340 verify

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)


def _add(a, b):
    if a is None:
        return b
    if b is None:
        return a
    if a[0] == b[0] and a[1] != b[1]:
        return None
    if a == b:
        lam = 3 * a[0] * a[0] * pow(2 * a[1], P - 2, P) % P
    else:
        lam = (b[1] - a[1]) * pow(b[0] - a[0], P - 2, P) % P
    x = (lam * lam - a[0] - b[0]) % P
    return (x, (lam * (a[0] - x) - a[1]) % P)


def _mul(pt, k):
    acc = None
    while k:
        if k & 1:
            acc = _add(acc, pt)
        pt = _add(pt, pt)
        k >>= 1
    return acc


def tagged(tag, data):
    t = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(t + t + data).digest()


def schnorr_verify(msg, pub, sig):
    if len(pub) != 32 or len(sig) != 64:
        return False
    x = int.from_bytes(pub, "big")
    if x >= P:
        return False
    y_sq = (pow(x, 3, P) + 7) % P
    y = pow(y_sq, (P + 1) // 4, P)
    if y * y % P != y_sq:
        return False
    point = (x, y if y % 2 == 0 else P - y)
    r = int.from_bytes(sig[:32], "big")
    s = int.from_bytes(sig[32:], "big")
    if r >= P or s >= N:
        return False
    e = int.from_bytes(tagged("BIP0340/challenge", sig[:32] + pub + msg), "big") % N
    big_r = _add(_mul(G, s), _mul(point, N - e))
    return big_r is not None and big_r[1] % 2 == 0 and big_r[0] == r


# ------------------------------------------------------------- parsing

class Refused(Exception):
    def __init__(self, code, detail):
        super().__init__(f"{code}: {detail}")
        self.code = code


PRINTABLE = re.compile(r"^[\x20-\x7e]*$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
INSTANT = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
HOST = re.compile(r"^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")
HEADER_RULES = {
    "format": None,  # checked first, separately
    "issuer": HOST,
    "keyId": re.compile(r"^[A-Za-z0-9._-]{1,32}$"),
    "statementNo": re.compile(r"^[A-Z0-9-]{1,40}$"),
    "account": HEX64,
    "periodStart": DAY,
    "periodEnd": DAY,
    "utcOffset": re.compile(r"^[+-](0\d|1[0-4]):[0-5]\d$"),
    "issuedAt": INSTANT,
    "count": int,
    "satsIn": int,
    "satsOut": int,
    "merkleRoot": HEX64,
}
OPTIONAL_HEADER = {"fiat"}


def canonical(value):
    """Canonical JSON within the tsf/1 subset; raises on anything outside it."""
    if isinstance(value, bool) or value is None or isinstance(value, (float, list)):
        raise Refused("not-canonical", f"value not allowed in tsf/1: {value!r}")
    if isinstance(value, int):
        if not 0 <= value <= 2**53 - 1:
            raise Refused("not-canonical", "integer out of range")
        return str(value)
    if isinstance(value, str):
        if not PRINTABLE.match(value):
            raise Refused("not-canonical", "non-ASCII or control character in a string")
        return json.dumps(value)
    if isinstance(value, dict):
        return "{" + ",".join(json.dumps(k) + ":" + canonical(value[k]) for k in sorted(value)) + "}"
    raise Refused("not-canonical", f"unexpected type {type(value).__name__}")


def b64url_decode(s):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", s):
        raise Refused("malformed", "token part is not base64url")
    if len(s) % 4 == 1:
        raise Refused("malformed", "token part is not a whole number of bytes")
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def valid_day(s):
    try:
        datetime.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def parse_token(token):
    """Returns (header dict, header bytes, signature bytes) or raises Refused."""
    token = token.strip()
    if "#" in token:
        token = token.split("#", 1)[1]
    if len(token) > 4096:
        raise Refused("malformed", "token too long")
    parts = token.split(".")
    if len(parts) != 2:
        raise Refused("malformed", "a token has exactly two parts")
    header_bytes, sig = b64url_decode(parts[0]), b64url_decode(parts[1])
    if len(sig) != 64:
        raise Refused("malformed", "signature is not 64 bytes")
    try:
        header = json.loads(header_bytes.decode("ascii"), parse_float=float, parse_int=int)
    except (UnicodeDecodeError, ValueError, RecursionError):
        raise Refused("malformed", "header is not ASCII JSON")
    if not isinstance(header, dict):
        raise Refused("malformed", "header is not a JSON object")
    if header.get("format") != "tsf/1":
        raise Refused("unsupported-format", f"format {header.get('format')!r}")
    try:
        canonical_bytes = canonical(header).encode()
    except RecursionError:
        raise Refused("malformed", "header is nested too deeply")
    if canonical_bytes != header_bytes:
        raise Refused("not-canonical", "header bytes are not the canonical form of the header")
    check_header(header)
    return header, header_bytes, sig


def check_header(h):
    for key in h:
        if key not in HEADER_RULES and key not in OPTIONAL_HEADER:
            raise Refused("invalid-field", f"unknown header field {key}")
    for key, rule in HEADER_RULES.items():
        if key not in h:
            raise Refused("invalid-field", f"missing header field {key}")
        if rule is int:
            if not isinstance(h[key], int):
                raise Refused("invalid-field", f"{key} must be an integer")
        elif rule is not None and not (isinstance(h[key], str) and rule.match(h[key])):
            raise Refused("invalid-field", f"{key} is not well formed")
    if not (valid_day(h["periodStart"]) and valid_day(h["periodEnd"]) and h["periodStart"] <= h["periodEnd"]):
        raise Refused("invalid-field", "period is not a valid date range")
    if "fiat" in h:
        if not isinstance(h["fiat"], dict) or not h["fiat"]:
            raise Refused("invalid-field", "fiat must be a non-empty object")
        for cur, t in h["fiat"].items():
            if not re.fullmatch(r"[A-Z]{3}", cur) or not isinstance(t, dict) or set(t) != {"in", "out"}:
                raise Refused("invalid-field", f"fiat.{cur} is not well formed")
            if not (isinstance(t["in"], int) and isinstance(t["out"], int)):
                raise Refused("invalid-field", f"fiat.{cur} totals must be integers")


# --------------------------------------------------------------- keys

MAX_STATEMENTS_JSON = 65536


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # SPEC 3.2: the file is served without redirects. Returning None makes
    # urllib raise on any 3xx, so another host can never supply the keys.
    def redirect_request(self, *args, **kwargs):
        return None


def load_statements_json(source):
    """Returns the parsed file, or None when it cannot be read as JSON."""
    try:
        if re.match(r"^https://", source):
            with urllib.request.build_opener(_NoRedirect).open(source, timeout=10) as r:
                data = r.read(MAX_STATEMENTS_JSON + 1)
        else:
            with open(source, "rb") as f:
                data = f.read(MAX_STATEMENTS_JSON + 1)
        if len(data) > MAX_STATEMENTS_JSON:
            return None
        return json.loads(data)
    except (OSError, ValueError, RecursionError):
        return None


def find_key(statements_json, header):
    if not isinstance(statements_json, dict) or not isinstance(statements_json.get("keys"), list):
        raise Refused("no-key", "the issuer's statements.json could not be read")
    if statements_json.get("issuer") != header["issuer"]:
        raise Refused("no-key", "statements.json belongs to a different issuer")
    for k in statements_json["keys"]:
        if isinstance(k, dict) and k.get("keyId") == header["keyId"] and well_formed_key(k):
            return k
    raise Refused("no-key", f"keyId {header['keyId']} is not published by {header['issuer']}")


def well_formed_key(k):
    def day(v):
        return isinstance(v, str) and DAY.match(v) and valid_day(v)
    return (isinstance(k.get("publicKey"), str) and HEX64.match(k["publicKey"])
            and k.get("status") in ("current", "retired", "compromised")
            and day(k.get("validFrom"))
            and (day(k["retiredAt"]) if "retiredAt" in k else k["status"] == "current"))


def check_seal(header, header_bytes, sig, statements_json):
    key = find_key(statements_json, header)
    if not schnorr_verify(tagged("TSF/1 header", header_bytes), bytes.fromhex(key["publicKey"]), sig):
        raise Refused("bad-signature", "the seal does not match these details under the issuer's key")
    # SPEC 13.3: anyone may hold a leaked key, and offline there is no record to ask.
    if key["status"] == "compromised":
        raise Refused("key-compromised", "sealed with a key the issuer has reported as leaked")
    issued = header["issuedAt"][:10]
    if issued < key["validFrom"] or issued > key.get("retiredAt", "9999-12-31"):
        raise Refused("key-dates", "issued outside the dates the issuer used this key")


# --------------------------------------------------------------- rows

# A printed row, as SPEC.md section 5.1 allows it to appear: column -> rule.
# Required columns have no "?"; the four local-money columns come together.
ROW_COLUMNS = {
    "no": re.compile(r"^\d{1,9}$"),
    "time": re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$"),
    "direction": re.compile(r"^(Sent|Received)$"),
    "btc": re.compile(r"^\d{1,8}\.\d{8}$"),
    "type?": re.compile(r"^[\x20-\x7e]{1,40}$"),
    "lightning?": HEX64,
    "onchain?": re.compile(r"^[0-9a-f]{64}:(0|[1-9]\d{0,9})$"),
    "rail?": re.compile(r"^[a-z0-9-]{1,40}$"),
    "currency?": re.compile(r"^[A-Z]{3}$"),
    "amount?": re.compile(r"^(\d{1,3}(,\d{3})*|\d+)(\.\d+)?$"),
    "ref?": re.compile(r"^[\x20-\x7e]{1,64}$"),
}
FIAT_COLUMNS = {"rail", "currency", "amount", "ref"}


def check_printed_row(p, position):
    """Refuses a row that breaks a rule of SPEC.md section 5, whatever it hashes to."""
    def bad(why):
        return Refused("invalid-row", f"row {position}: {why}")
    if not isinstance(p, dict):
        raise bad("not an object")
    known = {c.rstrip("?") for c in ROW_COLUMNS}
    if set(p) - known:
        raise bad("has a value tsf/1 does not define")
    for column, rule in ROW_COLUMNS.items():
        name = column.rstrip("?")
        if name not in p:
            if not column.endswith("?"):
                raise bad(f"{name} is missing")
        elif not (isinstance(p[name], str) and rule.match(p[name])):
            raise bad(f"{name} is not well formed")
    if int(p["no"]) != position:
        raise bad("rows are numbered from 1 with no gaps")
    if ("lightning" in p) == ("onchain" in p):
        raise bad("needs a Lightning hash or an on-chain output, not both")
    if FIAT_COLUMNS & set(p) and not FIAT_COLUMNS <= set(p):
        raise bad("the local-money values come together or not at all")


def leaf_from_printed(p, offset):
    sign = 1 if offset[0] == "+" else -1
    delta = datetime.timedelta(hours=int(offset[1:3]), minutes=int(offset[4:6])) * sign
    try:
        local = datetime.datetime.strptime(p["time"], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise Refused("invalid-row", f"row {p['no']}: not a real date and time")
    whole, _, frac = p["btc"].partition(".")
    leaf = {
        "i": int(p["no"]),
        "t": (local - delta).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "dir": {"Sent": "out", "Received": "in"}[p["direction"]],
        "sats": int(whole) * 100_000_000 + int(frac),
    }
    if "type" in p:
        leaf["type"] = p["type"]
    if "lightning" in p:
        leaf["ln"] = p["lightning"]
    if "onchain" in p:
        leaf["tx"] = p["onchain"]
    if "rail" in p:
        leaf["fiat"] = {
            "rail": p["rail"],
            "currency": p["currency"],
            "amountMinor": int(p["amount"].replace(",", "").replace(".", "")),
            "ref": p["ref"],
        }
    return leaf


def check_rows(header, printed_rows):
    if not isinstance(printed_rows, list):
        raise Refused("invalid-row", "the rows are not a list")
    for position, p in enumerate(printed_rows, 1):
        check_printed_row(p, position)
    leaves = [leaf_from_printed(p, header["utcOffset"]) for p in printed_rows]
    if any(a["t"] > b["t"] for a, b in zip(leaves, leaves[1:])):
        raise Refused("invalid-row", "rows are not in time order, oldest first")
    if len(leaves) != header["count"]:
        raise Refused("row-count", f"the page shows {len(leaves)} rows, the seal covers {header['count']}")
    level = [tagged("TSF/1 leaf", canonical(l).encode()) for l in leaves]
    while len(level) > 1:
        level = [tagged("TSF/1 node", level[i] + level[i + 1]) if i + 1 < len(level) else level[i]
                 for i in range(0, len(level), 2)]
    root = level[0].hex() if level else "0" * 64
    if root != header["merkleRoot"]:
        raise Refused("root-mismatch", "the rows on the page are not the rows that were sealed")
    sums = {"in": 0, "out": 0}
    fiat = {}
    for l in leaves:
        sums[l["dir"]] += l["sats"]
        if "fiat" in l:
            f = fiat.setdefault(l["fiat"]["currency"], {"in": 0, "out": 0})
            f[l["dir"]] += l["fiat"]["amountMinor"]
    if sums != {"in": header["satsIn"], "out": header["satsOut"]} or fiat != header.get("fiat", {}):
        raise Refused("totals-mismatch", "the sealed totals are not the sums of the rows")


# ----------------------------------------------------------------- PDF

def token_from_pdf(data):
    m = re.search(rb"TSF1 ([A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)", data)
    if not m:
        raise Refused("malformed", "no tsf/1 token in this PDF's properties")
    return m.group(1).decode(), hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- main

def verify(token, statements_json, printed_rows=None, fetched_from=None):
    """Returns "ok" or the refusal code. fetched_from is the URL the keys
    came from, when they were fetched and not read from a local file."""
    try:
        header, header_bytes, sig = parse_token(token)
        if fetched_from is not None and fetched_from != f"https://{header['issuer']}/.well-known/statements.json":
            raise Refused("no-key", "the keys were not fetched from the issuer's own statements.json")
        check_seal(header, header_bytes, sig, statements_json)
        if printed_rows is not None:
            check_rows(header, printed_rows)
        return "ok"
    except Refused as r:
        return r.code


def run_vectors(path):
    import os
    with open(path, encoding="utf-8") as f:
        v = json.load(f)
    base = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    keys = load_statements_json(os.path.join(base, v["issuerKeys"]["statementsJson"]))
    printed = [r["printed"] for r in v["rows"]]
    cases = [("sample statement with its printed rows", verify(v["token"], keys, printed), "ok"),
             ("retired key", verify(v["retiredKeyToken"]["token"], keys), "ok"),
             ("edited row", verify(v["token"], keys, v["editedRows"]["printed"]), "root-mismatch")]
    cases += [(n["name"], verify(n["token"], keys), n["expect"]) for n in v["negative"]]
    cases += [("rows: " + c["name"], verify(c.get("token", v["token"]), keys, c["printed"]), c["expect"])
              for c in v["rowCases"]]
    header, header_bytes, _ = parse_token(v["token"])
    if header_bytes.decode() != v["canonicalHeader"]:
        cases.append(("canonical header", "differs", "same"))
    with open(os.path.join(base, v["pdf"]["file"]), "rb") as f:
        pdf_token, pdf_hash = token_from_pdf(f.read())
    cases.append(("sample PDF carries the token", "same" if pdf_token == v["token"] else "differs", "same"))
    cases.append(("sample PDF hash", "same" if pdf_hash == v["pdf"]["sha256"] else "differs", "same"))
    failed = 0
    for name, got, want in cases:
        ok = got == want
        failed += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {name}: {got}" + ("" if ok else f" (expected {want})"))
    return failed == 0


def main(argv):
    if len(argv) == 2 and argv[0] == "--vectors":
        return 0 if run_vectors(argv[1]) else 1
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    source = argv[0]
    rows = None
    try:
        if source.lower().endswith(".pdf"):
            with open(source, "rb") as f:
                source, digest = token_from_pdf(f.read())
            print(f"file sha256 {digest} (compare with the issuer's record on a verify page)")
        if len(argv) == 3:
            with open(argv[2], encoding="utf-8") as f:
                rows = json.load(f)
    except Refused as r:
        print(f"NOT VALID: {r.code}")
        return 1
    except (OSError, ValueError) as e:
        print(f"could not read the input: {e}")
        return 2
    fetched_from = argv[1] if argv[1].startswith("https://") else None
    result = verify(source, load_statements_json(argv[1]), rows, fetched_from)
    if result == "key-compromised":
        print("NOT VALID: key-compromised. The issuer has reported this key as leaked, so the seal alone proves\n"
              "nothing. Check the statement on a verify page, which asks the issuer's record.")
        return 1
    print("VALID: the details carry this issuer's seal" if result == "ok" else f"NOT VALID: {result}")
    return 0 if result == "ok" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
