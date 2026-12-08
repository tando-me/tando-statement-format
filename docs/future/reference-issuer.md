# Reference issuer (open for contribution)

Status: **open for contribution.**

This repository ships the format, test vectors, an offline checker and a
verify page. It doesn't ship issuing code you can run, because issuing
depends on each company's own data, keys and infrastructure. With
[AGENTS.md](../../AGENTS.md), an AI assistant can build the issuing side on
any backend from the spec and vectors.

A standalone reference issuer would still lower the bar further. What it
would be:

- A small service, in any mainstream language, that takes a list of
  completed payments (in the row shape of SPEC section 5) and an account
  fingerprint, and returns a `tsf/1` PDF, its token and its record.
- `statements.json` and `POST {api}/status` backed by a simple store.
- The owner check as an interface for the issuer to plug its own app into.
- A vetted BIP-340 library, a pluggable signer (environment key, KMS, HSM),
  and every test vector in its test suite.
- No layout opinions beyond a plain, neutral template.

Guardrails: no holder data beyond what the spec allows, no storage of PDFs,
and nothing that makes it look like any particular issuer's product.

Open an issue titled "Reference issuer: ..." before starting, so efforts
don't duplicate.
