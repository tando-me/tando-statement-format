# Why it works this way

[SPEC.md](SPEC.md) says what to do. This file says why, in plain language,
so that anyone adapting the format knows which choices carry weight and
which are convention. These ideas came out of building statements for
Tando's customers in Kenya in 2026.

## The problem

Every bank and mobile money provider lets its customers download a
statement, and those statements are what embassies, landlords, lenders and
auditors accept as evidence of financial activity. People who use bitcoin
have had no equivalent. Their activity is real, and often more provable than
a bank's, but it isn't in a form a visa officer recognises.

Kenya's M-Pesa statement shows the pattern the market already trusts: a
summary, a detailed table, and a short code any official can check. We copied
that pattern and added what only a bitcoin-native issuer can: a payment proof
on every row, and a seal that anyone can check with mathematics, not a phone
call.

The idea in one line: **not vouched for, verified.** Showing you are
financially responsible has always meant asking an institution to vouch for
you. A bitcoin statement can replace part of that trust with checks anyone
can run.

## Principles

1. **Activity, never holdings.** A statement proves payments happened. It
   says nothing about what someone owns, and it must never be dressed up as
   proof of net worth. Overclaiming is how a standard loses the trust of the
   people it is for.
2. **The reviewer is not technical.** Every design choice is tested
   against a visa officer with two minutes and no interest in cryptography.
   The verify page speaks of a "digital seal", "the issuer's record" and
   "the original file", never of signatures, databases or hashes.
3. **Precision over pomp.** Every claim on the page and the document is
   one the issuer can stand behind. "Genuine" means two checks passed;
   "unchanged" means a third did; "owner confirmed" means a fourth did.
4. **Nothing personal travels.** The statement is identified by an
   account fingerprint, not a name or phone number. The verify page never
   sees the PDF's bytes and never shows the rows.
5. **Copy the familiar, add the provable.** A statement should look like
   a statement. The innovation sits in what can be checked, not in how
   unusual it looks.

## Choices and their reasons

### Two checks, not one: the seal and the issuer's record

A digital seal alone proves the issuer's key sealed the details. But keys
leak. If a statement passed on the seal alone, a leaked key would let anyone
forge statements that check out forever.

So the issuer also keeps a record of every statement it issues, and a
statement is genuine only if the seal checks **and** the record exists. A
forger with a leaked key can make a valid seal but cannot add a record. That
is why the status API is required, why it answers from the record and never
from the seal, and why the verify page checks online.

### The issuer keeps the hash of the file, not the file

The issuer records the SHA-256 of the exact PDF it sent, then discards the
PDF. The verify page hashes the reviewer's copy in the browser and compares.
The issuer holds no documents to leak, purge or hand over, and the reviewer's
file never leaves their computer.

A file that does not match stops the check. The page cannot tell an edited
file from one that was only saved again through another program, and it
says so. But it cannot let the file through either. The sealed details hold
totals and a root, not the rows, and the page never sees the rows. Someone
who changes payments on the page and keeps the totals would pass every
other check, and the reviewer comparing details by eye would find nothing
wrong. The file's fingerprint is the only check that covers what the
document shows, so it has to be one that can fail. The cost is that a
holder whose copy was re-saved must send the original again.

A reviewer who opens only the link, with no file, still gets a result, but
it is about the sealed details and says the file was not checked.

### One offset per statement, not a time zone

Each row seals its time in UTC, and the statement prints times at one fixed
offset from the header. Where clocks change for daylight saving during the
period, some printed times are an hour away from the holder's own clock.

The alternatives cost more than that. An offset on every row is a new
sealed field for a difference in display. A named time zone would make every
verifier carry a time zone database, and two verifiers with different
versions of it could disagree about the same statement. With one printed
offset, anyone can turn a printed time back into the sealed instant with
arithmetic alone, and every time on the page names one exact moment.

### Rows hold only what is printed

Each row in the sealed data holds only values that appear on the page, either
exactly or through a stated lossless change (UTC to local time, satoshis to
BTC). So anyone holding the PDF can rebuild every row and the root from the
paper alone, without asking the issuer, and confirm that the payments listed
are the ones that were sealed.

Counterparty details (names, phone numbers) are deliberately left out of the
sealed data. The rail's reference, such as an M-Pesa receipt number, is in
it, and the rail binds the counterparty on its own side.

### Payment proofs on every row

Every row names the payment on its own network, so it can be matched against
a record the issuer does not control. What each reference shows, and to whom:

- **Lightning.** Anyone can check that the preimage's SHA-256 equals the
  payment hash. What that proves depends on who created the invoice. If
  someone else created it and the issuer paid it, the issuer could only have
  learned the preimage by paying, so it proves settlement. If the issuer's
  own node created the invoice, the issuer chose the preimage before anyone
  paid, and showing it proves nothing by itself. The other party's wallet
  still holds the same hash and preimage, and that is the independent record.
- **On-chain.** Anyone can look up the output in a block explorer and see
  that it exists, its amount and when it confirmed. That does not show whose
  output it is.
- **Local money.** The rail's reference, such as an M-Pesa receipt number,
  is the same one the other party received and the rail holds. There is
  usually no public lookup, so this is a check for the rail or the other
  party, not for a stranger.

These are cross-checks, not proof that stands alone. A reviewer who doubts a
row has somewhere to look that the issuer cannot edit. The spec does not
claim more than that.

### The account fingerprint

