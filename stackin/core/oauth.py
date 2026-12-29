"""OAuth2 credential that renews its own access token."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

import requests

from stackin.core.exceptions import APIError, ConnectionFailedError, _api_error

EXPIRY_MARGIN = timedelta(seconds=60)


class Lock(Protocol):
    """What `OAuth` needs from a lock: `threading.Lock` fits."""

    def acquire(self) -> Any: ...

    def release(self) -> Any: ...


class OAuth:
    """A public OAuth2 client's refresh token, renewed as it expires.

    `get_token()` returns the access token and renews it with
    `POST {base_url}/oauth/token` when fewer than 60 seconds remain or
    there is none. Each renewal rotates the refresh token: the old one
    stops working, so `on_refresh(access_token, refresh_token,
    expires_at)` must persist the new pair.

    `lock` serializes the renewal (anything with `acquire()` and
    `release()`); pass one shared between processes when several use the
    same refresh token. `base_url` defaults to the client's own.
    """

    def __init__(
        self,
        client_id: str,
        refresh_token: str,
        *,
        access_token: str | None = None,
        expires_at: datetime | None = None,
        base_url: str | None = None,
        on_refresh: Callable[[str, str, datetime], Any] | None = None,
        lock: Lock | None = None,
        timeout: int = 30,
    ) -> None:
        if expires_at is not None and expires_at.utcoffset() is None:
            raise ValueError("expires_at must be timezone-aware")

        self.client_id = client_id
        self.refresh_token = refresh_token
        self.access_token = access_token
        self.expires_at = expires_at
        self.base_url = base_url.rstrip("/") if base_url else None
        self.on_refresh = on_refresh
        self.lock: Lock = lock if lock is not None else threading.Lock()
        self.timeout = timeout

    def __repr__(self) -> str:
        return f"OAuth(client_id={self.client_id!r})"

    def _fresh(self) -> bool:
        if not self.access_token or self.expires_at is None:
            return False
        return self.expires_at - datetime.now(timezone.utc) > EXPIRY_MARGIN

    def get_token(self) -> str:
        """The access token to send, renewed first if it is about to expire."""
        if self._fresh():
            return str(self.access_token)

        return self.refresh()

    def refresh(self, stale: str | None = None) -> str:
        """Renew the pair and return the new access token.

        `stale` is the access token a request just failed with: when
        another caller already replaced it, nothing is renewed again.
        """
        self.lock.acquire()
        try:
            if stale is None:
                if self._fresh():
                    return str(self.access_token)
            elif self.access_token and self.access_token != stale:
                return self.access_token

            return self._renew()
        finally:
            self.lock.release()

    def _renew(self) -> str:
        base = self.base_url
        if base is None:
            from stackin.core.client import DEFAULT_BASE_URL

            base = DEFAULT_BASE_URL

        try:
            response = requests.post(
                f"{base}/oauth/token",
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": self.refresh_token,
                    "client_id": self.client_id,
                },
                headers={"Accept": "application/json"},
                timeout=self.timeout,
            )
        except requests.RequestException as error:
            raise ConnectionFailedError(str(error)) from error

        try:
            body = response.json() if response.content else {}
        except ValueError:
            body = {}

        if not response.ok:
            raise _api_error(
                response.status_code,
                _failure_detail(body, response.text),
                body,
                response.headers,
            )

        access = body.get("access_token") if isinstance(body, dict) else None
        refresh = body.get("refresh_token") if isinstance(body, dict) else None
        if not access or not refresh:
            raise APIError(response.status_code, "token response is missing its tokens")

        expires_in = body.get("expires_in")
        lifetime = expires_in if isinstance(expires_in, (int, float)) else 3600
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=lifetime)

        self.access_token = access
        self.refresh_token = refresh
        self.expires_at = expires_at

        if self.on_refresh is not None:
            self.on_refresh(access, refresh, expires_at)

        return str(access)


def _failure_detail(body: Any, text: str) -> Any:
    """The API's own words for a refused renewal, never the request's."""
    if isinstance(body, dict):
        return (
            body.get("error_description")
            or body.get("detail")
            or body.get("error")
            or text
        )

    return text
