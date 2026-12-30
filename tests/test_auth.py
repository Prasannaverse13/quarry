import pytest
import sr25519
from fastapi.testclient import TestClient

from quarry import auth, server, services

PUB, SEC = sr25519.pair_from_seed(bytes(range(32)))
ME = auth.address_of(PUB)


def sign(message, pair=(PUB, SEC), wrap=True):
    m = message.encode()
    return "0x" + sr25519.sign(pair, b"<Bytes>" + m + b"</Bytes>" if wrap else m).hex()


@pytest.fixture
def web(monkeypatch):
    monkeypatch.setattr(server, "_sessions", auth.Sessions())
    return TestClient(server.api)


def connect(web):
    c = web.post("/api/auth/challenge", json={"address": ME}).json()
    return web.post("/api/auth/login", json={"nonce": c["nonce"], "signature": sign(c["message"])})


def test_known_address():
    alice = bytes.fromhex("d43593c715fdd31c61141abd04a99fd6822c8558854ccde39a5684e7a56da27d")
    assert auth.address_of(alice) == "5GrwvaEF5zXb26Fz9rcQpDWS57CtERHpNehXCPcNoHGKutQY"
    # The same key in Polkadot's own format is the same wallet.
    assert auth.public_key("15oF4uVJwmo4TdGW7VfQxNLavjCXviqxT9S1MgbjMNHr6Sp5") == alice


@pytest.mark.parametrize("bad", ["", "hello", ME[:-1], ME[:-1] + ("a" if ME[-1] != "a" else "b"), "0x" + "ab" * 20, "1" * 48])
def test_bad_addresses(web, bad):
    assert web.post("/api/auth/challenge", json={"address": bad}).status_code == 422


def test_tools_are_locked_until_sign_in_and_after_disconnect(web, monkeypatch):
    monkeypatch.setattr(services, "balance", lambda key: 1.5 if key == PUB else 0)
    calls = lambda: (web.post("/api/run", json={"kind": "product"}).status_code, web.post("/api/score", json={"source": 1}).status_code, web.get("/api/wallet").status_code)
    assert calls() == (401, 401, 401)
    r = connect(web)
    assert r.json() == {"address": ME} and web.get("/api/auth/me").json() == {"address": ME}
    assert "httponly" in r.headers["set-cookie"].lower() and "samesite=strict" in r.headers["set-cookie"].lower()
    assert calls() == (422, 422, 200) and web.get("/api/wallet").json()["tao"] == 1.5     # past the lock, stopped by validation
    stolen = web.cookies.get(server.COOKIE)
    web.post("/api/auth/logout")
    web.cookies.set(server.COOKIE, stolen)      # an old cookie is dead too, not just deleted
    assert calls() == (401, 401, 401)


def test_wrong_signatures_and_replay(web):
    ask = lambda: web.post("/api/auth/challenge", json={"address": ME}).json()
    send = lambda c, s: web.post("/api/auth/login", json={"nonce": c["nonce"], "signature": s}).status_code
    thief = sr25519.pair_from_seed(bytes(32))
    a, b = ask(), ask()
    assert send(a, sign(a["message"], thief)) == 401            # someone else's key
    assert send(a, sign(a["message"])) == 401                   # that challenge is spent
    assert send(b, sign(a["message"])) == 401                   # signature for another challenge
    for junk in ("", "0x", "zz", "0x" + "00" * 64, "0x" + "00" * 65):
        assert send(ask(), junk) == 401
    c = ask(); s = sign(c["message"], wrap=False)
    assert send(c, s) == 401
    c = ask(); s = sign(c["message"])
    assert send(c, "0x01" + s[2:]) == 200 and send(c, s) == 401     # typed signature works, replay does not


def test_expiry():
    t = [1000.0]
    s = auth.Sessions(now=lambda: t[0])
    c = s.challenge(ME, "localhost"); t[0] += auth.CHALLENGE_TTL
    with pytest.raises(auth.AuthError):
        s.login(c["nonce"], sign(c["message"]))
    c = s.challenge(ME, "localhost"); token, _ = s.login(c["nonce"], sign(c["message"]))
    assert s.who(token) == ME
    t[0] += auth.SESSION_TTL
    assert s.who(token) is None


def test_unknown_domains_cannot_relay(web, monkeypatch):
    ask = lambda host: web.post("/api/auth/challenge", json={"address": ME}, headers={"host": host})
    assert ask("quarry-login.example").status_code == 400
    monkeypatch.setenv("QUARRY_DOMAIN", "quarry.example")
    assert "at quarry.example\n" in ask("quarry.example").json()["message"]

def test_servers_sharing_a_secret_accept_each_others_tokens():
    a, b, other = auth.Sessions(secret="s"), auth.Sessions(secret="s"), auth.Sessions(secret="t")
    c = a.challenge(ME, "quarry.example"); token, _ = b.login(c["nonce"], sign(c["message"]))
    assert a.who(token) == b.who(token) == ME and other.who(token) is None
    body, mark = token.split(".")
    for forged in ("", ".", body, f"{body}.{'0' * 64}", f"{body[:-4]}AAAA.{mark}", "\u00e9.\u00e9", c["nonce"]):
        assert a.who(forged) is None                # nor can a challenge be used as a session
    with pytest.raises(auth.AuthError):
        a.login(token, sign(c["message"]))

def test_daily_limit(web, monkeypatch):
    monkeypatch.setattr(server, "_used", {})
    monkeypatch.setattr(server.product, "run", lambda *a: iter([{"type": "done"}]))
    monkeypatch.setenv("QUARRY_DAILY", "2")
    connect(web)
    go = lambda: web.post("/api/run", json={"kind": "product", "urls": ["https://a.example"]}).status_code
    assert [go() for _ in range(6)] == [200, 200, 429, 429, 429, 429]      # and refusals free their slot
    monkeypatch.setenv("QUARRY_DAILY", "")
    assert go() == 200
