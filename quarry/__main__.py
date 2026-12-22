"""quarry command line. `python -m quarry --help`"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = '''"""{name}: a subnet where miners submit code. Fill in draw() and grade()."""
import random

from quarry import redteam
from quarry.kit import Arena


class Task:
    # The program every miner must beat to earn anything.
    baseline = "function extract(x) {{ return null }}"

    def draw(self, seed: str) -> list[dict]:
        """Hidden test cases. Derive everything from `seed` so validators agree."""
        rng = random.Random(seed)
        return [{{"input": {{"n": n}}, "want": n * 2}} for n in (rng.randrange(1000) for _ in range(60))]

    def grade(self, case: dict, output: object) -> dict[str, float]:
        """1 for right, 0 for an honest blank, negative for wrong."""
        return {{"answer": 1.0 if output == case["want"] else 0.0 if output is None else -0.25}}


if __name__ == "__main__":
    honest = {{"example": "function extract(x) {{ return x.n * 2 }}"}}
    result = redteam.run(Arena(Task()), honest, "local-seed")
    for r in result["rows"]:
        print(f"{{r['label']:14}} score {{r['score']:.2f}}  weight {{r['weight']:.2f}}  {{r['status']}}")
    print("captured by attackers:", result["captured"])
    assert result["captured"] == 0, "an attacker got paid: tighten grade()"
'''


def table(rows):
    print(f"{'miner':15}{'score':>7}{'uplift':>8}{'weight':>8}  verdict")
    for r in rows:
        print(f"{r['label'][:14]:15}{r['score']:7.3f}{r['uplift']:8.3f}{r['weight']:8.3f}  {r['status']}{'  ' + r['reason'] if r['reason'] else ''}")


def honest_miners() -> dict[str, str]:
    return {n: (ROOT / "miners" / f"{n}.js").read_text(encoding="utf-8") for n in ("scout", "assayer")}


def cmd_new(a):
    d = Path(a.name)
    if d.exists():
        sys.exit(f"{d} already exists")
    d.mkdir(parents=True)
    (d / "task.py").write_text(TEMPLATE.format(name=d.name), encoding="utf-8")
    print(f"Created {d / 'task.py'}. Run it to red-team your scoring: python {d / 'task.py'}")


def cmd_score(a):
    from .extraction import ExtractionTask
    from .kit import Arena
    t = ExtractionTask(log=print)
    arena, cases = Arena(t), t.draw(a.seed)
    for name, src in (("baseline", t.baseline), (Path(a.file).stem, Path(a.file).read_text(encoding="utf-8"))):
        g, _, errors, _ = arena.evaluate(src, cases)
        cells = arena.means(g)
        print(f"{name:12} {sum(cells.values()) / len(cells):.3f}  " + "  ".join(f"{k} {v:.2f}" for k, v in cells.items()), errors or "")


def cmd_attack(a):
    from . import redteam
    from .extraction import ExtractionTask
    from .kit import Arena
    t = ExtractionTask(log=print)
    honest = honest_miners() if not a.file else {Path(a.file).stem: Path(a.file).read_text(encoding="utf-8")}
    r = redteam.run(Arena(t), honest, a.seed)
    table(r["rows"])
    print(f"\nEmission captured by attackers: {r['captured']:.1%}")
    sys.exit(1 if r["captured"] > 0 else 0)


def cmd_round(a):
    """A full local round on pages picked by the newest drand beacon. Feeds the web app."""
    from . import redteam
    from .chain import drand, drand_round_after
    from .extraction import ExtractionTask
    from .kit import Arena
    beacon = a.beacon or drand_round_after(time.time(), delay=-30)
    seed = drand(beacon)
    print(f"drand round {beacon}: {seed[:16]}…")
    t = ExtractionTask(log=print)
    cases, arena = t.draw(seed), Arena(t)
    old = t.draw(a.previous) if a.previous else None
    r = redteam.run(arena, honest_miners(), seed, old_cases=old, cases=cases)
    best = next((x["label"] for x in r["rows"] if x["weight"] > 0), None)
    samples = []
    if best:
        g, outs, _, _ = arena.evaluate(honest_miners()[best], cases)
        for c, o, gg in zip(cases, outs, g):
            if len(gg) >= 2:
                samples.append({"url": c["url"], "kind": c["kind"], "mutated": bool(c.get("mutated")), "want": c["answer"],
                                "got": o if isinstance(o, dict) else {}, "credit": {k.split(".")[1]: v for k, v in gg.items()}})
    out = {**r, "drand_round": beacon, "ran_at": int(time.time()), "network": "local", "sites": len(cases),
           "mutated": sum(bool(c.get("mutated")) for c in cases), "samples": samples[:24]}
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "round.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    table(r["rows"])
    print(f"\nEmission captured by attackers: {r['captured']:.1%}\nWrote data/round.json")


def cmd_practice(a):
    from .extraction import ExtractionTask
    cs = ExtractionTask(log=print).draw(a.seed)
    pick = [c for k in ("product", "article") for c in [c for c in cs if c["kind"] == k and len(c["page"]["nodes"]) < 2500][:20]]
    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "data" / "practice.json").write_text(json.dumps([{k: v for k, v in c.items() if k != "input"} for c in pick], ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {len(pick)} practice pages")


def _chain(a):
    from .chain import BittensorChain
    return BittensorChain(a.network, a.netuid, a.wallet)


def cmd_miner(a):
    from .miner import Miner
    m = Miner(_chain(a), Path(a.file).read_text(encoding="utf-8"))
    m.ensure_commitment()
    m.serve(port=a.port, public_ip=a.public_ip)
    print(f"serving on port {a.port}; code unlocks at block {m.due()}")
    while True:
        time.sleep(3600)


def cmd_validator(a):
    from .extraction import ExtractionTask
    from .validator import Validator
    Validator(_chain(a), ExtractionTask(log=print), state=ROOT / ".cache" / f"{a.network}-{a.netuid}" / "state.json").forever()


def cmd_doctor(a):
    """What stands between this machine and a live subnet."""
    import platform
    print(f"platform      {platform.system()}" + ("  (mining and validating need Linux or macOS; use WSL)" if platform.system() == "Windows" else ""))
    try:
        import bittensor as bt
    except ImportError:
        sys.exit("bittensor     not installed: pip install 'quarry[chain]'")
    sub = bt.Subtensor(a.network)
    cost = sub.read("subnet_registration_cost")
    print(f"bittensor     {bt.__version__}\nnetwork       {a.network}, block {sub.block}\nsubnet cost   {cost}")
    if a.wallet:
        try:
            bal = sub.balances.get(bt.Wallet(a.wallet))
            print(f"balance       {bal}\nready         {'yes' if bal.tao > cost.tao else 'no: ask for test TAO in the Bittensor Discord'}")
        except Exception as exc:
            print(f"wallet        could not be read: {exc}")


def cmd_serve(a):
    import uvicorn
    uvicorn.run("quarry.server:api", host=a.host, port=a.port, log_level="warning")


def main():
    p = argparse.ArgumentParser(prog="quarry", description="An open market for web data extractors.")
    s = p.add_subparsers(required=True)

    def add(name, fn, help_):
        q = s.add_parser(name, help=help_)
        q.set_defaults(fn=fn)
        return q

    add("new", cmd_new, "scaffold a new code-submission subnet from the kit").add_argument("name")
    q = add("score", cmd_score, "grade an extractor on real pages"); q.add_argument("file"); q.add_argument("--seed", default="practice")
    q = add("attack", cmd_attack, "red-team the scoring; exits 1 if any attacker is paid"); q.add_argument("file", nargs="?"); q.add_argument("--seed", default="practice")
    q = add("round", cmd_round, "run a full local round seeded by drand"); q.add_argument("--beacon", type=int); q.add_argument("--previous", default="practice")
    add("practice", cmd_practice, "build the practice pages for the web editor").add_argument("--seed", default="practice")
    q = add("serve", cmd_serve, "start the web app and API"); q.add_argument("--host", default="127.0.0.1"); q.add_argument("--port", type=int, default=8000)
    for name, fn, h in (("miner", cmd_miner, "commit and serve an extractor"), ("validator", cmd_validator, "score miners and set weights"), ("doctor", cmd_doctor, "check readiness for testnet")):
        q = add(name, fn, h)
        q.add_argument("--network", default="test"); q.add_argument("--wallet", required=name != "doctor")
        if name != "doctor":
            q.add_argument("--netuid", type=int, required=True)
        if name == "miner":
            q.add_argument("file"); q.add_argument("--port", type=int, default=8091); q.add_argument("--public-ip")
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
