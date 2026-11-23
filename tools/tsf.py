"""Tando Statement Format, version 1 (tsf/1): the issuing side, Python
standard library only.

This module exists to produce the test vectors and the sample statement. It
is also a readable reference for anyone building an issuer: every function
here maps to a section of SPEC.md. It is NOT production code. In particular
the BIP-340 signing below is not constant-time; use a vetted library
(libsecp256k1, @noble/curves, rust-secp256k1, ...) for real issuer keys.
"""

import base64
import hashlib
import json
import re

FORMAT = "tsf/1"
TAG_HEADER = "TSF/1 header"
TAG_LEAF = "TSF/1 leaf"
TAG_NODE = "TSF/1 node"
PDF_MARKER = "TSF1"

# ------------------------------------------------------------------ BIP-340

P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)


def _add(p1, p2):
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    if p1[0] == p2[0] and p1[1] != p2[1]:
        return None
    if p1 == p2:
        lam = (3 * p1[0] * p1[0] * pow(2 * p1[1], P - 2, P)) % P
    else:
        lam = ((p2[1] - p1[1]) * pow(p2[0] - p1[0], P - 2, P)) % P
    x3 = (lam * lam - p1[0] - p2[0]) % P
    return (x3, (lam * (p1[0] - x3) - p1[1]) % P)


def _mul(point, scalar):
    result = None
    for i in range(256):
        if (scalar >> i) & 1:
            result = _add(result, point)
        point = _add(point, point)
    return result


def tagged_hash(tag, msg):
    t = hashlib.sha256(tag.encode()).digest()
    return hashlib.sha256(t + t + msg).digest()


def public_key(seckey_hex):
    d = int(seckey_hex, 16)
    return _mul(G, d)[0].to_bytes(32, "big").hex()


def schnorr_sign(msg, seckey_hex, aux=bytes(32)):
    d0 = int(seckey_hex, 16)
    if not 1 <= d0 < N:
        raise ValueError("bad secret key")
    pt = _mul(G, d0)
    d = d0 if pt[1] % 2 == 0 else N - d0
    t = (d ^ int.from_bytes(tagged_hash("BIP0340/aux", aux), "big")).to_bytes(32, "big")
    px = pt[0].to_bytes(32, "big")
    k0 = int.from_bytes(tagged_hash("BIP0340/nonce", t + px + msg), "big") % N
    r = _mul(G, k0)
    k = k0 if r[1] % 2 == 0 else N - k0
    rx = r[0].to_bytes(32, "big")
    e = int.from_bytes(tagged_hash("BIP0340/challenge", rx + px + msg), "big") % N
    return rx + ((k + e * d) % N).to_bytes(32, "big")


# ------------------------------------------------------- canonical JSON

ASCII = re.compile(r"^[\x20-\x7e]*$")
MAX_INT = 2**53 - 1


def canonical_json(value):
    """RFC 8785 restricted to what tsf/1 allows: objects, printable-ASCII
    strings and non-negative integers. No floats, no arrays, no null, no
    booleans. Within this subset every RFC 8785 implementation, JSON.stringify
    and json.dumps produce the same bytes."""
    if isinstance(value, bool) or value is None:
        raise ValueError("booleans and null are not allowed")
    if isinstance(value, int):
        if not 0 <= value <= MAX_INT:
            raise ValueError("integer out of range")
        return str(value)
    if isinstance(value, str):
        if not ASCII.match(value):
            raise ValueError("strings must be printable ASCII")
        return json.dumps(value)
    if isinstance(value, dict):
        return "{" + ",".join(canonical_json(k) + ":" + canonical_json(value[k]) for k in sorted(value)) + "}"
    raise ValueError(f"type not allowed: {type(value).__name__}")


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


# ------------------------------------------------------------- statement

def leaf_hash(row):
    return tagged_hash(TAG_LEAF, canonical_json(row).encode())


def merkle_root(rows):
    if not rows:
        return "0" * 64
    level = [leaf_hash(r) for r in rows]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            if i + 1 < len(level):
                nxt.append(tagged_hash(TAG_NODE, level[i] + level[i + 1]))
            else:
                nxt.append(level[i])  # an odd node moves up unchanged
        level = nxt
    return level[0].hex()


def totals(rows):
    sats = {"in": 0, "out": 0}
    fiat = {}
    for r in rows:
        sats[r["dir"]] += r["sats"]
        if "fiat" in r:
            cur = fiat.setdefault(r["fiat"]["currency"], {"in": 0, "out": 0})
            cur[r["dir"]] += r["fiat"]["amountMinor"]
    return sats, fiat


def build_header(meta, rows):
    sats, fiat = totals(rows)
    header = dict(meta)
    header.update({
        "format": FORMAT,
        "count": len(rows),
        "satsIn": sats["in"],
        "satsOut": sats["out"],
        "merkleRoot": merkle_root(rows),
    })
    if fiat:
        header["fiat"] = fiat
    return header


def header_digest(header_bytes):
    return tagged_hash(TAG_HEADER, header_bytes)


def make_token(header, seckey_hex):
    header_bytes = canonical_json(header).encode()
    sig = schnorr_sign(header_digest(header_bytes), seckey_hex)
    return b64url(header_bytes) + "." + b64url(sig), sig


def token_from_parts(header_bytes, sig):
    return b64url(header_bytes) + "." + b64url(sig)
