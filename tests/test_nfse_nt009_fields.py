import json
import unittest
from datetime import date
from decimal import Decimal
from typing import Any
from unittest.mock import patch

from pydantic import ValidationError

from stackin import DocumentType, Invoice
from stackin.br import (
    Condominium,
    CondominiumCharge,
    CondominiumChargeDetail,
    CondominiumDiscount,
    Deductions,
    ForeignTrade,
    IbsCbs,
    NfseDetails,
    Product,
)

TRADE_KEYS = {
    "invoice_number",
    "invoice_amount",
    "import_duimp",
    "export_due",
    "exchange_contract",
}


def trade(**fields: Any) -> ForeignTrade:
    base: dict[str, Any] = {
        "service_mode": 1,
        "relationship": 0,
        "currency_code": "220",
        "foreign_amount": Decimal("20.00"),
        "provider_support": 1,
        "recipient_support": 1,
        "temporary_goods": 1,
    }
    base.update(fields)

    return ForeignTrade(**base)


def condominium(**fields: Any) -> Condominium:
    base: dict[str, Any] = {
        "original_due_date": date(2026, 12, 10),
        "charges": [CondominiumCharge(type="01", amount=Decimal("100.00"))],
    }
    base.update(fields)

    return Condominium(**base)


def service(**fields: Any) -> Product:
    return Product(
        description="Condominio",
        unit_price=Decimal("100.00"),
        service_code="1.07",
        **fields,
    )


class IssueCase(unittest.TestCase):
    def setUp(self):
        self.client = Invoice(api_key="test-key")

    def body(self, method: str = "issue", **fields: Any) -> dict[str, Any]:
        call: dict[str, Any] = {
            "document_type": DocumentType.NFSE,
            "client_name": "Tomador",
            "tax_id": "11222333000181",
            "items": [service()],
        }
        call.update(fields)
        answer = {"valid": True} if method == "validate" else {}

        with patch.object(self.client, "_request", return_value=answer) as sent:
            getattr(self.client, method)(**call)

        body: dict[str, Any] = sent.call_args.kwargs["json"]

        return body


class TestForeignTrade(IssueCase):
    def test_unset_fields_are_not_in_the_body(self):
        sent = self.body(nfse=NfseDetails(foreign_trade=trade()))["nfse"]

        self.assertFalse(TRADE_KEYS & set(sent["foreign_trade"]))

    def test_the_fields_go_out_by_their_api_names(self):
        for method in ("issue", "validate"):
            with self.subTest(method=method):
                details = NfseDetails(
                    foreign_trade=trade(
                        temporary_goods=2,
                        invoice_number="123",
                        invoice_amount=Decimal("20.50"),
                        import_duimp="26BR0000000001A",
                        exchange_contract="99",
                    )
                )

                sent = self.body(method, nfse=details)["nfse"]["foreign_trade"]

                self.assertEqual(sent["invoice_number"], "123")
                self.assertEqual(sent["invoice_amount"], "20.50")
                self.assertEqual(sent["import_duimp"], "26BR0000000001A")
                self.assertEqual(sent["exchange_contract"], "99")
                self.assertNotIn("export_due", sent)

    def test_export_due_alone(self):
        sent = trade(temporary_goods=3, export_due="26BR0000000001").to_dict()

        self.assertEqual(sent["export_due"], "26BR0000000001")
        self.assertEqual(TRADE_KEYS & set(sent), {"export_due"})

    def test_the_shape_of_each_field(self):
        for field, value in (
            ("invoice_number", ""),
            ("invoice_number", "1" * 21),
            ("invoice_number", "12a"),
            ("invoice_amount", Decimal("-1")),
            ("invoice_amount", Decimal("1.001")),
            ("import_duimp", "26BR0000000001"),
            ("import_duimp", "26br0000000001a"),
            ("export_due", "26BR000000000"),
            ("export_due", "26br0000000001"),
            ("exchange_contract", ""),
            ("exchange_contract", "1" * 21),
        ):
            with self.subTest(field=field, value=value):
                with self.assertRaises(ValidationError):
                    trade(**{field: value})

    def test_the_declaration_rules_are_the_apis(self):
        trade(temporary_goods=1, import_duimp="26BR0000000001A")
        trade(temporary_goods=2)
        trade(temporary_goods=3)


