# Known issuers

[known-issuers.json](known-issuers.json) lists issuers that issue `tsf/1`
statements in production. Verify pages show a "known issuer" mark for
them and say plainly when an issuer is not listed.

Being listed means the maintainers have confirmed that the issuer:

1. is a real, operating business,
2. controls the domain it issues under (its `statements.json` is live),
3. passes every test vector and has issued at least one real statement
   that checks out on the reference verify page.

It is **not** an endorsement of any statement, of the issuer's data, or of
its customers. Listing can be withdrawn if an issuer stops meeting these
conditions; withdrawals are recorded in this file's git history.

## Entry format

    {"issuer": "example.com", "name": "Example Wallet", "country": "KE", "since": "2026-12-01"}

`country` is ISO 3166-1 alpha-2 for where the issuer is registered. `since`
is the date the issuer was listed.

## Asking to be listed

Open an issue titled "Known issuer: <your domain>" with your company's
registered name and country, a link to your `statements.json`, and the
verify link of one statement you are content for the maintainers to check
(a staff member's own statement is fine).

This list is a starting point. The longer-term answer is the
[issuer web of trust](../docs/future/issuer-web-of-trust.md), where trust
comes from many parties, not one list.
