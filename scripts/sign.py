"""Test wallet for shots.mjs: signs hex data with a throwaway key. `sign.py` alone prints the address."""
import sys
from pathlib import Path

import sr25519

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from quarry.auth import address_of

pair = sr25519.pair_from_seed(bytes(range(32)))
print("0x" + sr25519.sign(pair, bytes.fromhex(sys.argv[1][2:])).hex() if len(sys.argv) > 1 else address_of(pair[0]))
