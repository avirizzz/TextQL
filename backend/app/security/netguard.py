"""SSRF-safe web fetching: validate every hop, pin the resolved IP, cap size, extract text."""
from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
from html import unescape
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
from pydantic import BaseModel

ALLOWED_PORTS = {80, 443, 8080, 8443}
ALLOWED_TYPES = {"text/html", "application/xhtml+xml", "text/plain", "text/markdown", "text/xml",
                 "application/xml", "application/json"}
MAX_REDIRECTS = 3
_REDIRECT_CODES = {301, 302, 303, 307, 308}
_BLOCKED_NETS = [ipaddress.ip_network(n) for n in (
    "0.0.0.0/8", "100.64.0.0/10", "169.254.0.0/16", "192.0.0.0/24", "192.0.2.0/24", "198.18.0.0/15",
    "198.51.100.0/24", "203.0.113.0/24", "240.0.0.0/4", "64:ff9b::/96", "64:ff9b:1::/48", "2002::/16",
    "2001::/32", "fc00::/7", "fe80::/10", "100::/64",
)]
_METADATA = {"169.254.169.254", "169.254.170.2", "fd00:ec2::254", "100.100.100.200"}


class FetchError(Exception):
    """Raised when a URL or response is rejected by policy."""


class FetchResult(BaseModel):
    url: str
    status: int
    content_type: str
    text: str
    title: str = ""
    truncated: bool = False


def is_blocked_ip(addr: str) -> bool:
    try:
        ip: ipaddress.IPv4Address | ipaddress.IPv6Address = ipaddress.ip_address(addr.split("%")[0])
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if str(ip) in _METADATA:
        return True
    if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_unspecified:
        return True
    return any(ip in n for n in _BLOCKED_NETS if n.version == ip.version)


async def _resolve(host: str, port: int) -> list[str]:
    loop = asyncio.get_running_loop()
    infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return list(dict.fromkeys(str(i[4][0]) for i in infos))


def _client(timeout: float) -> httpx.AsyncClient:
    # trust_env=False: never route through env proxies, which would bypass IP pinning
    return httpx.AsyncClient(timeout=timeout, trust_env=False, follow_redirects=False,
                             headers={"User-Agent": "TextQL-fetch/0.1"})


async def validate_url(url: str) -> tuple[Any, str, int, str]:
    """Return (parts, host, port, pinned_ip) or raise FetchError."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https"):
        raise FetchError("only http/https URLs are allowed")
    if parts.username or parts.password:
        raise FetchError("credentials in URL are not allowed")
    host = parts.hostname
    if not host:
        raise FetchError("missing host")
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:
        raise FetchError("invalid port") from None
    if port not in ALLOWED_PORTS:
        raise FetchError(f"port {port} is not allowed")
    try:
        addrs = await _resolve(host, port)
    except OSError:
        raise FetchError("could not resolve host") from None
    if not addrs or any(is_blocked_ip(a) for a in addrs):
        raise FetchError("destination address is not allowed")
    return parts, host, port, addrs[0]


def _pinned_url(parts: Any, ip: str, port: int) -> str:
    netloc = f"[{ip}]:{port}" if ":" in ip else f"{ip}:{port}"
    return parts._replace(netloc=netloc).geturl()


def _extract(html: str) -> tuple[str, str]:
    import trafilatura

    text = trafilatura.extract(html, include_comments=False, include_tables=True) or ""
    meta = trafilatura.extract_metadata(html)
    title = (meta.title if meta and meta.title else "") or ""
    if not text:
        text = unescape(re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>|<[^>]+>", " ", html))
        text = re.sub(r"\s+", " ", text).strip()
    return text, title.strip()


async def _read_capped(resp: httpx.Response, max_bytes: int) -> tuple[bytes, bool]:
    buf = bytearray()
    async for chunk in resp.aiter_bytes():
        buf += chunk
        if len(buf) > max_bytes:
            return bytes(buf[:max_bytes]), True
    return bytes(buf), False


async def safe_fetch(url: str, max_bytes: int = 1_000_000, timeout: float = 10) -> FetchResult:
    try:
        async with asyncio.timeout(timeout * (MAX_REDIRECTS + 1)):
            return await _fetch(url, max_bytes, timeout)
    except TimeoutError:
        raise FetchError("fetch timed out") from None
    except httpx.HTTPError as e:
        raise FetchError(f"request failed: {type(e).__name__}") from None


async def _fetch(url: str, max_bytes: int, timeout: float) -> FetchResult:
    async with _client(timeout) as client:
        current = url
        for _hop in range(MAX_REDIRECTS + 1):
            parts, host, port, ip = await validate_url(current)
            req = client.build_request(
                "GET", _pinned_url(parts, ip, port),
                headers={"Host": host if port in (80, 443) else f"{host}:{port}"},
                extensions={"sni_hostname": host},
            )
            resp = await client.send(req, stream=True)
            try:
                if resp.status_code in _REDIRECT_CODES:
                    loc = resp.headers.get("location")
                    if not loc:
                        raise FetchError("redirect without Location")
                    current = urljoin(current, loc)
                    continue
                ctype = resp.headers.get("content-type", "").split(";")[0].strip().lower()
                if resp.status_code >= 400:
                    return FetchResult(url=current, status=resp.status_code, content_type=ctype, text="")
                if ctype not in ALLOWED_TYPES:
                    raise FetchError(f"content type not allowed: {ctype or 'unknown'}")
                raw, truncated = await _read_capped(resp, max_bytes)
                enc = resp.charset_encoding or "utf-8"
                html = raw.decode(enc, errors="replace")
                title = ""
                if ctype in ("text/html", "application/xhtml+xml"):
                    text, title = await asyncio.to_thread(_extract, html)
                else:
                    text = html
                return FetchResult(url=current, status=resp.status_code, content_type=ctype,
                                   text=text, title=title, truncated=truncated)
            finally:
                await resp.aclose()
        raise FetchError("too many redirects")
