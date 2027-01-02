"""The company's catalog of products and services, reused when issuing.

Company data, like everything on Invoice, so every method takes
`company` for one call over the client's own. The rules on an item's
fields (the NCM, the CFOP, a GTIN that checks out, an LC 116 service
code) are the API's: a refusal comes back as an APIError 422, not as a
guess made here.
"""

from __future__ import annotations

import mimetypes
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Any, TypedDict, cast

from stackin.core.client import _Client
from stackin.core.clients import _UNSET, _Unset
from stackin.core.reference import _segment

_UPSERT_FIELDS = (
    "kind",
    "description",
    "code",
    "unit_price",
    "unit",
    "external_reference",
    "notes",
    "ncm",
    "cfop",
    "tax_situation",
    "origin",
    "cest",
    "gtin",
    "service_code",
    "nbs",
    "municipal_service_code",
    "internal_code",
    "iss_retained",
    "net_weight",
    "gross_weight",
    "ibs_cbs_cst",
    "ibs_cbs_class",
)


class ItemImage(TypedDict):
    """An image of an item. `url` is signed and lasts one hour."""

    id: str
    url: str | None
    content_type: str
    size: int
    width: int
    height: int
    position: int
    is_primary: bool
    source: str
    external_reference: str | None
    checksum: str
    created_at: str


class ItemImageList(TypedDict):
    """The gallery of an item and the limits the API holds it to."""

    enabled: bool
    max_images: int
    max_file_bytes: int
    max_url_bytes: int
    content_types: list[str]
    data: list[ItemImage]


class CatalogItem(TypedDict):
    """An item as the API returns it, on every read and write."""

    id: str
    company_id: str
    kind: str
    description: str
    code: str | None
    unit_price: float
    unit: str | None
    source: str
    external_reference: str | None
    notes: str | None
    ncm: str | None
    cfop: str | None
    tax_situation: str | None
    origin: str | None
    cest: str | None
    gtin: str | None
    service_code: str | None
    nbs: str | None
    municipal_service_code: str | None
    internal_code: str | None
    iss_retained: bool | None
    net_weight: float | None
    gross_weight: float | None
    ibs_cbs_cst: str | None
    ibs_cbs_class: str | None
    is_active: bool
    uses_count: int
    last_used_at: str | None
    created_at: str
    updated_at: str
    images: list[ItemImage]
    primary_image_url: str | None


@dataclass(frozen=True)
class ItemSaved:
    """What `Items.upsert()` answers: the item, and whether it is new.

    `created` is True for the API's 201 and False for its 200, an
    existing item that the call updated.
    """

    item: CatalogItem
    created: bool


@dataclass(frozen=True)
class ItemImageSaved:
    """What `Items.add_image()` and `add_image_url()` answer.

    `created` is True for the API's 201 and False for its 200, the image
    the item already had.
    """

    image: ItemImage
    created: bool


def _price(value: Decimal | float | int | str | None) -> Any:
    """A Decimal as a string: JSON has no decimal, a float would round."""
    return format(value, "f") if isinstance(value, Decimal) else value


def _check_weight(name: str, value: Decimal | float | int | str | None) -> None:
    if value is None:
        return
    try:
        weight = Decimal(str(value))
    except ArithmeticError:
        raise ValueError(f"{name} must be a number") from None
    if not weight.is_finite() or weight < 0:
        raise ValueError(f"{name} must be 0 or more")
    if weight != weight.quantize(Decimal("0.000001")):
        raise ValueError(f"{name} takes at most 6 decimal places")


