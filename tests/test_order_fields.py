import unittest
from typing import Any
from unittest.mock import patch

from stackin import DocumentType, Invoice
from stackin.br import PaymentLink, SaleTerms
from tests.test_issue_options import BRAZIL, nfe_item

KEY = "35261112345678000195550010000000011000000014"
ALNUM_KEY = "351234" + "12ABC34501DE" + "5" * 26
KEY_2 = "35261112345678000195550010000000021000000019"
CNPJ = "11222333000181"

ORDER_KEYS = {
    "supply_place_indicator",
    "advance_payment_keys",
    "issuer_ibs_cbs_regime",
    "issuer_suframa_registration",
    "payment_links",
}


def link(**fields):
    data = {
        "transaction_id": "TX-0001",
        "method": "17",
        "receiver_tax_id": CNPJ,
        "psp_tax_id_root": "00000000",
    }
    data.update(fields)

    return PaymentLink(**data)


class OrderCase(unittest.TestCase):
    def setUp(self):
        self.client = Invoice(api_key="test-key")

    def call(self, method: str, **fields):
        args: dict[str, Any] = {
            "document_type": DocumentType.NFE,
            "client_name": "Buyer",
            "tax_id": "11111111111111",
            "items": [nfe_item()],
            "recipient_address": BRAZIL,
        }
        args.update(fields)

        with patch.object(
            self.client, "_request", return_value={"valid": True}
        ) as sent:
            getattr(self.client, method)(**args)

        return sent.call_args.kwargs["json"]


class TestSerialization(OrderCase):
    def test_unset_fields_are_not_in_the_body(self):
        for method in ("issue", "validate"):
            with self.subTest(method=method):
                self.assertFalse(ORDER_KEYS & set(self.call(method)))

    def test_every_field_goes_out_by_its_api_name(self):
        for method in ("issue", "validate"):
            with self.subTest(method=method):
                body = self.call(
                    method,
                    supply_place_indicator="010101",
                    advance_payment_keys=[KEY, KEY_2],
                    issuer_ibs_cbs_regime="2",
                    issuer_suframa_registration="123456789",
                    payment_links=[link(), link(transaction_id="TX-0002")],
                )

                self.assertEqual(body["supply_place_indicator"], "010101")
                self.assertEqual(body["advance_payment_keys"], [KEY, KEY_2])
                self.assertEqual(body["issuer_ibs_cbs_regime"], "2")
                self.assertEqual(body["issuer_suframa_registration"], "123456789")
                self.assertEqual(
                    body["payment_links"],
                    [
                        {
                            "transaction_id": "TX-0001",
                            "method": "17",
                            "receiver_tax_id": CNPJ,
                            "psp_tax_id_root": "00000000",
                        },
                        {
                            "transaction_id": "TX-0002",
                            "method": "17",
                            "receiver_tax_id": CNPJ,
                            "psp_tax_id_root": "00000000",
                        },
                    ],
                )

    def test_each_field_alone_sends_only_itself(self):
        values = {
            "supply_place_indicator": "010101",
            "advance_payment_keys": [KEY],
            "issuer_ibs_cbs_regime": "1",
            "issuer_suframa_registration": "12345678",
            "payment_links": [link()],
        }

        for name, value in values.items():
            with self.subTest(field=name):
                body = self.call("issue", **{name: value})

                self.assertEqual(ORDER_KEYS & set(body), {name})

    def test_an_alphanumeric_receiver_goes_out_untouched(self):
        body = self.call(
            "issue", payment_links=[link(receiver_tax_id="12ABC34501DE35")]
        )

        self.assertEqual(body["payment_links"][0]["receiver_tax_id"], "12ABC34501DE35")


class TestRefusals(OrderCase):
    def refused(self, **fields):
        with self.assertRaises(ValueError):
            self.call("issue", **fields)

    def test_supply_place_indicator_is_six_digits(self):
        for value in ("01010", "0101011", "01010a", ""):
            with self.subTest(value=value):
                self.refused(supply_place_indicator=value)

    def test_advance_payment_keys_are_a_list_of_44_digit_keys(self):
        self.refused(advance_payment_keys=KEY)
        self.refused(advance_payment_keys=[])
        self.refused(advance_payment_keys=[KEY[:-1]])
        self.refused(advance_payment_keys=[KEY] * 100)

    def test_an_alphanumeric_key_is_accepted(self):
        body = self.call("issue", advance_payment_keys=[ALNUM_KEY])

        self.assertEqual(body["advance_payment_keys"], [ALNUM_KEY])
        self.refused(advance_payment_keys=["351234" + "12abc34501de" + "5" * 26])
        self.refused(advance_payment_keys=["35123A" + "12ABC34501DE" + "5" * 26])

    def test_the_regime_is_one_to_four(self):
        for value in ("0", "5", 1):
            with self.subTest(value=value):
                self.refused(issuer_ibs_cbs_regime=value)

    def test_suframa_is_eight_or_nine_digits(self):
        for value in ("1234567", "1234567890", "1234567a"):
            with self.subTest(value=value):
                self.refused(issuer_suframa_registration=value)

    def test_payment_links_take_one_to_ninety_nine(self):
        self.refused(payment_links=[])
        self.refused(
            payment_links=[link(transaction_id=f"TX-{n:03d}") for n in range(100)]
        )

    def test_the_cross_field_rules_are_the_apis(self):
        body = self.call(
            "issue",
            supply_place_indicator="010104",
            advance_payment_keys=[KEY, KEY],
            payment_links=[link(), link()],
        )

        self.assertEqual(body["advance_payment_keys"], [KEY, KEY])
        self.assertEqual(len(body["payment_links"]), 2)


class TestPaymentLink(unittest.TestCase):
    def test_the_shape_of_each_field(self):
        for field, value in (
            ("transaction_id", "A"),
            ("transaction_id", "A" * 36),
            ("method", "7"),
            ("method", "ab"),
            ("receiver_tax_id", "123"),
            ("psp_tax_id_root", "0000000"),
            ("psp_tax_id_root", "abcdefgh"),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValueError):
                    link(**{field: value})

    def test_every_field_is_required(self):
        with self.assertRaises(ValueError):
            PaymentLink(**{"transaction_id": "TX-1", "method": "17"})


class TestSaleTermsRead(unittest.TestCase):
    def test_the_detail_fields_are_read_back(self):
        terms = SaleTerms.from_invoice(
            {
                "supply_place_indicator": "010101",
                "advance_payment_keys": [KEY],
                "issuer_ibs_cbs_regime": "2",
                "issuer_suframa_registration": "123456789",
                "payment_links": [link().to_dict()],
            }
        )

        self.assertEqual(terms.supply_place_indicator, "010101")
        self.assertEqual(terms.advance_payment_keys, [KEY])
        self.assertEqual(terms.issuer_ibs_cbs_regime, "2")
        self.assertEqual(terms.issuer_suframa_registration, "123456789")
        links = terms.payment_links or []
        self.assertEqual(links[0].transaction_id, "TX-0001")

    def test_absent_fields_are_none(self):
        terms = SaleTerms.from_invoice({})

        self.assertIsNone(terms.supply_place_indicator)
        self.assertIsNone(terms.advance_payment_keys)
        self.assertIsNone(terms.issuer_ibs_cbs_regime)
        self.assertIsNone(terms.issuer_suframa_registration)
        self.assertIsNone(terms.payment_links)


if __name__ == "__main__":
    unittest.main()
