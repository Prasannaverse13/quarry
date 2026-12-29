import pytest
from fastapi.testclient import TestClient

from helpers import product_html
from quarry import app, fetch, services


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    for s in services.SUBNETS:
        for k in s["needs"]:
            monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(fetch, "page", lambda u: (u, product_html("Blue Lamp", "42.50", "Acme")))
    monkeypatch.setattr(services, "anchor", lambda: {"block": 7, "hash": "0xab"})


def test_links_work_without_any_key():
    ev = list(app.run("product", urls=["https://a.example"]))
    done = ev[-1]
    cells = done["receipt"]["rows"][0]["cells"]
    assert cells["name"] == {"value": "Blue Lamp", "by": "quarry"} and cells["price"]["value"] == "42.50"
    assert done["subnets"] == ["blockmachine"]       # only what truly ran is credited


def test_topic_without_key_says_so():
    assert "Desearch key" in list(app.run("product", query="lamps"))[-1]["message"]


def test_model_answers_must_be_on_the_page(monkeypatch):
    monkeypatch.setenv("CHUTES_API_KEY", "k")
    monkeypatch.setattr(fetch, "page", lambda u: (u, product_html("Blue Lamp", "42.50", "Acme").replace('class="brand"', "").replace(" | Shop", "")))
    for said, kept in (("Acme", True), ("Invented Inc", False)):
        monkeypatch.setattr(services, "chutes_fill", lambda *a, said=said: {"brand": said})
        cells = list(app.run("product", urls=["https://a.example"]))[-1]["receipt"]["rows"][0]["cells"]
        assert (cells.get("brand", {}).get("by") == "chutes") is kept


def test_engy_marks_disputes(monkeypatch):
    monkeypatch.setenv("ENGY_API_KEY", "k")
    monkeypatch.setattr(services, "engy_check", lambda *a: {"name": True, "price": False})
    cells = list(app.run("product", urls=["https://a.example"]))[-1]["receipt"]["rows"][0]["cells"]
    assert cells["name"]["checked"] is True and cells["price"]["checked"] is False


def test_api_validation(monkeypatch):
    from quarry.server import api, signed_in
    monkeypatch.setitem(api.dependency_overrides, signed_in, lambda: "me")
    c = TestClient(api)
    assert c.post("/api/run", json={"kind": "product"}).status_code == 422
    assert c.post("/api/run", json={"kind": "nope", "query": "x"}).status_code == 422
    assert c.get("/api/miner/assayer").status_code == 200
    assert c.get("/api/miner/..%2F..%2Fpyproject").status_code == 404


def test_private_addresses_are_refused(monkeypatch):
    monkeypatch.undo()
    for u in ("http://127.0.0.1", "http://169.254.169.254/x", "http://[::1]/", "http://10.0.0.1", "file:///etc/passwd", "http://localhost:8000"):
        with pytest.raises(fetch.FetchError):
            fetch.page(u)


def test_status_reports_what_really_happened(monkeypatch):
    monkeypatch.setattr(services, "_last", {})
    monkeypatch.setenv("ENGY_API_KEY", "k")
    get = lambda: {s["id"]: (s["on"], s["works"], s["problem"]) for s in services.status()}
    assert get()["engy"] == (True, None, "")            # a key is not proof
    def broke(*a):
        raise services.ServiceError("engy SN53: the account is out of credit")
    monkeypatch.setattr(services, "engy_check", broke)
    list(app.run("product", urls=["https://a.example"]))
    assert get()["engy"] == (True, False, "the account is out of credit") and get()["blockmachine"] == (True, True, "")
    monkeypatch.setattr(services, "engy_check", lambda *a: {"name": True})
    list(app.run("product", urls=["https://a.example"]))
    assert get()["engy"] == (True, True, "")


def test_desearch_asks_for_a_count_the_api_accepts(monkeypatch):
    sent = {}
    monkeypatch.setenv("DESEARCH_API_KEY", "k")
    monkeypatch.setattr(services, "_call", lambda *a, **kw: sent.update(kw["json"]) or {"results": [{"url": f"https://x.com/{i}"} for i in range(10)]})
    assert len(services.desearch("pens", 8)) == 8 and sent["count"] == 10
