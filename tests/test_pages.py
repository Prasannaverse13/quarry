import json
import random

import pytest

from helpers import product_html
from quarry import pages


def test_answers_are_stripped():
    c = pages.case("u", product_html("Blue Lamp", "42.50", "Acme"))
    blob = json.dumps(c["page"])
    for leak in ("ld+json", "itemprop", "og:title", "content", "itemtype"):
        assert leak not in blob
    assert c["answer"] == {"name": "Blue Lamp", "price": "42.50", "brand": "Acme"}


def test_invisible_labels_are_dropped():
    html = product_html("Blue Lamp", "42.50", "Acme").replace('<div class="brand">Acme</div>', "")
    assert "brand" not in pages.case("u", html)["answer"]


def test_ambiguous_pages_are_skipped():
    other = '<script type="application/ld+json">{"@type":"Product","name":"Something Else"}</script>'
    assert pages.case("u", product_html("Blue Lamp", "42.50", "Acme", other)) is None


def test_counterfactual_changes_page_and_key_together():
    a, b = (pages.case("u", product_html(*x)) for x in (("Blue Lamp", "42.50", "Acme"), ("Red Chair", "10.00", "Bolt")))
    m = pages.counterfactual(a, b, random.Random(1))
    assert m["answer"]["name"] == "Red Chair" and m["answer"]["price"] != "42.50"
    blob = json.dumps(m["page"])
    assert "Blue Lamp" not in blob and "42.50" not in blob and m["answer"]["price"] in blob
    assert "Blue Lamp" in json.dumps(a["page"])     # the original is untouched


@pytest.mark.parametrize("s,v", [("$1,299.00", 1299), ("1.299,00 €", 1299), ("1 299 kr", 1299), ("42,5", 42.5), ("1.299", 1299), ("0.99", 0.99), ("free", None)])
def test_money(s, v):
    assert pages.money(s) == v


def test_grading():
    g = pages.grade_field
    assert g("name", " blue  LAMP ", "Blue Lamp") == 1
    assert g("name", None, "Blue Lamp") == 0 == g("name", "  ", "Blue Lamp")
    assert g("name", "Green Sofa", "Blue Lamp") == -0.25
    assert g("price", "€42,50", "42.5") == 1 and g("price", "42.51", "42.5") == -0.25
    assert g("name", {"a": 1}, "x") == 0 == g("name", True, "x")
