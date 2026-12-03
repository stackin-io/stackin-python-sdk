"""Me: the user behind an OAuth token, and why an API key is refused."""

import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from stackin import APIError, Me
from tests.test_reference import FakeResponse

BASE = "https://sdk.test/api/v1"
NOTIFICATION_ID = "9f0e1d2c-3b4a-5968-7766-554433221100"
USER_REQUIRED = {
    "error": "user_required",
    "error_description": "An API key belongs to a company, not a person.",
}


class EmptyResponse(FakeResponse):
    def __init__(self, status_code=204):
        super().__init__(status_code)
        self.content = b""


def _me():
    return Me(base_url="https://sdk.test", api_key="k")


def _sent(call, payload=None, response=None):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = response or FakeResponse(
            200, payload if payload is not None else {}
        )
        result = call(_me())
    return request.call_args, result


READS = {
    "profile": ("/me", dict),
    "account": ("/me/account", dict),
    "usage": ("/me/account/usage", dict),
    "usage_details": ("/me/account/usage/details", dict),
    "plans": ("/me/account/plans", list),
    "credit_packs": ("/me/account/credit-packs", list),
    "notifications": ("/me/notifications", dict),
    "credit_transactions": ("/me/account/credit-transactions", dict),
}


class ReadsTest(unittest.TestCase):
    def test_verb_path_and_parsed_body(self):
        for name, (path, kind) in READS.items():
            with self.subTest(name=name):
                body = kind()
                (args, kwargs), result = _sent(
                    lambda c, n=name: getattr(c, n)(), body
                )

                self.assertEqual(args[:2], ("GET", f"{BASE}{path}"))
                self.assertEqual(
                    kwargs["headers"]["Authorization"], "Bearer k"
                )
                self.assertIsNone(kwargs["json"])
                self.assertIsInstance(result, kind)

    def test_the_body_is_returned_as_is(self):
        profile = {"name": "Ana", "email": "ana@example.com", "locale": "pt"}
        _, result = _sent(lambda c: c.profile(), profile)
        self.assertEqual(result, profile)

        plans = [{"slug": "pro"}]
        _, result = _sent(lambda c: c.plans(), plans)
        self.assertEqual(result, plans)

    def test_an_api_key_gets_403_user_required(self):
        for name in READS:
            with (
                self.subTest(name=name),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaises(APIError) as caught,
            ):
                request.return_value = FakeResponse(
                    403, {"detail": USER_REQUIRED}
                )
                getattr(_me(), name)()
            self.assertEqual(caught.exception.status_code, 403)
            self.assertEqual(caught.exception.detail["error"], "user_required")

    def test_401_and_404_map_to_api_error(self):
        for status in (401, 404):
            with (
                self.subTest(status=status),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaises(APIError) as caught,
            ):
                request.return_value = FakeResponse(
                    status, {"detail": "refused"}
                )
                _me().profile()
            self.assertEqual(caught.exception.status_code, status)


class CreditTransactionsTest(unittest.TestCase):
    def test_no_filter_sends_no_params(self):
        (_, kwargs), _ = _sent(lambda c: c.credit_transactions())

        self.assertEqual(kwargs["params"], {})

    def test_every_filter_goes_out(self):
        since = datetime(
            2026, 12, 1, 9, 0, tzinfo=timezone(timedelta(hours=-3))
        )
        (_, kwargs), _ = _sent(
            lambda c: c.credit_transactions(
                limit=10,
                offset=20,
                sort_by="created_at",
                order_by="asc",
                type="purchase",
                company_id="c1",
                since=since,
            )
        )

        self.assertEqual(
            kwargs["params"],
            {
                "limit": 10,
                "offset": 20,
                "sort_by": "created_at",
                "order_by": "asc",
                "type": "purchase",
                "company_id": "c1",
                "since": "2026-12-01T09:00:00-03:00",
            },
        )

    def test_a_naive_since_is_refused(self):
        with (
            patch("stackin.core.client.requests.request") as request,
            self.assertRaisesRegex(ValueError, "since"),
        ):
            _me().credit_transactions(since=datetime(2026, 12, 1))
        request.assert_not_called()


class NotificationsTest(unittest.TestCase):
    def test_no_filter_sends_no_params(self):
        page = {"items": [], "unread": 0, "total": 0}
        (_, kwargs), result = _sent(lambda c: c.notifications(), page)

        self.assertEqual(kwargs["params"], {})
        self.assertEqual(result, page)

    def test_paging_goes_out(self):
        (_, kwargs), _ = _sent(lambda c: c.notifications(limit=50, offset=5))

        self.assertEqual(kwargs["params"], {"limit": 50, "offset": 5})

    def test_what_the_api_refuses_is_refused_first(self):
        for message, kwargs in {
            "limit": {"limit": 0},
            "limit ": {"limit": 101},
            "offset": {"offset": -1},
        }.items():
            with (
                self.subTest(message),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaisesRegex(ValueError, message.strip()),
            ):
                _me().notifications(**kwargs)
            request.assert_not_called()


class MarkReadTest(unittest.TestCase):
    def test_one_notification(self):
        (args, kwargs), result = _sent(
            lambda c: c.mark_notification_read(NOTIFICATION_ID),
            response=EmptyResponse(),
        )

        self.assertEqual(
            args[:2],
            ("POST", f"{BASE}/me/notifications/{NOTIFICATION_ID}/read"),
        )
        self.assertIsNone(kwargs["json"])
        self.assertIsNone(result)

    def test_all_notifications(self):
        (args, _), result = _sent(
            lambda c: c.mark_all_notifications_read(),
            response=EmptyResponse(),
        )

        self.assertEqual(
            args[:2], ("POST", f"{BASE}/me/notifications/read-all")
        )
        self.assertIsNone(result)

    def test_an_id_cannot_leave_its_segment(self):
        (args, _), _ = _sent(
            lambda c: c.mark_notification_read("a/b?x"),
            response=EmptyResponse(),
        )
        self.assertEqual(args[1], f"{BASE}/me/notifications/a%2Fb%3Fx/read")

        for value in ("", ".", ".."):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _me().mark_notification_read(value)

    def test_an_unknown_id_is_a_404_and_an_api_key_a_403(self):
        for status, detail in (
            (404, "Notification not found."),
            (403, USER_REQUIRED),
            (401, "bad key"),
        ):
            with (
                self.subTest(status=status),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaises(APIError) as caught,
            ):
                request.return_value = FakeResponse(status, {"detail": detail})
                _me().mark_notification_read(NOTIFICATION_ID)
            self.assertEqual(caught.exception.status_code, status)

    def test_mark_all_with_an_api_key_is_a_403(self):
        with (
            patch("stackin.core.client.requests.request") as request,
            self.assertRaises(APIError) as caught,
        ):
            request.return_value = FakeResponse(403, {"detail": USER_REQUIRED})
            _me().mark_all_notifications_read()
        self.assertEqual(caught.exception.detail["error"], "user_required")
