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
            {"keyId": "2026-11", "publicKey": tsf.public_key(ISSUER_KEY), "status": "current", "validFrom": "2026-11-01"},
            {"keyId": "2026-05", "publicKey": tsf.public_key(RETIRED_KEY), "status": "retired",
             "validFrom": "2026-05-01", "retiredAt": "2026-11-01"},
        ],
    }
    os.makedirs(os.path.join(ROOT, "examples/example.com/.well-known"), exist_ok=True)
    write("examples/example.com/.well-known/statements.json", json.dumps(well_known, indent=2) + "\n")
    write("examples/example.com/status.json", json.dumps(vectors["statusResponse"]) + "\n")
    print(f"header {len(canonical)} bytes, token {len(token)} chars, verify URL {len(VERIFY_PAGE) + 1 + len(token)} chars")
    print(f"pdf {len(pdf)} bytes sha256 {doc_sha}")


if __name__ == "__main__":
    main()
