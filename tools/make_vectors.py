#!/usr/bin/env python3
"""Regenerates test-vectors/tsf1.json, examples/sample-statement.pdf and the
example issuer files from invented data.

  python3 -I tools/make_vectors.py

Everything here is invented: the issuer is "Example Wallet" at example.com
(a domain reserved for documentation), and its key is secret key 3, a public
test key from BIP-340's own test vectors. Never use these keys for anything.

The output is deterministic. If running this changes any committed file, the
format has changed: see "Versioning" in SPEC.md.
"""

import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tsf  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ISSUER_KEY = "0000000000000000000000000000000000000000000000000000000000000003"
RETIRED_KEY = "0000000000000000000000000000000000000000000000000000000000000005"
OTHER_KEY = "0000000000000000000000000000000000000000000000000000000000000002"
LEAKED_KEY = "000000000000000000000000000000000000000000000000000000000000000b"
VERIFY_PAGE = "https://tando.me/verify"


def h(text):
    return hashlib.sha256(text.encode()).hexdigest()


# An invented account: the fingerprint is SHA-256 of an invented account key.
ACCOUNT = hashlib.sha256(bytes.fromhex(tsf.public_key("07" * 32))).hexdigest()

META = {
    "issuer": "example.com",
    "keyId": "2026-11",
    "statementNo": "EW-2026-09-0042",
    "account": ACCOUNT,
    "periodStart": "2026-09-01",
    "periodEnd": "2026-09-30",
    "utcOffset": "+03:00",
    "issuedAt": "2026-10-01T06:00:00Z",
}

PREIMAGES = {n: h(f"example preimage {n}") for n in (1, 2, 3, 5)}


def ln(n):
    return hashlib.sha256(bytes.fromhex(PREIMAGES[n])).hexdigest()


ROWS = [
    {"i": 1, "t": "2026-09-03T06:12:45Z", "dir": "out", "sats": 41250, "ln": ln(1), "type": "Send Money",
     "fiat": {"rail": "mpesa-ke", "currency": "KES", "amountMinor": 618700, "ref": "SJ31QK2M4P"}},
    {"i": 2, "t": "2026-09-09T14:02:10Z", "dir": "in", "sats": 25000, "ln": ln(2), "type": "Received"},
    {"i": 3, "t": "2026-09-14T20:59:59Z", "dir": "out", "sats": 3334, "ln": ln(3), "type": "Buy Goods",
     "fiat": {"rail": "mpesa-ke", "currency": "KES", "amountMinor": 50000, "ref": "SJE4LN8X2C"}},
    {"i": 4, "t": "2026-09-22T09:40:00Z", "dir": "out", "sats": 120000, "tx": h("example txid") + ":1",
     "type": "Bank Transfer",
     "fiat": {"rail": "pesalink-ke", "currency": "KES", "amountMinor": 1800000, "ref": "PL7731904452"}},
    {"i": 5, "t": "2026-09-30T20:30:00Z", "dir": "in", "sats": 64000, "ln": ln(5), "type": "Buy Bitcoin",
     "fiat": {"rail": "mpesa-ke", "currency": "KES", "amountMinor": 960000, "ref": "SJU7RT5B9D"}},
]

# --------------------------------------------------------------- printing
# How each leaf value appears on the page. These are the only transforms the
# spec allows (SPEC.md, "What the page must show").


def local_time(utc_iso, offset):
    import datetime
    sign = 1 if offset[0] == "+" else -1
    delta = datetime.timedelta(hours=int(offset[1:3]), minutes=int(offset[4:6])) * sign
    t = datetime.datetime.strptime(utc_iso, "%Y-%m-%dT%H:%M:%SZ") + delta
    return t.strftime("%Y-%m-%d %H:%M:%S")


def btc(sats):
    return f"{sats // 100_000_000}.{sats % 100_000_000:08d}"


def money(minor, digits=2):
    whole, frac = divmod(minor, 10**digits)
    s = f"{whole:,}"
    return s + (f".{frac:0{digits}d}" if digits else "")


