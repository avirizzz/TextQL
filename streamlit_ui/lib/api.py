"""Thin HTTP client for the TextQL backend: cookie session + CSRF double-submit."""
import os
from collections.abc import Iterator
from typing import Any

import httpx

from lib.sse import parse_sse

BASE_URL = os.environ.get("TEXTQL_API_URL", "http://127.0.0.1:8000").rstrip("/")
CSRF_COOKIE, CSRF_HEADER = "textql_csrf", "X-CSRF-Token"
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}


class ApiError(Exception):
    def __init__(self, status: int, detail: Any):
        self.status, self.detail = status, detail
        super().__init__(self.text)

    @property
    def text(self) -> str:
        d = self.detail
        if isinstance(d, list):  # pydantic validation errors
            return "; ".join(str(x.get("msg", x)) if isinstance(x, dict) else str(x) for x in d)
        return str(d)


def _detail(resp: httpx.Response) -> Any:
    try:
        body = resp.json()
    except ValueError:
        return resp.text[:300] or resp.reason_phrase
    return body.get("detail", body) if isinstance(body, dict) else body


class Api:
    def __init__(self, base: str = BASE_URL):
        self.base = base
        self.http = httpx.Client(base_url=base, timeout=httpx.Timeout(30, read=None), follow_redirects=False)
        self.user: dict | None = None
        self.permissions: list[str] = []

    # session
    def login(self, username: str, password: str) -> dict:
        data = self.request("POST", "/api/auth/login", json={"username": username, "password": password})
        self.user = data.get("user")
        self.refresh_me()
        return data

    def refresh_me(self) -> None:
        me = self.request("GET", "/api/auth/me")
        self.user, self.permissions = me.get("user"), me.get("permissions", [])

    def logout(self) -> None:
        try:
            self.request("POST", "/api/auth/logout")
        except (ApiError, httpx.HTTPError):
            pass
        self.http.cookies.clear()
        self.user = None

    def can(self, perm: str) -> bool:
        return perm in self.permissions

    # plain JSON calls
    def _headers(self, method: str) -> dict:
        if method in UNSAFE and (tok := self.http.cookies.get(CSRF_COOKIE)):
            return {CSRF_HEADER: tok}
        return {}

    def request(self, method: str, path: str, **kw) -> Any:
        try:
            r = self.http.request(method, path, headers=self._headers(method), **kw)
        except httpx.HTTPError as exc:
            raise ApiError(0, f"backend unreachable at {self.base}: {exc.__class__.__name__}") from None
        if r.status_code >= 400:
            raise ApiError(r.status_code, _detail(r))
        return r.json() if r.content and "json" in r.headers.get("content-type", "") else None

    def get(self, path: str, **params) -> Any:
        return self.request("GET", path, params={k: v for k, v in params.items() if v is not None})

    def post(self, path: str, body: dict | None = None) -> Any:
        return self.request("POST", path, json=body if body is not None else {})

    def delete(self, path: str) -> Any:
        return self.request("DELETE", path)

    def upload(self, name: str, data: bytes, mime: str) -> dict:
        return self.request("POST", "/api/uploads", files={"file": (name, data, mime)})

    # SSE runs
    def stream(self, path: str, body: dict) -> Iterator[tuple[str, dict]]:
        try:
            with self.http.stream("POST", path, json=body, headers=self._headers("POST")) as r:
                if r.status_code >= 400:
                    r.read()
                    raise ApiError(r.status_code, _detail(r))
                yield from parse_sse(r.iter_lines())
        except httpx.HTTPError as exc:
            raise ApiError(0, f"stream failed: {exc.__class__.__name__}") from None
