"""HTTP API for the web app. Run: python -m quarry serve"""
from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import app as product
from . import auth, services
from .kit import Arena
from .extraction import ExtractionTask

ROOT = Path(__file__).resolve().parent.parent
services.load_env()
api = FastAPI(title="Quarry", docs_url="/api/docs", openapi_url="/api/openapi.json")
_busy = threading.BoundedSemaphore(3)       # extraction and scoring are CPU heavy
_chain: dict = {"at": 0.0, "value": None}
_chain_lock = threading.Lock()
_sessions = auth.Sessions(secret=os.environ.get("QUARRY_SECRET", ""))
_used: dict[tuple[int, str], int] = {}      # extractions today, per wallet and in total
_used_lock = threading.Lock()
COOKIE, LOCAL = "quarry_session", {"localhost", "127.0.0.1", "testserver"}


class RunIn(BaseModel):
    kind: str = Field(pattern="^(product|article)$")
    query: str = Field("", max_length=300)
    urls: list[str] = Field(default_factory=list, max_length=product.MAX_PAGES)


class ScoreIn(BaseModel):
    source: str = Field(max_length=65_536)


class ChallengeIn(BaseModel):
    address: str = Field(max_length=64)


class LoginIn(BaseModel):
    nonce: str = Field(max_length=1000)
    signature: str = Field(max_length=200)


def site(request: Request) -> str:
    """The name shown in the signed message. Only names we own: otherwise a look-alike site could relay sign-ins."""
    name = request.url.hostname or ""
    if name not in LOCAL and name != os.environ.get("QUARRY_DOMAIN"):
        raise HTTPException(400, "Set QUARRY_DOMAIN in .env to this site's name to allow sign-in here.")
    return name


def signed_in(request: Request) -> str:
    who = _sessions.who(request.cookies.get(COOKIE))
    if not who:
        raise HTTPException(401, "Connect your wallet first.")
    return who


def spend(who: str) -> None:
    """On a public site each extraction spends the owner's credit, so QUARRY_DAILY caps them per wallet, and ten times that in all."""
    cap, day = int(os.environ.get("QUARRY_DAILY") or 0), int(time.time() // 86400)
    if not cap:
        return
    with _used_lock:
        for k in [k for k in _used if k[0] != day]:
            del _used[k]
        for name, most in ((who, cap), ("", cap * 10)):
            if _used.get((day, name), 0) >= most:
                raise HTTPException(429, "Today's free extractions are used up. They reset at midnight UTC.")
        for name in (who, ""):
            _used[day, name] = _used.get((day, name), 0) + 1


@api.post("/api/auth/challenge")
def challenge(body: ChallengeIn, name: str = Depends(site)):
    try:
        return _sessions.challenge(body.address, name)
    except auth.AuthError as exc:
        raise HTTPException(422, str(exc)) from exc


@api.post("/api/auth/login")
def login(body: LoginIn, response: Response, name: str = Depends(site)):
    try:
        token, who = _sessions.login(body.nonce, body.signature)
    except auth.AuthError as exc:
        raise HTTPException(401, str(exc)) from exc
    response.set_cookie(COOKIE, token, max_age=auth.SESSION_TTL, httponly=True, samesite="strict", secure=name not in LOCAL)
    return {"address": who}


@api.get("/api/auth/me")
def me(request: Request):
    return {"address": _sessions.who(request.cookies.get(COOKIE))}


@api.post("/api/auth/logout")
def logout(request: Request, response: Response):
    _sessions.logout(request.cookies.get(COOKIE))
    response.delete_cookie(COOKIE)
    return {"address": None}


@api.get("/api/wallet")
def wallet(who: str = Depends(signed_in)):
    try:
        return {"address": who, "tao": services.balance(auth.public_key(who))}
    except services.ServiceError as exc:
        raise HTTPException(502, "The balance could not be read from the chain.") from exc


@api.get("/api/state")
def state():
    def read(name):
        f = ROOT / "data" / name
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    return {"round": read("round.json"), "testnet": read("testnet.json"),
            "subnets": services.status(), "netuid": services.TESTNET_NETUID, "champion": product.champion()["name"]}


@api.get("/api/chain")
def chain():
    """Separate from /api/state so a slow RPC never delays the page."""
    with _chain_lock:       # one lookup serves everyone who asked meanwhile
        if time.time() - _chain["at"] > 20:
            try:
                _chain.update(value=services.anchor(), good=time.time())
            except services.ServiceError:
                if time.time() - _chain.get("good", 0) > 300:
                    _chain["value"] = None
            _chain["at"] = time.time()
    return {"chain": _chain["value"]}


@api.get("/api/miner/{name}")
def miner(name: str):
    f = ROOT / "miners" / f"{name}.js"
    if not name.isalnum() or not f.exists():
        raise HTTPException(404, "no such miner")
    return {"name": name, "source": f.read_text(encoding="utf-8")}


@api.post("/api/run")
def run(body: RunIn, who: str = Depends(signed_in)):
    if not body.query.strip() and not any(u.strip() for u in body.urls):
        raise HTTPException(422, "Enter a topic or at least one link.")
    if not _busy.acquire(blocking=False):
        raise HTTPException(429, "Busy with other requests. Try again in a few seconds.")
    try:
        spend(who)
    except HTTPException:
        _busy.release()
        raise

    def stream():
        try:
            for ev in product.run(body.kind, body.query.strip(), body.urls):
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
        finally:
            _busy.release()

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@api.post("/api/score", dependencies=[Depends(signed_in)])
def score(body: ScoreIn):
    """Grade someone's extractor on a public practice set (never on a live round's pages)."""
    if not _busy.acquire(blocking=False):
        raise HTTPException(429, "Busy with other requests. Try again in a few seconds.")
    try:
        task = ExtractionTask()
        cases = [{**c, "input": c["page"]} for c in json.loads((ROOT / "data" / "practice.json").read_text(encoding="utf-8"))]
        arena = Arena(task)
        g, outs, errors, fuel = arena.evaluate(body.source, cases)
        bg, *_ = arena.evaluate(task.baseline, cases)
        cells, base = arena.means(g), arena.means(bg)
        shown = []
        for c, o, gg in zip(cases, outs, g):
            for k, v in gg.items():
                if v <= 0 and len(shown) < 8:
                    f = k.split(".")[1]
                    shown.append({"url": c["url"], "field": k, "want": c["answer"][f], "got": (o or {}).get(f) if isinstance(o, dict) else None, "credit": v})
        return {"score": sum(cells.values()) / len(cells), "baseline": sum(base.values()) / len(base), "cells": cells,
                "baseline_cells": base, "errors": errors, "cases": len(cases), "misses": shown, "fuel": fuel // len(cases)}
    finally:
        _busy.release()


_dist = ROOT / "web" / "dist"
if _dist.exists():
    @api.get("/dashboard", include_in_schema=False)
    def dashboard():
        return FileResponse(_dist / "index.html")

    api.mount("/", StaticFiles(directory=_dist, html=True), name="web")
