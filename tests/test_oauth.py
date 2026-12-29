import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import requests

from stackin import (
    APIError,
    Clients,
    ConnectionFailedError,
    DocumentType,
    Invoice,
    OAuth,
)
from tests.test_client import FakeResponse

BASE = "https://sdk.test"


def token_response(access, refresh, expires_in=3600):
    return FakeResponse(
        json_data={
            "access_token": access,
            "token_type": "Bearer",
            "expires_in": expires_in,
            "refresh_token": refresh,
        }
    )


def in_seconds(seconds):
    return datetime.now(timezone.utc) + timedelta(seconds=seconds)


def oauth(**kwargs):
    kwargs.setdefault("access_token", "access-0")
    kwargs.setdefault("expires_at", in_seconds(3600))
    return OAuth("client-1", "refresh-0", **kwargs)


class OAuthTokenTest(unittest.TestCase):
    def test_a_fresh_token_is_returned_without_a_call(self):
        with patch("requests.post") as post:
            self.assertEqual(oauth().get_token(), "access-0")
        post.assert_not_called()

    def test_renews_when_less_than_a_minute_remains(self):
        seen = []
        credential = oauth(
            expires_at=in_seconds(30),
            base_url=BASE,
            on_refresh=lambda *pair: seen.append(pair),
        )

        with patch(
            "requests.post", return_value=token_response("access-1", "refresh-1")
        ) as post:
            self.assertEqual(credential.get_token(), "access-1")

        args, kwargs = post.call_args
        self.assertEqual(args[0], f"{BASE}/oauth/token")
        self.assertEqual(
            kwargs["data"],
            {
                "grant_type": "refresh_token",
                "refresh_token": "refresh-0",
                "client_id": "client-1",
            },
        )
        self.assertNotIn("client_secret", kwargs["data"])

    def test_renews_when_there_is_no_access_token(self):
        credential = OAuth("client-1", "refresh-0", base_url=BASE)

        with patch(
            "requests.post", return_value=token_response("access-1", "refresh-1")
        ) as post:
            self.assertEqual(credential.get_token(), "access-1")
            self.assertEqual(credential.get_token(), "access-1")

        self.assertEqual(post.call_count, 1)

    def test_rotation_calls_on_refresh_with_the_new_pair(self):
        seen = []
        credential = oauth(
            expires_at=in_seconds(0),
            base_url=BASE,
            on_refresh=lambda *pair: seen.append(pair),
        )

        with patch(
            "requests.post",
            return_value=token_response("access-1", "refresh-1", 1800),
        ):
            credential.get_token()

        self.assertEqual(len(seen), 1)
        access, refresh, expires_at = seen[0]
        self.assertEqual((access, refresh), ("access-1", "refresh-1"))
        self.assertAlmostEqual(
            expires_at.timestamp(), in_seconds(1800).timestamp(), delta=5
        )
        self.assertEqual(credential.refresh_token, "refresh-1")

    def test_the_next_renewal_presents_the_rotated_token(self):
        credential = oauth(expires_at=in_seconds(0), base_url=BASE)
        replies = [
            token_response("access-1", "refresh-1", 0),
            token_response("access-2", "refresh-2"),
        ]

        with patch("requests.post", side_effect=replies) as post:
            credential.get_token()
            credential.get_token()

        self.assertEqual(
            post.call_args_list[1].kwargs["data"]["refresh_token"], "refresh-1"
        )

    def test_a_refused_renewal_is_an_api_error_with_the_apis_message(self):
        credential = oauth(expires_at=in_seconds(0), base_url=BASE)
        refusal = FakeResponse(
            status_code=400,
            json_data={
                "error": "invalid_grant",
                "error_description": "refresh token already used",
            },
        )

        with (
            patch("requests.post", return_value=refusal),
            self.assertRaises(APIError) as caught,
        ):
            credential.get_token()

        self.assertEqual(caught.exception.status_code, 400)
        self.assertIn("refresh token already used", str(caught.exception))

    def test_a_dead_connection_is_a_connection_failure(self):
        credential = oauth(expires_at=in_seconds(0), base_url=BASE)

        with (
            patch("requests.post", side_effect=requests.ConnectionError("down")),
            self.assertRaises(ConnectionFailedError),
        ):
            credential.get_token()

    def test_concurrent_callers_share_one_renewal(self):
        credential = oauth(expires_at=in_seconds(0), base_url=BASE)
        results = []

        def slow_post(*args, **kwargs):
            time.sleep(0.05)
            return token_response("access-1", "refresh-1")

        def worker():
            results.append(credential.get_token())

        with patch("requests.post", side_effect=slow_post) as post:
            threads = [threading.Thread(target=worker) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        self.assertEqual(post.call_count, 1)
        self.assertEqual(results, ["access-1"] * 8)

    def test_the_injected_lock_wraps_the_renewal(self):
        events = []

        class RecordingLock:
            def acquire(self):
                events.append("acquire")

            def release(self):
                events.append("release")

        credential = oauth(
            expires_at=in_seconds(0), base_url=BASE, lock=RecordingLock()
        )

        with patch(
            "requests.post", return_value=token_response("access-1", "refresh-1")
        ):
            credential.get_token()

        self.assertEqual(events, ["acquire", "release"])

    def test_naive_expires_at_is_refused(self):
        with self.assertRaises(ValueError):
            OAuth("client-1", "refresh-0", expires_at=datetime(2030, 1, 1))

    def test_tokens_stay_out_of_repr(self):
        credential = oauth()
        text = repr(credential) + str(credential)
        self.assertNotIn("access-0", text)
        self.assertNotIn("refresh-0", text)

        client = Invoice(base_url=BASE, api_key=credential)
        self.assertNotIn("access-0", repr(client.api_key))


class OAuthClientTest(unittest.TestCase):
    def test_the_client_sends_the_current_token_and_lends_its_host(self):
        credential = oauth()
        client = Invoice(base_url=BASE, api_key=credential)

        with patch("requests.request", return_value=FakeResponse(json_data={})) as call:
            client.consult("K" * 44, document_type=DocumentType.NFE)

        self.assertEqual(
            call.call_args.kwargs["headers"]["Authorization"], "Bearer access-0"
        )
        self.assertEqual(credential.base_url, BASE)

    def test_an_explicit_auth_host_is_kept(self):
        credential = oauth(base_url="https://auth.test")
        Invoice(base_url=BASE, api_key=credential)
        self.assertEqual(credential.base_url, "https://auth.test")

    def test_the_other_clients_take_it_too(self):
        credential = oauth()
        client = Clients(base_url=BASE, api_key=credential)
        self.assertEqual(client._headers()["Authorization"], "Bearer access-0")

    def test_a_401_renews_once_and_repeats_the_request_once(self):
        seen = []
        credential = oauth(on_refresh=lambda *pair: seen.append(pair))
        client = Invoice(base_url=BASE, api_key=credential)
        replies = [
            FakeResponse(status_code=401, json_data={"detail": "expired"}),
            FakeResponse(json_data={"status": "authorized"}),
        ]

        with (
            patch("requests.request", side_effect=replies) as call,
            patch(
                "requests.post", return_value=token_response("access-1", "refresh-1")
            ) as post,
        ):
            result = client.consult("K" * 44, document_type=DocumentType.NFE)

        self.assertEqual(result["status"], "authorized")
        self.assertEqual(post.call_count, 1)
        self.assertEqual(call.call_count, 2)
        self.assertEqual(
            call.call_args_list[0].kwargs["headers"]["Authorization"],
            "Bearer access-0",
        )
        self.assertEqual(
            call.call_args_list[1].kwargs["headers"]["Authorization"],
            "Bearer access-1",
        )
        self.assertEqual(len(seen), 1)

    def test_a_repeated_401_is_the_usual_error_and_not_retried_again(self):
        client = Invoice(base_url=BASE, api_key=oauth())
        refused = FakeResponse(status_code=401, json_data={"detail": "no"})

        with (
            patch("requests.request", return_value=refused) as call,
            patch(
                "requests.post", return_value=token_response("access-1", "refresh-1")
            ) as post,
            self.assertRaises(APIError) as caught,
        ):
            client.consult("K" * 44, document_type=DocumentType.NFE)

        self.assertEqual(caught.exception.status_code, 401)
        self.assertEqual(call.call_count, 2)
        self.assertEqual(post.call_count, 1)

    def test_a_failed_renewal_on_401_is_an_api_error(self):
        client = Invoice(base_url=BASE, api_key=oauth())
        refusal = FakeResponse(
            status_code=400,
            json_data={"error": "invalid_grant", "error_description": "revoked"},
        )

        with (
            patch(
                "requests.request",
                return_value=FakeResponse(status_code=401, json_data={"detail": "x"}),
            ) as call,
            patch("requests.post", return_value=refusal),
            self.assertRaises(APIError) as caught,
        ):
            client.consult("K" * 44, document_type=DocumentType.NFE)

        self.assertIn("revoked", str(caught.exception))
        self.assertEqual(call.call_count, 1)

    def test_a_token_already_replaced_by_another_caller_is_not_renewed_again(self):
        credential = oauth()
        client = Invoice(base_url=BASE, api_key=credential)

        def request(*args, **kwargs):
            if kwargs["headers"]["Authorization"] == "Bearer access-0":
                credential.access_token = "access-1"
                credential.expires_at = in_seconds(3600)
                return FakeResponse(status_code=401, json_data={"detail": "x"})
            return FakeResponse(json_data={"status": "ok"})

        with (
            patch("requests.request", side_effect=request),
            patch("requests.post") as post,
        ):
            client.consult("K" * 44, document_type=DocumentType.NFE)

        post.assert_not_called()

    def test_a_fixed_key_is_sent_as_before_and_never_retried(self):
        client = Invoice(base_url=BASE, api_key="fixed-key")
        refused = FakeResponse(status_code=401, json_data={"detail": "no"})

        with (
            patch("requests.request", return_value=refused) as call,
            patch("requests.post") as post,
            self.assertRaises(APIError),
        ):
            client.consult("K" * 44, document_type=DocumentType.NFE)

        self.assertEqual(call.call_count, 1)
        self.assertEqual(
            call.call_args.kwargs["headers"]["Authorization"], "Bearer fixed-key"
        )
        post.assert_not_called()

    def test_tokens_stay_out_of_errors(self):
        client = Invoice(base_url=BASE, api_key=oauth())
        refused = FakeResponse(status_code=401, json_data={"detail": "no"})

        with (
            patch("requests.request", return_value=refused),
            patch(
                "requests.post", return_value=token_response("access-1", "refresh-1")
            ),
            self.assertRaises(APIError) as caught,
        ):
            client.consult("K" * 44, document_type=DocumentType.NFE)

        text = str(caught.exception) + repr(caught.exception)
        for secret in ("access-0", "access-1", "refresh-0", "refresh-1"):
            self.assertNotIn(secret, text)