The statement must be tied to one account, so that all of a holder's
statements visibly belong together and an owner check knows whom to ask. But
printing a phone number or a public key would expose the holder. The
fingerprint is a one-way derivation of the account: stable, unique, and
useless to anyone trying to identify the person. Plain hashes of phone numbers
are banned because every phone number in a country can be hashed in minutes.

### The owner check

Every other check is about the document. The owner check is about the person
presenting it: a genuine statement handed over by someone who isn't the
holder is still misuse. The issuer pushes a request to the holder's app; the
holder approves by typing the number the reviewer can see on the verify
page. Number matching stops someone approving a request they didn't start,
and a 60-second expiry stops stale approvals. The number is typed, not
picked from a few choices: a holder who taps a choice without reading is
right one time in three, and a holder who types without reading is right
one time in ninety.

Anyone holding a statement can start a check, so each statement has a hard
limit on how many reach the holder, and the holder can turn them off.

It is optional in the standard because it depends on each issuer's account
system, and small issuers should be able to adopt the format before they can
offer it. It is standardised when offered, so any verify page can run it.

The live check needs holder and reviewer online in the same minute. Most
statements are not reviewed that way: they are uploaded with an application
and read days later. So the holder can also confirm a statement in advance,
for up to 30 days, and withdraw that at any time. It is a weaker claim than
the live check, and the page words it as one. It shows that someone in
control of the account stood behind the statement on a date. It cannot show
that the person who handed it over is that person, because nobody watched.
The response carries two dates and no text from the holder, so nothing
personal can leak through it.

### What the statement does not say: who the holder is

A bank statement carries a name because the bank checked an identity
document. Many bitcoin apps never ask who their customers are, and a format
that required a name would either shut them out or invite them to print one
they never checked. So the sealed details carry an account fingerprint and
no name, and the spec says plainly that the checks do not show who the
holder is.

The owner check narrows the gap without closing it. It shows that someone
in control of the account approved. It ties that account to a person only
when the reviewer watches them do it. Whether issuers that do verify
identity should be able to seal a name is an
[open question](docs/future/holder-name.md).

### The issuer is a domain

Reviewers already understand web addresses, and domains are what the web uses
to decide who is who. Publishing keys at a fixed address on the issuer's own
domain means no central registry is needed to start, and any issuer can
adopt the format the day they read it.

The weakness is an unknown domain that looks official. The checks prove who
sealed a statement. They cannot prove the issuer is a business worth
believing, and no mathematics can. So the result names the domain every
time ("Genuine statement from example.com") and is never a bare "Verified",
look-alike characters are banned, and the page says separately whether it
knows the issuer. Each page operator decides which issuers its page knows,
so nobody's list decides who may issue. A stronger answer is the
[web of trust](docs/future/issuer-web-of-trust.md) chapter.

### One shared way to check

Any conforming verify page checks any issuer's statements. Reviewers learn one
page and one routine, and an issuer's statements stay checkable even if the
issuer's own page is down. The token travels in the URL fragment, which
browsers never send to servers, so a shared page learns nothing about what it
checks.

### BIP-340 keys

BIP-340 Schnorr over secp256k1 is the signature scheme Bitcoin itself uses
for Taproot, and the one Nostr uses. Bitcoin developers already have vetted
libraries for it in every language, and it keeps the door open to the Nostr
web of trust without a second key format. Issuer keys still must not be
reused as Nostr keys; tagged hashes make cross-use harmless, but separate
keys make it impossible.

### Tagged hashes everywhere

Every hash says what it is hashing ("TSF/1 header", "TSF/1 leaf", "TSF/1
node"). This stops a row being passed off as a tree node, and stops a seal
from one protocol being replayed in another. It costs nothing.

### Strict canonical JSON

Sealing JSON is only safe if everyone hashes the same bytes. The format
allows only what it needs (objects, ASCII strings, whole numbers) and refuses
anything else, so every language produces the same bytes with its standard
library and there is nothing to argue about. Money is always in whole minor
units, so there are no decimals to round.

### Why a readable token, not a compact binary one

Tando's own first format packed the header into a tight binary token, which
keeps the QR code small. A standard for many issuers needs the issuer's domain
and multi-currency totals, which don't fit a fixed binary layout without
adding a type-length-value scheme. Canonical JSON in base64url is easy to
build correctly from a description, and that matters more for adoption than
the QR code's size. The cost is a denser code, which is why the spec sets a
minimum print size. This trade-off is open for discussion until 1.0.0.

### Rows are completed payments only

A statement is a record of what happened. Pending, failed and refunded
payments are noise to a reviewer and invite disputes about what "really"
happened. This matches what mobile money statements show by default.

### Frozen vectors

The test vectors define the format. If a change alters a byte of them, it is
a new format with a new name, never a quiet edit. Statements are kept for
years; a verify page in 2030 must still check a statement from 2026.

## What a verify page should feel like

The reference page follows a few rules learned from watching people use one:

- **One check at a time, visibly.** Each check shows its own result before
  the next starts. Reviewers trust what they see happen.
- **The page draws results; it never decides them.** Visual elements (a
  summary card, badges) appear only after the check behind them passed.
- **Say what to do next.** Every failure tells the reviewer what it means
  and what to do: "Do not rely on this document", "Ask the account owner for
  the original file", "Wait a few minutes and reload".
- **The reviewer confirms the details.** The page shows the sealed summary
  and asks the reviewer to compare it with the paper in front of them. If they
  say it differs, the page says plainly not to rely on it.
- **Works on a desktop first.** Reviewers sit at desks with the PDF open;
  the phone is for scanning the QR code.
