"""ReceivedInvoices: stats, detail and pdf of what suppliers issued."""

import unittest
from unittest.mock import patch

from stackin import APIError, PaymentRequiredError, ReceivedInvoices
from tests.test_reference import FakeResponse

BASE = "https://sdk.test/api/v1"
RECEIVED_ID = "9f0e1d2c-3b4a-5968-7766-554433221100"
PDF = b"%PDF-1.4\x00\xff binary"


class BinaryResponse(FakeResponse):
    def __init__(self, status_code=200, body=b""):
        super().__init__(status_code)
        self.content = body


def _received():
    return ReceivedInvoices(base_url="https://sdk.test", api_key="k")


def _sent(call, response):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = response
        result = call(_received())
    return request.call_args, result


def _refused(call, status, detail="refused"):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = FakeResponse(status, {"detail": detail})
        with unittest.TestCase().assertRaises(APIError) as caught:
            call(_received())
    return caught.exception


class StatsTest(unittest.TestCase):
    def test_no_days_sends_no_params(self):
        (args, kwargs), _ = _sent(
            lambda c: c.stats(), FakeResponse(200, {"total": 0})
        )

        self.assertEqual(args[:2], ("GET", f"{BASE}/received-invoices/stats"))
        self.assertEqual(kwargs["params"], {})

    def test_days_goes_out_and_the_body_is_parsed(self):
        (_, kwargs), result = _sent(
            lambda c: c.stats(days=7),
            FakeResponse(200, {"total": 3, "pending": 1}),
        )

        self.assertEqual(kwargs["params"], {"days": 7})
        self.assertEqual(result, {"total": 3, "pending": 1})

    def test_days_outside_the_api_bounds_is_refused(self):
        for days in (0, 366):
            with (
                self.subTest(days=days),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaisesRegex(ValueError, "days"),
            ):
                _received().stats(days=days)
            request.assert_not_called()

    def test_company_names_the_header(self):
        (_, kwargs), _ = _sent(
            lambda c: c.stats(company="acme"), FakeResponse(200, {})
        )

        self.assertEqual(kwargs["headers"]["X-Stackin-Company"], "acme")

    def test_errors_map_to_api_error(self):
        for status in (401, 403, 404):
            with self.subTest(status=status):
                error = _refused(lambda c: c.stats(), status)
                self.assertEqual(error.status_code, status)


class DetailTest(unittest.TestCase):
    def test_verb_path_and_parsed_body(self):
        payload = {"id": RECEIVED_ID, "events": [{"type": "ciencia"}]}
        (args, kwargs), result = _sent(
            lambda c: c.detail(RECEIVED_ID), FakeResponse(200, payload)
        )

        self.assertEqual(
            args[:2],
            ("GET", f"{BASE}/received-invoices/{RECEIVED_ID}/detail"),
        )
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer k")
        self.assertEqual(result, payload)

    def test_an_id_cannot_leave_its_segment(self):
        (args, _), _ = _sent(
            lambda c: c.detail("a/b?x"), FakeResponse(200, {})
        )
        self.assertEqual(args[1], f"{BASE}/received-invoices/a%2Fb%3Fx/detail")

        for value in ("", ".", ".."):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _received().detail(value)

    def test_errors_map_to_api_error(self):
        for status in (401, 403, 404):
            with self.subTest(status=status):
                error = _refused(lambda c: c.detail(RECEIVED_ID), status)
                self.assertEqual(error.status_code, status)


class PdfTest(unittest.TestCase):
    def test_verb_path_and_raw_bytes(self):
        (args, _), result = _sent(
            lambda c: c.pdf(RECEIVED_ID), BinaryResponse(body=PDF)
        )

        self.assertEqual(
            args[:2],
            ("GET", f"{BASE}/received-invoices/{RECEIVED_ID}/pdf"),
        )
        self.assertIsInstance(result, bytes)
        self.assertEqual(result, PDF)

    def test_an_id_cannot_leave_its_segment(self):
        (args, _), _ = _sent(lambda c: c.pdf("a/b"), BinaryResponse(body=PDF))
        self.assertEqual(args[1], f"{BASE}/received-invoices/a%2Fb/pdf")

        with self.assertRaises(ValueError):
            _received().pdf("..")

    def test_errors_map_to_api_error(self):
        for status in (401, 403, 404):
            with self.subTest(status=status):
                error = _refused(lambda c: c.pdf(RECEIVED_ID), status)
                self.assertEqual(error.status_code, status)

    def test_payment_required_is_typed(self):
        error = _refused(
            lambda c: c.pdf(RECEIVED_ID),
            402,
            {"code": "RECEIVED_PAYMENT_REQUIRED", "message": "pay"},
        )

        self.assertIsInstance(error, PaymentRequiredError)
        self.assertEqual(error.code, "RECEIVED_PAYMENT_REQUIRED")
