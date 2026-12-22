"""quarry.kit: everything a "miners submit code" subnet needs, with no web extraction in it.

Bring a Task (how to draw cases, how to grade one answer). The kit supplies the
commit check, the sandbox, plagiarism detection, reward weights and a red team.
"""
from __future__ import annotations

import hashlib
import os
import random
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Protocol

from . import sandbox

MAX_SOURCE = 65_536


class Task(Protocol):
    baseline: str                                       # source every miner must beat

    def draw(self, seed: str) -> list[dict]: ...        # each case needs an "input" key
    def grade(self, case: dict, output: object) -> dict[str, float]: ...   # cell -> credit


@dataclass
class Submission:
    uid: int
    source: str
    commitment: str          # sha256 published on chain before the seed existed
    block: int               # block the commitment landed in
    hotkey: str = ""
    label: str = ""


@dataclass
class Report:
    uid: int
    label: str
    score: float = 0.0
    uplift: float = 0.0
    weight: float = 0.0
    status: str = "ok"       # ok, below-baseline, copy, bad-commit, late-commit, rejected
    copy_of: int | None = None
    reason: str = ""
    errors: dict[str, int] = field(default_factory=dict)
    cells: dict[str, float] = field(default_factory=dict)
    fuel: int = 0


def fingerprint(source: str, hotkey: str = "") -> str:
    """Binding the hotkey stops a rival from republishing someone else's hash."""
    return hashlib.sha256(f"quarry1\n{hotkey}\n{source}".encode()).hexdigest()


_JS = re.compile(r"//[^\n]*|/\*.*?\*/|(\"(?:\\.|[^\"\\])*\"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)|([A-Za-z_$][\w$]*)|(\d[\w.]*)|(\S)", re.S)
_KEYWORDS = set("const let var function return if else for of in while do class new this null true false typeof break continue switch case default try catch throw".split())


def shingles(source: str, k: int = 7) -> set[tuple]:
    """Token k-grams with names, comments and spacing erased, so renaming changes nothing."""
    toks = []
    for m in _JS.finditer(source):
        s, ident, num, sym = m.groups()
        if s: toks.append(s[1:-1])
        elif ident: toks.append(ident if ident in _KEYWORDS else "ID")
        elif num: toks.append(num)
        elif sym: toks.append(sym)
    return {tuple(toks[i:i + k]) for i in range(max(1, len(toks) - k + 1))}


def containment(a: set, b: set) -> float:
    """Share of the smaller program found in the larger. Padding cannot dilute it."""
    return len(a & b) / max(1, min(len(a), len(b)))


def _beats(challenger: list[float], original: list[float], margin: float, rng: random.Random, n: int = 400) -> bool:
    """Paired bootstrap: is the challenger better than the original by `margin`, 19 times in 20?"""
    diff = [a - b for a, b in zip(challenger, original)]
    if not diff or sum(diff) / len(diff) <= margin:
        return False
    means = sorted(sum(rng.choices(diff, k=len(diff))) / len(diff) for _ in range(n))
    return means[int(0.05 * n)] > margin


