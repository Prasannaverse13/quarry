"""Sign in with a Bittensor wallet: the browser signs a one-time message, the server checks it.

No password, no transaction, no TAO. An address alone proves nothing, so a session only
starts after an sr25519 signature over a message this server wrote for this site.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import secrets
import threading
import time

import sr25519

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"
BITTENSOR = 42          # SS58 prefix
CHALLENGE_TTL, SESSION_TTL, KEEP = 300, 12 * 3600, 10_000


class AuthError(ValueError):
    pass


def _checksum(body: bytes) -> bytes:
    return hashlib.blake2b(b"SS58PRE" + body, digest_size=64).digest()[:2]


def public_key(address: str) -> bytes:
    n = 0
    for c in address if 40 <= len(address) <= 60 else "!":
        if c not in B58:
            raise AuthError("That is not a Bittensor address.")
        n = n * 58 + B58.index(c)
    raw = n.to_bytes((n.bit_length() + 7) // 8, "big")
    raw = bytes(len(address) - len(address.lstrip("1"))) + raw
    if len(raw) != 35 or raw[0] > 63 or raw[-2:] != _checksum(raw[:-2]):
        raise AuthError("That is not a Bittensor address.")
    return raw[1:33]


def address_of(key: bytes) -> str:
    body = bytes([BITTENSOR]) + key
    n, out = int.from_bytes(body + _checksum(body), "big"), ""
    while n:
        n, r = divmod(n, 58)
        out = B58[r] + out
    return out


class Sessions:
    """Held in memory: restarting the server signs everyone out."""

    def __init__(self, now=time.time):
        self.now, self.lock = now, threading.Lock()
        self.pending: dict[str, tuple[float, bytes, str]] = {}
        self.live: dict[str, tuple[float, str]] = {}

    def _trim(self, d: dict) -> None:
        for k in [k for k, v in d.items() if v[0] <= self.now()]:
            del d[k]
        while len(d) >= KEEP:
            del d[next(iter(d))]

    def challenge(self, address: str, domain: str) -> dict:
        key, nonce = public_key(address.strip()), secrets.token_hex(16)
        at = dt.datetime.fromtimestamp(self.now(), dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        message = (f"Sign in to Quarry at {domain}\n\nThis only proves you own the wallet. It moves no TAO and costs nothing.\n\n"
                   f"Wallet: {address_of(key)}\nIssued: {at}\nNonce: {nonce}")
        with self.lock:
            self._trim(self.pending)
            self.pending[nonce] = (self.now() + CHALLENGE_TTL, key, message)
        return {"nonce": nonce, "message": message}

    def login(self, nonce: str, signature: str) -> tuple[str, str]:
        with self.lock:
            due, key, message = self.pending.pop(nonce, (0, b"", ""))      # one try per challenge
        if due <= self.now():
            raise AuthError("That sign-in request expired. Try again.")
        try:
            sig = bytes.fromhex(signature.removeprefix("0x"))
        except ValueError:
            sig = b""
        if len(sig) == 65 and sig[0] == 1:      # some wallets put the key type first
            sig = sig[1:]
        # Wallets wrap raw messages like this so a signature can never double as a transaction.
        try:
            good = len(sig) == 64 and sr25519.verify(sig, b"<Bytes>" + message.encode() + b"</Bytes>", key)
        except ValueError:                      # not an sr25519 signature or key at all
            good = False
        if not good:
            raise AuthError("The signature does not match that wallet.")
        token, who = secrets.token_urlsafe(32), address_of(key)
        with self.lock:
            self._trim(self.live)
            self.live[token] = (self.now() + SESSION_TTL, who)
        return token, who

    def who(self, token: str | None) -> str | None:
        with self.lock:
            due, address = self.live.get(token or "", (0, None))
        return address if due > self.now() else None

    def logout(self, token: str | None) -> None:
        with self.lock:
            self.live.pop(token or "", None)
