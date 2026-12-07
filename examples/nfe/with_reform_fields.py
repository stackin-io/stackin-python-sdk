import os
from decimal import Decimal

from dotenv import load_dotenv

from stackin import Address, DocumentType, Invoice
from stackin.br import (
    IbsCbs,
    IbsCbsSimplesNational,
    PaymentLink,
    Product,
    ReferencedDocument,
)

load_dotenv()


def main():
    client = Invoice(api_key=os.environ.get("STACKIN_API_KEY"))

    product = Product(
        description="Teclado",
        unit_price=Decimal("19.00"),
        ncm="84716052",
        cfop="5102",
        simples_activity="01",
        net_unit_price=Decimal("19.00"),
        net_amount=19.0,
        referenced_document=ReferencedDocument(
            access_key="35261112345678000195550010000000011000000014",
            item_number=1,
        ),
        ibs_cbs=IbsCbs(
            cst="000",
            classification="000001",
            simples_national=IbsCbsSimplesNational(cbs_rate=0.9),
        ),
    )

    result = client.issue(
        document_type=DocumentType.NFE,
        client_name="Comprador Teste Ltda",
        tax_id="11222333000181",
        items=[product],
        recipient_address=Address(
            street="Rua das Palmeiras",
            number="100",
            neighborhood="Centro",
            city="Florianopolis",
            state="SC",
            zip_code="88010000",
            city_code="4205407",
        ),
        supply_place_indicator="010101",
        issuer_suframa_registration="123456789",
        payment_links=[
            PaymentLink(
                transaction_id="TX-0001",
                method="17",
                receiver_tax_id="11222333000181",
                psp_tax_id_root="00000000",
            )
        ],
    )

    print(result)


if __name__ == "__main__":
    main()
