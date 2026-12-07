import unittest
from typing import Any

from pydantic import ValidationError

from stackin.br import IbsCbs, IbsCbsSimplesNational, Product, ReferencedDocument

KEY = "35261112345678000195550010000000011000000014"
ITEM_KEYS = {"simples_activity", "net_unit_price", "net_amount", "referenced_document"}


def item(**fields: Any) -> Product:
    base: dict[str, Any] = {
        "description": "Teclado",
        "ncm": "84716052",
        "cfop": "5102",
    }
    base.update(fields)

    return Product(**base)


class TestSerialization(unittest.TestCase):
    def test_unset_fields_are_not_in_the_body(self):
        body = item().to_dict()["product"]

        self.assertFalse(ITEM_KEYS & set(body.get("br", {})))
        self.assertFalse(ITEM_KEYS & set(body))

    def test_the_fields_go_under_br(self):
        body = item(
            simples_activity="03",
            net_unit_price=9.5,
            net_amount=19.0,
            referenced_document=ReferencedDocument(access_key=KEY, item_number=2),
        ).to_dict()["product"]

        self.assertEqual(
            body["br"]["referenced_document"],
            {"access_key": KEY, "item_number": 2},
        )
        self.assertEqual(body["br"]["simples_activity"], "03")
        self.assertEqual(body["br"]["net_unit_price"], 9.5)
        self.assertEqual(body["br"]["net_amount"], 19.0)
        self.assertFalse(ITEM_KEYS & set(body))

    def test_the_item_number_is_left_out_when_unset(self):
        body = item(referenced_document=ReferencedDocument(access_key=KEY)).to_dict()[
            "product"
        ]

        self.assertEqual(body["br"]["referenced_document"], {"access_key": KEY})

    def test_an_alphanumeric_key_is_accepted(self):
        key = "351234" + "12ABC34501DE" + "5" * 26

        br = item(referenced_document=ReferencedDocument(access_key=key)).to_dict()[
            "product"
        ]["br"]

        self.assertEqual(br["referenced_document"], {"access_key": key})

        with self.assertRaises(ValidationError):
            ReferencedDocument(access_key="351234" + "12abc34501de" + "5" * 26)

    def test_each_field_alone_sends_only_itself(self):
        values = {
            "simples_activity": "90",
            "referenced_document": ReferencedDocument(access_key=KEY),
        }

        for name, value in values.items():
            with self.subTest(field=name):
                br = item(**{name: value}).to_dict()["product"]["br"]

                self.assertEqual(ITEM_KEYS & set(br), {name})

    def test_zero_is_sent_not_left_out(self):
        br = item(net_unit_price=0, net_amount=0).to_dict()["product"]["br"]

        self.assertEqual(br["net_unit_price"], 0)
        self.assertEqual(br["net_amount"], 0)


class TestRefusals(unittest.TestCase):
    def refused(self, **fields: Any):
        with self.assertRaises(ValidationError):
            item(**fields)

    def test_the_activity_is_one_of_the_five_codes(self):
        for code in ("00", "05", "1", "91"):
            with self.subTest(code=code):
                self.refused(simples_activity=code)

        for code in ("01", "02", "03", "04", "90"):
            with self.subTest(code=code):
                item(simples_activity=code)

    def test_the_net_values_travel_as_a_pair(self):
        self.refused(net_unit_price=1.0)
        self.refused(net_amount=1.0)

    def test_the_net_values_are_not_negative(self):
        self.refused(net_unit_price=-1.0, net_amount=1.0)
        self.refused(net_unit_price=1.0, net_amount=-1.0)

    def test_the_referenced_document_shape(self):
        for field, value in (
            ("access_key", KEY[:-1]),
            ("access_key", KEY + "0"),
            ("access_key", "a" * 44),
            ("item_number", 0),
            ("item_number", 991),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValidationError):
                    ReferencedDocument(**{"access_key": KEY, field: value})

    def test_the_access_key_is_required(self):
        with self.assertRaises(ValidationError):
            ReferencedDocument(**{"item_number": 1})


class TestSimplesNational(unittest.TestCase):
    def group(self, **fields: Any) -> dict[str, Any]:
        data: dict[str, Any] = {"cst": "000", "classification": "000001"}
        data.update(fields)

        return data

    def test_the_rates_go_out_under_ibs_cbs(self):
        product = item(
            ibs_cbs=IbsCbs(
                **self.group(
                    simples_national=IbsCbsSimplesNational(ibs_rate=0.1, cbs_rate=0.9)
                )
            )
        )

        group = product.to_dict()["product"]["br"]["ibs_cbs"]

        self.assertEqual(group["simples_national"], {"ibs_rate": 0.1, "cbs_rate": 0.9})

    def test_the_ibs_rate_is_left_out_when_unset(self):
        group = IbsCbs(
            **self.group(simples_national=IbsCbsSimplesNational(cbs_rate=0.9))
        ).to_dict()

        self.assertEqual(group["simples_national"], {"cbs_rate": 0.9})

    def test_unset_is_not_in_the_group(self):
        self.assertNotIn("simples_national", IbsCbs(**self.group()).to_dict())

    def test_the_shape_of_the_rates(self):
        for fields in (
            {"cbs_rate": -0.1},
            {"cbs_rate": 100.1},
            {"cbs_rate": 1, "ibs_rate": -1},
            {"cbs_rate": 1, "ibs_rate": 101},
            {"ibs_rate": 1},
        ):
            with self.subTest(fields=fields):
                with self.assertRaises(ValidationError):
                    IbsCbsSimplesNational(**fields)

    def test_the_bounds_are_accepted(self):
        IbsCbsSimplesNational(ibs_rate=0, cbs_rate=0)
        IbsCbsSimplesNational(ibs_rate=100, cbs_rate=100)

    def test_the_cross_field_rules_are_the_apis(self):
        group = IbsCbs(
            **self.group(
                rate_state=0.1,
                rate_city=0.0,
                rate_federal=0.9,
                simples_national=IbsCbsSimplesNational(cbs_rate=0.9),
            )
        ).to_dict()

        self.assertIn("simples_national", group)
        self.assertIn("rate_state", group)


if __name__ == "__main__":
    unittest.main()
