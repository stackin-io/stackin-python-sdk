"""The issuer itself: its settings and its numbering.

Fixes what `Invoice.readiness()` reports missing — the address and, for
the company owner, the fiscal fields — and answers whether the company
can issue now. Reading what is missing stays `Invoice.readiness()`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any, cast

from stackin.core.client import _Client
from stackin.core.types import DocumentType

ADDRESS_FIELDS = (
    "street",
    "number",
    "neighborhood",
    "municipality_code",
    "municipality_name",
    "zip_code",
)

FISCAL_FIELDS = (
    "tax_regime",
    "simples_nacional",
    "simples_apuracao",
    "simples_apuracao_ibs_cbs",
    "state_registration",
    "service_code",
    "approximate_tax_simples_percent",
    "approximate_tax_federal_percent",
    "approximate_tax_state_percent",
    "approximate_tax_municipal_percent",
    "municipal_registration",
    "special_tax_regime",
    "iss_rate",
    "nfse_recipient_cpf_address",
)

MAX_DOCUMENT_NUMBER = 999_999_999

_SERVICE_CODE = re.compile(r"(\d{6}|\d{1,2}\.\d{1,2}(\.\d{1,2})?)")

_ENUMS = {
    "tax_regime": ("1", "2", "3", "4"),
    "simples_nacional": ("1", "2", "3"),
    "simples_apuracao": ("1", "2", "3"),
    "simples_apuracao_ibs_cbs": ("1", "3"),
    "special_tax_regime": ("0", "1", "2", "3", "4", "5", "6", "9"),
    "nfse_recipient_cpf_address": ("1", "0", ""),
}


class Company(_Client):
    """Client for the issuer's own address, fiscal fields and settings."""

    def nfse_profile(
        self,
        *,
        service_code: str | None = None,
        competence_date: date | str | None = None,
        company: str | None = None,
    ) -> dict:
        """Which NFS-e fields and company settings the company may fill.

        Computed from the checks an issuance runs, in the credential's
        environment. `service_code` (`1.07`, `01.07.02` or `010702`)
        defaults to the company's and `competence_date` to today in the
        company's city.
        """
        params: dict[str, Any] = {}
        if service_code is not None:
            if not _SERVICE_CODE.fullmatch(service_code):
                raise ValueError("service_code must be like 1.07, 01.07.02 or 010702")
            params["service_code"] = service_code
        if competence_date is not None:
            if isinstance(competence_date, str):
                competence_date = date.fromisoformat(competence_date)
            elif isinstance(competence_date, datetime):
                competence_date = competence_date.date()
            params["competence_date"] = competence_date.isoformat()

        return cast(
            dict,
            self._request(
                "GET", "/company/nfse-profile", params=params, company=company
            ),
        )

    def document_counters(self, *, company: str | None = None) -> list:
        """Where the automatic numbering stands, per document type and serie.

        Each row is the number the next document will take.
        """
        return cast(
            list,
            self._request("GET", "/company/document-counters", company=company),
        )

    def set_document_counter(
        self,
        document_type: DocumentType | str,
        next_number: int,
        *,
        series: str = "1",
        company: str | None = None,
    ) -> dict:
        """Sets the number the next document of a type and serie will take.

        For a company whose numbers were already used elsewhere.
        `next_number` (1 to 999999999) replaces the current one, higher or
        lower, and is not checked against the authority. `series` has 1 to
        3 characters. The counter is shared by homologation and production.
        The company owner's alone, else an APIError 403; an OAuth
        credential needs company:write. Returns the counter as stored.
        """
        if not 1 <= len(series) <= 3:
            raise ValueError("series must have 1 to 3 characters")

        if isinstance(next_number, bool) or not isinstance(next_number, int):
            raise ValueError("next_number must be an int")

        if not 1 <= next_number <= MAX_DOCUMENT_NUMBER:
            raise ValueError(f"next_number must be from 1 to {MAX_DOCUMENT_NUMBER}")

        payload = {
            "document_type": DocumentType(document_type).value,
            "series": series,
            "next_number": next_number,
        }

        return cast(
            dict,
            self._request(
                "PUT", "/company/document-counters", json=payload, company=company
            ),
        )

    def connected_apps(self, *, company: str | None = None) -> list:
        """The apps authorized on the company in the credential's environment.

        Each row has what the app may do and until when; who approved it
        is shown only in the dashboard.
        """
        return cast(
            list,
            self._request("GET", "/company/connected-apps", company=company),
        )

    def update(
        self,
        *,
        address: Mapping[str, str | None] | None = None,
        fiscal_fields: Mapping[str, str | None] | None = None,
        block_activity_mismatch: bool | None = None,
        received_sync_enabled: bool | None = None,
        company: str | None = None,
    ) -> dict:
        """Fixes the issuer's address and, for the owner, its fiscal fields.

        `address` takes street, number, neighborhood, municipality_code
        (7-digit IBGE code of a city in the company's state),
        municipality_name and zip_code (8-digit CEP, a mask accepted).
        There is no complement, and the state changes only in the
        dashboard. `fiscal_fields` takes tax_regime (CRT 1-4),
        simples_nacional (1-3), simples_apuracao (1-3),
        simples_apuracao_ibs_cbs (1 in the DAS, 3 outside it; only 3
        lets an ME/EPP's NFS-e carry IBS/CBS), state_registration and
        service_code; and, for an NFS-e, `municipal_registration` (up to
        15 letters or digits), `special_tax_regime` (regEspTrib: 0, 1, 2,
        3, 4, 5, 6 or 9), `iss_rate` (percent above 0 and at most 5),
        `nfse_recipient_cpf_address` ("1" sends the address of a recipient
        identified by CPF, the default; "0" leaves it out; "" clears the
        setting) and the approximate-tax defaults `approximate_tax_simples_percent`,
        `approximate_tax_federal_percent`, `approximate_tax_state_percent`
        and `approximate_tax_municipal_percent` (percent, 0 to 100, 0 to
        99.99 for the Simples one); they are the company
        owner's alone, and anyone else gets an APIError 403. A percentage or
        rate is checked by the API, which answers a bad one as an APIError.

        `block_activity_mismatch` (owner only, else APIError 403) makes
        the API refuse an issuance whose activity is not allowed or not
        registered (MEI_ACTIVITY_NOT_ALLOWED, ACTIVITY_NOT_REGISTERED) as
        a 422 instead of a warning; True and False are both sent.

        `received_sync_enabled` (owner only, else APIError 403) False stops
        every read of received NF-e, so nothing new is stored or billed and
        the notes already received stay listed; True resumes from where it
        stopped.

        Only what is given is sent; a call with nothing changes nothing.
        Returns every readiness() field plus `address` and
        `fiscal_fields` as stored. An OAuth credential needs
        company:write.
        """
        payload: dict[str, Any] = {}
        if address is not None:
            fields = _group("address", address, ADDRESS_FIELDS)
            code = fields.get("municipality_code")
            if code is not None and not re.fullmatch(r"[0-9]{7}", code):
                raise ValueError("municipality_code must be the 7-digit IBGE code")
            if "zip_code" in fields:
                digits = re.sub(r"[\s.-]", "", fields["zip_code"])
                if not re.fullmatch(r"[0-9]{8}", digits):
                    raise ValueError("zip_code must be the 8-digit CEP")
                fields["zip_code"] = digits
            if fields:
                payload["address"] = fields
        if fiscal_fields is not None:
            fields = _group("fiscal_fields", fiscal_fields, FISCAL_FIELDS)
            for key, allowed in _ENUMS.items():
                if key in fields and fields[key] not in allowed:
                    known = ", ".join(value or "''" for value in allowed)
                    raise ValueError(f"{key} must be one of {known}")
            if fields:
                payload["fiscal_fields"] = fields

        if block_activity_mismatch is not None:
            if not isinstance(block_activity_mismatch, bool):
                raise ValueError("block_activity_mismatch must be a bool")
            payload["block_activity_mismatch"] = block_activity_mismatch

        if received_sync_enabled is not None:
            if not isinstance(received_sync_enabled, bool):
                raise ValueError("received_sync_enabled must be a bool")

            payload["received_sync_enabled"] = received_sync_enabled

        return cast(
            dict,
            self._request("PATCH", "/company", json=payload, company=company),
        )


def _group(
    name: str, given: Mapping[str, str | None], allowed: tuple[str, ...]
) -> dict[str, str]:
    """`given` without its None values, refusing a key the API refuses."""
    unknown = sorted(set(given) - set(allowed))
    if unknown:
        raise ValueError(
            f"unknown {name} fields: {', '.join(unknown)}. "
            f"Known: {', '.join(allowed)}"
        )
    return {key: value for key, value in given.items() if value is not None}
