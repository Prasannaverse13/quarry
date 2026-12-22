"""Synthetic pages for fast, offline tests. Real pages are used by `quarry round`."""
import json
import random

from quarry import pages
from quarry.extraction import ExtractionTask

A = "amber brass cobalt delta ember flint garnet hazel indigo jade kelp lunar maple noble onyx pearl quartz raven slate topaz".split()
B = "lamp chair kettle satchel jacket clock mirror basket candle bottle".split()


def product_html(name, price, brand, extra="", banner=False):
    ld = {"@type": "Product", "name": name, "brand": {"name": brand}, "offers": {"price": price}}
    # Two layouts: a struck-out old price, or a "$50" shipping banner above the product.
    top = "<p>Free shipping over $50</p>" if banner else ""
    old = "" if banner else '<del class="old-price">$999.00</del>'
    return f"""<html><head><title>{name} | Shop</title><meta property="og:title" content="{name}">
<script type="application/ld+json">{json.dumps(ld)}</script></head><body><nav><a href="/">Home</a><a href="/s">Sale</a></nav>{top}
<main itemscope itemtype="Product"><h1 class="product-title" itemprop="name">{name}</h1><div class="brand">{brand}</div>
<p>{old} <span class="price" itemprop="price" content="{price}">${price}</span></p>
<p>Great thing.</p><ul><li>One</li><li>Two</li><li>Three</li></ul>{extra}</main><footer><p>Contact</p><p>Terms</p></footer></body></html>"""


def cases(n=40, seed="s", mutate=True):
    rng = random.Random(seed)
    out = []
    for i in range(n):
        nm = f"{rng.choice(A)} {rng.choice(A)} {rng.choice(B)} {i}".title()
        out.append(pages.case(f"https://{i}.example/p", product_html(nm, f"{rng.randint(5, 400)}.{rng.randint(10, 99)}", rng.choice(A).title() + " Co", banner=i % 2 == 0)))
    if mutate:
        out = [(pages.counterfactual(c, out[(i + 1) % n], rng) or c) if i % 3 == 0 else c for i, c in enumerate(out)]
    return [{**c, "input": c["page"]} for c in out]


class OfflineTask(ExtractionTask):
    def draw(self, seed):
        return cases(seed=seed)
