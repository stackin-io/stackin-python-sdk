"""FiscalReference: countries, subdivisions, fiscal fields, CEP."""

import unittest
from unittest.mock import patch

from stackin import APIError, FiscalReference
from tests.test_reference import FakeResponse

BASE = "https://sdk.test/api/v1"


def _client():
    return FiscalReference(base_url="https://sdk.test", api_key="k")


def _sent(call, payload=None):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = FakeResponse(
            200, payload if payload is not None else []
        )
        result = call(_client())
    return request.call_args, result


class CountriesTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"code": "BR", "name": "Brasil", "documents": ["nfe"]}]
        (args, kwargs), result = _sent(lambda c: c.countries(), rows)

        self.assertEqual(args[:2], ("GET", f"{BASE}/countries"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer k")
        self.assertEqual(result, rows)


class SubdivisionsTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"code": "SP", "name": "Sao Paulo"}]
        (args, _), result = _sent(lambda c: c.subdivisions("br"), rows)

        self.assertEqual(
            args[:2], ("GET", f"{BASE}/countries/BR/subdivisions")
        )
        self.assertEqual(result, rows)

    def test_a_code_cannot_leave_its_segment(self):
        for code in ("", "B", "BRA", ".."):
            with (
                self.subTest(code=code),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaises(ValueError),
            ):
                _client().subdivisions(code)
            request.assert_not_called()

    def test_a_slash_is_escaped(self):
        (args, _), _ = _sent(lambda c: c.subdivisions("a/"))

        self.assertEqual(args[1], f"{BASE}/countries/A%2F/subdivisions")


class FiscalFieldsTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"name": "tax_regime", "type": "select"}]
        (args, _), result = _sent(lambda c: c.fiscal_fields("BR"), rows)

        self.assertEqual(
            args[:2], ("GET", f"{BASE}/countries/BR/fiscal-fields")
        )
        self.assertEqual(result, rows)

    def test_a_code_of_the_wrong_size_is_refused(self):
        with self.assertRaises(ValueError):
            _client().fiscal_fields("BRA")


class ItemFieldsTest(unittest.TestCase):
    def test_verb_path_and_parsed_list(self):
        rows = [{"name": "ncm", "required": True}]
        (args, _), result = _sent(lambda c: c.item_fields("nfe"), rows)

        self.assertEqual(
            args[:2], ("GET", f"{BASE}/document-types/nfe/item-fields")
        )
        self.assertEqual(result, rows)

    def test_a_type_cannot_leave_its_segment(self):
        (args, _), _ = _sent(lambda c: c.item_fields("a/b?x"))
        self.assertEqual(
            args[1], f"{BASE}/document-types/a%2Fb%3Fx/item-fields"
        )

        for value in ("", ".", ".."):
            with self.subTest(value=value), self.assertRaises(ValueError):
                _client().item_fields(value)


class PostalCodeTest(unittest.TestCase):
    def test_verb_path_and_parsed_body(self):
        body = {
            "street": "Av. Paulista",
            "city_code": "3550308",
            "state": "SP",
        }
        (args, _), result = _sent(lambda c: c.postal_code("01310100"), body)

        self.assertEqual(args[:2], ("GET", f"{BASE}/postal-codes/01310100"))
        self.assertEqual(result, body)

    def test_a_mask_is_kept_for_the_api(self):
        (args, _), _ = _sent(lambda c: c.postal_code("01310-100"), {})

        self.assertEqual(args[1], f"{BASE}/postal-codes/01310-100")

    def test_a_cep_cannot_leave_its_segment(self):
        (args, _), _ = _sent(lambda c: c.postal_code("../x"), {})
        self.assertEqual(args[1], f"{BASE}/postal-codes/..%2Fx")

        with self.assertRaises(ValueError):
            _client().postal_code("..")

    def test_unknown_and_malformed_cep_map_to_api_error(self):
        for status in (404, 422):
            with (
                self.subTest(status=status),
                patch("stackin.core.client.requests.request") as request,
                self.assertRaises(APIError) as caught,
            ):
                request.return_value = FakeResponse(
                    status, {"detail": "no address"}
                )
                _client().postal_code("01310100")
            self.assertEqual(caught.exception.status_code, status)


class RefusalsTest(unittest.TestCase):
    def test_401_and_403_map_to_api_error(self):
        calls = (
            lambda c: c.countries(),
            lambda c: c.subdivisions("BR"),
            lambda c: c.fiscal_fields("BR"),
            lambda c: c.item_fields("nfe"),
            lambda c: c.postal_code("01310100"),
        )
        for index, call in enumerate(calls):
            for status in (401, 403):
                with (
                    self.subTest(call=index, status=status),
                    patch("stackin.core.client.requests.request") as request,
                    self.assertRaises(APIError) as caught,
                ):
                    request.return_value = FakeResponse(
                        status, {"detail": "refused"}
                    )
                    call(_client())
                self.assertEqual(caught.exception.status_code, status)
