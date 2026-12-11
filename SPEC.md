# Tando Statement Format, version 1 (`tsf/1`)

Status: **DRAFT for review.** Nothing here is final until version 1.0.0 is
tagged. After that, `tsf/1` is frozen: see [Versioning](#14-versioning).

The key words MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are used as in
RFC 2119. Plain-language reasons for each rule are in
[RATIONALE.md](RATIONALE.md); this file says only what to do.

Contents:

1. [What a statement is](#1-what-a-statement-is)
2. [Parties and checks](#2-parties-and-checks)
3. [Issuer identity and keys](#3-issuer-identity-and-keys)
4. [Canonical JSON](#4-canonical-json)
5. [Rows](#5-rows)
6. [Transaction set root](#6-transaction-set-root)
7. [The header](#7-the-header)
8. [The digital seal](#8-the-digital-seal)
9. [The token, the verify link and the PDF](#9-the-token-the-verify-link-and-the-pdf)
10. [The issuer's record and the status API](#10-the-issuers-record-and-the-status-api)
11. [The owner check (optional)](#11-the-owner-check-optional)
    (live check, and confirmation in advance)
12. [Verifying a statement](#12-verifying-a-statement)
13. [Privacy and security requirements](#13-privacy-and-security-requirements)
14. [Versioning](#14-versioning)
15. [Conformance checklists](#15-conformance-checklists)
16. [Planned and open chapters](#16-planned-and-open-chapters)

---

## 1. What a statement is

A Bitcoin Account Statement is a PDF an app issues to its customer, listing
the bitcoin payments on that customer's account over a period. Anyone the
customer shows it to can check, without trusting the customer, that:

- the details were issued by the named issuer and have not been changed
  (**digital seal**),
- the issuer still stands behind it (**issuer's record**),
- the file is the exact file that was issued (**original file**),
- the payments listed are the payments that were sealed (**transaction set
  root**),
- optionally, the person presenting it controls the account (**owner check**).

A statement records **activity**: payments made and received. It MUST NOT
claim or imply holdings, balances, net worth or creditworthiness. It is
evidence a reviewer can rely on, not a judgement about the customer.

`tsf/1` fixes the data, the seal, where the seal travels with the document,
and the conversation between a verify page and the issuer. It does not fix
the visual layout of the PDF: each issuer designs its own.

## 2. Parties and checks

| Party | Role |
|---|---|
| **Issuer** | The app or company that issues statements. Identified by a domain name. Holds a signing key, keeps a record of every statement it issues, answers status queries. |
| **Holder** | The issuer's customer. Requests a statement from the issuer and shows it to reviewers. |
| **Reviewer** | Anyone checking a statement: a visa officer, a landlord, a lender. Uses a verify page. |
| **Verify page** | A web page that runs the checks in [section 12](#12-verifying-a-statement). Any conforming verify page can check any issuer's statements. |

## 3. Issuer identity and keys

### 3.1 The issuer is a domain

An issuer is identified by a hostname it controls, written in the header's
`issuer` field. It MUST be lowercase ASCII letters, digits, hyphens and
dots, with at least one dot, no port, no trailing dot, and no IP address
(regular expression in [section 7](#7-the-header)). Internationalised
domains MUST NOT be used, in any form, because look-alike characters are the
easiest way to impersonate an issuer.

### 3.2 `statements.json`

The issuer MUST publish a JSON file at:

    https://<issuer>/.well-known/statements.json

served with `Content-Type: application/json`,
`Access-Control-Allow-Origin: *`, without a redirect, and at most 64 KB. Example: [examples/example.com/.well-known/statements.json](examples/example.com/.well-known/statements.json).

| Field | Required | Meaning |
|---|---|---|
| `formats` | yes | List of formats the issuer issues. Contains `"tsf/1"`. |
| `issuer` | yes | The issuer's domain. MUST equal the host the file is served from. |
| `name` | yes | The issuer's display name, printable ASCII, at most 60 characters. |
| `api` | yes | Base URL of the issuer's statement API ([section 10](#10-the-issuers-record-and-the-status-api)). MUST be `https://`. |
| `ownerCheck` | yes | `true` if the issuer offers the live owner check ([section 11](#11-the-owner-check-optional)), else `false`. |
| `ownerConfirmation` | no | `true` if holders can confirm a statement in advance ([section 11.4](#114-confirmation-in-advance)). Absent means `false`. |
| `verify` | no | The verify page the issuer prints on its statements. Informational. |
| `keys` | yes | Every signing key the issuer has ever used (below). |

Each entry in `keys`:

| Field | Required | Meaning |
|---|---|---|
| `keyId` | yes | Matches the header's `keyId`. `[A-Za-z0-9._-]{1,32}`. Never reused for a different key. |
| `publicKey` | yes | 32-byte x-only secp256k1 public key, 64 lowercase hex characters (BIP-340). |
| `status` | yes | `"current"` (signs new statements), `"retired"` (no longer signs) or `"compromised"` (leaked, see [section 13.3](#133-key-compromise)). |
| `validFrom` | yes | The first day the key sealed statements, as a UTC date, `YYYY-MM-DD`. |
| `retiredAt` | unless `"current"` | The last day the key sealed statements, as a UTC date. |

Rules:

- A key, once published, MUST stay published for as long as any statement
  it sealed may be checked. Retiring a key moves it to `"retired"`; it never
  removes it. Removing a key makes every statement it sealed uncheckable.
- An issuer SHOULD have exactly one `"current"` key.
- Verifiers MUST accept seals from `"retired"` keys. Whether a statement is
  still valid is the status API's answer, not the key's status.
- Verifiers MUST refuse a statement whose `issuedAt`, as a UTC date, is
  before the key's `validFrom` or after its `retiredAt` (result
  `key-dates`). Both days are included. `issuedAt` is written by whoever
  holds the key, so this does not stop a thief dating a forgery inside the
  key's dates. It does stop a retired key sealing anything dated after it
  was retired.
- A seal from a `"compromised"` key proves nothing by itself (result
  `key-compromised`). A verify page goes on to the issuer's record and
  relies on that alone. A verifier that cannot ask the issuer MUST refuse.
- A key entry with an unknown `status`, or without the dates its status
  needs, is treated as not published (`no-key`).
- Verifiers MUST fetch the file from exactly that address, MUST NOT follow
  a redirect, and MUST stop reading at 64 KB. A redirect would let another
  host supply the issuer's keys.
- Unknown fields MUST be ignored by verifiers, so issuers can add fields
  (for example a Nostr public key, see [section 16](#16-planned-and-open-chapters)).

### 3.3 The signing key

- The algorithm is BIP-340 Schnorr over secp256k1.
- The key MUST sign only statement headers. It MUST NOT be reused as a
  Nostr key, a Lightning node key, a wallet key or for any other purpose.
- The private key MUST NOT be published, logged, or stored with the
  statement records. If it leaks, see [section 13.3](#133-key-compromise).

## 4. Canonical JSON

Every signed or hashed structure is JSON in one exact byte form, so that
every implementation hashes the same bytes. `tsf/1` uses a strict subset of
RFC 8785 (JSON Canonicalization Scheme):

- **Allowed values:** objects, strings, and integers from 0 to
  2^53 − 1 inclusive. Nothing else: no decimals, no negative numbers, no
  arrays, no `true`/`false`, no `null`.
- **Strings:** printable ASCII only (bytes 0x20 to 0x7E). Inside a string,
  `"` is written `\"` and `\` is written `\\`; no other escapes appear.
- **Objects:** keys sorted in ascending byte order, no duplicate keys, no
  whitespace anywhere, `"key":value` pairs separated by `,`.
- **Integers:** plain decimal digits, no leading zeros, no sign, no
  exponent.
- **Encoding:** the result is ASCII, hashed as its bytes.

Within this subset, RFC 8785, JavaScript's `JSON.stringify` with sorted
keys, and Python's `json.dumps` with sorted keys and `separators=(",",":")`
all produce identical bytes.

A verifier that receives JSON bytes MUST re-serialise them canonically and
refuse them if the result differs from the bytes received (result
`not-canonical`). This closes every "same meaning, different bytes" trick.

## 5. Rows

Each payment on the statement is one row. A row is a canonical JSON object:

| Key | Required | Value |
|---|---|---|
| `i` | yes | Row number, starting at 1, consecutive, in the order printed. |
| `t` | yes | When the payment completed, UTC, `YYYY-MM-DDTHH:MM:SSZ` (whole seconds, truncated). |
| `dir` | yes | `"out"` (paid from the account) or `"in"` (received into it). |
| `sats` | yes | The bitcoin amount in whole satoshis. Millisatoshi amounts are truncated to whole satoshis. |
| `ln` | one of `ln`, `tx` | Lightning: the payment hash, 64 lowercase hex characters. |
| `tx` | one of `ln`, `tx` | On-chain: `<txid>:<vout>`, the txid as 64 lowercase hex characters in the usual (block explorer) byte order and the output index in decimal with no leading zeros. |
| `type` | no | The issuer's own label for the payment, exactly as printed, for example `"Send Money"`. Printable ASCII, 1 to 40 characters. |
| `fiat` | no | The local-money leg of the payment, if there is one (below). |

`fiat`, when present:

| Key | Value |
|---|---|
| `rail` | The payment rail's identifier from [docs/rails.md](docs/rails.md), for example `"mpesa-ke"`. Lowercase letters, digits and hyphens. |
| `currency` | ISO 4217 code, for example `"KES"`. |
| `amountMinor` | The amount in the currency's minor unit per ISO 4217: KES 6,187.00 is `618700`; UGX 15,000 is `15000`. |
| `ref` | The rail's own reference for the transfer (an M-Pesa receipt number, a bank reference), exactly as the rail issued it. Printable ASCII, 1 to 64 characters. |

Rules:

- Rows MUST be ordered by `t`, oldest first; rows with the same `t` keep the
  issuer's order. `i` follows that order.
- A row MUST be a payment that completed. Failed, pending and refunded
  payments are left out. A refund that was itself a completed payment back
  to the holder MAY appear as an `"in"` row.
- A row MUST NOT contain any other key. Information about the counterparty
  (names, phone numbers, account numbers) MUST NOT appear in a row; it MAY
  be printed on the PDF outside the sealed data, where the rail's `ref`
  binds it on the rail's side.

### 5.1 What the page must show

Every value in every row MUST be printed on the PDF, either exactly or
through one of these transforms, so that anyone holding the PDF can rebuild
every row and the root without asking the issuer:

| Value | May be printed as |
|---|---|
| `t` | The time at the header's `utcOffset`, `YYYY-MM-DD HH:MM:SS`. The same offset for every row, even across a daylight-saving change ([section 7](#7-the-header)). |
| `dir` | `Sent` for `"out"`, `Received` for `"in"`. |
| `sats` | BTC with exactly 8 decimals, for example `0.00041250`. |
| `fiat.amountMinor` | The amount with exactly the currency's minor-unit decimals and optional `,` thousands separators, for example `6,187.00`. |
| everything else | Exactly as stored. |

Where on the page and in what style is the issuer's choice. For Lightning
rows the issuer SHOULD also print the payment preimage when it holds it. Its
SHA-256 is the payment hash. It proves settlement where the issuer paid an
invoice someone else created. Where the issuer's own node created the
invoice, the issuer knew the preimage before payment, and the issuer MUST
NOT describe it as proof of settlement
([section 13.2](#132-what-the-checks-do-and-do-not-prove)).

## 6. Transaction set root

The rows are committed to by a Merkle tree with domain-separated hashes.
`tagged(tag, data)` is the BIP-340 tagged hash:
`SHA-256(SHA-256(tag) || SHA-256(tag) || data)`.

1. Leaf hash of each row: `tagged("TSF/1 leaf", canonical_json(row))`.
2. Pair adjacent hashes left to right:
   `tagged("TSF/1 node", left || right)` (64 bytes in).
3. When a level has an odd number of hashes, the last one moves up to the
   next level unchanged. It is never paired with itself.
4. Repeat until one hash remains. That is `merkleRoot`, written as 64
   lowercase hex characters.
5. A statement with no rows has `merkleRoot` = 64 zeros.

Test vector `merkleShapes` pins the roots for 0 to 5 rows.

## 7. The header

The header is the sealed summary of the statement: a canonical JSON object
with exactly these keys and no others.

| Key | Value | Rule |
|---|---|---|
| `format` | `"tsf/1"` | exactly |
| `issuer` | The issuer's domain | `^(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$` |
| `keyId` | The signing key's id in `statements.json` | `^[A-Za-z0-9._-]{1,32}$` |
| `statementNo` | The issuer's number for this statement, unique per issuer | `^[A-Z0-9-]{1,40}$` |
| `account` | The account fingerprint ([below](#71-the-account-fingerprint)) | 64 lowercase hex |
| `periodStart` | First day covered, local date at `utcOffset` | `YYYY-MM-DD` |
| `periodEnd` | Last day covered, inclusive | `YYYY-MM-DD`, not before `periodStart` |
| `utcOffset` | The fixed offset all printed times use | `^[+-](0\d\|1[0-4]):[0-5]\d$`, for example `"+03:00"` |
| `issuedAt` | When the statement was issued, UTC | `YYYY-MM-DDTHH:MM:SSZ` |
| `count` | Number of rows | integer |
| `satsIn` | Sum of `sats` over `"in"` rows | integer |
| `satsOut` | Sum of `sats` over `"out"` rows | integer |
| `fiat` | Per currency, the sums of `amountMinor` over rows with that currency: `{"KES":{"in":960000,"out":2468700}}` | present only if some row has `fiat`; both `in` and `out` always present, both integers |
| `merkleRoot` | [Section 6](#6-transaction-set-root) | 64 lowercase hex |

A period that runs through the day of issue covers payments completed up to
`issuedAt`.

A statement has one `utcOffset`, and it does not change within the
statement. Every printed time, and the first and last day of the period,
is at that offset. It is not a time zone: where the holder's clocks change
for daylight saving during the period, the issuer still chooses one offset
for the whole statement, and some printed times will be an hour away from
what the holder's clock showed. They are not wrong. Each row seals the
instant in UTC, and the offset is printed, so every time on the page names
one exact moment. An issuer that would rather avoid the difference MAY use
`"+00:00"`, or issue a separate statement for each side of the change.

### 7.1 The account fingerprint

`account` identifies the holder's account without revealing who they are.
The issuer MUST derive it so that it is:

- **stable**: the same for every statement on that account,
- **unique** within the issuer,
- **not reversible**: nobody without the issuer's secrets can work out the
  account, the holder or their phone number from it.

How:

- If the account is identified by a high-entropy public key (as in Tando,
  where it is the app's 32-byte key), use `SHA-256(key bytes)`. This is
  safe only while both of these hold:
  - the key never changes for the life of the account. A new key would be
    a new fingerprint, and the account's statements would stop matching
    each other;
  - the key is known only to the holder's app and the issuer. A public key
    is not a secret. Anyone who learns it can hash it and recognise every
    statement on that account.

  An issuer whose accounts can move to a new key, or whose account keys are
  visible to anyone else (a key also used as a Nostr identity, a Lightning
  node key), MUST use the next rule instead.
- Otherwise (phone number, email, username, numeric id) use
  `HMAC-SHA-256(issuer_secret, account_id)` with a secret of at least 32
  random bytes that is kept for the life of the issuer, or store a random
  32-byte value per account. A plain hash of a phone number MUST NOT be
  used: every phone number in a country can be hashed in minutes.

The holder MAY be shown their own fingerprint in the app, so they can
confirm that a statement is theirs.

## 8. The digital seal

1. `header_bytes = canonical_json(header)`
2. `digest = tagged("TSF/1 header", header_bytes)` (32 bytes)
3. `signature = BIP340_sign(issuer_private_key, digest)` (64 bytes)

Verifying: look up `publicKey` for (`issuer`, `keyId`) in the issuer's
`statements.json` and run `BIP340_verify(publicKey, digest, signature)`.

Issuers MUST use a vetted BIP-340 implementation (libsecp256k1,
@noble/curves, rust-secp256k1 or equivalent) with fresh auxiliary
randomness. The signing code in `tools/` exists only to make the test
vectors and is not safe for real keys.

## 9. The token, the verify link and the PDF

### 9.1 The token

The token carries the header and the seal together:

    token = base64url(header_bytes) + "." + base64url(signature)

base64url is RFC 4648 section 5, without `=` padding. A token is at most
4,096 characters.

### 9.2 The verify link and QR code

    <verify page URL>#<token>

The token travels in the URL fragment, which browsers never send to a
server: the verify page's host does not learn which statements are checked.

- The PDF MUST print a QR code encoding the verify link, and SHOULD print
  the verify page's address in text beside it.
- The verify page is the issuer's choice: its own, or a shared one such as
  `https://tando.me/verify`. Any conforming page checks any issuer.
- The printed address is a convenience, not part of what is checked. A
  page the issuer chose can show anything, so a reviewer SHOULD open a
  verify page they already trust and load the statement there.
- The QR code SHOULD use error correction level M and SHOULD be printed at
  least 40 mm wide: a `tsf/1` link is typically 650 to 750 characters.

### 9.3 Inside the PDF

The PDF's document information dictionary MUST carry the token in
`/Keywords`, as a literal string:

    /Keywords (TSF1 <token>)

The dictionary MUST NOT be inside a compressed object stream, so that a
verifier can find the token by scanning the file's bytes for
`TSF1 ` followed by a token. Other keywords MAY follow after a space.

### 9.4 The document hash

After rendering, the issuer computes `documentSha256 = SHA-256(the PDF
bytes)` and stores it with the statement record. The issuer MUST record it
before the PDF is released to the holder: a PDF released without a record
would be refused online as a forgery. The PDF itself SHOULD NOT be stored by
the issuer; the record is all that checking needs.

## 10. The issuer's record and the status API

### 10.1 The record

For every statement issued, the issuer keeps, for as long as the statement
may be checked:

- `header_bytes` exactly as sealed, as a string or bytes, never re-built
  from parsed fields,
- the signature,
- `documentSha256`,
- its status: `issued` or `revoked`, with the revocation time and reason,
- whatever private link back to the account and rows the issuer needs.

A statement with no record reads as "not issued by this issuer", which is
what a reviewer is shown for a forgery. So losing records harms the holders
whose statements they were:

- The record MUST be stored durably before the PDF is released, and kept at
  least as safely as the issuer's payment data.
- Backups MUST cover the records. Before restoring from a backup, the
  issuer finds out which statements were issued after it was taken: once
  restored, those statements are genuine and will be refused.
- An issuer that has lost records MUST tell the affected holders and issue
  their statements again. It SHOULD NOT rebuild a record from a file a
  holder sends back: a record made that way vouches for whatever the file
  says.

A record's content never changes after issue. Revocation changes only the
status. Revocation is an issuer action for incidents (a statement issued
from wrong data, a key compromise), never a holder action, and it is never
silent deletion.

### 10.2 `POST {api}/status`

Request: `{"token": "<token>"}`

The issuer MUST answer `"issued"` or `"revoked"` only if the token's seal
verifies **and** a record holds byte-identical `header_bytes` and signature.
A token sealed with a leaked key but never issued has no record, so it
returns `"unknown"`.

| Response (HTTP 200) | Meaning |
|---|---|
| `{"status":"issued","documentSha256":"<64 hex>"}` | Issued and not revoked. |
| `{"status":"revoked","documentSha256":"<64 hex>","revokedAt":"<UTC instant>"}` | Issued, then withdrawn. |
| `{"status":"unknown"}` | No record of this token. |

A verify page MUST treat an `"issued"` response without a well-formed
`documentSha256` as no answer: otherwise leaving it out would skip the file
check.

An `"issued"` response MAY also carry `ownerConfirmation`
([section 11.4](#114-confirmation-in-advance)). Verify pages MUST ignore
response fields they do not know.

Errors use HTTP 4xx/5xx with `{"error":{"code":"<code>","message":"<plain text>"}}`.
HTTP 429 means rate-limited; the page tells the reviewer to wait.

The response MUST NOT contain the account, the rows, the holder's identity
or anything not already printed on the statement.

### 10.3 Transport

All API routes MUST be HTTPS, MUST send `Access-Control-Allow-Origin: *`,
MUST answer without a redirect, MUST NOT use cookies or credentials, and
SHOULD be rate-limited per client IP. Verify pages MUST NOT follow a
redirect from an API route. They take no authentication: their caller is a stranger holding the
statement.

## 11. The owner check (optional)

The owner check answers a different question from the other checks: is the
person presenting the statement the account holder? There are two forms,
and an issuer MAY offer either, both or neither:

- **The live check** (11.1 to 11.3): the holder approves while the reviewer
  watches. An issuer that offers it sets `"ownerCheck": true` and MUST
  implement the two routes exactly, so that every verify page can run it.
- **Confirmation in advance** (11.4): the holder confirms a statement
  beforehand, for reviews where holder and reviewer are never online
  together.

### 11.1 `POST {api}/owner-check`

Request: `{"token": "<token>"}`. The issuer refuses (HTTP 4xx) unless the
status would be `"issued"`.

The issuer creates a challenge that expires 60 seconds later, picks a
random two-digit `matchNumber` (10 to 99), and asks the account holder to
approve, through a channel only the holder controls. The holder is shown the
statement number and the time, and types the two digits the reviewer's
screen shows. The issuer MUST NOT show `matchNumber` to the holder, or
offer numbers to pick from: a holder who taps without reading would then
approve a request they never started one time in three. Typed, a blind
guess is right one time in ninety.

Response (HTTP 200):

    {"checkId":"<opaque, at most 64 chars>","matchNumber":42,"expiresAt":"<UTC instant>","notified":true}

`notified` is `false` if the issuer could not reach the holder directly; the
page then asks the reviewer to have the holder open the issuer's app.

### 11.2 `GET {api}/owner-check/{checkId}`

Response (HTTP 200): `{"status":"<status>"}` plus `"approvedAt":"<UTC instant>"`
when approved.

| Status | Meaning |
|---|---|
| `pending` | Waiting for the holder. |
| `approved` | The holder approved and typed `matchNumber`. |
| `wrong-number` | The holder typed a different number. The check failed; a new one must be started. |
| `denied` | The holder refused. |
| `expired` | 60 seconds passed. |

Pages poll every 2 seconds and stop at any status other than `pending`.

### 11.3 Requirements on the issuer

- The approval MUST be bound to the account the statement belongs to,
  re-resolved at the time of the check. Where an issuer's accounts can
  move to a new device or key, the approval follows the account, not the
  device or key that was in use when the statement was issued.
- An answer counts once, only while pending and unexpired, and only from
  the holder's account. A wrong number fails the challenge.
- The issuer MUST NOT describe an approval as proof of who the presenter
  is. The protocol cannot tell where the holder was when they approved
  ([section 13.2](#132-what-the-checks-do-and-do-not-prove)).
- The notification MUST NOT reveal the statement's contents.
- Approval SHOULD require the holder to unlock (PIN or biometric) and SHOULD
  be signed by a key the holder's app holds. SMS-only or email-only approval
  is weak (SIM swaps, shared inboxes). An issuer that uses it MUST NOT
  describe the result to its own customers or reviewers more strongly than
  "approved by a code sent to the account's phone".
- Anyone holding a statement can start a check, and each one reaches the
  holder's phone. So the issuer MUST limit them: at most 3 challenges per
  statement per 10 minutes, and never more than one pending per statement
  (a new challenge cancels the one before it). At most 10 per client IP
  per hour is RECOMMENDED.
- The issuer SHOULD let the holder turn requests off for a statement.
  While they are off, `POST {api}/owner-check` answers HTTP 403 and
  nothing is sent to the holder.

How Tando does it (one good approach, not required): the app holds a
BIP-340 key per install; the server sends a generic push; the app opens a
screen reachable only from that push; the holder unlocks, types the number,
and the app sends the answer signed with its key (NIP-98).

### 11.4 Confirmation in advance

Statements are often uploaded and reviewed days later by someone the holder
never meets, and a 60-second check cannot run then. An issuer that sets
`"ownerConfirmation": true` lets the holder confirm a statement beforehand.

The holder, in a channel only the holder controls (the issuer's app),
chooses one of their own statements and confirms it. The issuer records
when, and until when the confirmation stands. While it stands, the status
response for that statement carries:

    {"status":"issued","documentSha256":"<64 hex>","ownerConfirmation":{"confirmedAt":"<UTC instant>","expiresAt":"<UTC instant>"}}

Requirements on the issuer:

- The confirmation MUST come from the account the statement belongs to,
  under the same rules as a live approval ([11.3](#113-requirements-on-the-issuer)):
  it SHOULD require the holder to unlock and SHOULD be signed by a key the
  holder's app holds.
- The holder chooses how long it stands, at most 30 days. `expiresAt` MUST
  NOT be more than 30 days after `confirmedAt`.
- The holder MUST be able to withdraw a confirmation at any time.
  Withdrawing it does not revoke the statement.
- The issuer MUST leave `ownerConfirmation` out once it has expired or been
  withdrawn, and whenever the status is not `"issued"`.
- A statement has at most one confirmation. Confirming again replaces it.
- The response carries the two instants and nothing else: no purpose, no
  note, nothing the holder typed.

Requirements on the verify page:

- It MUST ignore an `ownerConfirmation` that is not two well-formed
  instants, whose `expiresAt` has passed, whose `confirmedAt` is in the
  future, or that stands for more than 30 days.
- It MUST show the date: "The account owner confirmed this statement on
  2026-12-01". It MUST NOT report it in the words used for a live check
  ([section 12.2](#122-what-a-verify-page-shows-and-never-shows)).

What it proves: someone in control of the account confirmed this statement
on that date. It does not prove that the person presenting the statement is
that person. Only a live check the reviewer watches does that.

## 12. Verifying a statement

A verify page runs these steps in this order, shows each one's result, and
never shows a later result as passed when an earlier one did not pass.

### Step 1: Load the statement

From the URL fragment (a scanned QR code) or from a PDF the reviewer opens
on the page (token from `/Keywords`, and the file's SHA-256 computed in the
browser). The PDF bytes MUST NOT leave the reviewer's device.

Parse the token ([section 9.1](#91-the-token)), check canonical form
([section 4](#4-canonical-json)) and every header rule
([section 7](#7-the-header)).

### Step 2: The document checks

1. **Digital seal.** Fetch `https://<issuer>/.well-known/statements.json`,
   check its `issuer` equals the header's, find `keyId`, verify the seal.
2. **Issuer's record.** `POST {api}/status`. Only `"issued"` passes.
3. **Original file.** If the reviewer opened a PDF, compare its SHA-256 with
   `documentSha256`. If they differ, the page stops here (result
   `file-mismatch`) and MUST NOT go on to a result. The file may have been
   edited, or only saved again by a program that rewrote it. The page
   cannot tell which, says so, and asks for the original file. The sealed
   details are still genuine, but they say nothing about what a different
   file shows: someone can change the rows and leave every sealed total as
   it was.

   If the reviewer opened only the link, there is no file to compare. The
   page goes on, and its result says the file was not checked.

### Step 3: Details match

The page shows the sealed summary, and the reviewer confirms it matches the
document in front of them: issuer, statement number, account fingerprint,
period, row count, totals. If the reviewer says the details differ, the
page MUST show the statement as not to be relied on.

### Step 4: Account owner

If the status response carries a confirmation in advance
([section 11.4](#114-confirmation-in-advance)), show it with its date.

If `ownerCheck` is `true`: offer the live check
([section 11](#11-the-owner-check-optional)), whether or not there is a
confirmation in advance. If `false`: show **"Not offered by this issuer"**
for the live check, a neutral state, never a failure. The reviewer MAY skip
this step.

### Step 5: Result

A summary of what passed, worded no more strongly than what was checked,
saying whether the file was checked, and naming the issuer's domain ([section 12.2](#122-what-a-verify-page-shows-and-never-shows)).

### 12.1 Result codes

Verifiers SHOULD use these codes (the test vectors do):

| Code | Meaning | Reviewer sees |
|---|---|---|
| `ok` | Passed | |
| `malformed` | Not a `tsf/1` token | Not a Bitcoin Account Statement |
| `unsupported-format` | A format this page does not know | Cannot be checked here |
| `not-canonical` | Header bytes not canonical | Not genuine |
| `invalid-field` | A header value breaks its rule | Not genuine |
| `no-key` | Issuer does not publish this key | Cannot be checked; do not rely on it |
| `key-dates` | Issued outside the dates the issuer used this key | Not genuine |
| `key-compromised` | Sealed with a key the issuer has reported as leaked | On a verify page: the seal no longer counts, the issuer's record decides. Offline: cannot be checked here |
| `bad-signature` | Seal does not match | Not genuine |
| `unknown` | Issuer has no record | Not issued by this issuer |
| `revoked` | Issuer withdrew it | Withdrawn on <date> |
| `file-mismatch` | The file opened is not the file the issuer issued | This file cannot be relied on; ask for the original |
| `invalid-row` | A printed row breaks a rule of [section 5](#5-rows) (offline tools) | Not genuine |
| `row-count` / `root-mismatch` / `totals-mismatch` | Printed rows do not match the seal (offline tools) | Not genuine |

### 12.2 What a verify page shows and never shows

- MUST show the issuer's domain prominently, next to the issuer's `name`,
  so look-alike domains are visible.
- MUST name the issuer's domain in the result itself, for every issuer:
  "Genuine statement from example.com". A result MUST NOT be a bare word
  such as "Verified" or "Valid". The checks prove who sealed the statement.
  They do not prove the issuer is a business worth believing, and the
  result must not read as if they did.
- SHOULD say whether the page knows the issuer, as a statement of its own,
  apart from the result of the checks: "This page knows this issuer" or
  "This page does not know this issuer". Knowing an issuer never changes
  whether a check passed.
- Which issuers a page knows is that page operator's own decision.
  [issuers/known-issuers.json](issuers/known-issuers.json) is the list this
  repository's maintainers keep. An operator MAY use it, add to it, or keep
  a different list. No list decides who may issue.
- MUST NOT show rows, counterparties or anything not in the header.
- MUST insert every value as text, never as HTML.
- MUST NOT claim more than what was checked. "Genuine" means seal and
  record passed. "Genuine statement" and "unchanged" additionally need the
  file check: without it the result is "Genuine details from example.com"
  and says the file was not checked. A file that differs from the issuer's
  record never gets a result. "Owner
  confirmed" needs an approved live owner check. A confirmation in advance
  is always reported with its date ("confirmed by the account owner on
  2026-12-01"), never as "owner confirmed".
- SHOULD use plain words: "digital seal", not "signature"; "issuer's
  record", not "database"; "withdrawn", not "revoked".

A reference page is in [reference/verify-page/](reference/verify-page/).

## 13. Privacy and security requirements

### 13.1 Privacy

- Neither the token, the header nor any API response contains the holder's
  name, phone number, email, public key or counterparties.
- The issuer stores the document hash, not the document.
- The token travels in the URL fragment and the PDF is hashed locally, so
  a shared verify page learns nothing about the statements it checks.
- Statements and rows MUST NOT be published anywhere, including Nostr
  relays or blockchains. Only hashes MAY be published (see the Bitcoin
  timestamp chapter).

### 13.2 What the checks do and do not prove

- They prove the issuer issued these exact details and still stands behind
  them, and (with the file check) that the file is the original.
- They do not prove the issuer's data was correct. Each row names its
  payment on the payment's own network, and that is why those references
  are printed: a row can be matched against a record the issuer does not
  control. An on-chain output can be looked up by anyone, and shows the
  amount and time but not whose output it is. A Lightning preimage proves
  settlement only where the issuer did not create the invoice; otherwise
  the independent record is the other party's wallet. A rail reference can
  be checked by the rail or the other party, and usually has no public
  lookup. Issuers and verify pages MUST NOT say a row can be checked
  without trusting the issuer unless that holds for that row.
- They do not prove holdings. A statement is activity.
- They do not prove who the holder is. The sealed details name an account
  by its fingerprint and carry no name. A name printed on the PDF is
  covered by the original-file check only, and it means what the issuer
  knows: an issuer that has not verified a customer's identity MUST NOT
  print their name in a way that suggests it has.
- The owner check proves that someone in control of the account approved.
  It ties the account to the person in front of the reviewer only when the
  reviewer watches that person approve a live check: a holder can approve
  from anywhere, for anyone. A confirmation in advance never ties the
  account to the presenter.

### 13.3 Key compromise

If a signing key leaks, the issuer:

1. Publishes a new key as `"current"` and marks the leaked one
   `"compromised"`, at once. `"retired"` is for routine rotation only: it
   tells verifiers the key's seals are still good.
2. Leaves the records of genuine statements as they are. A forged token has
   no record, so the status API answers `"unknown"` for it, and every
   statement the issuer really issued still checks online. Revoking them
   all would punish holders and stop no forgery.
3. Reviews the records created since the key could have leaked, and revokes
   any it cannot account for. Whoever took the key may also have reached
   the system that issues statements.

From then on a seal from that key proves nothing by itself. A verify page
says so and relies on the issuer's record. A tool that cannot ask the
issuer refuses the statement, because it cannot tell a forgery from a real
one. A tool working from a copy of `statements.json` saved before the leak
cannot know at all. That is the limit of any signature scheme, and the
reason verify pages check online.

### 13.4 Other requirements

- Issuers MUST let a holder request statements only for their own account.
- The status and owner-check routes MUST be rate-limited.
- Verify pages MUST refuse tokens over 4,096 characters and
  `statements.json` files over 64 KB, MUST NOT follow redirects from an
  issuer, and MUST time out fetches (10 seconds is RECOMMENDED).

## 14. Versioning

- `tsf/1` is frozen once version 1.0.0 of this repository is tagged. The
  test vectors are its definition: any change that alters a byte of
  `test-vectors/tsf1.json` is a new format (`tsf/2`), never an edit.
- Clarifications that change no bytes are allowed in 1.x releases. Adding
  a vector that pins a rule this document already states is a
  clarification. Changing or removing a value already in the file is not.
- A verify page MUST refuse formats it does not know
  (`unsupported-format`) rather than guess.
- An issuer moving to a new format keeps answering status queries for
  statements in the old one.

## 15. Conformance checklists

### Issuer

- [ ] `statements.json` served as in [3.2](#32-statementsjson), CORS open, no redirect
- [ ] Signing key used only for statements; vetted BIP-340 library
- [ ] Every key published with its status and dates; a leaked key marked `"compromised"`, never `"retired"`
- [ ] Account fingerprint is stable, unique and not reversible ([7.1](#71-the-account-fingerprint)); a hash of a key only if that key never changes and nobody else sees it
- [ ] Rows: completed payments only, ordered, no counterparty data in the leaf
- [ ] Every row value printed exactly or through a [5.1](#51-what-the-page-must-show) transform; one `utcOffset` for the whole statement, printed on it
- [ ] Root, header and seal reproduce `test-vectors/tsf1.json` byte for byte
- [ ] Token in a QR code and in `/Keywords`, uncompressed info dictionary
- [ ] Record (with `documentSha256`) stored durably before the PDF is released, and covered by backups
- [ ] `POST {api}/status` answers from the record, never from the seal alone
- [ ] Live owner check either absent (`false`) or exactly as [section 11](#11-the-owner-check-optional): the holder types the number, and challenges are limited per statement
- [ ] Confirmation in advance either absent or as [11.4](#114-confirmation-in-advance): holder-only, at most 30 days, withdrawable
- [ ] Holders can request only their own statements; rate limits in place
- [ ] The statement says it records activity, not holdings

### Verify page

- [ ] Every negative test vector refused with its expected code
- [ ] A seal from a `"compromised"` key never counted; the issuer's record decides
- [ ] Every `ownerConfirmationCases` vector shown or ignored as expected
- [ ] Checks run and shown in the [section 12](#12-verifying-a-statement) order
- [ ] PDF hashed in the browser; bytes never uploaded
- [ ] A file that differs from the issuer's record never reaches a result; a result from the link alone says the file was not checked
- [ ] No redirect followed from an issuer; fetches capped at 64 KB and timed out
- [ ] Issuer domain shown prominently and named in the result; no bare "Verified"
- [ ] Whether the page knows the issuer shown apart from the checks' result
- [ ] "Not offered by this issuer" for issuers without the live owner check
- [ ] A confirmation in advance shown with its date, and ignored when expired or malformed
- [ ] Values inserted as text; no rows shown; wording no stronger than the checks

## 16. Planned and open chapters

These are not part of `tsf/1`. They are written down so that anyone who
adopts or forks this standard can pick them up.

- [Bitcoin timestamp](docs/future/bitcoin-timestamp.md): anchoring each
  statement in a Bitcoin block with OpenTimestamps, so a statement stays
  provably genuine even if the issuer's key later leaks. Designed at Tando;
  planned as an optional extension.
- [Issuer web of trust](docs/future/issuer-web-of-trust.md) (version 2,
  open for contribution): how a reviewer can trust an issuer they have
  never heard of, using Nostr.
- [Reference issuer](docs/future/reference-issuer.md) (open for
  contribution): standalone issuing code any app can run.
- [Holder name](docs/future/holder-name.md) (open question): whether an
  issuer that has verified a customer's identity can seal their name
  without putting it in the token.