def printed(row, offset):
    p = {
        "no": f"{row['i']:02d}",
        "time": local_time(row["t"], offset),
        "direction": "Sent" if row["dir"] == "out" else "Received",
        "type": row["type"],
        "btc": btc(row["sats"]),
    }
    if "ln" in row:
        p["lightning"] = row["ln"]
    else:
        p["onchain"] = row["tx"]
    if "fiat" in row:
        f = row["fiat"]
        p.update({"rail": f["rail"], "currency": f["currency"], "amount": money(f["amountMinor"]), "ref": f["ref"]})
    return p


# --------------------------------------------------------------------- PDF

def pdf_escape(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(header, token, rows):
    verify_url = VERIFY_PAGE + "#" + token
    sats_in, sats_out = header["satsIn"], header["satsOut"]
    kes = header["fiat"]["KES"]
    lines = [
        ("F2", 15, "Example Wallet: Bitcoin Account Statement"),
        ("F1", 8, "SAMPLE ONLY. Invented issuer, invented account, invented payments. Tando Statement Format tsf/1."),
        ("F1", 9, ""),
        ("F1", 9, f"Statement number   {header['statementNo']}"),
        ("F1", 9, f"Issuer             example.com (Example Wallet)"),
        ("F1", 9, f"Period             {header['periodStart']} to {header['periodEnd']} (times are UTC{header['utcOffset']})"),
        ("F1", 9, f"Issued             {local_time(header['issuedAt'], header['utcOffset'])}"),
        ("F1", 9, "Account            " + " ".join(header["account"][i:i + 4] for i in range(0, 32, 4))),
        ("F1", 9, "                   " + " ".join(header["account"][i:i + 4] for i in range(32, 64, 4))),
        ("F1", 9, ""),
        ("F2", 10, "Summary"),
        ("F1", 9, f"Payments           {header['count']}"),
        ("F1", 9, f"Bitcoin received   {btc(sats_in)} BTC"),
        ("F1", 9, f"Bitcoin sent       {btc(sats_out)} BTC"),
        ("F1", 9, f"KES received       {money(kes['in'])}"),
        ("F1", 9, f"KES paid out       {money(kes['out'])}"),
        ("F1", 9, ""),
        ("F2", 10, "Payments"),
    ]
    for r in rows:
        p = printed(r, header["utcOffset"])
        lines.append(("F1", 8, f"{p['no']}  {p['time']}  {p['direction']:<8}  {p['type']:<13}  {p['btc']} BTC"
                      + (f"  {p['currency']} {p['amount']}  {p['rail']}  ref {p['ref']}" if "rail" in p else "")))
        proof = ("Lightning payment hash " + p["lightning"]) if "lightning" in p else ("On-chain output " + p["onchain"])
        lines.append(("F1", 7, "      " + proof))
    lines += [
        ("F1", 9, ""),
        ("F2", 10, "Payment proofs"),
        ("F1", 8, "A Lightning payment is settled when the payer holds the preimage whose SHA-256 is the payment hash."),
    ]
    for n, pre in PREIMAGES.items():
        lines.append(("F1", 7, f"{n:02d}  preimage {pre}"))
    lines += [
        ("F1", 9, ""),
        ("F2", 10, "Check this statement"),
        ("F1", 8, "Open the address below, or scan the QR code printed on a real statement (omitted from this sample)."),
        ("F1", 8, "The page checks the issuer's digital seal, the issuer's record, and whether this file is the original."),
    ]
    for i in range(0, len(verify_url), 110):
        lines.append(("F1", 6, verify_url[i:i + 110]))
    lines.append(("F1", 8, f"Transaction set root  {header['merkleRoot']}"))

    content = ["BT", "50 800 Td"]
    for font, size, text in lines:
        content.append(f"/{font} {size} Tf")
        content.append(f"0 -{size + 4} Td ({pdf_escape(text)}) Tj")
    content.append("ET")
    stream = "\n".join(content).encode("ascii")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        ("<< /Title (" + pdf_escape(header["statementNo"]) + ") /Producer (tools/make_vectors.py) /Keywords ("
         + tsf.PDF_MARKER + " " + token + ") >>").encode("ascii"),
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 7 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


# ----------------------------------------------------------------- vectors

def write(path, data):
    full = os.path.join(ROOT, path)
    mode = "wb" if isinstance(data, bytes) else "w"
    with open(full, mode, **({} if mode == "wb" else {"encoding": "utf-8", "newline": "\n"})) as f:
        f.write(data)


def signed_token(header_bytes, key=ISSUER_KEY):
    sig = tsf.schnorr_sign(tsf.header_digest(header_bytes), key)
    return tsf.token_from_parts(header_bytes, sig)


def main():
    header = tsf.build_header(META, ROWS)
    canonical = tsf.canonical_json(header)
    token, sig = tsf.make_token(header, ISSUER_KEY)
    pdf = make_pdf(header, token, ROWS)
    doc_sha = hashlib.sha256(pdf).hexdigest()

    # Negative cases: each must be refused with the stated result.
    def variant(**changes):
        return dict(header, **changes)

    non_canonical = json.dumps(header, separators=(",", ":")).encode()  # insertion order, not sorted
    assert non_canonical != canonical.encode()
    float_bytes = canonical.replace('"satsIn":' + str(header["satsIn"]), '"satsIn":89000.0').encode()
    negatives = [
        {"name": "edited-total", "expect": "bad-signature",
         "about": "satsOut raised by 1 after signing; the original signature is kept",
         "token": tsf.token_from_parts(tsf.canonical_json(variant(satsOut=header["satsOut"] + 1)).encode(), sig)},
        {"name": "wrong-key", "expect": "bad-signature",
         "about": "a correct header signed with a key the issuer never published, under the issuer's keyId",
         "token": signed_token(canonical.encode(), OTHER_KEY)},
        {"name": "unknown-key-id", "expect": "no-key",
         "about": "signed, but its keyId is not in the issuer's statements.json",
         "token": signed_token(tsf.canonical_json(variant(keyId="2099-01")).encode())},
        {"name": "not-canonical", "expect": "not-canonical",
         "about": "validly signed, but the header bytes are not in canonical form (keys unsorted)",
         "token": signed_token(non_canonical)},
        {"name": "float", "expect": "not-canonical",
         "about": "validly signed, but a number is written as a decimal",
         "token": signed_token(float_bytes)},
        {"name": "future-format", "expect": "unsupported-format",
         "about": "a format this verifier does not know",
         "token": signed_token(tsf.canonical_json(variant(format="tsf/9")).encode())},
        {"name": "bad-issuer", "expect": "invalid-field",
         "about": "issuer is not a lowercase hostname",
         "token": signed_token(tsf.canonical_json(variant(issuer="Example.COM")).encode())},
        {"name": "two-parts-missing", "expect": "malformed",
         "about": "no signature part",
         "token": tsf.b64url(canonical.encode())},
        {"name": "bad-base64-length", "expect": "malformed",
         "about": "the signature part has a length no base64url text can have",
         "token": tsf.b64url(canonical.encode()) + ".abcde"},
    ]

    # Every case below is validly signed unless it says otherwise, so the
    # only thing a verifier can refuse it for is the rule it names.
    def sealed(name, expect, about, text):
        data = text if isinstance(text, bytes) else text.encode()
        negatives.append({"name": name, "expect": expect, "about": about, "token": signed_token(data)})

    def changed(name, expect, about, **changes):
        sealed(name, expect, about, tsf.canonical_json(variant(**changes)))

    def rewritten(name, expect, about, old, new):
        assert canonical.count(old) == 1, old
        sealed(name, expect, about, canonical.replace(old, new))

    count = '"count":' + str(header["count"])
    kes = header["fiat"]["KES"]
    sealed("missing-field", "invalid-field", "the header has no merkleRoot",
           tsf.canonical_json({k: v for k, v in header.items() if k != "merkleRoot"}))
    changed("unknown-field", "invalid-field", "the header has a key tsf/1 does not define", note="x")
    changed("period-reversed", "invalid-field", "periodEnd is before periodStart",
            periodStart="2026-09-30", periodEnd="2026-09-01")
    changed("impossible-date", "invalid-field", "periodEnd is a day that does not exist", periodEnd="2026-09-31")
    changed("bad-utc-offset", "invalid-field", "utcOffset is beyond +14:00", utcOffset="+15:00")
    changed("bad-issued-at", "invalid-field", "issuedAt is not a UTC instant", issuedAt="2026-10-01 06:00:00")
    changed("bad-statement-number", "invalid-field", "statementNo has lowercase letters", statementNo="ew-2026-09-0042")
    changed("count-as-text", "invalid-field", "count is a string, not an integer", count=str(header["count"]))
    changed("fiat-total-as-text", "invalid-field", "a fiat total is a string, not an integer",
            fiat={"KES": {"in": str(kes["in"]), "out": kes["out"]}})
    changed("fiat-missing-side", "invalid-field", "a fiat currency has no out total", fiat={"KES": {"in": kes["in"]}})
    changed("fiat-empty", "invalid-field", "fiat is present but empty", fiat={})
    changed("fiat-bad-currency", "invalid-field", "a fiat currency code is not three capital letters", fiat={"kes": kes})
    changed("other-issuer", "no-key", "sealed with the issuer's key, but the header names another domain",
            issuer="other.example")
    rewritten("negative-number", "not-canonical", "a number is negative", count, '"count":-1')
    rewritten("number-too-large", "not-canonical", "a number is above 2^53 - 1", count, '"count":9007199254740992')
    rewritten("array-value", "not-canonical", "a value is an array", count, '"count":[5]')
    rewritten("boolean-value", "not-canonical", "a value is true", count, '"count":true')
    rewritten("null-value", "not-canonical", "a value is null", count, '"count":null')
    rewritten("duplicate-key", "not-canonical", "a key appears twice", count, count + "," + count)
    rewritten("whitespace", "not-canonical", "a space follows a colon", count, '"count": ' + str(header["count"]))
    rewritten("escaped-character", "not-canonical", "a letter is written as a \\u escape",
              '"statementNo":"E', '"statementNo":"\\u0045')
    sealed("non-ascii-bytes", "malformed", "the header bytes are not ASCII",
           canonical.replace('"statementNo":"E', '"statementNo":"\u00c9').encode("utf-8"))
    sealed("not-an-object", "malformed", "the header is a JSON string, not an object", '"tsf/1"')
    sealed("not-json", "malformed", "the header is not JSON", "tsf/1 statement")
    negatives += [
        {"name": "three-parts", "expect": "malformed", "about": "a third part follows the signature",
         "token": token + ".AAAA"},
        {"name": "short-signature", "expect": "malformed", "about": "the signature is 63 bytes",
         "token": tsf.token_from_parts(canonical.encode(), sig[:63])},
        {"name": "too-long", "expect": "malformed", "about": "the token is over 4,096 characters",
         "token": "A" * 4100 + "." + tsf.b64url(sig)},
    ]

    # SPEC 3.2: what a key's status and dates mean for a seal it made.
    def sealed_by(name, expect, about, key, **changes):
        negatives.append({"name": name, "expect": expect, "about": about,
                          "token": signed_token(tsf.canonical_json(variant(**changes)).encode(), key)})

    sealed_by("compromised-key", "key-compromised",
              "validly sealed, by a key the issuer has since reported as leaked. An offline tool refuses it; "
              "a verify page goes on to the issuer's record, which decides",
              LEAKED_KEY, keyId="2025-11", issuedAt="2026-03-01T06:00:00Z")
    sealed_by("before-key-dates", "key-dates", "issuedAt is the day before the key's validFrom",
              RETIRED_KEY, keyId="2026-05", issuedAt="2026-04-30T23:59:59Z")
    sealed_by("after-key-dates", "key-dates", "issuedAt is the day after the key's retiredAt",
              RETIRED_KEY, keyId="2026-05", issuedAt="2026-10-02T00:00:00Z")

    # Rows a holder might present. Each is checked against the sample token
    # unless it carries its own.
    def rows_with(change):
        rows = [printed(r, META["utcOffset"]) for r in ROWS]
        change(rows)
        return rows

    def row_case(name, expect, about, change, case_token=None):
        case = {"name": name, "expect": expect, "about": about, "printed": rows_with(change)}
        if case_token:
            case["token"] = case_token
        return case

    def swap_times(rows):
        rows[1]["time"], rows[2]["time"] = rows[2]["time"], rows[1]["time"]

    row_cases = [
        row_case("row-removed", "row-count", "the last row is left out", lambda r: r.pop()),
        row_case("direction-flipped", "root-mismatch", "row 02 is printed as Sent",
                 lambda r: r[1].update(direction="Sent")),
        row_case("totals-not-sums", "totals-mismatch",
                 "the true rows, under a validly sealed header whose satsIn is 1 too high",
                 lambda r: None, signed_token(tsf.canonical_json(variant(satsIn=header["satsIn"] + 1)).encode())),
        row_case("number-gap", "invalid-row", "row 03 is numbered 07", lambda r: r[2].update(no="07")),
        row_case("out-of-order", "invalid-row", "rows 02 and 03 have each other's times", swap_times),
        row_case("two-references", "invalid-row", "row 04 has a Lightning hash as well as its on-chain output",
                 lambda r: r[3].update(lightning=ROWS[0]["ln"])),
        row_case("no-reference", "invalid-row", "row 02 has neither a Lightning hash nor an on-chain output",
                 lambda r: r[1].pop("lightning")),
        row_case("unknown-column", "invalid-row", "row 01 has a value tsf/1 does not define",
                 lambda r: r[0].update(note="x")),
        row_case("type-too-long", "invalid-row", "row 01's type is 41 characters", lambda r: r[0].update(type="T" * 41)),
        row_case("bad-rail", "invalid-row", "row 01's rail is not lowercase letters, digits and hyphens",
                 lambda r: r[0].update(rail="MPESA KE")),
        row_case("ref-too-long", "invalid-row", "row 01's reference is 65 characters", lambda r: r[0].update(ref="R" * 65)),
        row_case("fiat-incomplete", "invalid-row", "row 01 has a rail and an amount but no reference",
                 lambda r: r[0].pop("ref")),
        row_case("btc-seven-decimals", "invalid-row", "row 01's bitcoin amount shows 7 decimals",
                 lambda r: r[0].update(btc=r[0]["btc"][:-1])),
    ]

    # SPEC 11.4: when a verify page shows a confirmation in advance.
    confirmation_cases = {
        "about": "ownerConfirmation values from a status response, judged at the instant `now`",
        "now": "2026-12-10T12:00:00Z",
        "cases": [
            {"name": "standing", "expect": "shown", "about": "stands now, for exactly 30 days",
             "ownerConfirmation": {"confirmedAt": "2026-12-01T09:00:00Z", "expiresAt": "2026-12-31T09:00:00Z"}},
            {"name": "expired", "expect": "ignored", "about": "expired one second ago",
             "ownerConfirmation": {"confirmedAt": "2026-12-01T09:00:00Z", "expiresAt": "2026-12-10T11:59:59Z"}},
            {"name": "expires-now", "expect": "ignored", "about": "expires at this instant",
             "ownerConfirmation": {"confirmedAt": "2026-12-01T09:00:00Z", "expiresAt": "2026-12-10T12:00:00Z"}},
            {"name": "future-dated", "expect": "ignored", "about": "confirmed one second from now",
             "ownerConfirmation": {"confirmedAt": "2026-12-10T12:00:01Z", "expiresAt": "2026-12-20T12:00:00Z"}},
            {"name": "over-30-days", "expect": "ignored", "about": "stands for 30 days and one second",
             "ownerConfirmation": {"confirmedAt": "2026-12-01T09:00:00Z", "expiresAt": "2026-12-31T09:00:01Z"}},
            {"name": "no-expiry", "expect": "ignored", "about": "expiresAt is missing",
             "ownerConfirmation": {"confirmedAt": "2026-12-01T09:00:00Z"}},
            {"name": "dates-not-instants", "expect": "ignored", "about": "dates where instants are required",
             "ownerConfirmation": {"confirmedAt": "2026-12-01", "expiresAt": "2026-12-31"}},
            {"name": "not-an-object", "expect": "ignored", "about": "a bare true",
             "ownerConfirmation": True},
        ],
    }
    edited_rows = [printed(r, META["utcOffset"]) for r in ROWS]
    edited_rows[3]["amount"] = "1,900,000.00"
    signed_by_retired = signed_token(tsf.canonical_json(variant(keyId="2026-05")).encode(), RETIRED_KEY)

    vectors = {
        "description": "Tando Statement Format tsf/1 test vectors. Invented data. Generated by tools/make_vectors.py; "
                       "any change to a value here is a format change (SPEC.md, Versioning).",
        "issuerKeys": {
            "note": "BIP-340 test keys (secret keys 3 and 5). Public knowledge: never use them for real statements.",
            "statementsJson": "examples/example.com/.well-known/statements.json",
            "current": {"keyId": "2026-11", "publicKey": tsf.public_key(ISSUER_KEY), "secretKey": ISSUER_KEY},
            "retired": {"keyId": "2026-05", "publicKey": tsf.public_key(RETIRED_KEY), "secretKey": RETIRED_KEY},
        },
        "rows": [
            {"leaf": r, "canonical": tsf.canonical_json(r), "leafHash": tsf.leaf_hash(r).hex(),
             "printed": printed(r, META["utcOffset"])}
            for r in ROWS
        ],
        "merkleRoot": header["merkleRoot"],
        "header": header,
        "canonicalHeader": canonical,
        "headerDigest": tsf.header_digest(canonical.encode()).hex(),
        "signature": sig.hex(),
        "token": token,
        "verifyUrl": VERIFY_PAGE + "#" + token,
        "pdf": {"file": "examples/sample-statement.pdf", "sha256": doc_sha,
                "keywords": tsf.PDF_MARKER + " " + token},
        "statusResponse": {"status": "issued", "documentSha256": doc_sha},
        "retiredKeyToken": {"about": "signed by the retired key; must still verify (retired keys stay published)",
                            "expect": "ok", "token": signed_by_retired},
        "negative": negatives,
        "editedRows": {"about": "the printed rows with row 04's amount changed; rebuilding must give a different root",
                       "expect": "root-mismatch", "printed": edited_rows},
        "rowCases": row_cases,
        "ownerConfirmationCases": confirmation_cases,
        "merkleShapes": {
            "about": "roots for the first n rows, to pin the odd-node rule",
            "roots": {str(n): tsf.merkle_root(ROWS[:n]) for n in range(0, 6)},
        },
    }
    write("test-vectors/tsf1.json", json.dumps(vectors, indent=2) + "\n")
    write("examples/sample-statement.pdf", pdf)

    well_known = {
        "formats": ["tsf/1"],
        "issuer": "example.com",
        "name": "Example Wallet",
        "verify": VERIFY_PAGE,
        "api": "https://api.example.com/statements",
        "ownerCheck": True,
        "ownerConfirmation": True,
        "keys": [
            {"keyId": "2026-11", "publicKey": tsf.public_key(ISSUER_KEY), "status": "current", "validFrom": "2026-10-01"},
            {"keyId": "2026-05", "publicKey": tsf.public_key(RETIRED_KEY), "status": "retired",
             "validFrom": "2026-05-01", "retiredAt": "2026-10-01"},
            {"keyId": "2025-11", "publicKey": tsf.public_key(LEAKED_KEY), "status": "compromised",
             "validFrom": "2025-11-01", "retiredAt": "2026-05-01"},
        ],
    }
    os.makedirs(os.path.join(ROOT, "examples/example.com/.well-known"), exist_ok=True)
    write("examples/example.com/.well-known/statements.json", json.dumps(well_known, indent=2) + "\n")
    write("examples/example.com/status.json", json.dumps(vectors["statusResponse"]) + "\n")
    print(f"header {len(canonical)} bytes, token {len(token)} chars, verify URL {len(VERIFY_PAGE) + 1 + len(token)} chars")
    print(f"pdf {len(pdf)} bytes sha256 {doc_sha}")


if __name__ == "__main__":
    main()
