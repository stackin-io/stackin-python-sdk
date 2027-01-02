"""The item gallery: listing, sending, ordering, the primary and removal."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from stackin import (
    APIError,
    ItemImageLimitReachedError,
    ItemImageNotFoundError,
    ItemImagesUnavailableError,
    Items,
    RateLimitedError,
)
from tests.test_reference import FakeResponse

ITEM_ID = "5c1f0e2a-3b7d-4a96-8e41-9d2c7b6a1f03"
IMAGE_ID = "9a1f0e2a-3b7d-4a96-8e41-9d2c7b6a1f77"
BASE = "https://sdk.test/api/v1"
IMAGES = f"{BASE}/items/{ITEM_ID}/images"
PNG = b"\x89PNG\r\n\x1a\nbytes"


def _items():
    return Items(base_url="https://sdk.test", api_key="sk_live_do_not_leak")


def _sent(call, status=200, payload=None):
    with patch("stackin.core.client.requests.request") as request:
        request.return_value = FakeResponse(status, payload or {})
        result = call(_items())
    return request.call_args, result


def _image(**extra):
    return {"id": IMAGE_ID, "url": "https://files.test/a", "is_primary": True, **extra}


class GalleryTest(unittest.TestCase):
    def test_images_reads_the_gallery(self):
        gallery = {"enabled": True, "max_images": 10, "data": [_image()]}

        (args, kwargs), result = _sent(lambda c: c.images(ITEM_ID), payload=gallery)

        self.assertEqual(args[:2], ("GET", IMAGES))
        self.assertNotIn("files", kwargs)
        self.assertEqual(result, gallery)

    def test_the_result_envelope_is_unwrapped(self):
        _, result = _sent(
            lambda c: c.images(ITEM_ID), payload={"result": {"enabled": False}}
        )

        self.assertEqual(result, {"enabled": False})

    def test_company_header_goes_along(self):
        with patch("stackin.core.client.requests.request") as request:
            request.return_value = FakeResponse(200, {})
            _items().images(ITEM_ID, company="12345678000190")

        self.assertIn("12345678000190", request.call_args.kwargs["headers"].values())


class AddImageTest(unittest.TestCase):
    def test_bytes_go_as_multipart_with_the_flag(self):
        (args, kwargs), saved = _sent(
            lambda c: c.add_image(
                ITEM_ID,
                PNG,
                is_primary=True,
                filename="front.png",
                content_type="image/png",
            ),
            status=201,
            payload=_image(),
        )

        self.assertEqual(args[:2], ("POST", IMAGES))
        self.assertEqual(kwargs["files"], {"file": ("front.png", PNG, "image/png")})
        self.assertEqual(kwargs["data"], {"is_primary": "true"})
        self.assertIsNone(kwargs["json"])
        self.assertTrue(saved.created)
        self.assertEqual(saved.image["id"], IMAGE_ID)

    def test_a_path_gives_its_name_and_type(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "photo.jpg"
            path.write_bytes(b"jpegbytes")

            (_, kwargs), _ = _sent(
                lambda c: c.add_image(ITEM_ID, str(path)), status=201
            )

        self.assertEqual(
            kwargs["files"], {"file": ("photo.jpg", b"jpegbytes", "image/jpeg")}
        )
        self.assertEqual(kwargs["data"], {"is_primary": "false"})

    def test_bytearray_and_memoryview_are_content_not_paths(self):
        for content in (bytearray(PNG), memoryview(PNG)):
            (_, kwargs), _ = _sent(lambda c: c.add_image(ITEM_ID, content), status=201)

            self.assertEqual(kwargs["files"], {"file": ("image", PNG)})

    def test_bytes_without_a_name_still_go(self):
        (_, kwargs), _ = _sent(lambda c: c.add_image(ITEM_ID, PNG), status=201)

        self.assertEqual(kwargs["files"], {"file": ("image", PNG)})

    def test_200_is_the_image_the_item_already_had(self):
        _, saved = _sent(
            lambda c: c.add_image(ITEM_ID, PNG), status=200, payload=_image()
        )

        self.assertFalse(saved.created)

    def test_a_missing_file_raises_before_the_network(self):
        with patch("stackin.core.client.requests.request") as request:
            with self.assertRaises(FileNotFoundError):
                _items().add_image(ITEM_ID, "/no/such/photo.png")

        request.assert_not_called()


class AddImageUrlTest(unittest.TestCase):
    def test_sends_the_four_fields(self):
        (args, kwargs), saved = _sent(
            lambda c: c.add_image_url(
                ITEM_ID,
                "https://cdn.test/a.jpg",
                source="nuvemshop",
                external_reference="img-9",
                is_primary=True,
            ),
            status=201,
            payload=_image(source="nuvemshop"),
        )

        self.assertEqual(args[:2], ("POST", f"{IMAGES}/url"))
        self.assertEqual(
            kwargs["json"],
            {
                "url": "https://cdn.test/a.jpg",
                "source": "nuvemshop",
                "external_reference": "img-9",
                "is_primary": True,
            },
        )
        self.assertTrue(saved.created)

    def test_defaults_are_manual_and_not_primary(self):
        (_, kwargs), saved = _sent(
            lambda c: c.add_image_url(ITEM_ID, "https://cdn.test/a.jpg"),
            status=200,
            payload=_image(),
        )

        self.assertEqual(kwargs["json"]["source"], "manual")
        self.assertIsNone(kwargs["json"]["external_reference"])
        self.assertFalse(kwargs["json"]["is_primary"])
        self.assertFalse(saved.created)


class OrderPrimaryDeleteTest(unittest.TestCase):
    def test_order_sends_every_id(self):
        (args, kwargs), result = _sent(
            lambda c: c.order_images(ITEM_ID, ["b", "a"]),
            payload={"data": []},
        )

        self.assertEqual(args[:2], ("PUT", f"{IMAGES}/order"))
        self.assertEqual(kwargs["json"], {"image_ids": ["b", "a"]})
        self.assertEqual(result, {"data": []})

    def test_primary_is_a_put_with_no_body(self):
        (args, kwargs), _ = _sent(lambda c: c.set_primary_image(ITEM_ID, IMAGE_ID))

        self.assertEqual(args[:2], ("PUT", f"{IMAGES}/{IMAGE_ID}/primary"))
        self.assertIsNone(kwargs["json"])

    def test_delete_answers_nothing(self):
        (args, _), result = _sent(
            lambda c: c.delete_image(ITEM_ID, IMAGE_ID), status=204
        )

        self.assertEqual(args[:2], ("DELETE", f"{IMAGES}/{IMAGE_ID}"))
        self.assertIsNone(result)


class SegmentTest(unittest.TestCase):
    def test_ids_are_one_escaped_segment(self):
        (args, _), _ = _sent(lambda c: c.delete_image("a/b", "c d"), status=204)

        self.assertEqual(args[1], f"{BASE}/items/a%2Fb/images/c%20d")

    def test_dots_are_refused_before_the_network(self):
        calls = [
            lambda c: c.images(".."),
            lambda c: c.add_image(".", PNG),
            lambda c: c.add_image_url("..", "https://cdn.test/a.jpg"),
            lambda c: c.order_images("..", []),
            lambda c: c.set_primary_image(ITEM_ID, ".."),
            lambda c: c.delete_image(ITEM_ID, "."),
        ]

        for call in calls:
            with patch("stackin.core.client.requests.request") as request:
                with self.assertRaises(ValueError):
                    call(_items())

            request.assert_not_called()


class ErrorsTest(unittest.TestCase):
    def _refused(self, status, code, call):
        with patch("stackin.core.client.requests.request") as request:
            request.return_value = FakeResponse(
                status, {"detail": {"code": code, "message": "no"}}
            )

            with self.assertRaises(APIError) as caught:
                call(_items())
        return caught.exception

    def test_typed_errors(self):
        cases = [
            (404, "ITEM_IMAGE_NOT_FOUND", ItemImageNotFoundError),
            (409, "ITEM_IMAGE_LIMIT_REACHED", ItemImageLimitReachedError),
            (503, "ITEM_IMAGES_UNAVAILABLE", ItemImagesUnavailableError),
        ]

        for status, code, error in cases:
            refused = self._refused(status, code, lambda c: c.images(ITEM_ID))

            self.assertIsInstance(refused, error)
            self.assertEqual(refused.code, code)

    def test_other_refusals_are_plain_api_errors_with_the_code(self):
        cases = [
            (413, "ITEM_IMAGE_TOO_LARGE"),
            (422, "ITEM_IMAGE_UNSUPPORTED_TYPE"),
            (422, "ITEM_IMAGE_UNREADABLE"),
            (422, "ITEM_IMAGE_ORDER_MISMATCH"),
            (422, "ITEM_IMAGE_URL_REFUSED"),
            (422, "ITEM_IMAGE_URL_UNREACHABLE"),
        ]

        for status, code in cases:
            refused = self._refused(status, code, lambda c: c.add_image(ITEM_ID, PNG))

            self.assertIs(type(refused), APIError)
            self.assertEqual(refused.code, code)
            self.assertEqual(refused.status_code, status)

    def test_429_is_rate_limited(self):
        with patch("stackin.core.client.requests.request") as request:
            request.return_value = FakeResponse(
                429, {"detail": "slow"}, headers={"Retry-After": "7"}
            )
            with self.assertRaises(RateLimitedError):
                _items().add_image(ITEM_ID, PNG)

    def test_the_key_never_reaches_the_error(self):
        refused = self._refused(
            404, "ITEM_IMAGE_NOT_FOUND", lambda c: c.images(ITEM_ID)
        )

        self.assertNotIn("sk_live_do_not_leak", str(refused))
        self.assertNotIn("sk_live_do_not_leak", repr(refused.__dict__))

    def test_the_key_stays_out_of_the_body(self):
        (_, kwargs), _ = _sent(lambda c: c.add_image(ITEM_ID, PNG), status=201)

        self.assertNotIn("sk_live_do_not_leak", str(kwargs["data"]))
        self.assertNotIn("sk_live_do_not_leak", repr(kwargs["files"]))
