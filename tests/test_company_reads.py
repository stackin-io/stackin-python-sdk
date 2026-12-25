"""Company.nfse_profile, the document counters and connected_apps."""

import unittest
from datetime import date, datetime
from unittest.mock import patch

from stackin import APIError, Company, DocumentType
from tests.test_reference import FakeResponse

BASE = "https://sdk.test/api/v1"


def _company():
    return Company(base_url="https://sdk.test", api_key="k")


def _sent(call, payload=None):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = FakeResponse(200, payload if payload is not None else {})
        result = call(_company())
    return request.call_args, result


class ReadsTest(unittest.TestCase):
    def test_errors_map_to_api_error(self):
        calls = {
            "nfse_profile": lambda c: c.nfse_profile(),
            "document_counters": lambda c: c.document_counters(),
            "set_document_counter": lambda c: c.set_document_counter("nfe", 5),
            "connected_apps": lambda c: c.connected_apps(),
        }
        for name, call in calls.items():
            for status in (401, 403, 404):
                with (
                    self.subTest(name=name, status=status),
                    patch("stackin.core.client.requests.request") as request,
                    self.assertRaises(APIError) as caught,
                ):
                    request.return_value = FakeResponse(status, {"detail": "refused"})
                    call(_company())
                self.assertEqual(caught.exception.status_code, status)

    def test_company_names_the_header(self):
        calls = (
            lambda c: c.nfse_profile(company="acme"),
            lambda c: c.document_counters(company="acme"),
            lambda c: c.set_document_counter("nfe", 5, company="acme"),
            lambda c: c.connected_apps(company="acme"),
        )
        for call in calls:
            (_, kwargs), _ = _sent(call, [])
            self.assertEqual(kwargs["headers"]["X-Stackin-Company"], "acme")


class NfseProfileTest(unittest.TestCase):
    def test_no_filter_sends_no_params(self):
        (args, kwargs), result = _sent(
            lambda c: c.nfse_profile(), {"fields": ["tax_retained"]}
        )

        self.assertEqual(args[:2], ("GET", f"{BASE}/company/nfse-profile"))
        self.assertEqual(kwargs["params"], {})
        self.assertEqual(result, {"fields": ["tax_retained"]})

    def test_filters_go_out(self):
        (_, kwargs), _ = _sent(
            lambda c: c.nfse_profile(
                service_code="01.07.02", competence_date=date(2026, 12, 1)
            )
        )

        self.assertEqual(
            kwargs["params"],
            {"service_code": "01.07.02", "competence_date": "2026-12-01"},
        )

    def test_competence_date_as_text_or_datetime(self):
        for value in ("2026-12-01", datetime(2026, 12, 1, 9, 30)):
            with self.subTest(value=value):
                (_, kwargs), _ = _sent(
                    lambda c, v=value: c.nfse_profile(competence_date=v)
                )
                self.assertEqual(kwargs["params"], {"competence_date": "2026-12-01"})

    def test_service_code_the_api_refuses_is_refused_first(self):
        for code in ("", "abc", "1.07.02.1", "12345"):
            with (
                self.subTest(code=code),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaisesRegex(ValueError, "service_code"),
            ):
                _company().nfse_profile(service_code=code)
            request.assert_not_called()

    def test_service_code_forms_the_api_takes_pass(self):
        for code in ("1.07", "01.07.02", "010702"):
            with self.subTest(code=code):
                (_, kwargs), _ = _sent(lambda c, v=code: c.nfse_profile(service_code=v))
                self.assertEqual(kwargs["params"], {"service_code": code})


class DocumentCountersTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"document_type": "nfe", "series": "1", "next_number": 12}]
        (args, kwargs), result = _sent(lambda c: c.document_counters(), rows)

        self.assertEqual(args[:2], ("GET", f"{BASE}/company/document-counters"))
        self.assertIsNone(kwargs["json"])
        self.assertEqual(result, rows)


class SetDocumentCounterTest(unittest.TestCase):
    def test_verb_path_body_and_parsed_row(self):
        row = {"document_type": "nfe", "series": "2", "next_number": 1501}
        (args, kwargs), result = _sent(
            lambda c: c.set_document_counter(DocumentType.NFE, 1501, series="2"), row
        )

        self.assertEqual(args[:2], ("PUT", f"{BASE}/company/document-counters"))
        self.assertEqual(kwargs["json"], row)
        self.assertEqual(result, row)

    def test_text_type_and_default_series(self):
        (_, kwargs), _ = _sent(lambda c: c.set_document_counter("nfse", 1))

        self.assertEqual(
            kwargs["json"],
            {"document_type": "nfse", "series": "1", "next_number": 1},
        )

    def test_the_highest_number_passes(self):
        (_, kwargs), _ = _sent(lambda c: c.set_document_counter("nfe", 999_999_999))

        self.assertEqual(kwargs["json"]["next_number"], 999_999_999)

    def test_refusals_before_the_call(self):
        cases = {
            "document_type": lambda c: c.set_document_counter("nfce", 5),
            "zero": lambda c: c.set_document_counter("nfe", 0),
            "too high": lambda c: c.set_document_counter("nfe", 1_000_000_000),
            "text number": lambda c: c.set_document_counter("nfe", "5"),
            "bool number": lambda c: c.set_document_counter("nfe", True),
            "empty series": lambda c: c.set_document_counter("nfe", 5, series=""),
            "long series": lambda c: c.set_document_counter("nfe", 5, series="1234"),
        }
        for name, call in cases.items():
            with (
                self.subTest(name),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaises(ValueError),
            ):
                call(_company())
            request.assert_not_called()


class ConnectedAppsTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"id": "c1", "name": "Assistant", "scopes": ["invoice:read"]}]
        (args, _), result = _sent(lambda c: c.connected_apps(), rows)

        self.assertEqual(args[:2], ("GET", f"{BASE}/company/connected-apps"))
        self.assertEqual(result, rows)
