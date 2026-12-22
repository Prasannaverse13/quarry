"""Draw a round's hidden pages from Common Crawl, addressed only by a random seed.

Nobody chooses the pages. The seed is a drand beacon published after miners
commit, so every validator derives the same byte ranges and nobody can prepare.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import random
import re
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

import httpx

from . import pages

CC = "https://data.commoncrawl.org/"
DEFAULT_CRAWL = "CC-MAIN-2026-51"
CACHE = Path(__file__).resolve().parent.parent / ".cache"
UA = {"User-Agent": "quarry-subnet/0.1"}
_GZ = b"\x1f\x8b\x08"


def _get(url: str, headers: dict | None = None, timeout: float = 60) -> bytes:
    last: Exception | None = None
    for i in range(4):
        try:
            r = httpx.get(url, headers={**UA, **(headers or {})}, timeout=timeout)
            if r.status_code == 416:      # window starts past the end of the file: same for everyone
                return b""
            r.raise_for_status()
            return r.content
        except httpx.HTTPError as exc:
            last = exc
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"could not fetch {url}: {last}")


def warc_paths(crawl: str) -> list[str]:
    f = CACHE / f"{crawl}.paths.gz"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(_get(f"{CC}crawl-data/{crawl}/warc.paths.gz"))
    return gzip.decompress(f.read_bytes()).decode().split()


def _records(buf: bytes):
    """Yield WARC records from an arbitrary byte window, resynchronising on gzip headers."""
    i = buf.find(_GZ)
    while i >= 0:
        d = zlib.decompressobj(31)
        try:
            rec = d.decompress(buf[i:i + 4_000_000], 4_000_000)
        except zlib.error:
            i = buf.find(_GZ, i + 1)
            continue
        if not d.eof or not rec.startswith(b"WARC/"):
            i = buf.find(_GZ, i + 1)
            continue
        yield rec
        i = buf.find(_GZ, min(i + 4_000_000, len(buf)) - len(d.unused_data))


def slice_cases(path: str, offset: int, size: int) -> tuple[int, list[dict]]:
    buf = _get(CC + path, {"Range": f"bytes={offset}-{offset + size - 1}"}, 120)
    seen, out = 0, []
    for rec in _records(buf):
        if b"WARC-Type: response" not in rec[:500]:
            continue
        seen += 1
        if b"ld+json" not in rec:
            continue
        m = re.search(rb"WARC-Target-URI: (\S+)", rec)
        parts = rec.split(b"\r\n\r\n", 2)
        if not m or len(parts) < 3:
            continue
        cs = re.search(rb"charset=[\"']?([\w-]+)", rec[:6000], re.I)
        try:
            raw = parts[2].decode(cs[1].decode() if cs else "utf-8", "replace")
        except LookupError:
            raw = parts[2].decode("utf-8", "replace")
        c = pages.case(m[1].decode("utf-8", "replace"), raw)
        if c:
            out.append(c)
    return seen, out


def draw(seed: str, *, slices: int = 16, size: int = 8_000_000, per_kind: int = 60,
         crawl: str = DEFAULT_CRAWL, mutate: float = 0.35, workers: int = 8, log=lambda *_: None) -> list[dict]:
    """Deterministically derive the graded cases for `seed`."""
    key = hashlib.sha256(f"{seed}|{slices}|{size}|{per_kind}|{crawl}|{mutate}|v3".encode()).hexdigest()[:20]
    f = CACHE / f"round-{key}.json.gz"
    if f.exists():
        return json.loads(gzip.decompress(f.read_bytes()))
    rng = random.Random(seed)
    paths = warc_paths(crawl)
    jobs = [(rng.choice(paths), rng.randrange(0, 700_000_000), size) for _ in range(slices)]

    # A slice that cannot be fetched aborts the round. Skipping it would leave this
    # validator grading different pages from its peers.
    with ThreadPoolExecutor(workers) as ex:
        got = list(ex.map(lambda j: slice_cases(*j), jobs))
    pool: dict[str, list] = {"product": [], "article": []}
    hosts = set()
    for _, cs in got:
        for c in cs:
            h = urlparse(c["url"]).netloc
            if h in hosts:          # one page per site: breadth beats a big template
                continue
            hosts.add(h)
            pool[c["kind"]].append(c)
    cases = []
    for kind, cs in pool.items():
        cs.sort(key=lambda c: hashlib.sha256((seed + c["url"]).encode()).hexdigest())
        cs = cs[:per_kind]
        for i, c in enumerate(cs):
            if len(cs) > 1 and rng.random() < mutate:
                c = pages.counterfactual(c, cs[(i + 1) % len(cs)], rng) or c
            cases.append(c)
    log(f"{sum(n for n, _ in got)} pages scanned, {len(cases)} graded cases")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(gzip.compress(json.dumps(cases, ensure_ascii=False).encode()))
    return cases
