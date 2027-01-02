<div align="center">

<img alt="stackin Python SDK for NF-e and NFS-e" src="https://raw.githubusercontent.com/stackin-io/stackin-python-sdk/master/docs/assets/stackin.png" width="120" />

**Integrate once. Issue everywhere.**

[![Python](https://img.shields.io/badge/python-3.10%2B-blue?style=flat-square)](pyproject.toml)
[![PyPI](https://img.shields.io/pypi/v/stackin-python-sdk?style=flat-square)](https://pypi.org/project/stackin-python-sdk/)
[![License](https://img.shields.io/badge/license-MIT-informational?style=flat-square)](https://github.com/stackin-io/stackin-python-sdk)

[stackin API reference for NF-e and NFS-e](https://docs.stackin.io) · [Python SDK guide for NF-e and NFS-e](https://docs.stackin.io/blog/python-sdk)

</div>

---

# stackin — Python SDK for NF-e and NFS-e (nota fiscal eletrônica)

Official Python SDK for the stackin API: issue, consult, cancel, correct and reissue Brazilian electronic invoices — NF-e (nota fiscal eletrônica, authorized by the SEFAZ) and NFS-e (nota fiscal de serviço eletrônica) — with IBS/CBS tax reform fields and simulation. A handful of business fields, nothing about certificates, XML, XSD, signing or SOAP. The API resolves all of that from the issuer's own configuration, identified by `api_key`.

> **Em português:** SDK Python para emitir NF-e e NFS-e com uma única chave de API, sem lidar com certificado digital, XML, assinatura ou SOAP. Emita, consulte, cancele e corrija notas fiscais eletrônicas, e use os campos e a simulação de IBS e CBS da reforma tributária. Instalação: `pip install stackin-python-sdk`.

**One class, `Invoice`** — `issue()`/`consult()`/`cancel()`/`reissue()`/`correct()`/`invalidate()`/`pdf()`/`history()`/`submissions()`/`received()`/`sync_received()`/`manifest()`/`usage()`, nothing else to instantiate. Each line item is a `Product` (`stackin.br`) — `description` plus either `unit_price` or `amount` are universal, everything else (`ncm`/`cfop`/`cest`/tax groups...) is Brazil-specific and only required for NFE; NFSE ignores it.

## What a line item is worth

`unit_price` is the price of **one unit**. `amount` is the **gross total of
the line's products**, before discount, freight, insurance and other
expenses. Send either; sending both asserts that they agree.

```python
from decimal import Decimal

# One unit
Product(description="Consultoria", quantity=Decimal("1"), unit_price=Decimal("1500.00"))

# More than one unit — amount is computed as 2 x 120.00 = 240.00
Product(description="Teclado", quantity=Decimal("2"), unit_price=Decimal("120.00"))

# A fractional quantity — 1.5 x 30.00 = 45.00
Product(description="Cabo", quantity=Decimal("1.5"), unit_price=Decimal("30.00"))

# Legacy: amount alone still means the line's gross total
Product(description="Servico", quantity=Decimal("3"), amount=Decimal("150.00"))

# Both, checked against each other before the document is transmitted
Product(
    description="Teclado",
    quantity=Decimal("2"),
    unit_price=Decimal("120.00"),
    amount=Decimal("240.00"),
)

# With charges: 5000.00 - 100.50 + 40.00 + 10.00 = 4949.50 on the note
Product(
    description="Servidor",
    quantity=Decimal("2"),
    unit_price=Decimal("2500.00"),
    discount=100.50,
    freight=40.00,
    insurance=10.00,
)
```

Amounts that do not add up are refused before the authorizer sees them,
with a `422` naming the line and both numbers:

```json
{
  "detail": {
    "code": "ITEM_TOTAL_MISMATCH",
    "field": "items[0].amount",
    "message": "amount is 50.00, but quantity x unit_price is 150.00.",
    "expected": "150.00",
    "received": "50.00"
  }
}
```

### Migrating

```text
Before:  quantity = 3, amount = 150.00
After:   quantity = 3, unit_price = 50.00
```

Nothing has to migrate. `amount` keeps the meaning it always had and is
not deprecated in this release; a line sent with `amount` alone is built
exactly as it was before.

## Install

```bash
pip install stackin-python-sdk
```

## Usage

Get an `api_key` from the [stackin dashboard](https://app.stackin.io) — select the issuing company, then Management → Integrations → API keys (context `sdk`). One key per issuing company, shown once at creation. The API resolves the issuer (CNPJ, state, address, certificate, environment) entirely from it; nothing about the issuer is ever passed on a call.

```python
from decimal import Decimal

from stackin import Invoice, DocumentType, Address
from stackin.br import Product  # Brazil-specific line item — NCM/CFOP

client = Invoice(api_key="COMPANY_API_KEY")  # defaults to https://sdk.stackin.io

invoice = client.issue(
    document_type=DocumentType.NFSE,
    client_name="John Doe",
    tax_id="00000000000",
    items=[Product(description="Software development", unit_price=Decimal("5000.00"))],
)

status = client.consult("ACCESS_KEY...", document_type=DocumentType.NFSE)
client.cancel(
    "ACCESS_KEY...",
    document_type=DocumentType.NFSE,
    reason="Typo",
)
client.reissue(invoice["id"])  # retries a rejected/failed submission

# The PDF, as raw bytes: the API draws the DANFE for an NF-e and the
# DANFSe for an NFS-e itself. The XML stays the legally valid document.
with open("nota.pdf", "wb") as file:
    file.write(client.pdf(access_key, document_type=DocumentType.NFSE))

# The authorized XML of an issued document, as text, read from what the API stored.
xml = client.xml(access_key, document_type=DocumentType.NFSE)

# NFE requires ncm/cfop on every item, plus the buyer's full recipient_address:
client.issue(
    document_type=DocumentType.NFE,
    client_name="Buyer Company Ltd",
    tax_id="11111111111111",
    items=[
        Product(
            description="Teclado",
            quantity=Decimal("2"),
            unit_price=Decimal("120.00"),
            unit="UN",
            ncm="84716052",
            cfop="5102",
        )
    ],
    recipient_address=Address(
        street="Avenida Atlantica",
        number="500",
        neighborhood="Copacabana",
        city="Rio de Janeiro",
        state="RJ",
        zip_code="22010000",
    ),
    external_reference="order-1234",
)
```

`external_reference` is your own id for the document — an order number, a ticket. It is stored as sent, returned on every read and webhook, and `GET /invoices?external_reference=` finds the document by it.

`recipient_address` is an `Address` — the buyer's address, **required for NFE**. On NFE street, number, neighborhood, city, state and zip code are required (a buyer abroad trades the zip code for a country, see [A buyer abroad](#a-buyer-abroad-nf-e)): it becomes `enderDest` on the wire and the SEFAZ rejects a partial one. `city_code` (the 7-digit IBGE municipality code) may be left out — the API resolves it from city and state and answers `CITY_NOT_FOUND` (422) when it cannot; send it yourself when the name is ambiguous. `state` is also what resolves `idDest` — a buyer in another state is emitted as an interstate operation automatically. On NFSE it is the tomador's address: optional, except when any item has `tax_retained=True` (the ISSQN retained by the tomador), where the city authorizer refuses the document without it (`E0237`) — then every field except `city_code` is required. In both cases a missing or incomplete address raises a `ValueError` locally, before the request goes out.

`items` is a list of `Product` (`stackin.br`) — `description`/`amount` apply to any document type; `ncm`/`cfop` (plus everything else on `Product`: `cest`, tax groups, presumed credits...) are Brazil-specific and required per item for NFE, ignored for NFSE (a service isn't a physical good). `ncm` is the full 8 digits, or `00` for a service line — the SEFAZ rejects any other short code (rejection `777`), so one fails at construction. `recopi_number` must be the 20-digit RECOPI number; the SDK checks its two modulo-11 check digits (MOC §8.5) before sending.

## Optional document fields

Each of these is left out of the request body when unset, so a call that does not use them sends exactly what it sent before. The SDK checks only types and enums locally; the fiscal rules on them are the API's, answered as an `APIError` that names the rule.

`discount` — a `Decimal` (zero or more) taken off the whole document; the API spreads it over the lines:

```python
client.issue(..., discount=Decimal("15.00"))
```

`issued_at` — the emission moment, a **timezone-aware** `datetime`, sent as ISO 8601 with its offset. A naive one raises `ValueError`. NF-e: at most 30 days back and 5 minutes ahead; NFS-e: never ahead.

```python
from datetime import datetime, timedelta, timezone

client.issue(..., issued_at=datetime(2026, 11, 15, 9, 30, tzinfo=timezone(timedelta(hours=-3))))
```

`purpose` — NF-e only, why it is issued: `Purpose.NORMAL` (the default), `COMPLEMENTARY`, `ADJUSTMENT` or `RETURN`:

```python
from stackin import Purpose

client.issue(..., purpose=Purpose.COMPLEMENTARY, referenced_keys=["3526..."])
```

`direction` — NF-e only: `Direction.OUT` (the default) or `Direction.IN`, an incoming note the company issues itself, such as goods returned by the buyer:

```python
from stackin import Direction

client.issue(..., purpose=Purpose.RETURN, direction=Direction.IN, referenced_keys=["3526..."])
```

`referenced_keys` — NF-e only, a list of the 44-character access keys this note refers to: required for `COMPLEMENTARY` (exactly one) and, but for a few CFOPs, for `RETURN`:

```python
client.issue(..., purpose=Purpose.RETURN, referenced_keys=["35261112345678000195550010000000011000000014"])
```

`contingency` — NF-e only: `True` sends the document through the UF's contingency authorizer (SVC-AN or SVC-RS, `tpEmis` 6/7) for when its own is down. Left `False`, nothing is sent:

```python
client.issue(..., contingency=True)
```

With `contingency=True` it also takes `contingency_started_at` (a timezone-aware `datetime`, written as `dhCont`; defaults to the emission moment and may not be later than it) and `contingency_reason` (15 to 256 characters, written as `xJust`; the API has a default reason). Both are left out of the body when unset, and the API refuses either one without `contingency=True`:

```python
client.issue(
    ...,
    contingency=True,
    contingency_started_at=datetime(2026, 11, 25, 9, 0, tzinfo=timezone.utc),
    contingency_reason="SEFAZ authorizer unavailable since 09:00",
)
```

### A buyer abroad (NF-e)

A `recipient_address` with `state="EX"` is a buyer outside Brazil. There `tax_id` is left out, `zip_code` and `city_code` may be left out, and `country_code` (the BACEN code, not Brazil's 1058) is required, with `country_name` beside it. The SDK does not check the BACEN code's check digit: the official table has countries whose digit does not close.

`foreign_id` — the buyer's passport or other document (5 to 20 characters), in place of a CPF/CNPJ:

```python
client.issue(..., recipient_address=Address(..., state="EX", country_code="2496", country_name="Estados Unidos"), foreign_id="P12345678")
```

`export` — an `Export` (`stackin.br`) naming where the goods leave Brazil, required for an outgoing note abroad: `exit_state` and `place`, optionally `dispatch_place`:

```python
from stackin.br import Export

client.issue(..., export=Export(exit_state="SP", place="Porto de Santos"))
```

### Fuel (NF-e)

`fuel` on a `Product` is the layout's fuel group (`comb`), needed for a fuel CFOP: `anp_code` (9 digits), `anp_description` and `consumer_state` are required; `glp_percent`, `natural_gas_national_percent`, `natural_gas_imported_percent`, `starting_value`, `codif`, `temperature_quantity` and `biodiesel_percent` are optional. It travels under the product's `fuel` key and is refused together with `extra_groups["comb"]`:

```python
from stackin.br import Fuel, Product

Product(description="Gasolina C", ncm="27101259", cfop="5656", fuel=Fuel(anp_code="320102001", anp_description="GASOLINA C COMUM", consumer_state="SP"))
```

### IBS/CBS

`ibs_cbs` on a `Product` is the Reforma Tributária group, and what it takes depends on the document type. The API enforces it, by field name; the SDK checks only the formats.

On an **NF-e**: `cst` (3 digits), `classification` (the 6-digit cClassTrib), `rate_state`, `rate_city` and `rate_federal` (percent) are required; `base` defaults to the item amount. `reduction_ibs` and `reduction_cbs` (0 to 100) are the cClassTrib's pRedIBS and pRedCBS — the API takes them for CST 011, 200 and 515 only and refuses them for any other; left out, they are not sent and the API reads them from the classification table, refusing the item when the table has none. The SDK checks only the range and leaves the CST rule to the API:

```python
from stackin.br import IbsCbs, Product

Product(description="Arroz", ncm="10063021", cfop="5102", ibs_cbs=IbsCbs(cst="200", classification="200003", rate_state=0.1, rate_city=0.0, rate_federal=0.9, reduction_ibs=60, reduction_cbs=60))
```

On an **NFS-e**: `cst`, `classification` and `operation_indicator` (cIndOp, the 6-digit code of the NFS-e place-of-supply table, mandatory on a production NFS-e), plus the optional groups `personal_use` (indFinal), `government` (`IbsCbsGovernment`), `referenced_nfse` (access keys), `recipient` (`IbsCbsRecipient`, with an `IbsCbsRecipientAddress`), `real_estate` (`RealEstate`, `RealEstateLease`, `RealEstateUnit`), `movable_goods` (`MovableGood`), `regular_taxation` (`IbsCbsRegularTaxation`), `deferral` (`IbsCbsDeferral`) and `presumed_credit` (cCredPres). The Sefin Nacional computes the base, rates and amounts, so the API refuses the rates, `base` and the reductions there. An ME/EPP may send the group only with `simples_apuracao_ibs_cbs` `"3"` (see `Company.update`); an MEI never:

```python
Product(description="Consultoria", unit_price=Decimal("1000.00"), ibs_cbs=IbsCbs(cst="000", classification="000001", operation_indicator="100301"))
```

### Sale terms (NF-e)

`issue()` and `validate()` take `presence` (`"0"`, `"1"`, `"2"`, `"3"`, `"5"` or `"9"`), `intermediary`, `transport`, `payments` (1 to 100) and `change`; each is left out of the body when unset, and a `Product` takes `net_weight` and `gross_weight` (kg per unit). `reissue()` reuses the terms stored on the invoice. The SDK checks only the code sets and that method `"99"` carries a `description`; every other rule is the API's, answered as an `APIError`:

```python
from decimal import Decimal
from stackin.br import Carrier, Intermediary, Payment, PaymentCard, SaleTerms, Transport, TransportVolume

client.issue(
    ...,
    presence="2",
    intermediary=Intermediary(tax_id="11222333000181", identifier="loja-42"),
    transport=Transport(
        freight_mode="0",
        carrier=Carrier(tax_id="11222333000181", name="Transportes Exemplo Ltda", state_registration="251234567", address="Rua das Cargas, 100, Centro", city="Joinville", state="SC"),
        volumes=[TransportVolume(quantity=1, net_weight=Decimal("1.5"))],
    ),
    payments=[Payment(method="03", amount=Decimal("10.00"), card=PaymentCard(integration="2", brand="01"))],
)
SaleTerms.from_invoice(invoice)
```

A `Transport` takes an optional `carrier` (`Carrier`: `tax_id` as a CNPJ or CPF, `name` 2 to 60, `state_registration` 2 to 14 digits or `"ISENTO"`, `address` and `city` 1 to 60, `state`), all fields optional; a carrier abroad has `state="EX"` and no `tax_id`. The API refuses an empty carrier, a `state_registration` without `state` (`CARRIER_STATE_REQUIRED`), a carrier with freight mode `"9"` (`CARRIER_NOT_ALLOWED_WITHOUT_TRANSPORT`), mode `"3"` with a carrier other than the sender (`CARRIER_IS_NOT_THE_SENDER`) and mode `"4"` with one other than the recipient (`CARRIER_IS_NOT_THE_RECEIVER`).

`SaleTerms.from_invoice()` reads the five stored fields from an invoice detail, each `None` when absent. `Items.create()`, `upsert()` and `update()` take `net_weight`, `gross_weight`, `ibs_cbs_cst` and `ibs_cbs_class`.

### IBS/CBS fields of the NF-e (NT 2025.002, 2026.005, 2026.006, 2026.008)

`issue()` and `validate()` take, for an NF-e only and each left out of the body when unset: `advance_payment_keys` (1 to 99 access keys of the model-55 notes that billed advance payments), `issuer_ibs_cbs_regime` (`"1"` to `"4"`), `issuer_suframa_registration` (8 or 9 digits) and `payment_links` (1 to 99 `PaymentLink`: `transaction_id`, `method`, `receiver_tax_id`, `psp_tax_id_root`). A `Product` takes `simples_activity` (`"01"`, `"02"`, `"03"`, `"04"` or `"90"`), `net_unit_price` and `net_amount` (sent as a pair), `referenced_document` (a `ReferencedDocument`: `access_key` and optionally `item_number`), and its `ibs_cbs` takes `simples_national` (an `IbsCbsSimplesNational`: `ibs_rate` and `cbs_rate`). `SaleTerms.from_invoice()` reads the order-level fields back from the invoice detail.

`supply_place_indicator` (cIndOp) is reserved: leave it out. The API accepts no value on an NF-e today, because the only two codes the national table allows there, `010104` and `010105`, need the `retirada` group, which the API does not write; any other code answers `SUPPLY_PLACE_NOT_ALLOWED_IN_NFE`.

The SDK checks each field's own shape (patterns, lengths, ranges, code sets); the rules between them (which regime fits which CRT, the key check digits, repeated keys, the net amount against the quantity, the `gTribSN` fill table) are the API's, answered as an `APIError`.

In production the API refuses `issuer_ibs_cbs_regime`, `payment_links`, `simples_activity`, `net_unit_price`, `net_amount` and `ibs_cbs.simples_national` before 2026-12-14 (`FIELD_NOT_IN_PRODUCTION_YET`); homologation takes them now. `advance_payment_keys`, `issuer_suframa_registration` and `referenced_document` reach production now.

```python
from stackin.br import IbsCbs, IbsCbsSimplesNational, PaymentLink, Product, ReferencedDocument

client.issue(
    ...,
    issuer_suframa_registration="123456789",
    payment_links=[
        PaymentLink(transaction_id="TX-0001", method="17", receiver_tax_id="11222333000181", psp_tax_id_root="00000000")
    ],
    items=[
        Product(
            description="Teclado",
            ncm="84716052",
            cfop="5102",
            simples_activity="01",
            net_unit_price=9.5,
            net_amount=19.0,
            referenced_document=ReferencedDocument(access_key="3526...", item_number=1),
            ibs_cbs=IbsCbs(cst="000", classification="000001", simples_national=IbsCbsSimplesNational(cbs_rate=0.9)),
        )
    ],
)
```

## Retrying safely

Issuing is the one call you must not repeat blindly. If the response is lost — a
timeout, a dropped connection — the document may well have been authorized, and a
second attempt issues a **second** fiscal document: another credit, another number
burned, and undoing it means cancelling, which has a deadline.

Pass `idempotency_key` to make the retry safe:

```python
from decimal import Decimal

key = str(uuid.uuid4())

result = invoice.issue(
    document_type=DocumentType.NFSE,
    client_name="Maria Silva",
    tax_id="12345678909",
    items=[Product(description="Consultoria", unit_price=Decimal("1500.00"))],
    idempotency_key=key,
)
```

Retry with the **same key and the same body** and you get the first response back,
replayed — no second document, no credit consumed. `reissue()` takes the same
argument.

| Situation | What the API does |
|---|---|
| New key | issues normally, records the response |
| Same key, same body | replays the recorded response |
| Same key, different body | `APIError` 422 |
| Same key, first call still running | `APIError` 409 |
| Previous attempt failed | key is released — the retry issues |
| Key older than 24 hours | treated as new |

Generate the key yourself and keep it for as long as you might retry — a `uuid4` per
business event, not per HTTP call. The SDK never generates one, because a key minted
per call would protect nothing, and because two genuinely separate invoices for the
same customer and amount on the same day are a normal thing to issue.

## Correcting a document

Some mistakes don't need a cancellation. A wrong product name, wrong
transport details, a typo in the extra information — a **CC-e** (carta de
correção) fixes those, and it is free: no new credit, no burned series
number, no reissue.

```python
result = invoice.correct(
    "35240912345678000199550010000000011000000017",
    document_type=DocumentType.NFE,
    correction="Transportadora corrigida para Rapido Ltda",
)
```

The correction text is 15 to 1000 characters, checked locally before the call.

What a CC-e **cannot** fix: anything that changes the tax owed (base, rate,
price, quantity, totals), the buyer or the seller, or the issue date. Those
still mean cancelling and reissuing. The API sends the legally fixed wording
that says exactly this, attached to every correction.

The original document does not change — the CC-e is an event attached to it, and
the authorized XML stays as it was. A document accepts at most 20 of them, and
they are numbered for you.

**NF-e only.** NFS-e has no correction letter — cancel and reissue it instead.
The access key says which one it is: an NF-e access key is 44 characters, an
NFS-e key 50. A key that is not an NF-e access key (44 characters: digits, with
uppercase letters allowed in the first 12 positions of the issuer CNPJ, which
can be alphanumeric from July 2026) raises a `ValueError` locally, before the call:
`correct is NFe only. NFSe has no correction letter — cancel and reissue instead.`
What only the API can know stays an `APIError` with status `409`: an NF-e key
sent with `document_type=DocumentType.NFSE`, or a key for a document the API
does not hold.

## Invalidating unused numbers

NF-e numbering is sequential and the SEFAZ expects it to have no gaps. A number
gets reserved the moment issuing starts, so a submission that fails afterwards —
a rejection, a timeout — leaves a hole in the series. Reporting that range is how
you close it.

```python
result = invoice.invalidate(
    series="1",
    number_start=10,
    number_end=12,
    reason="Numeracao reservada e nao utilizada por falha no ERP",
)
```

The reason is 15 to 255 characters and the range is inclusive; both are checked
locally, as is `number_end` not being below `number_start`.

A number that already reached the authorizer can't be invalidated. The API checks
its own records first and answers `409` naming the offending numbers, without a
round trip — and the authorizer checks again for what we can't see from here.

**NF-e only**, and it takes no access key: there is no document to point at.

Ranges already reported are listed, a page at a time, with the SEFAZ `status` and
`protocol` of each — read it before reporting the same range twice:

```python
page = invoice.invalidations(limit=20)
```

## Before the first document, and after a refusal

```python
ready = client.readiness()        # GET /company
if not ready["ready"]:
    print(ready["missing"])       # certificate, certificate_expired, certificate_unreadable, address, state_registration, plan
    print(ready["by_document_type"]["nfse"]["missing"])   # [{"code": "address", "fields": ["zip_code"]}]
    print(ready["fix_url"])       # the dashboard screen for the first blocker

why = client.rejection(invoice_id)          # a rejected document, by its local id
print(why["code"], why["explanation"], why["steps"], why["suggested"])

stats = client.stats(days=7)      # totals, by type and status, this week against the last
```

`readiness()` says whether the company can issue right now and, when it cannot,
what is missing — per document type in `by_document_type`, with the fields at
fault and the defaults it would declare, and `fix_url` pointing at the dashboard
screen that fixes the first blocker — plus the certificate's expiry, the tax
regime (CRT), the default série per document type and `suggested_fiscal_fields`,
what the CNPJ registry suggests (never applied). `rejection()` reads the authorizer's answer
(`submissions()` has it raw) in plain words, with the field to fix and, when there
is one, a suggested value; a document that is not rejected is an `APIError` 409.
`stats()` takes `days` from 1 to 365 (the API's default 30), checked locally.

## Dry run: `validate`

```python
result = invoice.validate(document_type=DocumentType.NFE, ...)   # same arguments as issue()
if not result.valid:
    for finding in result.errors:
        print(finding.code, finding.field, finding.message, finding.sefaz_rejection)
for warning in result.warnings:
    print(warning.code, warning.message)
```

`validate()` runs the rules `issue()` would without transmitting, taking a number or
charging, and takes `issue()`'s arguments but `idempotency_key`. A document the rules
refuse is a `ValidationResult` with `valid=False`, not an exception; `errors` and
`warnings` are lists of `Finding` (`code`, `message`, `field`, `sefaz_rejection`,
`expected`, `received`, `fix_url`). A malformed request, an unknown client, a 401 or a
429 still raise `APIError`.

## An NFS-e whose answer never came, and received XML

```python
try:
    invoice.issue(document_type=DocumentType.NFSE, ...)
except APIError as error:
    if error.code == "OUTCOME_UNKNOWN":
        note = invoice.consult_by_dps(error.document_id)    # GET /invoices/dps/{dps_id}

xml = invoice.received_xml(access_key)    # bytes, the received document's procNFe
```

`consult_by_dps()` returns what `consult()` does and may carry status `cancelled`; an id
that is not the company's is an `APIError` 400 and a note the authority does not have
(nothing was issued) a 404. `received_xml()` returns the XML as raw bytes: a document
held only as a summary is an `APIError` 409 with `code == "RECEIVED_XML_NOT_AVAILABLE"`
(manifest it first), and an account with nothing left to pay for it a
`PaymentRequiredError` with `code == "RECEIVED_PAYMENT_REQUIRED"`.

## Received documents: stats, detail and DANFE

```python
from stackin import ReceivedInvoices

received = ReceivedInvoices(api_key="...")

received.stats(days=30)               # counts, amount, suppliers, pending answers (1 to 365 days)
received.detail(received_id)          # summary, full NF-e once it arrived, events
with open("danfe.pdf", "wb") as file:
    file.write(received.pdf(received_id))   # bytes; 404 until the full document arrived
```

`received_id` is the `id` that `Invoice.received()` returns. A PDF the account has
nothing left to pay for is a `PaymentRequiredError`. Listing, syncing, the XML and the
manifestation stay on `Invoice`.

## What the company may fill, numbering and connected apps

```python
from stackin import Company

company = Company(api_key="...")

company.nfse_profile(service_code="01.07.02")   # NFS-e fields and settings it may fill
company.document_counters()                     # the next number per document type and serie
company.connected_apps()                        # apps authorized on the company, with scopes
```

`nfse_profile()` also takes `competence_date`; both default to the company's own.
`company.update()` keeps writing the address and fiscal fields.

When the numbers were already used elsewhere, the owner sets the next one:

```python
from stackin import DocumentType

company.set_document_counter(DocumentType.NFE, 1501, series="1")   # PUT /company/document-counters
# {"document_type": "nfe", "series": "1", "next_number": 1501}
```

`next_number` (1 to 999999999) replaces the current one, higher or lower, and is not
checked against the authority. `series` (1 to 3 characters) defaults to `"1"`. The counter
is shared by homologation and production. Anyone but the company owner is an `APIError`
403, and an OAuth credential needs `company:write`.

## Integrations (read only)

```python
from stackin import Integrations

integrations = Integrations(api_key="...")

integrations.list()                                   # every integration, with order counts
integrations.get(integration_id)                      # one, by the id list() returns
integrations.orders(integration_id, status="rejected", page=1, per_page=50)
integrations.data_requests(integration_id)            # personal-data requests, newest first
```

`orders()` takes `status` from `stackin.ORDER_STATUSES`, `page` (1 to 10000) and
`per_page` (1 to 100), and returns a page. An id the company does not have is an
`APIError` 404.

## The user: profile, account and notifications

`Me` reads a person's own data, so it needs an OAuth token a user approved. An API key
belongs to a company, not a person, and gets an `APIError` 403 whose
`detail["error"]` is `"user_required"`.

```python
from stackin import APIError, Me

me = Me(api_key="OAUTH_ACCESS_TOKEN")

me.profile()                          # name, e-mail, language
me.account()                          # the account the user bills on and its balance
me.usage()                            # the plan and how much of it is used
me.usage_details()                    # usage by day, money charged, next renewal
me.plans()                            # plans the account can switch to
me.credit_transactions(limit=20, type="purchase")   # the ledger, a page
me.credit_packs()                     # credit packs for purchase
page = me.notifications(limit=20)     # unread first, with the unread count and total
me.mark_notification_read(notification_id)
me.mark_all_notifications_read()

try:
    Me(api_key="COMPANY_API_KEY").profile()
except APIError as error:
    assert error.status_code == 403 and error.detail["error"] == "user_required"
```

`credit_transactions()` also takes `offset`, `sort_by`, `order_by`, `company_id` and a
timezone-aware `since`; `notifications()` takes `limit` (1 to 100) and `offset`. Both
mark calls return `None`, and an id the inbox does not show is a 404.

## NBS, activity warnings and language

An NFS-e line takes `nbs`, the NBS code of the service (nine digits or dotted,
`"1.1502.10.00"`), sent beside `service_code`. The API requires it on a line that
carries `ibs_cbs` (422 `NBS_REQUIRED`) and refuses an unknown code (422
`NBS_UNKNOWN`); both arrive as an `APIError`. Catalog items take it too:
`Items.upsert()`, `create()` and `update()`.

```python
result = invoice.issue(
    document_type=DocumentType.NFSE,
    client_name="Maria Silva",
    tax_id="12345678909",
    items=[
        Product(
            description="Consultoria",
            unit_price=Decimal("1500.00"),
            service_code="01.07",
            nbs="1.1502.10.00",
        )
    ],
    accept_language="pt-BR",
)
for warning in result["warnings"]:
    print(warning["code"], warning["message"], warning["field"])
```

`issue()` adds `warnings` to its result: always a list, empty when there are none, of
activity findings (`MEI_ACTIVITY_NOT_ALLOWED`, `ACTIVITY_NOT_REGISTERED`,
`MEI_NO_ICMS_ACTIVITY`) as dicts with `code`, `message` and `field` (`None` when no
single field is at fault). `validate()` returns the same findings in
`result.warnings`. `accept_language` (`pt-BR`, `en` or `es`; the API falls back to
English) localizes their `message` on `issue()` and `validate()`; it goes only in the
`Accept-Language` header and is left off when unset.

## NFS-e fields beyond the lines

`issue()` and `validate()` take, for an NFS-e only and each left out of the body when unset,
`nfse` (an `NfseDetails`), `recipient_municipal_registration` (toma/IM, up to 15 letters or
digits) and, for a recipient abroad, `foreign_id_missing_reason` (`1` exempt from a NIF, `2`
not required) instead of `foreign_id`. A line takes `municipal_service_code` (cTribMun, three
digits), `internal_code` (cIntContrib, up to 20 letters or digits) and `conditional_discount`
(BRL, a `Decimal`). The recipient `Address` takes `complement` and, for state `EX`,
`country_iso2` (ISO alpha-2), `postal_code` and `province`; a `complement` the document cannot
carry is left out by the API with the warning `RECIPIENT_COMPLEMENT_OMITTED`.

`NfseDetails` holds `approximate_taxes`, `competence_date`, `service_city_code` or
`service_country_code`, `iss`, `federal`, `deductions`, `substitution`, `construction`,
`event`, `references`, `provider` (a `NfseProvider`: the company's `caepf`, `phone` and
`email`), `recipient_caepf` (toma/CAEPF, 14 digits), `intermediary` and `foreign_trade`, each a model in `stackin.br` with
the API's field names. An NFS-e takes one line: more is refused 422 `NFSE_SINGLE_ITEM`. The
SDK checks each field's own shape (patterns, lengths, ranges, code sets); which groups may
travel together, and the MEI, Simples and layout rules, are the API's, answered as an
`APIError`. The answer's `warnings` carry what did not stop the issuance (such as
`APPROXIMATE_TAXES_MISSING` and the `*_RECOMMENDED` codes), and the invoice detail returns the
stored `nfse` and `substituted_by_invoice_id`. A deduction document also takes `other_dfe` (an
`OtherDfe` with `key` and `description`) for a national-repository document that is not an NFS-e,
NF-e or CT-e; the API accepts it only in the homologation layout.

```python
from datetime import date
from decimal import Decimal

from stackin.br import ApproximateTaxes, IssDetails, NfseDetails

invoice.issue(
    document_type=DocumentType.NFSE,
    client_name="Maria Silva",
    tax_id="12345678909",
    recipient_municipal_registration="123456",
    items=[
        Product(
            description="Consultoria",
            unit_price=Decimal("1500.00"),
            service_code="01.07",
            nbs="1.1502.10.00",
            municipal_service_code="001",
            conditional_discount=Decimal("50.00"),
        )
    ],
    nfse=NfseDetails(
        competence_date=date(2026, 11, 1),
        approximate_taxes=ApproximateTaxes(
            federal_percent=Decimal("13.45"),
            state_percent=Decimal("0"),
            municipal_percent=Decimal("2"),
        ),
        iss=IssDetails(rate=Decimal("2.5"), retention="none"),
    ),
)
```

### NFS-e fields of NT 009 (homologation only)

These work only in the homologation layout; production refuses each with its layout code (`FOREIGN_TRADE_FIELD_LAYOUT_UNSUPPORTED`, `DEDUCTIONS_LAYOUT_UNSUPPORTED`, `IBS_CBS_FIELD_LAYOUT_UNSUPPORTED`). Each is left out of the body when unset, and the API owns the rules between fields.

- `ForeignTrade` takes `invoice_number` (nFatura, up to 20 digits), `invoice_amount` (vFatura), `import_duimp` (nDUIMP, 15 characters), `export_due` (nDUE, 14 characters) and `exchange_contract` (nContCambio, up to 20 digits). `temporary_goods` 2 needs `import_declaration` in production or `import_duimp` in homologation; 3 needs `export_registration` or `export_due`.
- `Deductions.foreign_trade_adjustment` is a signed `Decimal`, never zero, for an exported service (`iss.taxation="export"`). It may go alone.
- `IbsCbs.condominium` (a `Condominium`) is for the `99.05` service code only: `original_due_date`, `charges` (1 to 20 `CondominiumCharge`, each with optional `details` of `CondominiumChargeDetail`) and optionally `discounts` (1 to 10 `CondominiumDiscount`). The charges must add up to the line amount.

```python
from datetime import date
from decimal import Decimal

from stackin.br import Condominium, CondominiumCharge, Deductions, IbsCbs, NfseDetails

IbsCbs(
    cst="000",
    classification="000001",
    condominium=Condominium(
        original_due_date=date(2026, 12, 10),
        charges=[CondominiumCharge(type="01", amount=Decimal("1500.00"))],
    ),
)
NfseDetails(deductions=Deductions(foreign_trade_adjustment=Decimal("-120.50")))
```

An MEI cannot state `municipal_service_code`, `iss.rate`, `federal`, `deductions`, a
`special_tax_regime` other than 0 or `approximate_taxes.simples_percent`; the API refuses each (for
instance `MUNICIPAL_SERVICE_CODE_NOT_FOR_MEI`, `DEDUCTIONS_NOT_FOR_MEI`,
`FEDERAL_TAXES_NOT_FOR_MEI`). `Company.update(fiscal_fields=...)` also takes the company's
defaults for these: `approximate_tax_simples_percent`, `approximate_tax_federal_percent`,
`approximate_tax_state_percent`, `approximate_tax_municipal_percent`, `municipal_registration`,
`special_tax_regime` (0 to 6 or 9) and `iss_rate`.

## Fix the issuer: `Company.update`

```python
from stackin import Company

company = Company(api_key="...")
fixed = company.update(                     # PATCH /company
    address={
        "street": "Av. Paulista",
        "number": "1000",
        "neighborhood": "Bela Vista",
        "municipality_code": "3550308",     # IBGE; the name is filled in from it
        "zip_code": "01310-100",            # the mask is stripped
    },
    fiscal_fields={"tax_regime": "1", "simples_nacional": "3"},   # the owner's alone
)
print(fixed["ready"], fixed["missing"], fixed["address"], fixed["fiscal_fields"])
```

It fixes what `readiness()` reports missing and answers with the same fields,
plus `address` and `fiscal_fields` as stored. Only what is given is sent. The
address takes `street`, `number`, `neighborhood`, `municipality_code`,
`municipality_name` and `zip_code` — no `complement`, and the state changes only
in the dashboard; any other key is a `ValueError` before the call, as are a
`municipality_code` that is not 7 digits, a `zip_code` that is not 8 and a
`tax_regime` (1–4), `simples_nacional` or `simples_apuracao` (1–3) outside its
codes, or a `simples_apuracao_ibs_cbs` other than 1 (IBS/CBS in the DAS) or 3
(outside it, which an ME/EPP needs for IBS/CBS on an NFS-e). `fiscal_fields`
(`tax_regime`, `simples_nacional`, `simples_apuracao`, `simples_apuracao_ibs_cbs`,
`state_registration`, `service_code`, and for an NFS-e `municipal_registration`,
`special_tax_regime`, `iss_rate` and the four `approximate_tax_*_percent`) belong to the company owner: anyone else is
an `APIError` 403. `block_activity_mismatch=True` (also the owner's alone) makes the
API refuse an issuance with `MEI_ACTIVITY_NOT_ALLOWED` or `ACTIVITY_NOT_REGISTERED` as
a 422 instead of a warning; `False` turns it back off, and only a `bool` is accepted.

Two more settings are the owner's alone:

```python
company.update(
    received_sync_enabled=False,                            # stop reading received NF-e
    fiscal_fields={"nfse_recipient_cpf_address": "0"},      # leave a CPF recipient's address out of the NFS-e
)
```

`received_sync_enabled=False` stops every read of received NF-e: nothing new is stored or
billed, and the notes already received stay listed. `True` resumes from where it stopped.
`nfse_recipient_cpf_address` is `"1"` to send the address of a recipient identified by CPF
(the default), `"0"` to leave it out and `""` to clear the setting; it is still sent when the
recipient withholds the ISS or the IBS/CBS group places the supply at the recipient's address.
`readiness()` answers both as stored: `received_sync_enabled` and `fiscal_fields`.

An OAuth credential needs `company:write`
(`InsufficientPermissionError` without it); an IBGE check that cannot run right
now is a 503 with nothing written — retry.

## Suggesting a classification

```python
suggestion = client.classify(
    "Cerveja artesanal IPA 500ml",
    document_type=DocumentType.NFE,
    recipient_state="SP",
    answers={"purpose": "resale"},     # optional, from missing_information
)
best = suggestion["primary_candidate"]   # ncm, cfop, cst/csosn, cest, confidence
```

**A suggestion, never a decision.** Every code in a candidate is read from the
published tables, but the NCM and CFOP decide the tax owed: show it, have someone
confirm it, and only then put it on an item. `missing_information` lists what
would settle it; answer through `answers` and ask again. `description` is 3 to
500 characters, checked locally.

`answers` takes `origin` — `"resale"` or `"own_production"` — to settle an NF-e's CFOP: a
resold product is `x102`, the company's own production `x101`. When the description does
not say which, `missing_information` asks for it. `classify()` takes `accept_language`
(`pt-BR`, `en` or `es`), sent as the `Accept-Language` header only.

## Documents issued against you

Everything above serves the **issuer**. These two serve the **recipient**: what
suppliers billed to this CNPJ, and the formal answer to it.

Reading the list never calls the SEFAZ. Collecting runs on a schedule on the API
side, every six hours, and `sync_received()` asks for what is new right away. After
a read that finds nothing more, the SEFAZ makes the CNPJ wait an hour before the
next one; a sync inside that wait raises `RateLimitedError` with `code`
`DISTRIBUTION_COOLDOWN`, `retry_at` (when the wait ends) and `retry_after`
(seconds), and is refused before it reaches the SEFAZ.

The first 50 received documents a month are included in every plan; each one after
that takes R$ 0,05 from the account credit. Some existing accounts are exempt,
which `usage().received_free` tells.

Besides `data`, the page carries a `sync` object that says how fresh the list is:

| Field | Meaning |
|---|---|
| `status` | `ok` (the last read worked), `cooling_down` (the SEFAZ asked for a wait), `failing` (reads keep failing) or `never` (nothing read yet: no certificate, or the first sweep is pending) |
| `next_sync_at` | no read is allowed before this instant (UTC) |
| `competing_reader` | `True` when the SEFAZ blocks the reads because another system reads the same CNPJ with the same certificate |
| `hint` | the usual cause and what to do, in the language of `accept_language` (`pt-BR`, `en` or `es`) |

`received()` takes `accept_language` for the `hint`; `last_synced_at`, `failing_since`, `error_code`, `error_message` and `gaps_pending` come in the same object.

```python
from stackin import Manifestation

result = client.sync_received()   # ReceivedSync: stored, pages, next_sync_at
page = client.received(limit=20, accept_language="en")
if page["sync"]["status"] != "ok":
    print(page["sync"]["hint"])
for document in page["data"]:
    print(document["access_key"], document["issuer_name"], document["amount"])

client.manifest(access_key, manifestation=Manifestation.CIENCIA)
client.manifest(
    access_key,
    manifestation=Manifestation.OPERACAO_NAO_REALIZADA,
    reason="Mercadoria nunca chegou ao endereco",
)
```

Before you answer a document the SEFAZ sends only a **summary** (`resNFe`): access
key, issuer, amount, date. The **full document** (`nfeProc`) arrives after a
manifestation, and the `schema` field on each row says which one you hold.

The four answers are `210200` Confirmação da Operação, `210210` Ciência da
Operação, `210220` Desconhecimento da Operação and `210240` Operação não
Realizada. Only the last one takes a reason, and it requires one — both rules are
checked locally, before the request goes out, because a round trip to be told a
fixed rule is a round trip wasted.

## History and usage

`history()` lists what the company issued, newest first. `external_reference`
keeps only the documents issued with that exact reference, and `fields="summary"`
returns a lighter row per document (`items` and `fiscal_operation` left null;
`consult()` one document for its lines).

```python
page = client.history(external_reference="order-1042", fields="summary")

usage = client.usage()   # Usage, a typed model
print(usage.plan_name, usage.used_invoices, "/", usage.included_invoices)
print(usage.used_received, "/", usage.included_received, usage.received_free)
print(usage.credit_balance)   # cents
```

`usage()` reads the paying account's plan, shared by every company it holds
(`companies_on_account`). Amounts are in cents; `overage_price_cents` and
`current_period_end` may be `None`. Fields the API adds later are ignored.

## Looking up a code, or who a CNPJ belongs to

Two more clients, for the tables an issuer reads while filling a document. Neither writes anything.

```python
from stackin import FiscalReference, Taxpayer

ref = FiscalReference(api_key="...")          # country="BR" by default

ref.ncm.get("84716052")                       # one code
ref.ncm.search("teclado", limit=5)            # a page of matches
ref.cfop.get("5102")
ref.kinds()                                   # what this country has
ref.kind("ibs_cbs_class").get("000001")       # any kind, named or not
ref.search("teclado")                         # every kind at once

Taxpayer(api_key="...").get("00000000000191")
```

`cfop`, `ncm`, `cest`, `cst`, `csosn`, `iss_service`, `icms_fuel` and `ibs_cbs_class` have accessors. **`kind(name)` reaches anything else**, including a classification published after this release — ask `kinds()` rather than trusting this list.

`metadata` is passed through as the API sends it and differs per kind: `utrib` on an NCM, `ncm_code` on a CEST, `tax_type` on a CST, `None` on an ISS service.

`nbs_suggestions(service_code)` answers the NBS codes NFS-e Anexo VIII pairs with a service code (`1.07`, `1.03.02` or `010302`), as an `NbsSuggestions` whose `suggestions` each carry `nbs`, `description`, `operation_indicator` and `ibs_cbs_classification` for a line's `nbs` and `ibs_cbs`, and, when the official cClassTrib table has them, `classification_name`, `classification_cst` (for `ibs_cbs.cst`), `reduction_ibs` and `reduction_cbs` (percent reductions, `None` when the table gives none), `legal_reference` (the LC 214/2025 article), `incidence` (where Anexo VIII says the IBS is due) and `operation_variants`, the cIndOp for the same operation when it is not onerous or the acquirer is abroad (`onerous_domestic`, `onerous_abroad`, `free_domestic`, `free_abroad`). They are suggestions only: nothing is applied unless you send it.

```python
for found in ref.nbs_suggestions("1.07").suggestions:
    print(found.nbs, found.operation_indicator, found.ibs_cbs_classification)
    print(found.classification_cst, found.reduction_ibs, found.legal_reference)
    if found.operation_variants:
        print(found.operation_variants["free_abroad"])
```

`cities(name, state=None)` lists the municipalities whose name starts with `name`, at most 20, each with its IBGE `code` — issuing resolves `city_code` by itself, so this is for a name that matches more than one:

```python
ref.cities("santa rita", state="SP")   # [{"country": "BR", "code": "...", "name": "...", "state": "SP"}]
```

The same client lists what a company form needs:

```python
ref.countries()                  # countries a company can be registered under
ref.subdivisions("BR")           # the country's states
ref.fiscal_fields("BR")          # what Company.update(fiscal_fields=...) takes
ref.item_fields("nfe")           # the per-item fields of nfe or nfse
ref.postal_code("01310-100")     # street, neighborhood, IBGE city code and state of a CEP
```

An unknown CEP is an `APIError` 404 and one without 8 digits a 422.

Three things worth knowing before you loop:

- **These share the invoice read allowance** — 600 calls a minute per key, the same bucket `consult()`, `history()`, `received()` and `pdf()` draw from. One `search()` page beats N `get()` calls.
- **Ordering is fixed** (kind, then code, ascending). Unlike `history()`, these take no `sort_by`/`order_by`.
- **A 404 from `Taxpayer` does not mean the company does not exist.** That registry reloads monthly, so a recently registered CNPJ is simply not in it yet. Do not build a validation rule on it.

`Taxpayer` has one method and keeps one: the registry holds the names and addresses of real people, so there is no search over it, by design.

### Simulating IBS/CBS

`calculate_ibs_cbs` runs the NF-e IBS/CBS calculation and the cClassTrib/CST checks of NF-e issuance over 1 to 990 items, and answers per item and in total. **It is a simulation**: nothing is issued, stored or sent to a tax authority, and the result is not a fiscal document.

```python
from stackin import FiscalReference

result = FiscalReference(api_key="...").calculate_ibs_cbs(
    [{"cst": "000", "classification": "000001", "amount": 100}],
    operation_date="2026-11-22",
)
result.items[0].amounts.cbs     # "0.90"
result.items[0].rates_source    # "official_2026"
result.total.ibs
```

- `rates` (`IbsCbsRates` or a mapping of `rate_state`, `rate_city`, `rate_federal`) apply to every item; an item's own rate wins. With no rates the API applies the official ones it has for the year of `operation_date` (2026: CBS 0.9%, IBS UF 0.1%, IBS Mun 0%), and `rates_source` names them. For a year it has none for, it answers `APIError` 422 `IBS_CBS_RATES_REQUIRED`.
- Each item takes `cst`, `classification`, `amount` or `base`, and optionally its own rates and `reduction_ibs`/`reduction_cbs`.
- `document_type` (`nfe`, `nfce` or `nfse`) only picks the model the cClassTrib is checked for. The amounts are always the NF-e's: an NFS-e's are computed by the Sefin Nacional, not by Stackin.
- The result is an `IbsCbsCalculation`; amounts and rates are decimal strings, as the API sends them. A refused cClassTrib or CST is an `APIError` 422 whose `detail` carries the code and a `field` pointing into the request.

## Saved clients

The company keeps the recipients it issues to. A successful issuance saves a new
recipient on its own; `Clients` reads and edits them, and `issue(client_id=...)`
issues to one without retyping it.

```python
from stackin import ClientAlreadyExistsError, Clients, DocumentType, Invoice

clients = Clients(api_key="...")

page = clients.list(search="acme", limit=20)        # active ones, by name
clients.list(is_active=False)                       # the deactivated ones
clients.list(source="issued", sort_by="uses_count", order_by="desc")

try:
    acme = clients.create(name="ACME Ltda", tax_id="11.222.333/0001-81",
                          email="nf@acme.test")
except ClientAlreadyExistsError as error:
    acme = clients.get(error.client_id)            # it was there already

clients.update(acme["id"], phone="+5511999999999", notes=None)  # None clears
clients.deactivate(acme["id"])                      # kept, hidden from list()
clients.reactivate(acme["id"])
clients.erase(acme["id"])                           # deleted for good

Invoice(api_key="...").issue(
    document_type=DocumentType.NFSE,
    client_id=acme["id"],                           # name, tax_id, address from it
    items=[...],
)
```

- `list()` filters by `search` (part of the name, the tax id masked or not, or the
  `foreign_id`), `source` (`manual`, `issued`, `issuance`) and `is_active` (the API
  lists active clients when it is left out), and pages with `limit`/`offset`.
  `sort_by` takes `name`, `last_used_at`, `created_at` or `uses_count`.
- `deactivate()` keeps the client and `reactivate()` brings it back. `erase()` deletes
  it for good, active or not: it cannot be reactivated. Invoices already issued keep
  their own copy of the recipient.
- `update()` sends only the fields passed; `address` replaces the whole address. The
  API checks the client as a whole, so clearing a Brazilian client's `tax_id` is
  refused like a create without one.
- On `issue()`, the client fills whichever of `client_name`, `tax_id`, `foreign_id`
  and `recipient_address` are left out; the ones passed win. With `client_id` none
  of those four is required by the SDK: the API checks the merged request. The
  client's e-mail and phone likewise fill `client_email` and `client_phone` when
  left out. A
  deactivated client is refused there (422) until it is reactivated.
- `update_client=True` on `issue()` rewrites an existing client with that request's
  recipient data. Left out, the issuance only counts one more use of it.
- `client_email` and `client_phone` on `issue()` are the recipient's contact. They are
  saved on the client created after a successful issuance, and on an existing client
  only with `update_client=True` (then only the ones sent; a missing one never erases a
  saved one). They are also kept on the invoice and sent again on a reissue (which
  does not touch the client), and written into the fiscal document: NF-e `dest/email`
  (up to 60 characters) and `dest/enderDest/fone` (digits only, up to 14, only with a
  `recipient_address`); NFS-e `toma/email` (up to 80) and `toma/fone` (up to 20 digits).
  The phone goes out digits only, area code first; a `+55` is dropped unless the
  recipient is abroad. A value the layout cannot carry (too long, an e-mail with
  characters beyond Latin-1) is left out of the document and the issuance goes on.
  Left out, they are not sent; the API validates them (a valid e-mail; 8 to 15 digits
  for the phone, optional leading `+`).
- Reading needs `invoice:read`; creating, editing and deactivating need
  `invoice:issue`. `company` works here as everywhere else.

## Webhooks

`Webhooks` registers where the company's events are delivered: `invoice.authorized`,
`invoice.rejected`, `invoice.cancelled`, `invoice.corrected`, `received_invoice.stored`
(a received document was stored) and `received_invoice.full_document` (its full XML
arrived) (`stackin.EVENTS`).
An endpoint receives the events of the credential's own environment only.

```python
import os

from stackin import Webhooks

hooks = Webhooks(api_key="...")

endpoint = hooks.create(
    url="https://shop.example/stackin",
    secret=os.environ["STACKIN_WEBHOOK_SECRET"],   # 16 to 255 characters
    events=["invoice.authorized", "invoice.rejected"],   # left out: every event
)
hooks.list()                          # a plain list; secrets are never returned
hooks.deliveries(limit=20)            # every attempt: status, attempts, last_error
hooks.update_events(endpoint["id"], ["invoice.cancelled"])   # replaces the events, keeps queued deliveries
hooks.delete(endpoint["id"])          # stops delivery, keeps the history
```

The secret signs every delivery and is not returned again, so keep it. An `https://`
URL, the secret's length and the event names are checked locally; the API also
refuses a URL that points at a private network. On an OAuth credential every call
needs `webhook:manage`.

## Item catalog

The company keeps the products and services it sells. `Items` reads and edits that
catalog, and a line of `issue()` with `item_id` is filled from it.

```python
from stackin import DocumentType, Invoice, ItemAlreadyExistsError, Items
from stackin.br import Product

items = Items(api_key="...")

page = items.list(kind="product", search="cafe", limit=20)   # active ones, by description
items.list(is_active=False)                                  # the deactivated ones
items.list(source="nuvemshop", sort_by="uses_count", order_by="desc")

cafe = items.create(kind="product", description="Cafe torrado 500g", code="CAF-500",
                    unit_price="18.90", ncm="09012100", cfop="5102",
                    external_reference="ns-variant-1")

saved = items.upsert(kind="product", description="Cafe torrado 500g",
                     external_reference="ns-variant-1", unit_price="19.90")
saved.created                                       # False: the same item, updated

items.update(cafe["id"], notes="Safra nova", cest=None)   # None clears
items.deactivate(cafe["id"])                        # kept, hidden from list()
items.reactivate(cafe["id"])

Invoice(api_key="...").issue(
    document_type=DocumentType.NFE,
    client_id="...",
    items=[Product(item_id=cafe["id"], quantity=3)],  # description, price, ncm, cfop from it
)
```

- `kind` is `product` (NF-e) or `service` (NFS-e) and decides which fiscal fields an item
  may carry: `ncm`, `cfop`, `tax_situation`, `origin`, `cest`, `gtin` for a product,
  `service_code`, `nbs`, `municipal_service_code`, `internal_code` and `iss_retained` for a service.
  The API refuses the other kind's (422).
  Nothing fiscal is required to save an item; an NF-e still refuses a line with no `ncm` or
  `cfop` when it is issued.
- `create()` is the API's upsert: an item with the same `external_reference` (or the same
  `code`, when no reference is sent) is updated instead of duplicated, so the same call
  twice never makes two items. `upsert()` takes the same arguments and answers an
  `ItemSaved` whose `created` tells a new item (201) from an updated one (200).
  `source` (`manual`, `import`, `nuvemshop`, `invoice`) counts only on creation.
- `list()` filters by `kind`, `search` (description, code or `external_reference`; digits also
  match `ncm` and `gtin`), `source` and `is_active` (the API lists active items when it is left
  out), and pages with `limit`/`offset`. `sort_by` takes `description`, `code`, `unit_price`,
  `last_used_at`, `created_at` or `uses_count`.
- `unit_price` takes a `Decimal` or a string to keep every one of its ten places.
- `update()` sends only the fields passed. The API checks the item as a whole, so turning a
  product into a service while it still has an `ncm` is refused. `source` never changes.
- On `issue()`, a line with `item_id` takes whichever of `description`, `unit_price`, `unit`,
  `barcode`, `ncm`, `cfop`, `cest`, `tax`, `service_code` and `tax_retained` it leaves out;
  what the line sends wins. A `unit` or `tax_retained` the line does not set is not sent, so the catalog's apply; one you set is sent, `tax_retained=False` included. `description` is then optional, and the SDK leaves the NF-e
  `ncm`/`cfop` check to the API. A catalog `tax_situation` fills `product.br.tax` only for the
  ones that carry no amount (CSOSN 102, 103, 300, 400, CST 40, 41, 50); any other needs the
  line to send `tax` (`ItemTaxRequiredError`), or `ItemTaxRegimeMismatchError` when the item's CST/CSOSN does not fit the company's regime.
- Reading needs `invoice:read`; creating, editing and deactivating need `invoice:issue`.
  `company` works here as everywhere else.
- The CSV import is a dashboard feature and is not in the SDK.

### Item images

A product or a service holds up to 10 images, one of them the primary. An item read
carries `images` and `primary_image_url`.

```python
gallery = items.images(cafe["id"])                   # enabled, max_images, data[...]

if gallery["enabled"]:
    saved = items.add_image(cafe["id"], "front.jpg", is_primary=True)   # a path, or bytes
    saved.image["id"], saved.created                 # created False: the item had it

    items.add_image_url(cafe["id"], "https://cdn.example.com/back.jpg",
                        source="nuvemshop", external_reference="img-9")

    items.order_images(cafe["id"], [back_id, front_id])   # every image id, once
    items.set_primary_image(cafe["id"], back_id)
    items.delete_image(cafe["id"], back_id)
```

- JPEG, PNG or WebP, up to 4 MB as a file and 5 MB from a URL; the API judges the bytes, and
  answers 413 or 422 with a `code` (`ITEM_IMAGE_TOO_LARGE`, `ITEM_IMAGE_UNSUPPORTED_TYPE`,
  `ITEM_IMAGE_UNREADABLE`, `ITEM_IMAGE_ORDER_MISMATCH`, `ITEM_IMAGE_URL_REFUSED`,
  `ITEM_IMAGE_URL_UNREACHABLE`) as a plain `APIError`.
- `add_image()` takes a path or the bytes (`filename` and `content_type` name the bytes);
  `add_image_url()` asks the API to download an https URL. `source` is `manual`, `nuvemshop`,
  `yampi`, `wix`, `shopify` or `woocommerce`. Both answer an `ItemImageSaved`: `created` is
  True for a new image and False for the one the item already had.
- The first image becomes the primary, and removing the primary promotes the next.
- Each `url` is signed and lasts one hour: read the item again instead of storing it.
- While `images()` says `enabled` is False, sending and removing answer
  `ItemImagesUnavailableError` (503).
- Sending is limited to 120 requests a minute per company (`RateLimitedError`).
- Reading needs `product:read` or `service:read`; sending, ordering, choosing the primary and
  removing need `product:write` or `service:write`.

## Several companies

An API key belongs to one company and needs none of this. An OAuth credential may
cover several, each with its own permissions; name the one a request acts on with
`company` — its UUID or its CNPJ, punctuation or not. It goes out as the
`X-Stackin-Company` header. Left unset, nothing is sent and requests are exactly
what they were before.

```python
from stackin import Invoice

client = Invoice(api_key="...", company="11.222.333/0001-81")  # every request
client.history(company="6f1c2a9e-...")                         # this call only

client.companies()
# {"environment": "production",
#  "companies": [{"company_id": "...", "name": "...", "tax_id": "...",
#                 "permissions": ["invoice:read", ...]}]}
```

`companies()` lists what the credential covers and what it may do in each.
`FiscalReference` and `Taxpayer` take `company` too and send it on every lookup;
the API ignores it there.

## OAuth2 and token renewal

An integration that signs in through OAuth2 holds a refresh token. Pass an `OAuth` as the
credential and the SDK sends the current access token on every request, renewing it before
it expires. A plain string key behaves exactly as before.

```python
from stackin import Invoice, OAuth


def save(access_token, refresh_token, expires_at):
    store.write(access_token, refresh_token, expires_at)


credential = OAuth(
    client_id="CLIENT_ID",
    refresh_token=store.refresh_token,
    on_refresh=save,
)
client = Invoice(api_key=credential)
client.history()
```

- `OAuth(client_id, refresh_token, *, access_token=None, expires_at=None, base_url=None,
  on_refresh=None, lock=None, timeout=30)`; `expires_at` is a timezone-aware `datetime`.
  `base_url` is the authorization server and defaults to the client's own host.
- `get_token()` returns the access token, calling `POST /oauth/token` first when fewer than
  60 seconds remain or there is none.
- Each renewal rotates the refresh token and the old one stops working, so `on_refresh`
  receives `(access_token, refresh_token, expires_at)` and must store the new pair.
- A request answered with a 401 renews once and is sent once more; a second 401 raises the
  usual `APIError`. A fixed key is never retried.
- A refused renewal (`invalid_grant`, for instance) raises `APIError` with the API's message.
- `lock` is anything with `acquire()` and `release()` and wraps each renewal. The default is
  an in-process lock; pass a lock your processes share to serialize their renewals.
- Tokens never appear in `repr`, logs or error messages.

## Errors

- `stackin.APIError` — the API responded with a non-2xx status (`status_code`, `detail`, and, when the response carries them, `code`, `field`, `retryable`, `document_id`, `sefaz_rejection`, `expected`, `received`, each None otherwise) — a 401 here means `api_key` is missing, wrong, or was rotated.
- `stackin.CompanyRequiredError` (an `APIError`, 422) — the credential covers several companies and none was named. `companies` lists them.
- `stackin.CompanyNotInScopeError` (an `APIError`, 403) — the named company is not one the credential covers. `companies` lists the ones it does.
- `stackin.InsufficientPermissionError` (an `APIError`, 403) — the credential reaches the company but lacks the permission; `description` reads `needs X, has Y, company=<id>`. None of the three is worth retrying as is.
- `stackin.ClientAlreadyExistsError` (an `APIError`, 409) — `Clients.create()` or `update()` with a `tax_id` or `foreign_id` the company already has on another client. `client_id` names that client.
- `stackin.ClientInactiveError` (an `APIError`, 422) — `issue()` with the `client_id` of a deactivated client. `client_id` names it; `Clients.reactivate()` brings it back.
- `stackin.ClientNotFoundError` (an `APIError`, 404) — no client of this company has that `client_id`.
- `stackin.PaymentRequiredError` (an `APIError`, 402) — the account has no allowance or credit left for the call; `detail` says what ran out.
- `stackin.RateLimitedError` (an `APIError`, 429) — too many calls, or the SEFAZ's one-hour wait on received documents. `retry_after` is the `Retry-After` header in seconds, `code` names the limit (`DISTRIBUTION_COOLDOWN`) and `retry_at` the moment the wait ends; each is `None` when the response does not carry it.
- `stackin.ItemAlreadyExistsError` (an `APIError`, 409) — `Items.create()`, `upsert()` or `update()` with a `code` or `external_reference` that belongs to another item. `item_id` names that item and `field` says which one collided.
- `stackin.ItemNotFoundError` (an `APIError`, 404) — an `item_id` that is not this company's, on `Items` or on `issue()`.
- `stackin.ItemImageNotFoundError` (an `APIError`, 404), `ItemImageLimitReachedError` (409, the item holds 10 images) and `ItemImagesUnavailableError` (503, the API is not taking images now) — the item image calls.
- `stackin.ItemInactiveError` (an `APIError`, 422) — `issue()` with the `item_id` of a deactivated item. `Items.reactivate()` brings it back.
- `stackin.ItemKindMismatchError` (an `APIError`, 422) — a service item on an NF-e or a product item on an NFS-e. `item_id` names it and `index` the line.
- `stackin.ItemTaxRequiredError` (an `APIError`, 422) — a line whose item has a `tax_situation` that needs a base and a rate the catalog does not keep; send `product.br.tax` on that line; `item_id` and `index` name the item and the line.
- `stackin.ItemTaxRegimeMismatchError` (an `APIError`, 422) — a line whose item's CST/CSOSN does not fit the company's tax regime (a CSOSN is for Simples Nacional, a CST for the rest), or is not allowed on an export CFOP; `item_id` and `index` name the item and the line.
- `stackin.ConnectionFailedError` — the API didn't respond (network/DNS/timeout).
- `ValueError` — `issue()` without `client_name` or `tax_id` and no `client_id` (`tax_id` may be left out for an NF-e to a buyer abroad), `items` is empty, missing `ncm`/`cfop` on an item for NFE (a line with `item_id` is left to the API), an item `description` over 120 characters on NFE (the `xProd` limit; NFSE has no such limit), any string in an NFE request with a character the NF-e cannot carry (outside ISO-8859-1, latin1: an emoji, CJK, Cyrillic…; the error names the field — typographic quotes, dashes, ellipsis, bullet, `€` and `™` are not refused, the API converts them and folds tabs and line breaks into a space), a missing/incomplete `recipient_address` on NFE, or a missing/incomplete `recipient_address` (every field except `city_code`) on NFSE when any item has `tax_retained=True` (the ISSQN retained by the tomador).
- `ValueError` — `correct()` with a key that is not an NF-e access key (44 characters): a correction letter exists only on NF-e; an NFS-e is cancelled and reissued instead. An NF-e key sent with `DocumentType.NFSE`, or one the API does not hold, is an `APIError` 409, not a `ValueError`.
- `ValueError` — `stats()` with `days` outside 1–365, `classify()` with a `description` outside 3–500 characters or a `recipient_state` that is not two letters, `FiscalReference.cities()` with a `name` outside 2–100 characters, and `Webhooks.create()` with a URL that is not `https://`, a secret outside 16–255 characters or an event name not in `EVENTS` (also in `Webhooks.update_events()`).
- `pydantic.ValidationError` (a `ValueError`) — a model built with a value the NF-e 4.00 XSD refuses: an `ncm` that is not 8 digits (or `00` for a service line), a `barcode` that is not `SEM GTIN` or an 8/12/13/14-digit GTIN with a valid GS1 check digit, a `recopi_number` that is not 20 digits with valid check digits, or an `Address` `street`/`neighborhood` under 2 characters once trimmed.

Building the full fiscal document (issuer data, service code, tax groups, schema-accurate XML) is the API's job — configured once per company, not passed on every call.

## Examples

Runnable end-to-end scripts in [`examples/nfe/`](examples/nfe/) and [`examples/nfse/`](examples/nfse/) — one file per field/variant, from the bare minimum to every field filled. `examples/consult_invoice.py`, `examples/cancel_invoice.py`, and `examples/reissue_invoice.py` cover the operations that act on an already-issued document. `examples/lookup_fiscal_reference.py` and `examples/lookup_taxpayer.py` cover the two read-only clients.
