"""Everything that touches Bittensor, behind one small interface.

BittensorChain is the real thing (SDK v11). LocalChain is a JSON file with the
same methods, so the miner and validator processes can be tested end to end
without test TAO.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

DRAND = "52db9ba70e0cc0f6eaf7803dd07447a1f5477735fd3f661792ba94600c84e971"   # quicknet, 3s rounds
DRAND_GENESIS, DRAND_PERIOD = 1692803367, 3
DRAND_HOSTS = ("https://api.drand.sh", "https://api2.drand.sh", "https://drand.cloudflare.com")
ROUND_BLOCKS = 360
PREFIX = "quarry1:"
POOL_CLASH = ("temporarily banned", "priority is too low", "transaction is outdated")


@dataclass
class Peer:
    uid: int
    hotkey: str
    validator: bool = False
    ip: str = ""
    port: int = 0


def drand_round_after(ts: float, delay: int = 30) -> int:
    """The first beacon published at least `delay` seconds after `ts`."""
    return int((ts + delay - DRAND_GENESIS) // DRAND_PERIOD) + 2


def drand(round_number: int) -> str:
    """Fetch a beacon from two independent hosts and insist they agree."""
    import httpx
    seen: list[str] = []
    for host in DRAND_HOSTS:
        try:
            r = httpx.get(f"{host}/{DRAND}/public/{round_number}", timeout=10)
            r.raise_for_status()
            seen.append(r.json()["randomness"])
        except (httpx.HTTPError, KeyError, ValueError):
            continue
        if len(seen) == 2:
            if seen[0] != seen[1]:
                raise RuntimeError("drand hosts disagree; refusing to seed a round")
            return seen[0]
    raise RuntimeError(f"drand round {round_number} is not available from two hosts yet")


class BittensorChain:
    def __init__(self, network: str, netuid: int, wallet: str | None = None):
        import bittensor as bt
        self.bt, self.netuid, self.network = bt, netuid, network
        self.sub = bt.Subtensor(network)
        self.wallet = bt.Wallet(wallet) if wallet else None

    @property
    def hotkey(self) -> str:
        return self.wallet.hotkey.ss58_address

    def block(self) -> int:
        return int(self.sub.block)

    def block_time(self, block: int) -> float:
        return self.sub.block_info(block).timestamp.timestamp()

    def peers(self) -> list[Peer]:
        out = []
        for n in self.sub.subnets.metagraph(netuid=self.netuid).neurons:
            ip, port = _axon(n.axon)
            out.append(Peer(n.uid, n.hotkey, bool(n.validator_permit), ip, port))
        return out

    def commitment(self, hotkey: str) -> tuple[int, str] | None:
        c = self.sub.identity.channel_commitment(netuid=self.netuid, mechid=0, channel=0, hotkey_ss58=hotkey)
        if not c:
            return None
        get = c.get if isinstance(c, dict) else lambda k, d=None: getattr(c, k, d)
        data, block = get("data") or get("commitment"), get("block")
        return (int(block), str(data)[len(PREFIX):]) if data and block and str(data).startswith(PREFIX) else None

    def _do(self, intent, wait: float = 15):
        """Two programs sharing a coldkey can pick the same nonce; the pool then refuses one before it runs."""
        for left in (2, 1, 0):
            try:
                r = self.sub.execute(intent, self.wallet)
                r.raise_for_failure()
                return r
            except self.bt.BittensorError as exc:
                if not left or not any(m in str(exc).lower() for m in POOL_CLASH):
                    raise
                time.sleep(wait)

    def commit(self, digest: str):
        return self._do(self.bt.SetChannelCommitment(netuid=self.netuid, data=PREFIX + digest))

    def serve(self, ip: str, port: int):
        return self._do(self.bt.ServeAxon(netuid=self.netuid, ip=ip, port=port))

    def set_weights(self, weights: dict[int, float]):
        return self._do(self.bt.SetWeights(netuid=self.netuid, weights=weights))

    def sign(self, method: str, path: str, receiver: str) -> dict[str, str]:
        return self.bt.http_auth.sign(self.wallet, method=method, path=path, body=b"", receiver_ss58=receiver)

    def verify(self, headers, method: str, path: str) -> str:
        c = self.bt.http_auth.verify(headers, b"", method=method, path=path, self_hotkey_ss58=self.hotkey,
                                     expected_crypto_type=self.bt.CRYPTO_SR25519)
        return c.hotkey_ss58


def _axon(a) -> tuple[str, int]:
    if not a:
        return "", 0
    if isinstance(a, str):
        host, _, port = a.replace("http://", "").rpartition(":")
        return host, int(port or 0)
    get = a.get if isinstance(a, dict) else lambda k, d=None: getattr(a, k, d)
    return str(get("ip") or ""), int(get("port") or 0)


class LocalChain:
    """A file-backed stand-in. Blocks advance once per `block_time_s` of wall time."""

    def __init__(self, path: str | Path, hotkey: str, block_time_s: float = 1.0):
        self.path, self.hotkey, self.bts = Path(path), hotkey, block_time_s
        if not self.path.exists():
            self._save({"genesis": time.time(), "peers": {}, "commits": {}, "weights": {}})

    def _load(self):
        for _ in range(50):
            try:
                return json.loads(self.path.read_text())
            except (ValueError, PermissionError):
                time.sleep(0.02)
        raise RuntimeError("local chain file is unreadable")

    def _save(self, d):
        tmp = self.path.with_suffix(f".{self.hotkey}.tmp")
        tmp.write_text(json.dumps(d))
        tmp.replace(self.path)

    def register(self, uid: int, validator: bool = False):
        d = self._load()
        d["peers"][self.hotkey] = {"uid": uid, "validator": validator, "ip": "", "port": 0}
        self._save(d)

    def block(self):
        return int((time.time() - self._load()["genesis"]) / self.bts) + 1

    def block_time(self, block):
        return self._load()["genesis"] + (block - 1) * self.bts

    def peers(self):
        return [Peer(p["uid"], h, p["validator"], p["ip"], p["port"]) for h, p in self._load()["peers"].items()]

    def commitment(self, hotkey):
        c = self._load()["commits"].get(hotkey)
        return (c[0], c[1]) if c else None

    def commit(self, digest):
        b, d = self.block(), self._load()
        d["commits"][self.hotkey] = [b, digest]
        self._save(d)

    def serve(self, ip, port):
        d = self._load()
        d["peers"][self.hotkey].update(ip=ip, port=port)
        self._save(d)

    def set_weights(self, weights):
        d = self._load()
        d["weights"][self.hotkey] = {str(k): v for k, v in weights.items()}
        self._save(d)

    def sign(self, method, path, receiver):
        return {"X-Local-Hotkey": self.hotkey, "X-Local-Receiver": receiver}

    def verify(self, headers, method, path):
        if headers.get("X-Local-Receiver") != self.hotkey:
            raise PermissionError("request addressed to someone else")
        return headers["X-Local-Hotkey"]
