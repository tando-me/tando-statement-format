# Payment rail ids

A row's `fiat.rail` names the local-money rail its fiat leg moved over. Ids
are lowercase letters, digits and hyphens: the rail's short name, then the
ISO 3166 country code where the rail is national.

Add your rail with a pull request: one line, with a link to the rail's
operator. Ids are never renamed or reused once listed.

| Id | Rail | Reference (`ref`) is |
|---|---|---|
| `mpesa-ke` | M-Pesa, Kenya (Safaricom) | The M-Pesa receipt number, e.g. `SJ31QK2M4P` |
| `mpesa-tz` | M-Pesa, Tanzania (Vodacom) | The M-Pesa transaction id |
| `airtel-ke` | Airtel Money, Kenya | The Airtel Money transaction id |
| `pesalink-ke` | PesaLink, Kenya (bank-to-bank) | The PesaLink transaction reference |
| `bank-ke` | Other Kenyan bank transfer (EFT, RTGS) | The bank's transaction reference |

Unlisted rails: use a descriptive id following the pattern above and open a
pull request to list it. Verify pages show the id as text; they do not need
to know it.
