"""The person behind an OAuth token: profile, account and notifications.

These routes read a person's own data. An API key belongs to a company,
not a person, so every call made with one is an APIError 403 whose
`detail["error"]` is `user_required`; call them with an OAuth token a
user approved. A token without the scope gets `insufficient_scope`.
"""

from __future__ import annotations

import builtins
from datetime import datetime
from typing import Any, cast

from stackin.core.client import _Client, _issued_at_str, _page_params
from stackin.core.reference import _segment


class Me(_Client):
    """Client for the user who approved the OAuth token."""

    def profile(self) -> dict:
        """The user's name, e-mail and language (`GET /me`)."""
        return cast(dict, self._request("GET", "/me"))

    def account(self) -> dict:
        """The account the user bills on and its balance.

        Shared by every company on it; `companies` lists only those the
        token covers.
        """
        return cast(dict, self._request("GET", "/me/account"))

    def usage(self) -> dict:
        """The plan and how much of it the account has used, account-wide."""
        return cast(dict, self._request("GET", "/me/account/usage"))

    def usage_details(self) -> dict:
        """Usage by day, the money charged and the next renewal."""
        return cast(dict, self._request("GET", "/me/account/usage/details"))

    def plans(self) -> builtins.list:
        """The plans the account can switch to without checkout."""
        return cast(builtins.list, self._request("GET", "/me/account/plans"))

    def credit_transactions(
        self,
        *,
        limit: int | None = None,
        offset: int | None = None,
        sort_by: str | None = None,
        order_by: str | None = None,
        type: str | None = None,
        company_id: str | None = None,
        since: datetime | None = None,
    ) -> dict:
        """The account's ledger of purchases, grants and consumption, a page.

        Empty unless the user owns the account. `company_id` narrows it
        to one company the token covers, `type` to one kind of row and
        `since` (timezone-aware) to what came after it.
        """
        params = _page_params(limit, offset, sort_by, order_by)
        if type is not None:
            params["type"] = type
        if company_id is not None:
            params["company_id"] = company_id
        if since is not None:
            params["since"] = _issued_at_str(since, "since")

        return cast(
            dict,
            self._request(
                "GET", "/me/account/credit-transactions", params=params
            ),
        )

    def credit_packs(self) -> builtins.list:
        """The credit packs available for purchase."""
        return cast(
            builtins.list, self._request("GET", "/me/account/credit-packs")
        )

    def notifications(
        self, *, limit: int | None = None, offset: int | None = None
    ) -> dict:
        """The user's notifications, unread first, a page.

        Covers the companies the token covers. The page carries the
        unread count and the total. `limit` is 1 to 100.
        """
        params: dict[str, Any] = {}
        if limit is not None:
            if not 1 <= limit <= 100:
                raise ValueError("limit must be 1 to 100")
            params["limit"] = limit
        if offset is not None:
            if offset < 0:
                raise ValueError("offset must be 0 or more")
            params["offset"] = offset

        return cast(
            dict, self._request("GET", "/me/notifications", params=params)
        )

    def mark_notification_read(self, notification_id: str) -> None:
        """Marks one notification as read.

        An id the inbox does not show is an APIError 404.
        """
        self._request(
            "POST", f"/me/notifications/{_segment(notification_id)}/read"
        )

    def mark_all_notifications_read(self) -> None:
        """Marks every open notification the inbox shows as read."""
        self._request("POST", "/me/notifications/read-all")
