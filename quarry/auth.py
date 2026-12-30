"""Sign in with a Bittensor wallet: the browser signs a one-time message, the server checks it.

No password, no transaction, no TAO. An address alone proves nothing, so a session only
starts after an sr25519 signature over a message this server wrote for this site.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import hmac
import json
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
    """Signed tokens, so any copy of the server that shares `secret` accepts them.

    Without a secret a random one is made, and restarting signs everyone out. Spent challenges and
    signed-out sessions are remembered by each server on its own; elsewhere they last until they expire.
    """

    def __init__(self, now=time.time, secret: str = ""):
        self.now, self.lock = now, threading.Lock()
        self.secret = secret.encode() or secrets.token_bytes(32)
        self.dead: dict[str, float] = {}

    def _seal(self, use: str, ttl: int, *parts: str) -> str:
        body = json.dumps([use, self.now() + ttl, secrets.token_hex(16), *parts]).encode()
        return base64.urlsafe_b64encode(body).decode() + "." + hmac.new(self.secret, body, hashlib.sha256).hexdigest()

    def _open(self, use: str, token: str) -> list | None:
        """The token's parts, or None if it is forged, expired, spent, or made for something else."""
        try:
            text, _, mark = token.partition(".")
            body = base64.b64decode(text, altchars=b"-_", validate=True)
            if not hmac.compare_digest(hmac.new(self.secret, body, hashlib.sha256).hexdigest(), mark):
                return None
        except (ValueError, TypeError):
            return None
        kind, due, uid, *parts = json.loads(body)
        with self.lock:
            return [uid, due, *parts] if kind == use and due > self.now() and uid not in self.dead else None

    def _kill(self, uid: str, due: float) -> bool:
        """True the first time only."""
        with self.lock:
            if uid in self.dead:
                return False
            for k in [k for k, t in self.dead.items() if t <= self.now()]:
                del self.dead[k]
            while len(self.dead) >= KEEP:
                del self.dead[next(iter(self.dead))]
            self.dead[uid] = due
            return True

    def challenge(self, address: str, domain: str) -> dict:
        who = address_of(public_key(address.strip()))
        at = dt.datetime.fromtimestamp(self.now(), dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        message = (f"Sign in to Quarry at {domain}\n\nThis only proves you own the wallet. It moves no TAO and costs nothing.\n\n"
                   f"Wallet: {who}\nIssued: {at}\nNonce: {secrets.token_hex(16)}")
        return {"nonce": self._seal("challenge", CHALLENGE_TTL, who, message), "message": message}

    def login(self, nonce: str, signature: str) -> tuple[str, str]:
        found = self._open("challenge", nonce)
        if not found or not self._kill(found[0], found[1]):      # one try per challenge
            raise AuthError("That sign-in request expired. Try again.")
        who, message = found[2:]
        try:
            sig = bytes.fromhex(signature.removeprefix("0x"))
        except ValueError:
            sig = b""
        if len(sig) == 65 and sig[0] == 1:      # some wallets put the key type first
            sig = sig[1:]
        # Wallets wrap raw messages like this so a signature can never double as a transaction.
        try:
            good = len(sig) == 64 and sr25519.verify(sig, b"<Bytes>" + message.encode() + b"</Bytes>", public_key(who))
        except ValueError:                      # not an sr25519 signature or key at all
            good = False
        if not good:
            raise AuthError("The signature does not match that wallet.")
        return self._seal("session", SESSION_TTL, who), who

    def who(self, token: str | None) -> str | None:
        found = self._open("session", token or "")
        return found[2] if found else None

    def logout(self, token: str | None) -> None:
        found = self._open("session", token or "")
        if found:
            self._kill(found[0], found[1])
