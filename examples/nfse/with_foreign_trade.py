import os
from decimal import Decimal

from dotenv import load_dotenv

from stackin import Address, DocumentType, Invoice
from stackin.br import Deductions, ForeignTrade, IssDetails, NfseDetails, Product

load_dotenv()


def main():
    client = Invoice(api_key=os.environ.get("STACKIN_API_KEY"))

    result = client.issue(
        document_type=DocumentType.NFSE,
        client_name="Foreign Client Inc",
        foreign_id="P12345678",
        recipient_address=Address(
            state="EX",
            country_iso2="US",
            postal_code="10001",
            province="NY",
            street="Fifth Avenue",
            number="700",
            neighborhood="Midtown",
            city="New York",
        ),
        items=[
            Product(
                description="Consultoria exportada",
                unit_price=Decimal("1500.00"),
                service_code="1.07",
            )
        ],
        nfse=NfseDetails(
            iss=IssDetails(taxation="export"),
            deductions=Deductions(foreign_trade_adjustment=Decimal("-120.50")),
            foreign_trade=ForeignTrade(
                service_mode=1,
                relationship=0,
                currency_code="220",
                foreign_amount=Decimal("300.00"),
                provider_support=1,
                recipient_support=1,
                temporary_goods=1,
                invoice_number="1001",
                invoice_amount=Decimal("300.00"),
                exchange_contract="123456",
            ),
        ),
    )

    print(result)


if __name__ == "__main__":
    main()
