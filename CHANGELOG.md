# Changelog

## v0.37.0 — 2027-01-02

### Features
- **items:** imagens de item (#122)

## v0.36.2 — 2026-12-31

### Features
- **terms:** send transport.carrier on NF-e (#119)

### Docs
- **nfe:** describe supply_place_indicator as reserved (#117)

## v0.36.1 — 2026-12-31

### Bug Fixes
- **terms:** refuse unknown sale-term fields (#114)
- **nfse:** accept alphanumeric NFS-e access keys (#113)

## v0.36.0 — 2026-12-29

### Features
- **oauth:** renew OAuth2 access tokens with the refresh token (#108) (#109)

### Chores
- **platform:** restore platform.toml (#105) (#107)
- **platform:** remove platform.toml (#105) (#106)

## v0.35.1 — 2026-12-27

### Bug Fixes
- **ibs-cbs:** read any rates_source the API answers (#102) (#103)

## v0.35.0 — 2026-12-15

### Features
- **clients:** erase() deletes a saved client for good (#96)

## v0.34.2 — 2026-12-10

### Bug Fixes
- **deps:** set minimum versions for requests and pydantic (CVE-2026-25645) (#92)

## v0.34.1 — 2026-12-08

### Docs
- improve search discoverability of the python SDK (#89)

### Chores
- remove internal references (#87)

## v0.34.0 — 2026-12-07

### Features
- optional NF-e and NFS-e fields (#84)

## v0.33.0 — 2026-12-03

### Features
- **clients:** methods for the public read routes of the API 0.75.0 (#81)

## v0.32.0 — 2026-12-03

### Features
- **webhooks:** update the events of an endpoint (#78)

## v0.31.2 — 2026-11-29

### Bug Fixes
- **deps:** bump pytest to 9.2.0 (CVE-2025-71176)

## v0.31.1 — 2026-11-26

### Docs
- **readme:** name the new API keys menu path (#73)

### CI
- **conventional-commit:** name the job conventional-commit, the check the platform requires

## v0.31.0 — 2026-11-25

### Features
- NBS reduction fields, contingency moment and reason, Accept-Language on classify and received (#68)

### Docs
- received sync object, classify origin answer and the new NBS fields (#68)

### CI
- **publish:** build and publish the release tag, commit nothing back (#65)
- **publish:** publish when a release is deployed (#65)

### Chores
- **platform:** declare scopes and the deploy targets the platform observes

## v0.30.0 — 2026-11-24

### Features
- **nfse:** provider, recipient_caepf and other_dfe on deduction documents

### Docs
- provider, recipient_caepf and other_dfe

### Tests
- **nfse:** provider, recipient_caepf and other_dfe shapes

## v0.29.0 — 2026-11-24

### Features
- **reference:** nbs_suggestions for a service code
- **company:** NFS-e fiscal fields on update
- **items:** municipal_service_code and internal_code on catalog items
- **nfse:** DPS fields and typed models on the issuance request

### Docs
- NFS-e DPS fields, NBS suggestions and company defaults

### Tests
- **nfse:** DPS fields, NBS suggestions and shape checks

## v0.28.0 — 2026-11-24

### Features
- **company:** block_activity_mismatch on update
- **invoice:** warnings on the issue result and accept_language on issue and validate
- **items:** add nbs to NFS-e lines and catalog items

### Docs
- nbs, warnings, accept_language and block_activity_mismatch

### Tests
- nbs, warnings, accept_language and block_activity_mismatch

## v0.27.0 — 2026-11-23

### Features
- NF-e sale terms, line weights and item weight and IBS/CBS fields (#57)

### Bug Fixes
- sale terms accept presence 4, any 2-digit tPag and any card integration; drop item IBS/CBS format checks (#57)
- **items:** catalog weights take at most 6 decimal places (#57)
- keep only fixed-schema checks on the sale terms (#57)

## v0.26.0 — 2026-11-22

### Features
- error fields, received_xml, consult_by_dps, validate and received events (#55)

## v0.25.0 — 2026-11-22

### Features
- **company:** simples_apuracao_ibs_cbs fiscal field (#53)
- **product:** NFS-e ibs_cbs with operation_indicator and optional rates (#53)
- **reference:** calculate_ibs_cbs for POST /ibs-cbs/calculate (#53)

### Bug Fixes
- **reference:** send a datetime operation_date as its date (#53)

### Docs
- **product:** reductions are read from the cClassTrib table when left out (#53)
- **readme:** IBS/CBS simulation and the NFS-e ibs_cbs shape (#53)
- **issue:** client_id also fills the recipient's e-mail and phone

## v0.24.1 — 2026-11-22

### Docs
- **readme:** client email and phone are written into the fiscal document

## v0.24.0 — 2026-11-22

### Features
- **invoice:** client_email and client_phone on issue() (#49)

### Tests
- **invoice:** client_email and client_phone in the issue body (#49)

## v0.23.0 — 2026-11-22

### Features
- **items:** ITEM_TAX_REGIME_MISMATCH error
- **items:** items catalog resource and item_id on issue

### Bug Fixes
- **items:** ItemTaxRequiredError exposes index
- **items:** a line with item_id no longer sends the default unit and tax_retained

### Chores
- **gitignore:** block certificate, key and .env files

## v0.22.0 — 2026-11-21

### Features
- **company:** update() for PATCH /company

### Docs
- **readme:** Company.update and the new readiness fields
- **invoice:** readiness() names the API 0.30.0 fields

### Tests
- **company:** update body, local refusals and API errors

## v0.21.0 — 2026-11-20

### Features
- **invoice:** stats(), readiness(), rejection(), classify() and invalidations()
- **invoice:** contingency on issue()
- **reference:** cities() on FiscalReference
- **webhooks:** Webhooks client — create, list, delete and deliveries

### Docs
- **readme:** readiness, rejection, classification, cities, webhooks and contingency

### Tests
- **invoice:** public routes, contingency and webhooks

## v0.20.0 — 2026-11-18

### Features
- **invoice:** usage(), sync_received() and history filters (#42)
- **errors:** typed 402, 429 and saved-client refusals (#42)

### Docs
- **invoice:** pdf for both documents, the SEFAZ hour wait and received pricing (#42)

### Tests
- **invoice:** usage, received sync and history filters (#42)
- **errors:** payment required, rate limited and client refusals (#42)

## v0.19.0 — 2026-11-17

### Features
- **clients:** clients resource and client_id on issue

### Docs
- **readme:** saved clients section

## v0.18.0 — 2026-11-17

### Features
- **client:** headers sent on every request, never over the SDK's own

### Tests
- **client:** extra headers, precedence and lookup clients

## v0.17.0 — 2026-11-17

### Features
- **br:** add reduction_ibs and reduction_cbs to IbsCbs

## v0.16.0 — 2026-11-16

### Features
- **client:** company selection, companies() and typed company refusals (#36)

### Docs
- **readme:** document company selection and its errors (#36)

### Tests
- **client:** company header, companies() and the three refusals (#36)

## v0.15.1 — 2026-11-16

### Style
- **address:** ruff format (#33)

## v0.15.0 — 2026-11-16

### Features
- **address:** state_registration for the recipient's IE (#33)

### Tests
- **address:** state_registration masks, ISENTO and refusal (#33)

## v0.14.0 — 2026-11-15

### Features
- **client:** discount, issued_at, purpose, direction, referenced_keys and a buyer abroad on issue()
- **product:** typed fuel group (comb) on br.Product

### Docs
- **readme:** document the API v0.8-v0.9 issue() fields

## v0.13.0 — 2026-11-15

### Features
- **product:** validate the RECOPI check digits

## v0.12.0 — 2026-11-15

### Features
- **client:** external_reference on issue, city_code optional

### Docs
- external_reference and the optional city_code

## v0.11.0 — 2026-11-15

### Features
- **client:** require recipient_address for retained ISS on NFS-e
- **product:** validate the GTIN check digit on barcode
- **client:** reject non-latin1 characters on NF-e
- **product:** validate barcode, xProd and address lengths per XSD 4.00
- **client:** require a 44-digit NF-e key on correct()

### Bug Fixes
- **client:** refuse only what the API refuses in NF-e text
- **client:** accept an alphanumeric CNPJ in the correct() access key
- **client:** require a complete address for retained ISS on NFS-e
- **examples:** pass amount to PresumedCredit
- **client:** type the invoice responses for mypy
- **product:** accept only 8-digit NCM or 00

### Docs
- **client:** say which correct() keys fail locally and which get a 409

### Build
- add mypy and types-requests to the code-quality group

### Style
- apply ruff format to the tree

### Chores
- **platform:** add project manifest

# Changelog — invoice (SDK)

## 0.1.2

### Changed
- `examples/` split into `examples/nfe/` and `examples/nfse/`, one script per field variant instead of two large catalog scripts.
- Multi-line docstrings collapsed to a single line across `stackin/core`.

### Fixed
- `examples/nfse/with_tax_retained.py`/`full.py` now pass a `recipient_address` — required by the API when `tax_retained=True`.

### Added
- Full `unittest.TestCase` coverage for `stackin.core.client`, `stackin.br.product`, `stackin.br.tax`, `stackin.core.address`, `stackin.core.exceptions`, `stackin.core.types` (100%).

## 0.7.0

### Added
- `issue()`'s `recipient_address: Address | None` — sets NFe's `idDest` (interstate vs internal) correctly. Without it, idDest was always 1, wrong for interstate sales.

### Changed (breaking)
- `issue()`'s `address` param renamed to `issuer_address` — same `Address` type, but the old name implied it was the recipient's address when it's actually used to pick the issuer's own authorizer (UF/city). `recipient_address` is the actual customer's state now.

## 0.6.0

### Added
- `DocumentType.FACTURA` — Argentina/WSFEv1, wired through `issue()` end to end. Always fails against invoice-api today (`app/providers/ar/wsfe/` has no confirmed WSAA/WSFEv1 host), but the call reaches the API and gets a real 400, not a client-side dead end.
- `invoice.ar.InvoiceDocument`/`InvoiceClass` — comprobante metadata (class, point of sale, customer document) for FACTURA.

### Changed (breaking)
- `issue()`'s `product` param renamed to `extra: Product | InvoiceDocument | None` — one generic slot for country-specific data instead of a Brazil-named parameter. `Product` still goes there for NFE; `InvoiceDocument` now does too, for FACTURA.

## 0.5.0

### Added
- `Product` (pydantic) — `ncm`/`cfop`/`unit`/`quantity`, required for NFE (`product.ncm`/`product.cfop`), ignored for NFSE. Mirrors `Address`'s pattern instead of loose params on `issue()`.
- `examples/simple_issue_nfse.py` now catches `APIError` too, consistent with the NFE example.

### Changed
- `issue()`/`consult()`/`cancel()` now unwrap invoice-api's `{"result": ...}` envelope — callers get the authorizer's payload directly, not a nested dict.

## Unreleased

### Changed (breaking)
- `issue()`/`consult()`/`cancel()` drop `issuer_address`/`state` params entirely — invoice-api is now multi-tenant and resolves the issuer (CNPJ, state, address, certificate, environment) from `api_key` alone (one key per company, from `POST /api/v1/companies`). `api_key` on `Invoice(...)` goes from optional to required in practice. `recipient_address` is the only `Address` param left on `issue()`.

### Removed
- `DocumentType.FACTURA`, `invoice.ar.InvoiceDocument`/`InvoiceClass` — Argentina scaffold, removed with invoice-api's matching removal (no confirmed WSFEv1 source ever surfaced). `issue()`'s `extra` param is back to `Product | None`. The generic-slot pattern stays: a future country's type just needs to fit `extra` the same way `Product` does.

### Changed (breaking)
- SDK became a thin HTTP client of invoice-api — no longer talks directly to SEFAZ/ADN. All the protocol work (NFe/NFSe, XSD, signing) moved there.
- `Invoice.issue()` now takes a handful of business fields (`client_name`, `tax_id`, `description`, `amount`, `address`) instead of a full technical document (`NFeDoc`/`DPS`).
- `Address` (pydantic) replaces the loose `state`/`municipality_code` params — `address.state` feeds NFE, `address.city_code` feeds NFSE; everything else is optional.
- All field names in English (`client_name`, `tax_id`, `reason`...).

### Removed
- `nfe`/`nfse` (full SOAP/REST clients), `schemas/nfse_servico.py`, `nfse_valores.py`, `nfse_pessoa.py`, `nfe_pessoa.py` (schemas fully matching the official XSD) — all moved to `invoice-api/app/providers/`.
- Client-side certificate/`Config` dependency.

### Added
- `InvalidDocumentError` → later removed again along with the schema validation (no longer applicable, no technical document in the SDK anymore).
- `ConnectionFailedError` now handled correctly even when the API responds with a non-JSON error body (used to blow up with a raw `JSONDecodeError`).
