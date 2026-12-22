"""Turn a raw HTML page into (what the miner sees, the hidden answer key)."""
from __future__ import annotations

import html as _html
import json
import random
import re
import unicodedata

from lxml import etree
from lxml import html as LH

FIELDS = {"product": ("name", "price", "brand"), "article": ("headline", "author")}
KINDS = {"Product": "product", "Article": "article", "NewsArticle": "article", "BlogPosting": "article"}
DROP = ("script", "style", "noscript", "template", "svg", "iframe", "meta", "link", "head", "object")
KEEP_ATTR = {"id", "class", "title", "alt", "href", "datetime", "role", "aria-label", "rel", "type", "name"}
MAX_NODES = 5000
_LD = re.compile(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", re.S | re.I)


def norm(s: object) -> str:
    s = _html.unescape(re.sub(r"<[^>]+>", " ", str(s)))
    s = unicodedata.normalize("NFKC", s).casefold()
    return " ".join(re.sub(r"[\W_]+", " ", s).split())


def money(s: object) -> float | None:
    """Parse '1.299,00 €', '$1,299.00', '1 299' -> 1299.0"""
    m = re.search(r"\d[\d.,\s\u00a0']*", str(s))
    if not m:
        return None
    t = re.sub(r"[\s\u00a0']", "", m.group()).strip(".,")
    if "," in t and "." in t:
        t = t.replace(",", "") if t.rfind(".") > t.rfind(",") else t.replace(".", "").replace(",", ".")
    elif "," in t or "." in t:
        sep = "," if "," in t else "."
        head, tail = t.rsplit(sep, 1)
        t = (head.replace(sep, "") + "." + tail) if len(tail) != 3 else t.replace(sep, "")
    try:
        return round(float(t), 2)
    except ValueError:
        return None


def _flat(o):
    if isinstance(o, list):
        for x in o:
            yield from _flat(x)
    elif isinstance(o, dict):
        yield o
        for v in o.values():
            yield from _flat(v)


def _one(v):
    if isinstance(v, list):
        v = v[0] if v else None
    if isinstance(v, dict):
        v = v.get("name")
    return _html.unescape(str(v)).strip() if v not in (None, "") else None


def labels(raw: str) -> tuple[str, dict] | None:
    """Read the publisher's own JSON-LD. Pages describing several items are ambiguous and skipped."""
    found: dict[str, dict] = {}
    for block in _LD.findall(raw):
        try:
            data = json.loads(block.strip(), strict=False)
        except (ValueError, RecursionError):
            continue
        for d in _flat(data):
            t = d.get("@type")
            t = t[0] if isinstance(t, list) and t else t
            kind = KINDS.get(t) if isinstance(t, str) else None
            if not kind:
                continue
            if kind == "product":
                offer = d.get("offers")
                offer = offer[0] if isinstance(offer, list) and offer else offer
                offer = offer if isinstance(offer, dict) else {}
                got = {"name": _one(d.get("name")), "brand": _one(d.get("brand")),
                       "price": _one(offer.get("price") or offer.get("lowPrice"))}
                key = got["name"]
            else:
                got = {"headline": _one(d.get("headline")), "author": _one(d.get("author"))}
                key = got["headline"]
            if not key:
                continue
            if kind in found and norm(found[kind]["_key"]) != norm(key):
                return None
            found.setdefault(kind, {**got, "_key": key})
    if len(found) != 1:
        return None
    kind, got = found.popitem()
    got.pop("_key")
    return kind, {k: v for k, v in got.items() if v}


def parse(raw: str):
    raw = re.sub(r"^\s*<\?xml[^>]*\?>", "", raw)
    return LH.document_fromstring(raw, parser=LH.HTMLParser(encoding=None, recover=True, huge_tree=False))


def strip(root) -> str:
    """Remove every machine-readable answer, in place. Returns the <title> text, which stays."""
    title = " ".join((root.findtext(".//title") or "").split())[:400]
    etree.strip_elements(root, *DROP, etree.Comment, etree.ProcessingInstruction, with_tail=False)
    for el in root.iter():
        for k in list(el.attrib):
            v = el.attrib[k]
            if not (k in KEEP_ATTR or k.startswith("data-")) or len(v) > 300 or v.lstrip()[:1] in "{[":
                del el.attrib[k]
    return title


def to_nodes(root) -> list:
    out: list = []

    def walk(el, parent):
        if len(out) >= MAX_NODES or not isinstance(el.tag, str):
            return
        me = len(out)
        own = [el.text or ""] + [(c.tail or "") for c in el]
        text = " ".join(" ".join(own).split())[:2000]
        out.append([parent, el.tag.lower(), dict(el.attrib), text])
        for c in el:
            walk(c, me)

    body = root.find("body")
    try:
        walk(body if body is not None else root, -1)
    except RecursionError:
        pass
    return out


def visible(nodes: list, title: str) -> str:
    return " " + norm(" ".join([title] + [n[3] for n in nodes])) + " "


def view(raw: str) -> dict:
    """What an extractor receives for a live page (no answer key)."""
    root = parse(raw)
    title = strip(root)
    return {"title": title, "nodes": to_nodes(root)}


def _on_page(field: str, value: str, vis: str, nodes: list) -> bool:
    if field == "price":
        want = money(value)
        return bool(want) and any(money(m) == want for n in nodes for m in re.findall(r"\d[\d.,\u00a0' ]*", n[3]))
    return bool(norm(value)) and f" {norm(value)} " in vis


def case(url: str, raw: str) -> dict | None:
    """Build one graded test case, or None if the page has no trustworthy key."""
    lab = labels(raw)
    if not lab:
        return None
    kind, answer = lab
    try:
        v = view(raw)
    except (etree.LxmlError, ValueError):
        return None
    if len(v["nodes"]) < 15:
        return None
    vis = visible(v["nodes"], v["title"])
    answer = {k: a for k, a in answer.items() if _on_page(k, a, vis, v["nodes"])}
    if not answer or FIELDS[kind][0] not in answer:
        return None
    return {"url": url, "kind": kind, "page": {"kind": kind, **v}, "answer": answer}


def counterfactual(c: dict, donor: dict, rng: random.Random) -> dict | None:
    """Edit the page so its true answer changes. Memorised answers become wrong answers."""
    main = FIELDS[c["kind"]][0]
    old, new = c["answer"][main], donor["answer"][main]
    if c["kind"] == "product" and "price" in c["answer"]:
        old_p = c["answer"]["price"]
        new_p = f"{rng.randint(11, 989)}.{rng.randint(10, 99)}"
    else:
        old_p = new_p = None
    hits = 0
    pat = re.compile(r"\s+".join(map(re.escape, old.split())), re.I)

    def fix(s: str) -> str:
        nonlocal hits
        s, n = pat.subn(lambda _: new, s)
        hits += n
        if old_p:
            want = money(old_p)
            s = re.sub(r"\d[\d.,]*\d|\d", lambda m: new_p if money(m.group()) == want else m.group(), s)
        return s

    nodes = [[p, t, {k: (fix(v) if k in ("title", "alt", "aria-label") else v) for k, v in a.items() if not k.startswith("data-")}, fix(x)]
             for p, t, a, x in c["page"]["nodes"]]
    title = fix(c["page"]["title"])
    if not hits:
        return None
    answer = {**c["answer"], main: new, **({"price": new_p} if old_p else {})}
    vis = visible(nodes, title)
    answer = {k: a for k, a in answer.items() if _on_page(k, a, vis, nodes)}
    if main not in answer:
        return None
    return {**c, "page": {**c["page"], "title": title, "nodes": nodes}, "answer": answer, "mutated": True}


def _f1(a: str, b: str) -> float:
    x, y = a.split(), b.split()
    rest, common = list(y), 0
    for t in x:
        if t in rest:
            rest.remove(t); common += 1
    return 2 * common / (len(x) + len(y)) if common else 0.0


def grade_field(field: str, got: object, want: str) -> float:
    """1 correct, partial for near-exact text, 0 for an honest blank, -0.25 for a wrong answer."""
    if got is None or not isinstance(got, (str, int, float)) or isinstance(got, bool) or str(got).strip() == "":
        return 0.0
    if field == "price":
        a, b = money(got), money(want)
        return 1.0 if a is not None and a == b else -0.25
    a, b = norm(str(got)[:2000]), norm(want)
    if a == b:
        return 1.0
    f = _f1(a, b)
    return f if f >= 0.8 else -0.25
