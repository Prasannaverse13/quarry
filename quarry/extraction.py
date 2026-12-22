"""The Quarry subnet's Task: extract structured fields from pages nobody has seen."""
from __future__ import annotations

from pathlib import Path

from . import corpus, pages

ROOT = Path(__file__).resolve().parent.parent


class ExtractionTask:
    baseline = (ROOT / "miners" / "baseline.js").read_text(encoding="utf-8")

    def __init__(self, log=lambda *_: None, **draw_options):
        self.log, self.options = log, draw_options

    def draw(self, seed: str) -> list[dict]:
        return [{**c, "input": c["page"]} for c in corpus.draw(seed, log=self.log, **self.options)]

    def grade(self, case: dict, output: object) -> dict[str, float]:
        out = output if isinstance(output, dict) else {}
        return {f"{case['kind']}.{k}": pages.grade_field(k, out.get(k), want) for k, want in case["answer"].items()}
