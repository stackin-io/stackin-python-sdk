"""The documents issued against the company: stats, detail and DANFE.

Listing, syncing, the XML and the manifestation stay on `Invoice`.
"""

from __future__ import annotations

from typing import Any, cast

from stackin.core.client import _Client, _invoice_segment


class ReceivedInvoices(_Client):
    """Client for reading what suppliers issued against the company.

    Every method takes `company`, which names the company for that one
    call over the client's own.
    """

    def stats(
        self, *, days: int | None = None, company: str | None = None
    ) -> dict:
        """Counts, amount, suppliers and pending answers over `days`.

        `days` is 1 to 365 (the API's default is 30). Reads what was
        already collected, in the credential's environment.
        """
        params: dict[str, Any] = {}
        if days is not None:
            if not 1 <= days <= 365:
                raise ValueError("days must be 1 to 365")
            params["days"] = days

        return cast(
            dict,
            self._request(
                "GET",
                "/received-invoices/stats",
                params=params,
                company=company,
            ),
        )

    def detail(self, received_id: str, *, company: str | None = None) -> dict:
        """One received document by the `id` `Invoice.received()` returns.

        Its summary, the full NF-e once it arrived, and its events. An id
        the company does not have is an APIError 404.
        """
        return cast(
            dict,
            self._request(
                "GET",
                f"/received-invoices/{_invoice_segment(received_id)}/detail",
                company=company,
            ),
        )

    def pdf(self, received_id: str, *, company: str | None = None) -> bytes:
        """The DANFE drawn from the stored procNFe, as raw bytes.

        404 until the full document has arrived; an account with nothing
        left to pay for it gets a PaymentRequiredError (402).
        """
        response = self._send(
            "GET",
            f"/received-invoices/{_invoice_segment(received_id)}/pdf",
            company=company,
        )
        return response.content
