"""NF-e sale terms: presence, intermediary, freight and payment."""

from __future__ import annotations

import re
from collections.abc import Sequence
from decimal import Decimal
from typing import Any, Literal

from pydantic import (
    BaseModel,
    Field,
    ValidationInfo,
    field_serializer,
    model_validator,
)

Presence = Literal["0", "1", "2", "3", "4", "5", "9"]
FreightMode = Literal["0", "1", "2", "3", "4", "9"]

PRESENCES = ("0", "1", "2", "3", "4", "5", "9")
FREIGHT_MODES = ("0", "1", "2", "3", "4", "9")
PAYMENT_METHOD_PATTERN = re.compile(r"\d{2}")
PAYMENTS_MAX = 100
ADVANCE_PAYMENT_KEYS_MAX = 99
PAYMENT_LINKS_MAX = 99
IBS_CBS_REGIMES = ("1", "2", "3", "4")
CARRIER_STATE_REGISTRATION_PATTERN = r"^([0-9]{2,14}|ISENTO)$"
SUPPLY_PLACE_PATTERN = re.compile(r"[0-9]{6}")
ACCESS_KEY_PATTERN = re.compile(r"[0-9]{6}[0-9A-Z]{12}[0-9]{26}")
SUFRAMA_PATTERN = re.compile(r"[0-9]{8,9}")
_READING = {"reading": True}


def _money(value: Decimal) -> str:
    return format(value, "f")


class _Term(BaseModel):
    """Refuses a field the model does not have, unless it reads an answer."""

    @model_validator(mode="before")
    @classmethod
    def _known_fields(cls, data: Any, info: ValidationInfo) -> Any:
        if not isinstance(data, dict) or info.context == _READING:
            return data

        unknown = [str(name) for name in data if name not in cls.model_fields]

        if unknown:
            raise ValueError(f"{cls.__name__} has no field {', '.join(unknown)}")

        return data


class Intermediary(_Term):
    """The marketplace or platform the sale went through (`infIntermed`)."""

    tax_id: str = Field(description="CNPJ of the intermediary.")
    identifier: str = Field(
        min_length=2,
        max_length=60,
        description="The seller's user name or profile id at the intermediary.",
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


class TransportVolume(_Term):
    """One `transp/vol` group: packages carried and their weight in kg."""

    quantity: int | None = None
    species: str | None = None
    brand: str | None = None
    numbering: str | None = None
    net_weight: Decimal | None = Field(default=None, ge=0, decimal_places=3)
    gross_weight: Decimal | None = Field(default=None, ge=0, decimal_places=3)

    @field_serializer("net_weight", "gross_weight")
    def _weight(self, value: Decimal | None) -> str | None:
        return None if value is None else format(value, "f")

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


class Carrier(_Term):
    """`transporta`: the company that carries the goods.

    Every field is optional, but an empty carrier is refused by the API.
    `tax_id` is a CNPJ or a CPF; a carrier abroad (`state` `"EX"`) has
    none. A `state_registration` needs its `state`.
    """

    tax_id: str | None = None
    name: str | None = Field(default=None, min_length=2, max_length=60)
    state_registration: str | None = Field(
        default=None, pattern=CARRIER_STATE_REGISTRATION_PATTERN
    )
    address: str | None = Field(default=None, min_length=1, max_length=60)
    city: str | None = Field(default=None, min_length=1, max_length=60)
    state: str | None = Field(default=None, min_length=2, max_length=2)

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


class Transport(_Term):
    """`transp`: who arranges the freight, the carrier and the volumes carried.

    `volumes` left as None is left out, and the API writes one volume
    from the lines' weights when they carry them; an empty list writes
    none. `carrier` is left out when None and is refused with freight
    mode `"9"`.
    """

    freight_mode: FreightMode
    carrier: Carrier | None = None
    volumes: list[TransportVolume] | None = None

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"freight_mode": self.freight_mode}

        if self.carrier is not None:
            data["carrier"] = self.carrier.to_dict()

        if self.volumes is not None:
            data["volumes"] = [volume.to_dict() for volume in self.volumes]

        return data


class PaymentCard(_Term):
    """`card`: the electronic payment's processor and authorization."""

    integration: str
    tax_id: str | None = None
    brand: str | None = None
    authorization: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump(exclude_none=True)


class Payment(_Term):
    """One `detPag`: how much was paid and how.

    `method` is the national tPag code; 99 (other) needs `description`.
    """

    method: str
    amount: Decimal = Field(ge=0, decimal_places=2)
    description: str | None = None
    card: PaymentCard | None = None

    @model_validator(mode="after")
    def _rules(self) -> Payment:
        if not PAYMENT_METHOD_PATTERN.fullmatch(self.method):
            raise ValueError(f"method {self.method!r} is not a 2-digit tPag code")
        if self.method == "99" and self.description is None:
            raise ValueError("description is required for method 99")
        return self

    def to_dict(self) -> dict[str, Any]:
        data: dict[str, Any] = {"method": self.method, "amount": _money(self.amount)}
        if self.description is not None:
            data["description"] = self.description
        if self.card is not None:
            data["card"] = self.card.to_dict()
        return data


