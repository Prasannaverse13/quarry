#!/usr/bin/env bash
# Run the protocol with real Bittensor signatures on Linux (no TAO needed).
cd /mnt/d/Bittensor/quarry
PY=${PY:-$HOME/quarry/v/bin/python}
export PYTHONDONTWRITEBYTECODE=1
timeout 45 $PY -m quarry doctor --network test
timeout 60 $PY - <<'PYEOF'
import bittensor as bt
from bittensor.keyfiles import Keypair
from quarry.chain import BittensorChain
class W:                      # throwaway in-memory keys, never written to disk
    def __init__(s, uri): s.hotkey = s.coldkey = s.coldkeypub = Keypair.create_from_uri(uri)
a, b = BittensorChain("test", 738), BittensorChain("test", 738)
a.wallet, b.wallet = W("//val"), W("//min")
h = a.sign("GET", "/code", b.hotkey)
print("signature verified:", b.verify(h, "GET", "/code") == a.hotkey)
for name, args in (("wrong path", (h, "GET", "/x")), ("replay", (h, "GET", "/code"))):
    try: b.verify(*args); print(name, "ACCEPTED (bad)")
    except Exception as e: print(name, "rejected:", type(e).__name__)
blk = a.block(); print("live block", blk, "time", a.block_time(blk)); print("peers", [(p.uid, p.port, p.validator) for p in a.peers()][:4])
print("commitment read:", a.commitment(a.peers()[0].hotkey))
import inspect
from quarry.chain import PREFIX
print(bt.SetChannelCommitment(netuid=738, data=PREFIX + "0"*64))
PYEOF
