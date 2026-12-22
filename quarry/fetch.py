"""Fetch public web pages on a user's behalf without becoming a proxy into private networks."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import httpcore
import httpx

MAX_BYTES = 4_000_000
UA = "Mozilla/5.0 (compatible; quarry/0.1; data extraction)"


class FetchError(RuntimeError):
    pass


class _PublicOnly(httpcore.SyncBackend):
    """Resolve once, check the address, connect to that same address. DNS rebinding has no gap to use."""

    def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        try:
            infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except OSError as exc:
            raise httpcore.ConnectError("that site's address could not be found") from exc
        ips = [i[4][0] for i in infos]
        if not ips or any(not ipaddress.ip_address(ip.split("%")[0]).is_global for ip in ips):
            raise httpcore.ConnectError("that address is not on the public internet")
        return super().connect_tcp(ips[0], port, timeout, local_address, socket_options)


def _client() -> httpx.Client:
    t = httpx.HTTPTransport()
    t._pool = httpcore.ConnectionPool(ssl_context=httpx.create_ssl_context(), network_backend=_PublicOnly())
    return httpx.Client(transport=t, timeout=httpx.Timeout(10, connect=6), follow_redirects=False, trust_env=False,
                        headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml", "Accept-Language": "en;q=0.9,*;q=0.5"})


def page(url: str) -> tuple[str, str]:
    """Return (final_url, html)."""
    if "://" not in url:
        url = "https://" + url
    with _client() as c:
        for _ in range(6):
            p = urlparse(url)
            if p.scheme not in ("http", "https") or not p.hostname or p.port not in (None, 80, 443):
                raise FetchError("only ordinary http and https links are supported")
            try:
                with c.stream("GET", url) as r:
                    if r.is_redirect:
                        url = urljoin(url, r.headers["location"])
                        continue
                    if r.status_code >= 400:
                        raise FetchError(f"the site answered {r.status_code}")
                    if "html" not in r.headers.get("content-type", "html"):
                        raise FetchError("that link is not a web page")
                    body = b""
                    for chunk in r.iter_bytes():
                        body += chunk
                        if len(body) > MAX_BYTES:
                            break
                    return url, body.decode(r.charset_encoding or "utf-8", "replace")
            except httpx.HTTPError as exc:
                raise FetchError(str(exc) or type(exc).__name__) from exc
            except LookupError:
                return url, body.decode("utf-8", "replace")
    raise FetchError("too many redirects")