class PaymentLink(_Term):
    """One `gPgtoVinc/gPgto`: a payment transaction the note is tied to."""

    transaction_id: str = Field(
        min_length=2,
        max_length=35,
        description="idTransacao, as the payment provider gave it.",
    )
    method: str = Field(pattern=r"^[0-9]{2}$", description="tpMeioPgto.")
    receiver_tax_id: str = Field(
        min_length=14,
        description="CNPJReceb, numeric or alphanumeric.",
    )
    psp_tax_id_root: str = Field(
        pattern=r"^[0-9A-Z]{8}$",
        description="CNPJBasePSP, the first 8 characters of the PSP's CNPJ.",
    )

    def to_dict(self) -> dict[str, Any]:
        return self.model_dump()


class SaleTerms(BaseModel):
    """The sale terms an invoice was issued with, as the detail returns them.

    Each is None when none was sent. Build one from the invoice dict with
    `SaleTerms.from_invoice()`.
    """

    presence: str | None = None
    intermediary: Intermediary | None = None
    transport: Transport | None = None
    payments: list[Payment] | None = None
    change: Decimal | None = None
    supply_place_indicator: str | None = None
    advance_payment_keys: list[str] | None = None
    issuer_ibs_cbs_regime: str | None = None
    issuer_suframa_registration: str | None = None
    payment_links: list[PaymentLink] | None = None

    @classmethod
    def from_invoice(cls, invoice: dict[str, Any]) -> SaleTerms:
        return cls.model_validate(invoice, context=_READING)


def validate_presence(presence: str) -> str:
    if presence not in PRESENCES:
        raise ValueError(f"presence {presence!r} must be one of {', '.join(PRESENCES)}")
    return presence


def _check_change(change: Decimal) -> Decimal:
    if change < 0:
        raise ValueError("change must be 0 or more")
    if change != change.quantize(Decimal("0.01")):
        raise ValueError("change takes at most 2 decimal places")
    return change


def _check_supply_place(value: str) -> str:
    if not SUPPLY_PLACE_PATTERN.fullmatch(value):
        raise ValueError("supply_place_indicator must be 6 digits")

    return value


def _check_advance_payment_keys(keys: Sequence[str]) -> list[str]:
    if isinstance(keys, str) or not all(isinstance(key, str) for key in keys):
        raise ValueError("advance_payment_keys must be a list of access keys")

    if not 1 <= len(keys) <= ADVANCE_PAYMENT_KEYS_MAX:
        raise ValueError(
            f"advance_payment_keys takes 1 to {ADVANCE_PAYMENT_KEYS_MAX} keys"
        )

    for key in keys:
        if not ACCESS_KEY_PATTERN.fullmatch(key):
            raise ValueError(
                f"advance_payment_keys entry {key!r} is not a 44-character access key"
            )

    return list(keys)


def _check_regime(value: str) -> str:
    if value not in IBS_CBS_REGIMES:
        raise ValueError(
            f"issuer_ibs_cbs_regime {value!r} must be one of "
            f"{', '.join(IBS_CBS_REGIMES)}"
        )

    return value


def _check_suframa(value: str) -> str:
    if not SUFRAMA_PATTERN.fullmatch(value):
        raise ValueError("issuer_suframa_registration must be 8 or 9 digits")

    return value


def _check_payment_links(links: list[PaymentLink]) -> list[dict[str, Any]]:
    if not 1 <= len(links) <= PAYMENT_LINKS_MAX:
        raise ValueError(f"payment_links takes 1 to {PAYMENT_LINKS_MAX} entries")

    return [link.to_dict() for link in links]


def terms_payload(
    *,
    presence: str | None,
    intermediary: Intermediary | None,
    transport: Transport | None,
    payments: list[Payment] | None,
    change: Decimal | None,
    supply_place_indicator: str | None = None,
    advance_payment_keys: list[str] | None = None,
    issuer_ibs_cbs_regime: str | None = None,
    issuer_suframa_registration: str | None = None,
    payment_links: list[PaymentLink] | None = None,
) -> dict[str, Any]:
    body: dict[str, Any] = {}
    if presence is not None:
        body["presence"] = validate_presence(presence)
    if intermediary is not None:
        body["intermediary"] = intermediary.to_dict()
    if transport is not None:
        body["transport"] = transport.to_dict()
    if payments is not None:
        if not 1 <= len(payments) <= PAYMENTS_MAX:
            raise ValueError(f"payments takes 1 to {PAYMENTS_MAX} entries")
        body["payments"] = [payment.to_dict() for payment in payments]
    if change is not None:
        body["change"] = _money(_check_change(Decimal(change)))

    if supply_place_indicator is not None:
        body["supply_place_indicator"] = _check_supply_place(supply_place_indicator)

    if advance_payment_keys is not None:
        body["advance_payment_keys"] = _check_advance_payment_keys(advance_payment_keys)

    if issuer_ibs_cbs_regime is not None:
        body["issuer_ibs_cbs_regime"] = _check_regime(issuer_ibs_cbs_regime)

    if issuer_suframa_registration is not None:
        body["issuer_suframa_registration"] = _check_suframa(
            issuer_suframa_registration
        )

    if payment_links is not None:
        body["payment_links"] = _check_payment_links(payment_links)

    return body
