# Version 2: Issuer web of trust (open for contribution)

Status: **not designed in detail; open for contribution.** This chapter
states the problem, a direction, what is unsolved, and the guardrails any
design must keep. If you want to build it, start here.

## The problem

In `tsf/1` an issuer is a domain. The seal proves that the holder of
`example.com`'s key issued the statement. It doesn't tell a visa officer in
Berlin whether `example.com` is a real business with real customers, or a
convincing website set up last week to issue statements for a fee.

The known issuers list helps, but it is one list kept by one maintainer, so
it is a bottleneck and a single point of trust. A standard used across many
countries needs a way for trust in issuers to come from many places: other
issuers, industry bodies, auditors, regulators, and the reviewers' own
institutions.

## Design direction

Nostr is a good fit because issuer keys already use the same key format
(BIP-340), and Nostr is built for signed, portable claims that don't depend
on any one server.

- **Issuer identity on Nostr.** Each issuer publishes a Nostr public key in
  its `statements.json` (a separate key from its statement-signing key) and
  binds it to its domain the standard Nostr way (NIP-05).
- **Vouches.** A vouch is a signed Nostr event in which one party states
  that it knows an issuer: "We have verified that example.com is a licensed
  payments company in Kenya and has issued statements since 2026." Vouches
  name the issuer by domain and key.
- **A starting set of trusted parties.** Each verify page, or each reviewer,
  chooses whose vouches count: for example, the founding issuers, known
  industry bodies, or an embassy's own list. The page then shows an issuer as
  "vouched for by N parties you trust" with their names.
- **Withdrawing a vouch.** A party can retract a vouch with a later signed
  event; the page shows the most recent state.
- **Mirroring.** Nostr relays come and go. Vouches are small, signed and
  self-verifying, so verify pages and issuers can mirror them (for example in
  this repository or on each issuer's domain), and the page never depends on
  a single relay being up.

## Open questions

1. Who are the first trusted parties, and how does a new one join?
2. What exactly does a vouch claim? Free text, or a short fixed list
   (licensed, audited, operating since)? Fixed claims are easier to display
   honestly.
3. How does a reviewer's institution express its own list, and how does the
   verify page learn it?
4. How are compromised Nostr keys handled for vouchers and issuers?
5. How is a vouch displayed so it doesn't read as an endorsement of every
   statement the issuer ever made?
6. Should the known issuers list become a set of vouches from the
   maintainers, so it is just one voice among many?

## Guardrails

Any design must keep these:

- **Statements never go on Nostr.** No tokens, headers, rows or holder data
  are published. Only facts about issuers.
- **Version 1 statements keep verifying.** Trust in an issuer is an added
  signal on the page; it never changes whether a `tsf/1` statement's seal
  and record check out.
- **No single party can silently add or remove an issuer.** Every change in
  trust is a signed, visible event.
- **Reviewers stay in control** of whose vouches count for them.
- **Plain language on the page.** "Vouched for by", never jargon.

## How to contribute

Open an issue titled "Web of trust: ..." with a proposal, or with answers to
any of the open questions. Proposals with a working prototype against the
reference verify page move fastest. Tando will review and, where it fits,
adopt the result as `tsf/2` or as an extension.
