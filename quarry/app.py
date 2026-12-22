"""The product: ask for data, get a table, with a source for every cell."""
from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Iterator

from . import fetch, pages, sandbox, services

ROOT = Path(__file__).resolve().parent.parent
MAX_PAGES = 8


def champion() -> dict:
    """The current best extractor: the top paid miner of the latest round."""
    f = ROOT / "data" / "round.json"
    name = "assayer"
    if f.exists():
        rows = json.loads(f.read_text(encoding="utf-8"))["rows"]
        name = next((r["label"] for r in rows if r["weight"] > 0 and (ROOT / "miners" / f"{r['label']}.js").exists()), name)
    return {"name": name, "source": (ROOT / "miners" / f"{name}.js").read_text(encoding="utf-8")}


def _text(view: dict, limit: int = 14_000) -> str:
    return (view["title"] + "\n" + "\n".join(n[3] for n in view["nodes"] if n[3]))[:limit]


def _on_page(field: str, value: object, view: dict) -> bool:
    return isinstance(value, (str, int, float)) and pages._on_page(field, str(value), pages.visible(view["nodes"], view["title"]), view["nodes"])


def run(kind: str, query: str = "", urls: list[str] | None = None) -> Iterator[dict]:
    """Yield progress events, then rows, then a receipt."""
    t0, used = time.time(), set()
    fields = list(pages.FIELDS[kind])
    urls = [u.strip() for u in (urls or []) if u.strip()][:MAX_PAGES]
    if not urls:
        if not services.enabled("desearch"):
            yield {"type": "error", "message": "Searching by topic needs a Desearch key. Paste page links instead, or add the key to .env."}
            return
        yield {"type": "step", "id": "desearch", "state": "run"}
        try:
            urls = [r["url"] for r in services.desearch(query, MAX_PAGES)]
        except services.ServiceError as exc:
            services.report("desearch", str(exc))
            yield {"type": "error", "message": str(exc)}
            return
        used.add("desearch"); services.report("desearch")
        yield {"type": "step", "id": "desearch", "state": "done", "note": f"{len(urls)} pages found"}

    best = champion()
    yield {"type": "step", "id": "quarry", "state": "run", "note": best["name"]}

    def mine(i: int) -> dict:
        row = {"i": i, "url": urls[i], "cells": {}}
        try:
            row["url"], raw = fetch.page(urls[i])
            view = pages.view(raw)
        except fetch.FetchError as exc:
            return {**row, "error": str(exc)}
        except Exception:  # lxml raises several types on hopeless markup
            return {**row, "error": "the page could not be read"}
        t = time.perf_counter()
        r = sandbox.run(best["source"], {"kind": kind, **view})
        got = r.value if r.ok and isinstance(r.value, dict) else {}
        row["ms"] = round((time.perf_counter() - t) * 1000)
        for f in fields:
            v = got.get(f)
            if isinstance(v, (str, int, float)) and str(v).strip():
                row["cells"][f] = {"value": str(v).strip()[:500], "by": "quarry"}
        return {**row, "sha256": hashlib.sha256(raw.encode()).hexdigest(), "_view": view, "_raw": raw}

    rows: list[dict] = []
    with ThreadPoolExecutor(4) as ex:
        for row in ex.map(mine, range(len(urls))):
            rows.append(row)
            yield {"type": "row", "row": _public(row)}
    good = [r for r in rows if "error" not in r]
    yield {"type": "step", "id": "quarry", "state": "done", "note": f"{len(good)} of {len(rows)} pages read"}

    gaps = [(r, [f for f in fields if f not in r["cells"]]) for r in good]
    gaps = [(r, g) for r, g in gaps if g]
    if gaps and services.enabled("chutes"):
        yield {"type": "step", "id": "chutes", "state": "run"}
        n, fail = 0, ""
        for r, g in gaps:
            try:
                out = services.chutes_fill(kind, g, _text(r["_view"]))
            except services.ServiceError as exc:
                fail = str(exc); services.report("chutes", fail); break
            used.add("chutes"); services.report("chutes")
            for f in g:
                if _on_page(f, out.get(f), r["_view"]):       # a model may only quote the page, never invent
                    r["cells"][f] = {"value": str(out[f])[:500], "by": "chutes"}; n += 1
            yield {"type": "row", "row": _public(r)}
        yield {"type": "step", "id": "chutes", "state": "fail" if fail else "done", "note": fail or f"{n} gaps filled"}

    if good and services.enabled("engy"):
        yield {"type": "step", "id": "engy", "state": "run"}
        ok = bad = 0
        fail = ""
        for r in good:
            if not r["cells"]:
                continue
            try:
                verdict = services.engy_check(kind, {k: c["value"] for k, c in r["cells"].items()}, _text(r["_view"]))
            except services.ServiceError as exc:
                fail = str(exc); services.report("engy", fail); break
            used.add("engy"); services.report("engy")
            for f, c in r["cells"].items():
                if isinstance(verdict.get(f), bool):
                    c["checked"] = verdict[f]; ok += verdict[f]; bad += not verdict[f]
            yield {"type": "row", "row": _public(r)}
        yield {"type": "step", "id": "engy", "state": "fail" if fail else "done", "note": fail or f"{ok} confirmed, {bad} disputed"}

    receipt = {"kind": kind, "query": query, "extractor": best["name"], "extractor_sha256": hashlib.sha256(best["source"].encode()).hexdigest(),
               "rows": [_public(r) for r in rows]}
    yield {"type": "step", "id": "blockmachine", "state": "run"}
    try:
        receipt["anchor"] = services.anchor(); used.add("blockmachine"); services.report("blockmachine")
        yield {"type": "step", "id": "blockmachine", "state": "done", "note": f"block {receipt['anchor']['block']:,}"}
    except services.ServiceError as exc:
        services.report("blockmachine", str(exc))
        yield {"type": "step", "id": "blockmachine", "state": "fail", "note": str(exc)}
    receipt["sha256"] = hashlib.sha256(json.dumps(receipt, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if good and services.enabled("hippius"):
        yield {"type": "step", "id": "hippius", "state": "run"}
        try:
            bundle = {**receipt, "pages": {r["sha256"]: r["_raw"] for r in good}}
            receipt["stored"] = services.hippius_put(f"{receipt['sha256']}.json", json.dumps(bundle, ensure_ascii=False).encode())
            used.add("hippius"); services.report("hippius")
            yield {"type": "step", "id": "hippius", "state": "done", "note": "evidence stored"}
        except services.ServiceError as exc:
            services.report("hippius", str(exc))
            yield {"type": "step", "id": "hippius", "state": "fail", "note": str(exc)}
    yield {"type": "done", "receipt": receipt, "subnets": sorted(used), "seconds": round(time.time() - t0, 1)}


def _public(r: dict) -> dict:
    return {k: v for k, v in r.items() if not k.startswith("_")}
