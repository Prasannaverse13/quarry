"""Turn a validator's saved testnet round into data/testnet.json, checked against the chain.

    python scripts/publish_round.py 800 8767440      (Linux, macOS or WSL)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from quarry.chain import BittensorChain  # noqa: E402
from quarry.kit import fingerprint  # noqa: E402

netuid, block = int(sys.argv[1]), int(sys.argv[2])
r = json.loads((ROOT / ".cache" / f"test-{netuid}" / f"round-{block}.json").read_text(encoding="utf-8"))
chain = BittensorChain("test", netuid)
peers = {p.uid: p.hotkey for p in chain.peers()}
miners = []
for x in r["reports"]:
    hotkey = peers[x["uid"]]
    committed, digest = chain.commitment(hotkey)
    name = next((f.stem for f in sorted((ROOT / "miners").glob("*.js"))
                 if fingerprint(f.read_text(encoding="utf-8"), hotkey) == digest), f"uid {x['uid']}")
    miners.append({"uid": x["uid"], "name": name, "hotkey": hotkey, "committed_at": committed, "commitment": digest,
                   **{k: x[k] for k in ("score", "uplift", "weight", "status", "cells")}})
out = {"netuid": netuid, "block": block, "drand_round": r["drand_round"], "seed": r["seed"], "sites": r["cases"],
       "baseline": r["baseline"], "weights": r["weights"], "finished": int(r["finished"]), "miners": miners}
(ROOT / "data" / "testnet.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
