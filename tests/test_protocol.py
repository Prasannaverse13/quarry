"""Real miner HTTP servers and a real validator, over the file-backed chain."""
import httpx
import pytest

from helpers import OfflineTask
from quarry.__main__ import honest_miners
from quarry.chain import BittensorChain, LocalChain, drand_round_after
from quarry.miner import Miner
from quarry.validator import Validator


@pytest.fixture
def net(tmp_path):
    f = tmp_path / "chain.json"
    chains = {}
    for uid, (hk, v) in enumerate([("owner", True), ("scout", False), ("assayer", False), ("copy", False)]):
        chains[hk] = LocalChain(f, hk, block_time_s=0.25)
        chains[hk].register(uid, v)
    return chains, tmp_path


def test_full_round(net):
    import time
    chains, tmp = net
    src = honest_miners()
    miners, servers = [], []
    for hk, code in (("scout", src["scout"]), ("assayer", src["assayer"]), ("copy", src["assayer"])):
        m = Miner(chains[hk], code, round_blocks=20, log=lambda *_: None)
        m.ensure_commitment()
        srv = m.serve("127.0.0.1", 0)
        chains[hk].serve("127.0.0.1", srv.server_port)
        miners.append(m); servers.append(srv)
        time.sleep(0.3)         # distinct commit blocks
    url = f"http://127.0.0.1:{servers[1].server_port}/code"
    owner = chains["owner"]
    assert httpx.get(url, headers=owner.sign("GET", "/code", "assayer")).status_code == 425      # sealed
    boundary = max(m.due() for m in miners)
    while owner.block() < boundary:
        time.sleep(0.1)
    assert httpx.get(url, headers=chains["copy"].sign("GET", "/code", "assayer")).status_code == 403
    assert httpx.get(url, headers=owner.sign("GET", "/code", "someone-else")).status_code == 401
    v = Validator(owner, OfflineTask(), round_blocks=20, state=tmp / "s.json", seed_fn=lambda n: f"beacon-{n}", log=lambda *_: None)
    out = v.run_round(boundary)
    st = {r["label"]: r["status"] for r in out["reports"]}
    assert st == {"scout": "ok", "assayer": "ok", "copy": "copy"}
    w = owner._load()["weights"]["owner"]
    assert set(w) == {"1", "2"} and w["2"] > w["1"] and abs(sum(w.values()) - 1) < 1e-9
    assert len(Validator(owner, OfflineTask(), state=tmp / "s.json").history) == 3
    for s in servers:
        s.shutdown()


def test_beacon_is_published_after_the_boundary():
    from quarry.chain import DRAND_GENESIS, DRAND_PERIOD
    ts = 1_800_000_000.0
    n = drand_round_after(ts)
    published = DRAND_GENESIS + (n - 1) * DRAND_PERIOD
    assert ts + 30 <= published <= ts + 40


@pytest.mark.parametrize("message, calls", [("Transaction is temporarily banned", 3), ("Not enough balance", 1)])
def test_only_wallet_collisions_are_retried(message, calls):
    class SdkError(Exception):
        pass

    class Sub:
        n = 0

        def execute(self, *_):
            self.n += 1
            raise SdkError(message)

    chain = object.__new__(BittensorChain)
    chain.sub, chain.wallet, chain.bt = Sub(), None, type("bt", (), {"BittensorError": SdkError})
    with pytest.raises(SdkError):
        chain._do(None, wait=0)
    assert chain.sub.n == calls
