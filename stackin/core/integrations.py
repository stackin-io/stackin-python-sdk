"""What a connector reports about the platform accounts it serves.

Read only: `GET /integrations`. The connector's own writes (accounts,
orders and data requests) are not part of this client.
"""

from __future__ import annotations

import builtins
from typing import Any, cast

from stackin.core.client import _Client
from stackin.core.reference import _segment

ORDER_STATUSES = (
    "received",
    "pending_payment",
    "awaiting_manual",
    "pending_fiscal_map",
    "pending_tax_id",
    "pending_address",
    "issuing",
    "authorized",
    "rejected",
    "failed",
    "cancelled",
)


class Integrations(_Client):
    """Client for the integrations connected to the company.

    Every method takes `company`, which names the company for that one
    call over the client's own. Reads cover the credential's environment.
    """

    def list(self, *, company: str | None = None) -> list:
        """Every integration, uninstalled ones included, with order counts.

        A plain list, not a page.
        """
        return cast(
            list, self._request("GET", "/integrations", company=company)
        )

    def get(self, integration_id: str, *, company: str | None = None) -> dict:
        """One integration by the `id` `list()` returns.

        An id the company does not have is an APIError 404.
        """
        return cast(
            dict,
            self._request(
                "GET",
                f"/integrations/{_segment(integration_id)}",
                company=company,
            ),
        )

    def orders(
        self,
        integration_id: str,
        *,
        status: str | None = None,
        page: int | None = None,
        per_page: int | None = None,
        company: str | None = None,
    ) -> dict:
        """The integration's orders, most recently updated first, a page.

        `status` is one of ORDER_STATUSES, `page` 1 to 10000 and
        `per_page` 1 to 100 (the API's default is 20).
        """
        params: dict[str, Any] = {}
        if status is not None:
            if status not in ORDER_STATUSES:
                raise ValueError(
                    f"unknown status: {status}. Known: {', '.join(ORDER_STATUSES)}"
                )
            params["status"] = status
        if page is not None:
            if not 1 <= page <= 10000:
                raise ValueError("page must be 1 to 10000")
            params["page"] = page
        if per_page is not None:
            if not 1 <= per_page <= 100:
                raise ValueError("per_page must be 1 to 100")
            params["per_page"] = per_page

        return cast(
            dict,
            self._request(
                "GET",
                f"/integrations/{_segment(integration_id)}/orders",
                params=params,
                company=company,
            ),
        )

    def data_requests(
        self, integration_id: str, *, company: str | None = None
    ) -> builtins.list:
        """The personal-data requests the platform forwarded, newest first."""
        return cast(
            builtins.list,
            self._request(
                "GET",
                f"/integrations/{_segment(integration_id)}/data-requests",
                company=company,
            ),
        )