class TestDeductionAdjustment(IssueCase):
    def test_unset_is_not_in_the_body(self):
        sent = self.body(nfse=NfseDetails(deductions=Deductions(amount=Decimal("5"))))[
            "nfse"
        ]["deductions"]

        self.assertNotIn("foreign_trade_adjustment", sent)

    def test_it_goes_out_as_a_decimal_string(self):
        for value, text in (
            (Decimal("12.50"), "12.50"),
            (Decimal("-12.50"), "-12.50"),
        ):
            with self.subTest(value=value):
                details = NfseDetails(
                    deductions=Deductions(foreign_trade_adjustment=value)
                )

                sent = self.body(nfse=details)["nfse"]["deductions"]

                self.assertEqual(sent, {"foreign_trade_adjustment": text})

    def test_it_may_go_with_the_other_shapes(self):
        sent = Deductions(
            amount=Decimal("5"), foreign_trade_adjustment=Decimal("1")
        ).to_dict()

        self.assertEqual(sent["amount"], "5")
        self.assertEqual(sent["foreign_trade_adjustment"], "1")

    def test_zero_and_bad_shapes_are_refused(self):
        for value in (
            Decimal("0"),
            Decimal("1.001"),
            Decimal("1000000000000000"),
            Decimal("-1000000000000000"),
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    Deductions(foreign_trade_adjustment=value)

    def test_the_export_only_rule_is_the_apis(self):
        Deductions(foreign_trade_adjustment=Decimal("1"))


class TestCondominium(IssueCase):
    def test_unset_is_not_in_the_body(self):
        line = self.body(
            items=[service(ibs_cbs=IbsCbs(cst="000", classification="000001"))]
        )["items"][0]

        self.assertNotIn("condominium", line["product"]["br"]["ibs_cbs"])

    def test_the_group_goes_out_under_ibs_cbs(self):
        group = condominium(
            charges=[
                CondominiumCharge(
                    type="02",
                    amount=Decimal("60.00"),
                    details=[
                        CondominiumChargeDetail(type="007", amount=Decimal("60.00"))
                    ],
                ),
                CondominiumCharge(
                    type="99", description="Other", amount=Decimal("40.00")
                ),
            ],
            discounts=[
                CondominiumDiscount(
                    type="1", amount=Decimal("5.00"), description="Prompt"
                )
            ],
        )
        ibs = IbsCbs(cst="000", classification="000001", condominium=group)

        line = self.body(items=[service(ibs_cbs=ibs)])["items"][0]
        sent = line["product"]["br"]["ibs_cbs"]["condominium"]

        self.assertEqual(json.loads(json.dumps(sent)), sent)
        self.assertEqual(sent["original_due_date"], "2026-12-10")
        self.assertEqual(sent["charges"][0]["type"], "02")
        self.assertEqual(sent["charges"][0]["amount"], "60.00")
        self.assertEqual(sent["charges"][0]["details"][0]["type"], "007")
        self.assertNotIn("description", sent["charges"][0])
        self.assertNotIn("details", sent["charges"][1])
        self.assertEqual(sent["charges"][1]["description"], "Other")
        self.assertEqual(
            sent["discounts"],
            [{"type": "1", "amount": "5.00", "description": "Prompt"}],
        )

    def test_discounts_are_left_out_when_unset(self):
        self.assertNotIn("discounts", condominium().to_dict())

    def test_the_shape_of_each_field(self):
        charge = CondominiumCharge(type="01", amount=Decimal("1"))
        cases: list[Any] = [
            lambda: condominium(charges=[]),
            lambda: condominium(charges=[charge] * 21),
            lambda: condominium(discounts=[]),
            lambda: CondominiumCharge(type="06", amount=Decimal("1")),
            lambda: CondominiumCharge(type="01", amount=Decimal("-1")),
            lambda: CondominiumCharge(type="01", amount=Decimal("1.001")),
            lambda: CondominiumCharge(type="01", amount=Decimal("1"), details=[]),
            lambda: CondominiumCharge(
                type="99", description="x" * 151, amount=Decimal("1")
            ),
            lambda: CondominiumChargeDetail(type="01", amount=Decimal("1")),
            lambda: CondominiumChargeDetail(type="0001", amount=Decimal("1")),
            lambda: CondominiumDiscount(type="3", amount=Decimal("1"), description="x"),
            lambda: CondominiumDiscount(type="1", amount=Decimal("1"), description=""),
            lambda: Condominium(**{"charges": [charge]}),
        ]

        for index, build in enumerate(cases):
            with self.subTest(case=index):
                with self.assertRaises(ValidationError):
                    build()

    def test_the_cross_field_rules_are_the_apis(self):
        condominium(
            charges=[
                CondominiumCharge(type="01", amount=Decimal("1")),
                CondominiumCharge(type="01", amount=Decimal("1")),
                CondominiumCharge(type="99", amount=Decimal("1")),
            ]
        )
        CondominiumCharge(
            type="01",
            amount=Decimal("1"),
            details=[CondominiumChargeDetail(type="007", amount=Decimal("5"))],
        )


if __name__ == "__main__":
    unittest.main()
