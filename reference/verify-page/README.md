# Reference verify page

A static page that checks `tsf/1` statements from any issuer, following
SPEC.md section 12. No build step, no server code, no dependencies beyond
the bundled BIP-340 library in `vendor/`.

## Deploying

1. Copy `index.html`, `verify.js`, `core.js` and `vendor/` to any static
   host.
2. Copy [../../issuers/known-issuers.json](../../issuers/known-issuers.json)
   next to them as `known-issuers.json`, and keep it in step with this
   repository.
3. Serve with a Content-Security-Policy like:

        default-src 'self'; connect-src https:; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; frame-ancestors 'none'

   `connect-src https:` is needed because the page fetches each issuer's
   `statements.json` and API, whichever issuer the statement names.
4. If you cache scripts for a long time, version their URLs
   (`verify.js?v=2`, `core.js?v=2`) and change the version on every update. Otherwise
   browsers can run old code against a new page.

Add your own branding around the checks if you like, but keep the check
order, the wording rules in SPEC.md 12.2, and the issuer's domain shown
prominently.

## Trying it locally

From the repository root:

    python3 -I -m http.server 8765 --bind 127.0.0.1

Then open (one line):

    http://127.0.0.1:8765/reference/verify-page/index.html?fixtures=/examples/&known=/issuers/known-issuers.json#<token>

with `<token>` from `test-vectors/tsf1.json`, or open the page without a
token and drop `examples/sample-statement.pdf` on it. On localhost only,
`?fixtures=` reads the issuer's files from `examples/<issuer>/` and simulates
an owner check that approves after five seconds. The deployed page ignores
these parameters.

Try the `negative` tokens in the vectors too: each must be refused.

## Testing

`core.js` holds the checks that need no network: parsing the token, the
header rules, the seal, and when a confirmation in advance stands. The
vectors run against that same file:

    node reference/verify-page/test/run-vectors.js

If you change the page, keep this passing. `verify.js` holds the journey
and the wording, and is checked by hand.
