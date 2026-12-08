# Bitcoin timestamp

Status: **designed, not yet built.** Planned as an optional extension to
`tsf/1` that changes no bytes of the format: it adds a field to the status
response and a check to the verify page. Tando is building it first;
contributions and second implementations are welcome.

## The problem it solves

The seal plus the issuer's record stops forgeries made with a leaked key, but
only for online checks, and only while the issuer is around to answer. If an
issuer's key leaks, nobody checking offline can tell a statement sealed before
the leak from a forgery made after it. And if an issuer shuts down, its
statements can no longer be confirmed at all.

A Bitcoin timestamp proves that a statement existed by a certain Bitcoin
block. A forger cannot place a new statement in a block that is already
mined. So a statement anchored before a leak stays provably genuine after it,
and its existence stays provable even if the issuer disappears.

## Design direction

- **What is stamped:** a digest that commits to both the sealed details and
  the original file:
  `tagged("TSF/1 timestamp", headerDigest || documentSha256)`. Nothing
  readable leaves the issuer; calendars and the blockchain see only a hash.
- **How:** [OpenTimestamps](https://opentimestamps.org). The issuer submits
  the digest to several public calendar servers when the statement is
  issued, never blocking issue if they are slow. Calendars aggregate many
  digests into one Bitcoin transaction, so it costs the issuer nothing.
- **Upgrading:** a background job asks the calendars for the completed proof
  after the transaction confirms (typically hours). The statement record is
  the work queue: each record carries its timestamp state (`unsubmitted`,
  `pending`, `anchored`, `failed`), so restarts lose nothing.
- **Status API:** `POST {api}/status` gains
  `"timestamp": {"status": "pending" | "anchored" | "unavailable", "blockHeight": n, "proof": "<base64 .ots>"}`.
- **Verify page:** a fourth document check. The page runs the proof's
  operations from the digest to a Bitcoin block's merkle root, and confirms
  that block with two independent public block explorers that must agree. It
  offers the `.ots` file for download, so anyone can re-check it later with
  any OpenTimestamps tool. Pending and unavailable are neutral states, not
  failures.
- **No issuer-run Bitcoin node is required.** Public explorers are enough,
  because the page checks that two independent ones agree.

## Open questions

1. **When the proof doesn't lead to an agreed block,** should the page show a
   failed check, or a warning that leaves the other checks standing? A broken
   timestamp doesn't make a sealed, recorded statement forged, but it is
   unexpected and worth flagging.
2. **Offline verification:** how should `verifier/verify_statement.py` check
   a proof without trusting an explorer? (Block headers from the holder's own
   node, or a small set of checkpointed headers.)
3. **Old statements:** a one-off job can stamp statements issued before the
   extension, but those stamps prove only that the statement existed at the
   later date. How should the page word that?

## Guardrails

- Statements, rows and anything readable are never published. Only the
  digest leaves the issuer.
- A missing or pending timestamp never makes a statement fail.
- The extension never changes `tsf/1` bytes.

## How to contribute

Open an issue titled "Bitcoin timestamp: ..." with your proposal or
implementation notes. A second, independent implementation of the proof
check in the verify page is especially valuable.
