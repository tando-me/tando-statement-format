# Tando Statement Format

An open format for **Bitcoin Account Statements**: PDF statements of bitcoin
activity that anyone can check, issued by any app on its own backend.

## The problem

The world is moving to a bitcoin standard. More and more people earn, save
and spend in bitcoin. But the systems that ask for a "bank statement", such
as visa applications, rental agreements and loan applications, don't yet
accept a bitcoin statement. Someone who lives on bitcoin can be turned away
from things anyone with a bank account takes for granted. And we all know
that much of the world is underbanked or unbanked, and bitcoin gives them
financial access. Bitcoin Account Statements are an effort to help those
"banked" by Bitcoin also gain access to the same services as the banked.

Choosing bitcoin should not cost anyone the rights and privileges of people
who still live on the old fiat system. If anything, bitcoin should earn
extra credit. A bank statement is usually a PDF that anyone with an editor
can change, and the person reading it cannot tell. Bitcoin payments carry
cryptographic proof. A statement built on that proof can be checked by
anyone, and any edit shows.

**Proof of Spend** is stronger evidence of how someone lives and pays their
way than a document that is easy to forge.

## The goal

Make the bitcoin statement normal: a document a visa officer, landlord or
lender recognises and accepts the way they accept a bank statement today,
as evidence of someone's financial health. That only happens if many apps
issue statements that check the same way. This repository is that shared
format, free for any app to adopt.

## How it works

A visa officer, landlord or lender who receives a statement opens a verify page,
and within a minute knows whether:

- the statement was issued by the named app and has not been changed
  (**digital seal**),
- the app still stands behind it (**issuer's record**),
- the file is the exact one the app issued (**original file**),
- the person showing it owns the account (**owner check**, where the app
  offers it).

Every payment on the statement also carries its own reference (a Lightning
payment hash and preimage, an on-chain output, a mobile money receipt). Each
one can be matched against a record the issuer does not control: the Bitcoin
blockchain, the other party's wallet, or the payment rail's own records.

**Coming next: a Bitcoin timestamp.** A hash of each statement is anchored
in a Bitcoin block with [OpenTimestamps](https://opentimestamps.org), at no
cost to the issuer. Nobody can add a statement to a block that is already
mined, so a statement stays provably genuine even if the issuer's key later
leaks or the issuer shuts down. Only the hash leaves the issuer, never the
statement. See [the design](docs/future/bitcoin-timestamp.md).

**Not vouched for. Verified.**

## Status

Draft. The format is `tsf/1`; it freezes when this repository tags 1.0.0.
Originated by [Tando](https://tando.me), which issues these statements to its
customers in Kenya.

## What's here

| Path | What it is |
|---|---|
| [SPEC.md](SPEC.md) | The format: rules every issuer and verify page follows |
| [RATIONALE.md](RATIONALE.md) | Why each rule exists, in plain language |
| [AGENTS.md](AGENTS.md) | Step-by-step instructions for an AI assistant building this on your backend |
| [test-vectors/tsf1.json](test-vectors/tsf1.json) | The format's definition, byte for byte, with cases that must be refused |
| [examples/](examples/) | A sample statement and issuer files for an invented issuer, "Example Wallet" |
| [verifier/](verifier/) | An offline checker, Python standard library only |
| [tools/](tools/) | The code that generates the vectors and the sample |
| [reference/verify-page/](reference/verify-page/) | A verify page that checks any issuer's statements |
| [issuers/](issuers/) | The known issuers list |
| [docs/](docs/) | Payment rail ids, a guide for reviewers, and future chapters open for contribution |

## Building it with an AI assistant

Point your assistant at this repository and ask it to implement `tsf/1` on
your backend. [AGENTS.md](AGENTS.md) tells it what to read, what to ask you,
what to build in which order, and how to prove it is done.

## Check the sample yourself

    python3 -I verifier/verify_statement.py --vectors test-vectors/tsf1.json
    python3 -I verifier/verify_statement.py examples/sample-statement.pdf examples/example.com/.well-known/statements.json

## What this is not

- Not proof of holdings, balance or net worth, and not a credit score. Like
  a bank statement, it records activity, and the reviewer judges what that
  activity says about the person.
- Not proof of identity. A statement names an account, not a person. The
  owner check shows the presenter controls that account when the reviewer
  watches them approve.
- Not a layout. Each issuer designs its own PDF, but you are free to copy
  our layout and modify it to meet your own needs. See the samples in
  [examples/tando-layout/](examples/tando-layout/) (invented data).
- Not a service. There is no central server. Issuers publish their own keys
  and answer for their own statements.

## Contributing, security, license

- Questions and proposals: GitHub issues. See [CONTRIBUTING.md](CONTRIBUTING.md).
- Security problems: report privately. See [SECURITY.md](SECURITY.md).
- Code is under the [MIT license](LICENSE). The written specification and
  documentation are under [CC BY 4.0](LICENSE-docs). You may rename your
  own statements anything you like.
- The Tando name, logo and seal artwork are not covered by these licenses.
