"""Invoice.xml: GET /invoices/{access_key}/xml, returned as text."""

import unittest
from unittest.mock import patch

from stackin import APIError, DocumentType, Invoice
from tests.test_reference import FakeResponse

BASE = "https://sdk.test/api/v1"
KEY = "35" + "0" * 42
XML = '<?xml version="1.0"?><nfeProc><x>Ação</x></nfeProc>'


class XmlResponse(FakeResponse):
    def __init__(self, status_code=200, body=b""):
        super().__init__(status_code)
        self.content = body


def _invoice():
    return Invoice(base_url="https://sdk.test", api_key="k")


def _sent(call, response):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = response
        result = call(_invoice())
    return request.call_args, result


class XmlTest(unittest.TestCase):
    def test_verb_path_and_query(self):
        (args, kwargs), _ = _sent(
            lambda c: c.xml(KEY, document_type=DocumentType.NFE),
            XmlResponse(body=XML.encode("utf-8")),
        )

        self.assertEqual(args[:2], ("GET", f"{BASE}/invoices/{KEY}/xml"))
        self.assertEqual(kwargs["params"], {"document_type": "nfe"})
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer k")

    def test_returns_the_text(self):
        _, result = _sent(
            lambda c: c.xml(KEY, document_type=DocumentType.NFSE),
            XmlResponse(body=XML.encode("utf-8")),
        )

        self.assertIsInstance(result, str)
        self.assertEqual(result, XML)

    def test_company_names_the_header(self):
        (_, kwargs), _ = _sent(
            lambda c: c.xml(
                KEY, document_type=DocumentType.NFE, company="acme"
            ),
            XmlResponse(body=b"<a/>"),
        )

        self.assertEqual(kwargs["headers"]["X-Stackin-Company"], "acme")

    def test_a_key_cannot_leave_its_segment(self):
        (args, _), _ = _sent(
            lambda c: c.xml("a/b?x", document_type=DocumentType.NFE),
            XmlResponse(body=b"<a/>"),
        )
        self.assertEqual(args[1], f"{BASE}/invoices/a%2Fb%3Fx/xml")

        for key in ("", ".", ".."):
            with self.subTest(key=key), self.assertRaises(ValueError):
                _invoice().xml(key, document_type=DocumentType.NFE)

    def test_errors_map_to_api_error(self):
        for status in (401, 403, 404):
            with self.subTest(status=status):
                with patch("stackin.core.client.requests.request") as request:
                    request.return_value = FakeResponse(
                        status, {"detail": "refused"}
                    )
                    with self.assertRaises(APIError) as caught:
                        _invoice().xml(KEY, document_type=DocumentType.NFE)
                self.assertEqual(caught.exception.status_code, status)
