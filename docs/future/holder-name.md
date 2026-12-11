# Holder name (open question)

Status: **not decided.** This would add a header field, so it is a format
change and has to be settled before `tsf/1` freezes, or wait for `tsf/2`.

## The problem

The sealed details name an account by its fingerprint and carry no name. A
reviewer used to bank statements expects the document to say whose it is.
The owner check ties the account to a person only when the reviewer watches
them approve, and most statements are reviewed without the holder present.

A name printed on the PDF is covered only by the original-file check, and a
statement opened from its link alone never has that check.

## Direction

For issuers that have verified a customer's identity, and only for them:

- The header carries `holder`: a hash of the verified name and a random
  salt, for example `tagged("TSF/1 holder", salt || name)`.
- The name and the salt are printed on the PDF. Neither is in the token.
- A reviewer who holds the PDF types or scans the name and salt, and the
  verify page checks them against `holder` in the browser.
- Issuers that have not verified identity leave the field out, and the page
  says "This issuer does not confirm the holder's name".

The token still carries nothing personal: without the salt, the hash cannot
be tested against a list of names.

## Open questions

1. Is a name enough, or does a reviewer need a document number or date of
   birth to match it to a person? Each addition is more to leak from the PDF.
2. Names are not ASCII. `tsf/1` strings are. How is a name normalised so
   that every implementation hashes the same bytes?
3. What does an issuer have to have done to claim a name is verified, and
   how does the page word that without vouching for the issuer's process?
4. Does this pull the format towards identity documents, which principle 4
   in [RATIONALE.md](../../RATIONALE.md) ("Nothing personal travels") was
   written to avoid?

## Guardrails

- No name, and nothing that can be tested against a list of names, in the
  token, the header or any API response.
- Never required. An issuer that does not verify identity stays fully
  conforming.
- The page never shows a name it did not check against the seal.

## How to contribute

Open an issue titled "Holder name: ..." with a proposal or an answer to any
of the open questions.
