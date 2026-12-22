"""The validator: draw hidden pages, collect code, run it, and put the weights on chain."""
from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

import httpx

from . import corpus
from .chain import ROUND_BLOCKS, drand, drand_round_after
from .kit import MAX_SOURCE, Arena, Submission

BURN_UID = 0        # the subnet owner's slot; emission sent here is destroyed by the chain


class Validator:
    def __init__(self, chain, task, *, round_blocks: int = ROUND_BLOCKS, state: Path | None = None,
                 seed_fn=drand, log=print):
        self.chain, self.arena, self.round_blocks = chain, Arena(task), round_blocks
        self.seed_fn, self.log = seed_fn, log
        self.state = state or corpus.CACHE / "validator-state.json"
        self.history = [Submission(**h) for h in json.loads(self.state.read_text())] if self.state.exists() else []

    def _fetch(self, p) -> str | None:
        """Miners are strangers: fixed path, no redirects, short timeout, hard size cap."""
        try:
            with httpx.stream("GET", f"http://{p.ip}:{p.port}/code", headers=self.chain.sign("GET", "/code", p.hotkey),
                              timeout=8, follow_redirects=False) as r:
                body = b""
                for chunk in r.iter_bytes():
                    body += chunk
                    if len(body) > MAX_SOURCE * 2:
                        return None
                src = json.loads(body).get("source") if r.status_code == 200 else None
                return src if isinstance(src, str) else None
        except (httpx.HTTPError, ValueError, AttributeError) as exc:
            self.log(f"uid {p.uid}: {type(exc).__name__}")
            return None

    def collect(self) -> list[Submission]:
        me = self.chain.hotkey
        peers = [p for p in self.chain.peers() if p.port and p.hotkey != me]

        def one(p):
            c = self.chain.commitment(p.hotkey)
            src = self._fetch(p) if c else None
            return Submission(p.uid, src, c[1], c[0], p.hotkey) if src else None

        with ThreadPoolExecutor(8) as ex:
            return [s for s in ex.map(one, peers) if s]

    def run_round(self, boundary: int) -> dict:
        beacon = drand_round_after(self.chain.block_time(boundary))
        seed = self.seed_fn(beacon)
        self.log(f"round at block {boundary}: drand {beacon}")
        subs = self.collect()
        result = self.arena.round(seed, boundary, subs, history=self.history)
        weights = {r.uid: r.weight for r in result["reports"] if r.weight > 0} or {BURN_UID: 1.0}
        self.chain.set_weights(weights)
        known = {(h.hotkey, h.commitment) for h in self.history}
        self.history += [s for s in subs if (s.hotkey, s.commitment) not in known]
        self.state.parent.mkdir(parents=True, exist_ok=True)
        self.state.write_text(json.dumps([asdict(h) for h in self.history]))
        out = {**result, "reports": [asdict(r) for r in result["reports"]], "boundary": boundary, "drand_round": beacon,
               "weights": weights, "finished": time.time()}
        (self.state.parent / f"round-{boundary}.json").write_text(json.dumps(out))
        for r in result["reports"]:
            self.log(f"  uid {r.uid:<4} score {r.score:.3f} weight {r.weight:.3f} {r.status} {r.reason}")
        return out

    def forever(self):
        done = -1
        while True:
            try:
                b = self.chain.block() // self.round_blocks * self.round_blocks
                if b > done and time.time() > self.chain.block_time(b) + 45:
                    self.run_round(b)
                    done = b
            except Exception as exc:  # one bad round must not take the validator offline
                self.log(f"round failed, will retry: {type(exc).__name__}: {exc}")
            time.sleep(12)
