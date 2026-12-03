"""Integrations: the read-only routes under /integrations."""

import unittest
from unittest.mock import patch

from stackin import ORDER_STATUSES, APIError, Integrations
from tests.test_reference import FakeResponse

BASE = "https://sdk.test/api/v1"
INTEGRATION_ID = "9f0e1d2c-3b4a-5968-7766-554433221100"


def _client():
    return Integrations(base_url="https://sdk.test", api_key="k")


def _sent(call, payload=None):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = FakeResponse(
            200, payload if payload is not None else {}
        )
        result = call(_client())
    return request.call_args, result


class ListTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"id": INTEGRATION_ID, "provider": "shop", "orders": 3}]
        (args, kwargs), result = _sent(lambda c: c.list(), rows)

        self.assertEqual(args[:2], ("GET", f"{BASE}/integrations"))
        self.assertIsNone(kwargs["json"])
        self.assertEqual(result, rows)

    def test_company_names_the_header(self):
        (_, kwargs), _ = _sent(lambda c: c.list(company="acme"), [])

        self.assertEqual(kwargs["headers"]["X-Stackin-Company"], "acme")


class GetTest(unittest.TestCase):
    def test_verb_path_and_parsed_body(self):
        body = {"id": INTEGRATION_ID, "provider": "shop"}
        (args, _), result = _sent(lambda c: c.get(INTEGRATION_ID), body)

        self.assertEqual(
            args[:2], ("GET", f"{BASE}/integrations/{INTEGRATION_ID}")
        )
        self.assertEqual(result, body)


class OrdersTest(unittest.TestCase):
    def test_no_filter_sends_no_params(self):
        (args, kwargs), _ = _sent(lambda c: c.orders(INTEGRATION_ID))

        self.assertEqual(
            args[:2],
            ("GET", f"{BASE}/integrations/{INTEGRATION_ID}/orders"),
        )
        self.assertEqual(kwargs["params"], {})

    def test_filters_go_out_and_the_page_is_parsed(self):
        page = {"items": [{"id": "o1"}], "total": 1}
        (_, kwargs), result = _sent(
            lambda c: c.orders(
                INTEGRATION_ID, status="authorized", page=2, per_page=50
            ),
            page,
        )

        self.assertEqual(
            kwargs["params"],
            {"status": "authorized", "page": 2, "per_page": 50},
        )
        self.assertEqual(result, page)

    def test_every_status_the_api_takes_passes(self):
        for status in ORDER_STATUSES:
            with self.subTest(status=status):
                (_, kwargs), _ = _sent(
                    lambda c, v=status: c.orders(INTEGRATION_ID, status=v)
                )
                self.assertEqual(kwargs["params"], {"status": status})

    def test_what_the_api_refuses_is_refused_first(self):
        cases = {
            "status": {"status": "paid"},
            "page": {"page": 0},
            "page ": {"page": 10001},
            "per_page": {"per_page": 0},
            "per_page ": {"per_page": 101},
        }
        for message, kwargs in cases.items():
            with (
                self.subTest(message),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaisesRegex(ValueError, message.strip()),
            ):
                _client().orders(INTEGRATION_ID, **kwargs)
            request.assert_not_called()


class DataRequestsTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"id": "r1", "kind": "export"}]
        (args, _), result = _sent(
            lambda c: c.data_requests(INTEGRATION_ID), rows
        )

        self.assertEqual(
            args[:2],
            ("GET", f"{BASE}/integrations/{INTEGRATION_ID}/data-requests"),
        )
        self.assertEqual(result, rows)


class SegmentTest(unittest.TestCase):
    def test_an_id_cannot_leave_its_segment(self):
        (args, _), _ = _sent(lambda c: c.get("a/b?x"))
        self.assertEqual(args[1], f"{BASE}/integrations/a%2Fb%3Fx")

        (args, _), _ = _sent(lambda c: c.orders("a/b"), {})
        self.assertEqual(args[1], f"{BASE}/integrations/a%2Fb/orders")

        (args, _), _ = _sent(lambda c: c.data_requests("a/b"), [])
        self.assertEqual(args[1], f"{BASE}/integrations/a%2Fb/data-requests")

        calls = (
            lambda c, v: c.get(v),
            lambda c, v: c.orders(v),
            lambda c, v: c.data_requests(v),
        )
        for call in calls:
            for value in ("", ".", ".."):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    call(_client(), value)


class RefusalsTest(unittest.TestCase):
    def test_401_403_and_404_map_to_api_error(self):
        calls = (
            lambda c: c.list(),
            lambda c: c.get(INTEGRATION_ID),
            lambda c: c.orders(INTEGRATION_ID),
            lambda c: c.data_requests(INTEGRATION_ID),
        )
        for index, call in enumerate(calls):
            for status in (401, 403, 404):
                with (
                    self.subTest(call=index, status=status),
                    patch("stackin.core.client.requests.request") as request,
                    self.assertRaises(APIError) as caught,
                ):
                    request.return_value = FakeResponse(
                        status, {"detail": {"code": "integration_not_found"}}
                    )
                    call(_client())
                self.assertEqual(caught.exception.status_code, status)