class Items(_Client):
    """Client for the company's catalog, `/items`."""

    def list(
        self,
        *,
        kind: str | None = None,
        search: str | None = None,
        source: str | None = None,
        is_active: bool | None = None,
        limit: int | None = None,
        offset: int | None = None,
        sort_by: str | None = None,
        order_by: str | None = None,
        company: str | None = None,
    ) -> dict:
        """A page of the company's items, by description unless sort_by
        says otherwise.

        `kind` is product or service. `search` matches part of the
        description, code or external_reference; digits also match the
        ncm and gtin. `source` is manual, import, nuvemshop or invoice.
        The API lists active items when `is_active` is left out; False
        lists the deactivated ones. `sort_by` takes description, code,
        unit_price, last_used_at, created_at or uses_count.
        """
        params: dict[str, Any] = {}
        if kind is not None:
            params["kind"] = kind
        if search:
            params["search"] = search
        if source is not None:
            params["source"] = source
        if is_active is not None:
            params["is_active"] = "true" if is_active else "false"
        if limit is not None:
            params["limit"] = limit
        if offset is not None:
            params["offset"] = offset
        if sort_by is not None:
            params["sort_by"] = sort_by
        if order_by is not None:
            params["order_by"] = order_by

        return cast(
            dict,
            self._request("GET", "/items", params=params, company=company),
        )

    def get(self, item_id: str, *, company: str | None = None) -> CatalogItem:
        """One item, deactivated or not. Another company's is a 404."""
        return cast(
            CatalogItem,
            self._request("GET", f"/items/{_segment(item_id)}", company=company),
        )

    def create(
        self,
        *,
        kind: str,
        description: str,
        code: str | None = None,
        unit_price: Decimal | float | int | str | None = None,
        unit: str | None = None,
        external_reference: str | None = None,
        notes: str | None = None,
        ncm: str | None = None,
        cfop: str | None = None,
        tax_situation: str | None = None,
        origin: str | None = None,
        cest: str | None = None,
        gtin: str | None = None,
        service_code: str | None = None,
        nbs: str | None = None,
        municipal_service_code: str | None = None,
        internal_code: str | None = None,
        iss_retained: bool | None = None,
        net_weight: Decimal | float | int | str | None = None,
        gross_weight: Decimal | float | int | str | None = None,
        ibs_cbs_cst: str | None = None,
        ibs_cbs_class: str | None = None,
        source: str | None = None,
        company: str | None = None,
    ) -> CatalogItem:
        """Saves an item; returns it.

        This is the API's upsert (POST /items): an item the company
        already has with the same `external_reference`, or the same
        `code` when none is sent, is updated with the fields passed
        instead of duplicated, so sending the same call twice never makes
        two items. Use upsert() to learn which of the two happened.
        A `code` or `external_reference` that belongs to a different item
        raises ItemAlreadyExistsError, whose `item_id` names it.

        `kind` is product (NF-e) or service (NFS-e) and decides which
        fiscal fields apply: ncm, cfop, tax_situation, origin, cest and
        gtin for a product, service_code, nbs, municipal_service_code (three
        digits), internal_code (up to 20 letters or digits) and iss_retained
        for a service.
        `net_weight` and `gross_weight` (kg per unit, up to 6 decimal places) are product-only and fill the issuance line's weights;
        `ibs_cbs_cst` and `ibs_cbs_class` fill its IBS/CBS
        group. `source` (manual by default) is kept only when the item is
        new. Each field left as None is left out of the body.
        """
        return self.upsert(
            kind=kind,
            description=description,
            code=code,
            unit_price=unit_price,
            unit=unit,
            external_reference=external_reference,
            notes=notes,
            ncm=ncm,
            cfop=cfop,
            tax_situation=tax_situation,
            origin=origin,
            cest=cest,
            gtin=gtin,
            service_code=service_code,
            nbs=nbs,
            municipal_service_code=municipal_service_code,
            internal_code=internal_code,
            iss_retained=iss_retained,
            net_weight=net_weight,
            gross_weight=gross_weight,
            ibs_cbs_cst=ibs_cbs_cst,
            ibs_cbs_class=ibs_cbs_class,
            source=source,
            company=company,
        ).item

    def upsert(
        self,
        *,
        kind: str,
        description: str,
        code: str | None = None,
        unit_price: Decimal | float | int | str | None = None,
        unit: str | None = None,
        external_reference: str | None = None,
        notes: str | None = None,
        ncm: str | None = None,
        cfop: str | None = None,
        tax_situation: str | None = None,
        origin: str | None = None,
        cest: str | None = None,
        gtin: str | None = None,
        service_code: str | None = None,
        nbs: str | None = None,
        municipal_service_code: str | None = None,
        internal_code: str | None = None,
        iss_retained: bool | None = None,
        net_weight: Decimal | float | int | str | None = None,
        gross_weight: Decimal | float | int | str | None = None,
        ibs_cbs_cst: str | None = None,
        ibs_cbs_class: str | None = None,
        source: str | None = None,
        company: str | None = None,
    ) -> ItemSaved:
        """Like create(), but says whether the item was created.

        `ItemSaved.created` is True when the API answered 201 (a new
        item) and False when it answered 200 (an existing one, updated).
        """
        values: dict[str, Any] = {
            "kind": kind,
            "description": description,
            "code": code,
            "unit_price": _price(unit_price),
            "unit": unit,
            "external_reference": external_reference,
            "notes": notes,
            "ncm": ncm,
            "cfop": cfop,
            "tax_situation": tax_situation,
            "origin": origin,
            "cest": cest,
            "gtin": gtin,
            "service_code": service_code,
            "nbs": nbs,
            "municipal_service_code": municipal_service_code,
            "internal_code": internal_code,
            "iss_retained": iss_retained,
            "net_weight": _price(net_weight),
            "gross_weight": _price(gross_weight),
            "ibs_cbs_cst": ibs_cbs_cst,
            "ibs_cbs_class": ibs_cbs_class,
        }
        _check_weight("net_weight", net_weight)
        _check_weight("gross_weight", gross_weight)
        payload = {
            key: values[key] for key in _UPSERT_FIELDS if values[key] is not None
        }
        if source is not None:
            payload["source"] = source

        response = self._send("POST", "/items", json=payload, company=company)
        body = response.json() if response.content else {}
        if isinstance(body, dict):
            body = body.get("result", body)
        return ItemSaved(
            item=cast(CatalogItem, body), created=response.status_code == 201
        )

    def update(
        self,
        item_id: str,
        *,
        kind: str | _Unset = _UNSET,
        description: str | _Unset = _UNSET,
        code: str | None | _Unset = _UNSET,
        unit_price: Decimal | float | int | str | _Unset = _UNSET,
        unit: str | None | _Unset = _UNSET,
        external_reference: str | None | _Unset = _UNSET,
        notes: str | None | _Unset = _UNSET,
        ncm: str | None | _Unset = _UNSET,
        cfop: str | None | _Unset = _UNSET,
        tax_situation: str | None | _Unset = _UNSET,
        origin: str | None | _Unset = _UNSET,
        cest: str | None | _Unset = _UNSET,
        gtin: str | None | _Unset = _UNSET,
        service_code: str | None | _Unset = _UNSET,
        nbs: str | None | _Unset = _UNSET,
        municipal_service_code: str | None | _Unset = _UNSET,
        internal_code: str | None | _Unset = _UNSET,
        iss_retained: bool | None | _Unset = _UNSET,
        net_weight: Decimal | float | int | str | None | _Unset = _UNSET,
        gross_weight: Decimal | float | int | str | None | _Unset = _UNSET,
        ibs_cbs_cst: str | None | _Unset = _UNSET,
        ibs_cbs_class: str | None | _Unset = _UNSET,
        is_active: bool | _Unset = _UNSET,
        company: str | None = None,
    ) -> CatalogItem:
        """Changes only the fields passed; None clears one.

        `source` is set on creation and never changes. The API checks the
        result as a whole, so turning a product into a service while it
        still has an ncm is refused (422). Taking the code or
        external_reference of another item raises ItemAlreadyExistsError.
        """
        fields: dict[str, Any] = {
            "kind": kind,
            "description": description,
            "code": code,
            "unit_price": unit_price,
            "unit": unit,
            "external_reference": external_reference,
            "notes": notes,
            "ncm": ncm,
            "cfop": cfop,
            "tax_situation": tax_situation,
            "origin": origin,
            "cest": cest,
            "gtin": gtin,
            "service_code": service_code,
            "nbs": nbs,
            "municipal_service_code": municipal_service_code,
            "internal_code": internal_code,
            "iss_retained": iss_retained,
            "net_weight": net_weight,
            "gross_weight": gross_weight,
            "ibs_cbs_cst": ibs_cbs_cst,
            "ibs_cbs_class": ibs_cbs_class,
            "is_active": is_active,
        }
        payload = {key: value for key, value in fields.items() if value is not _UNSET}
        for key in ("unit_price", "net_weight", "gross_weight"):
            if key in payload:
                payload[key] = _price(payload[key])
        for key in ("net_weight", "gross_weight"):
            if isinstance(fields[key], _Unset):
                continue
            _check_weight(key, fields[key])
        return cast(
            CatalogItem,
            self._request(
                "PATCH",
                f"/items/{_segment(item_id)}",
                json=payload,
                company=company,
            ),
        )

    def deactivate(self, item_id: str, *, company: str | None = None) -> None:
        """Deactivates an item. It is kept, and reactivate() brings it back.

        A deactivated item is left out of list() by default, still holds
        its code, and issuing with its item_id is refused until it is
        reactivated.
        """
        self._send("DELETE", f"/items/{_segment(item_id)}", company=company)

    def reactivate(self, item_id: str, *, company: str | None = None) -> CatalogItem:
        """Brings a deactivated item back; returns it."""
        return self.update(item_id, is_active=True, company=company)

    def images(self, item_id: str, *, company: str | None = None) -> ItemImageList:
        """The item's gallery, in order, with the limits the API holds.

        While `enabled` is False the API refuses sending and removing images
        with ItemImagesUnavailableError. Each image `url` is signed and lasts
        one hour: read again instead of storing it.
        """
        return cast(
            ItemImageList,
            self._request("GET", f"/items/{_segment(item_id)}/images", company=company),
        )

    def add_image(
        self,
        item_id: str,
        file: str | Path | bytes | bytearray | memoryview,
        *,
        is_primary: bool = False,
        filename: str | None = None,
        content_type: str | None = None,
        company: str | None = None,
    ) -> ItemImageSaved:
        """Sends an image file, as a path or as its bytes.

        Type, size and dimensions are checked by the API, which answers 422
        or 413 with a `code`. Sending the same image again answers the one
        the item has, with `created` False. The first image is the primary.
        `filename` and `content_type` name bytes; a path gives both.
        """
        if isinstance(file, (bytes, bytearray, memoryview)):
            content = bytes(file)
            name = filename or "image"
        else:
            path = Path(file)
            content = path.read_bytes()
            name = filename or path.name

        kind = content_type or mimetypes.guess_type(name)[0]
        part = (name, content, kind) if kind else (name, content)

        return self._saved_image(
            "POST",
            f"/items/{_segment(item_id)}/images",
            company=company,
            multipart={
                "files": {"file": part},
                "data": {"is_primary": "true" if is_primary else "false"},
            },
        )

    def add_image_url(
        self,
        item_id: str,
        url: str,
        *,
        source: str = "manual",
        external_reference: str | None = None,
        is_primary: bool = False,
        company: str | None = None,
    ) -> ItemImageSaved:
        """Asks the API to download an image from an https URL.

        `source` is manual, nuvemshop, yampi, wix, shopify or woocommerce;
        `external_reference` is the store's id for the image. A reference
        already saved is not downloaded again and answers the image held,
        with `created` False.
        """
        return self._saved_image(
            "POST",
            f"/items/{_segment(item_id)}/images/url",
            company=company,
            json={
                "url": url,
                "source": source,
                "external_reference": external_reference,
                "is_primary": is_primary,
            },
        )

    def order_images(
        self,
        item_id: str,
        image_ids: Sequence[str],
        *,
        company: str | None = None,
    ) -> ItemImageList:
        """Sets the gallery order; every image id goes once.

        The primary stays the same image. A list that misses or repeats an
        image is a 422 ITEM_IMAGE_ORDER_MISMATCH.
        """
        return cast(
            ItemImageList,
            self._request(
                "PUT",
                f"/items/{_segment(item_id)}/images/order",
                json={"image_ids": list(image_ids)},
                company=company,
            ),
        )

    def set_primary_image(
        self,
        item_id: str,
        image_id: str,
        *,
        company: str | None = None,
    ) -> ItemImageList:
        """Makes one image the primary; returns the gallery."""
        return cast(
            ItemImageList,
            self._request(
                "PUT",
                f"/items/{_segment(item_id)}/images/{_segment(image_id)}/primary",
                company=company,
            ),
        )

    def delete_image(
        self,
        item_id: str,
        image_id: str,
        *,
        company: str | None = None,
    ) -> None:
        """Removes an image. Removing the primary promotes the next one."""
        self._send(
            "DELETE",
            f"/items/{_segment(item_id)}/images/{_segment(image_id)}",
            company=company,
        )

    def _saved_image(
        self,
        method: str,
        path: str,
        *,
        company: str | None,
        json: dict | None = None,
        multipart: dict | None = None,
    ) -> ItemImageSaved:
        response = self._send(
            method, path, json=json, multipart=multipart, company=company
        )
        body = response.json() if response.content else {}

        if isinstance(body, dict):
            body = body.get("result", body)

        return ItemImageSaved(
            image=cast(ItemImage, body), created=response.status_code == 201
        )