class Arena:
    def __init__(self, task: Task, *, fuel: int = 1_500_000_000, margin: float = 0.01, power: float = 2.0,
                 code_similarity: float = 0.72, mistake_similarity: float = 0.9, workers: int | None = None):
        self.task, self.fuel, self.margin, self.power = task, fuel, margin, power
        self.code_similarity, self.mistake_similarity = code_similarity, mistake_similarity
        self.workers = workers or min(8, max(2, (os.cpu_count() or 4) - 2))

    def evaluate(self, source: str, cases: list[dict]) -> tuple[list[dict[str, float]], list[object], dict[str, int], int]:
        def one(c):
            return sandbox.run(source, c["input"], fuel=self.fuel)

        probe = 10      # a program that fails its first ten cases is not worth a validator's time
        with ThreadPoolExecutor(self.workers) as ex:
            rs = list(ex.map(one, cases[:probe]))
            if len(cases) > probe and not any(r.ok for r in rs):
                rs += [sandbox.Result(False, error=rs[0].error, detail="skipped after ten failures")] * (len(cases) - probe)
            else:
                rs += list(ex.map(one, cases[probe:]))
        grades, outs, errors, fuel = [], [], {}, 0
        for c, r in zip(cases, rs):
            if not r.ok:
                errors[r.error] = errors.get(r.error, 0) + 1
            outs.append(r.value if r.ok else None)
            grades.append(self.task.grade(c, r.value if r.ok else None))
            fuel += r.fuel
        return grades, outs, errors, fuel

    @staticmethod
    def means(grades: list[dict[str, float]]) -> dict[str, float]:
        """Average per cell type first, so common fields cannot drown rare hard ones."""
        acc: dict[str, list[float]] = {}
        for g in grades:
            for k, v in g.items():
                acc.setdefault(k, []).append(v)
        return {k: sum(v) / len(v) for k, v in sorted(acc.items())}

    def lineage(self, s: Submission, history: list[Submission]) -> int:
        """First block at which this hotkey showed recognisably the same program.

        Without this, an author who ships an improved v2 would be dated after a rival
        who copied v1, and the author would be the one called a copy.
        """
        code = shingles(s.source)
        own = [h.block for h in history if h.hotkey == s.hotkey and containment(code, shingles(h.source)) >= self.code_similarity]
        return min([s.block, *own])

    def round(self, seed: str, seed_block: int, subs: list[Submission], cases: list[dict] | None = None,
              history: list[Submission] | None = None) -> dict:
        history = history or []
        cases = cases if cases is not None else self.task.draw(seed)
        rng = random.Random(seed)
        base_g, *_ = self.evaluate(self.task.baseline, cases)
        base_cells = self.means(base_g)
        base = sum(base_cells.values()) / max(1, len(base_cells))
        reports: dict[int, Report] = {}
        live: list[tuple[Submission, set, list[float], list[str]]] = []
        cache: dict[str, tuple] = {}

        common = shingles(self.task.baseline)       # snippets everyone starts from are nobody's property
        for s in sorted(subs, key=lambda s: (self.lineage(s, history), s.uid)):
            r = reports[s.uid] = Report(s.uid, s.label or s.hotkey[:8])
            if len(s.source.encode()) > MAX_SOURCE:
                r.status, r.reason = "rejected", f"source is over {MAX_SOURCE // 1024} KB"; continue
            if fingerprint(s.source, s.hotkey) != s.commitment:
                r.status, r.reason = "bad-commit", "code does not match its on-chain hash"; continue
            if s.block >= seed_block:
                r.status, r.reason = "late-commit", "committed after the pages were known"; continue
            h = hashlib.sha256(s.source.encode()).hexdigest()
            if h not in cache:
                cache[h] = self.evaluate(s.source, cases)
            grades, outs, r.errors, r.fuel = cache[h]
            r.cells = self.means(grades)
            r.score = sum(r.cells.values()) / max(1, len(r.cells))
            r.uplift = max(0.0, (r.score - base) / max(1e-9, 1 - base))
            flat = [v for g in grades for v in g.values()]
            wrong = [f"{i}:{k}={str((o or {}).get(k) if isinstance(o, dict) else o)[:200]}"
                     for i, (g, o) in enumerate(zip(grades, outs)) for k, v in g.items() if v < 0]
            code = shingles(s.source) - common
            for prev, pcode, pflat, pwrong in live:
                sim = containment(code, pcode)
                small, big = sorted((set(wrong), set(pwrong)), key=len)
                same = len(small & big) / len(small) if len(small) >= 8 else 0.0
                jac = len(small & big) / max(1, len(small | big))
                if sim < self.code_similarity and not (same >= self.mistake_similarity and jac >= 0.8):
                    continue
                if _beats(flat, pflat, self.margin, rng):
                    continue        # a real improvement on public code is exactly what we pay for
                r.status, r.copy_of = "copy", prev.uid
                r.reason = f"{sim:.0%} of its code is shared" if sim >= self.code_similarity else f"makes {same:.0%} of the same mistakes"
                break
            if r.status == "ok" and r.uplift <= 0:
                r.status, r.reason = "below-baseline", "does not beat the free baseline"
            live.append((s, code, flat, wrong))

        pay = {u: r.uplift ** self.power for u, r in reports.items() if r.status == "ok"}
        total = sum(pay.values())
        for u, v in pay.items():
            reports[u].weight = v / total
        order = sorted(reports.values(), key=lambda r: (-r.weight, -r.score, r.uid))
        return {"seed": seed, "cases": len(cases), "baseline": base, "baseline_cells": base_cells,
                "reports": order, "burn": total == 0}
