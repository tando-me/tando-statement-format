# Contributing

Thank you for helping make bitcoin statements something every reviewer
recognises.

## What helps most

- **Implementations.** If you issue `tsf/1` statements, tell us in an issue:
  what worked, what was unclear, what you had to guess. Unclear wording in
  SPEC.md is a bug.
- **Payment rails.** Add your rail's id to [docs/rails.md](docs/rails.md)
  with a pull request.
- **Known issuers.** Once you issue `tsf/1` statements in production, ask
  to be added to [issuers/known-issuers.json](issuers/known-issuers.json)
  (see [issuers/README.md](issuers/README.md)).
- **The open chapters.** [docs/future/](docs/future/) holds work that is
  designed but not built, or not yet designed. Each chapter says what is
  open and how to propose a solution.

## Rules for changes

- **The test vectors are the format.** A pull request that changes or
  removes a value already in `test-vectors/tsf1.json` is proposing a new
  format (`tsf/2`), and needs an issue first explaining why it can't be
  done within `tsf/1`. Adding a case that pins a rule SPEC.md already
  states is welcome: every MUST should have a vector that fails without it.
- **Clarifications are welcome** in any 1.x release, as long as they change
  no bytes and no existing conforming implementation becomes non-conforming.
- **Keep it checkable by non-experts.** Proposals that make the verify page
  harder for a non-technical reviewer to understand need a strong reason.
- **Keep it private.** Nothing that would put a holder's identity, phone
  number or counterparties into a token, header, row or API response.
- Plain language in docs. No proof-of-wealth claims, anywhere.

## Process

1. Open an issue describing the problem before writing a large change.
2. Pull requests run `python3 -I verifier/verify_statement.py --vectors test-vectors/tsf1.json`,
   `node reference/verify-page/test/run-vectors.js`, and
   `python3 -I tools/make_vectors.py` (which must leave the committed
   files unchanged).
3. A maintainer reviews. Format changes need agreement from at least one
   issuer besides the proposer.

By contributing you agree that your code is licensed under MIT and your
documentation under CC BY 4.0, as in this repository.
