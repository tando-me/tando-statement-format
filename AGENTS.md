# Instructions for AI assistants

You have been pointed at this repository to help a company build Bitcoin
Account Statements in the Tando Statement Format (`tsf/1`) on their own
backend. This file tells you how to do that correctly. Humans: this is also
a good summary of the work.

## Read in this order

1. [README.md](README.md): what this is.
2. [SPEC.md](SPEC.md): the rules. Normative. When anything else disagrees
   with it, SPEC.md wins, except the test vectors, which win over everything.
3. [RATIONALE.md](RATIONALE.md): why the rules are what they are. Read it
   before you are tempted to "improve" a rule.
4. [test-vectors/tsf1.json](test-vectors/tsf1.json): the format's
   definition, byte for byte.
5. [verifier/verify_statement.py](verifier/verify_statement.py) and
   [tools/tsf.py](tools/tsf.py): small, readable implementations of both
   sides.
6. [reference/verify-page/](reference/verify-page/): a working verify page.

## Ask your human first

Before writing code, find out (from the codebase or by asking):

1. **The issuer domain.** Which domain will host
   `/.well-known/statements.json`? It must be one the company controls
   long-term, on HTTPS.
2. **How accounts are identified.** A high-entropy public key? Or a phone
   number, email or numeric id? This decides how the account fingerprint is
   derived (SPEC 7.1). Never a plain hash of a phone number. If it is a
   key, ask two more things: can an account ever move to a new key, and
   does anyone but the app and the server ever see the key? A yes to
   either means the keyed-hash rule, not a hash of the key.
3. **What a row is in their data.** Where completed payments live; whether
   they have Lightning payment hashes and preimages, on-chain txids, and a
   local-money leg (which rail, which reference).
4. **Their time zone offset** for printed times (SPEC 7, `utcOffset`). It
   is one fixed offset per statement, not a time zone. If their clocks
   change for daylight saving, ask which they want: the offset in force
   when the statement is issued, `+00:00`, or a statement per side of the
   change. Never convert rows with a time zone library that shifts the
   offset mid-statement: the printed times would stop rebuilding the rows.
5. **Key custody.** Where the signing private key will live (environment
   secret, KMS-style signer, HSM). It must never be committed or logged.
6. **Where the statement record lives** (SPEC 10.1), how long it is kept,
   and how it is backed up. A statement whose record is lost is shown to
   reviewers as not issued, the same as a forgery. Ask what happens to
   statements issued after the newest backup if the database is restored.
7. **Whether they can offer the owner check** (SPEC 11): do they have an app
   that can receive a push and hold a key? If not, set `ownerCheck: false`
   and skip it. Ask separately about confirmation in advance (SPEC 11.4),
   which needs an app the holder signs in to but no push.
8. **Which verify page** their QR codes point to: their own copy of the
   reference page, or a shared one.

## Build in this order

1. **Canonical JSON, tagged hashes, Merkle root, seal.** Write these first,
   as pure functions with no I/O. Make them reproduce
   `test-vectors/tsf1.json` exactly: every `leafHash`, every root in
   `merkleShapes`, `canonicalHeader`, `headerDigest`, `token`. The test
   signature is deterministic only because the vectors use all-zero
   auxiliary randomness; your production signer should use fresh randomness,
   so compare signatures by **verifying** them, not by equality, except in a
   test that pins aux to zero.
2. **Refusals.** Make a verifier function refuse every entry in
   `negative` with its `expect` code, and refuse `editedRows` and every
   entry in `rowCases`. Accept `retiredKeyToken`. The `compromised-key`
   entry is refused by a tool that cannot ask the issuer; a verify page
   carries on to the issuer's record instead (SPEC 13.3). If you build a verify
   page, make it treat each entry in `ownerConfirmationCases` as stated.
3. **The row builder.** From the company's payment data, build rows
   (SPEC 5): completed payments only, ordered by completion time, values
   exactly as they will be printed.
4. **The record and the issue flow.** Build rows, header, seal, render the
   PDF (with the QR code and `/Keywords`), hash it, store the record, and
   only then return the PDF. If storing the record fails, the PDF must not
   be released.
5. **`statements.json` and `POST {api}/status`.** Status answers from the
   record only.
6. **The verify page.** Deploy a copy of `reference/verify-page/` or point
   QR codes at a shared page.
7. **Owner check**, if offered: the live check, confirmation in advance,
   or both. For confirmation in advance, the status route adds
   `ownerConfirmation` only while it stands, and never returns text the
   holder typed.

**Not part of `tsf/1`:** the chapters in `docs/future/` (the Bitcoin
timestamp, the issuer web of trust, the reference issuer). Don't build them
unless your human asks. If they do, follow the chapter, and never change
`tsf/1` bytes to fit them. Either way, design the statement record so a
timestamp state can be added to it later without a migration of the sealed
data.

## Do not

- Add, rename or remove header or row fields. That is a new format, not
  `tsf/1`, and no verify page will accept it.
- Use floating-point numbers anywhere in amounts. Satoshis and minor units
  are integers.
- Re-build the header from parsed fields when answering status queries.
  Store and compare the exact sealed bytes.
- Answer `"issued"` from the seal alone. The record is the check that stops
  forgeries made with a leaked key.
- Put names, phone numbers, public keys or counterparties in the token, the
  header, a row or any API response.
- Store the PDFs. Store their hash.
- Sign with the example keys in the vectors, or write your own elliptic
  curve code for production. Use a vetted BIP-340 library.
- Copy Tando's name, logo or seal artwork. The format is open; the brand is
  not. The layout is free to copy and adapt: see `examples/tando-layout/`.
- Describe a statement as proof of holdings, balance, net worth or
  creditworthiness, anywhere.

## Done means

- All test vectors reproduce and every negative case is refused, in the
  company's own test suite.
- `python3 -I verifier/verify_statement.py <a real statement PDF> https://<issuer>/.well-known/statements.json`
  prints `VALID` for a statement from their staging environment.
- The reference verify page, pointed at staging, passes every check for a
  freshly issued statement, and refuses an edited copy.
- The statement records are in the backups, and the team knows which
  statements a restore would lose and how their holders would be told.
- The conformance checklist in SPEC section 15 is ticked.
