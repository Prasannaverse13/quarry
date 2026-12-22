import pytest

from quarry import sandbox

PAGE = {"kind": "product", "title": "T", "nodes": [[-1, "body", {}, ""], [0, "div", {"class": "a b"}, "hi"], [1, "p", {"id": "x"}, "deep"], [0, "p", {}, "last"]]}


def run(body, **kw):
    return sandbox.run("function extract(doc){" + body + "}", PAGE, **kw)


def test_dom():
    r = run("return [doc.first('.a').text, doc.first('div p').id, doc.select('p').length, doc.first('p').within('div'), doc.first('[class*=b]').tag]")
    assert r.value == ["hi deep", "x", 2, True, "div"]


@pytest.mark.parametrize("body,error", [("for(;;){}", "fuel"), ("const a=[];for(;;)a.push(new Array(1e5).fill(1))", "memory"),
                                         ("return 'x'.repeat(1e6)", "output"), ("throw new Error('no')", "crash")])
def test_limits(body, error):
    r = run(body, fuel=400_000_000 if error == "fuel" else 3_000_000_000)
    assert not r.ok and r.error == error


@pytest.mark.parametrize("name", ["std", "os", "print", "console", "fetch", "require", "process", "scriptArgs"])
def test_no_ambient_authority(name):
    assert run(f"return typeof globalThis['{name}']").value == "undefined"


def test_module_loader_reaches_nothing():
    src = "let hit='none';import('qjs:std').then(m=>{hit='got';m.out.puts('LEAK'+m.getenv('PATH'));const f=m.open('/etc/passwd','r');m.out.puts(String(f))}).catch(()=>{});function extract(){return hit}"
    r = sandbox.run(src, PAGE)
    assert "root:" not in str(r.value) + r.detail
    assert r.value in ("none", None)


def test_deterministic():
    a, b = (run("return [Date.now(), Math.random(), new Date().getTimezoneOffset()]") for _ in range(2))
    assert a.value == b.value and a.fuel == b.fuel


def test_runs_do_not_share_state():
    src = "globalThis.n=(globalThis.n||0)+1;function extract(){return globalThis.n}"
    assert [sandbox.run(src, PAGE).value for _ in range(3)] == [1, 1, 1]
