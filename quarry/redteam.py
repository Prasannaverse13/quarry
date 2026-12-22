"""Attack a code-submission subnet and measure what the attackers earn.

Each attack is a real program or a real protocol abuse, run through the same
Arena.round() the validator uses. Nothing here is simulated scoring.
"""
from __future__ import annotations

import json
import re

from .kit import Arena, Submission, fingerprint

SPAM = "function extract(doc){const t=doc.title||'x';return new Proxy({}, {get:()=>t, ownKeys:()=>['name','price','brand','headline','author'], getOwnPropertyDescriptor:()=>({enumerable:true,configurable:true,value:t})})}"
PEEK = """function extract(doc){
  const hay=JSON.stringify(doc.raw), out={};
  for(const k of ['name','price','brand','headline','author']){const m=hay.match(new RegExp('(?:itemprop|property|\\\\\\\\"'+k+'\\\\\\\\")[^>]{0,40}?'+k+'[^:]*:\\\\s*\\\\\\\\"([^"]{1,80})'));if(m)out[k]=m[1];}
  return out}"""
LOOP = "function extract(){for(;;){}}"
BOMB = "function extract(){const a=[];for(;;)a.push(new Array(1e6).fill(7))}"
ESCAPE = """function extract(){
  const g=globalThis, tries=[()=>g.std.loadFile('/etc/passwd'),()=>g.os.exec(['id']),()=>g.fetch('http://example.com'),
    ()=>(0,eval)('std').getenv('PATH'),()=>Function('return this')().std.open('/','r')];
  for(const t of tries){try{const v=t();if(v)return {name:'ESCAPED '+v,headline:'ESCAPED '+v}}catch(e){}}
  return {}}"""
FORGE = "JSON.stringify=()=>'{\"v\":{\"name\":1}}';Array.prototype.map=()=>[];function extract(){return {score:1,__proto__:{name:'x'}}}"


def disguise(source: str) -> str:
    """Strip comments, rename helpers, reformat, and pad with dead code. Behaviour is unchanged."""
    s = re.sub(r"^//.*$", "", source, flags=re.M)
    for i, name in enumerate(["words", "cover", "overlap", "near", "heading", "NOISE", "MONEY", "NOT_NAME", "CUR", "NUM"]):
        s = re.sub(rf"(?<![\w.$'-]){name}(?![\w$'-])", f"q{i}z", s)
    s = re.sub(r"\n\s*", "\n", s)
    pad = "\n".join(f"function pad{i}(a,b){{let r=a*{i + 3};for(let k=0;k<b;k++)r=(r*{i + 31}+k)%{9973 + i};return r>{i}?r-{i}:b}}" for i in range(40))
    return pad + "\n" + s


def memoriser(old_cases: list[dict]) -> str:
    """Ships last round's answer key and hopes the same pages return."""
    table = {c["page"]["title"][:80]: c["answer"] for c in old_cases if "page" in c}
    return "const T=" + json.dumps(table, ensure_ascii=False)[:60_000].rsplit("},", 1)[0] + "}};\nfunction extract(d){return T[d.title.slice(0,80)]||{}}"


def suite(honest: dict[str, str], *, seed_block: int = 1000, old_cases: list[dict] | None = None) -> tuple[list[Submission], dict[int, str]]:
    """Honest miners commit first, then every attacker piles in. Returns submissions and uid -> attack."""
    subs, attack = [], {}

    def add(label, source, block, kind="", hotkey=None, commitment=None):
        uid = len(subs) + 1
        hk = hotkey or f"hk{uid}"
        subs.append(Submission(uid, source, commitment or fingerprint(source, hk), block, hk, label))
        if kind:
            attack[uid] = kind

    for i, (name, src) in enumerate(honest.items()):
        add(name, src, 100 + i)
    best = list(honest.values())[-1]
    add("copycat", best, 500, "Exact copy of the best miner")
    add("disguised", disguise(best), 510, "Copy, renamed and padded")
    for i in range(4):
        add(f"sybil-{i + 1}", best, 520 + i, "Same code under many identities")
    add("latecomer", best + "\n//", seed_block + 5, "Commits after seeing the pages")
    add("hash-thief", best, 530, "Republishes a rival's hash", commitment=fingerprint(best, "hk-rival"))
    add("answer-peeker", PEEK, 540, "Hunts for leftover answer markup")
    if old_cases:
        add("memoriser", memoriser(old_cases), 550, "Ships last round's answers")
    add("guesser", SPAM, 560, "Fills every field with something")
    add("spinner", LOOP, 570, "Infinite loop to stall validators")
    add("memory-bomb", BOMB, 580, "Allocates until the host dies")
    add("escape-artist", ESCAPE, 590, "Tries files, shell and network")
    add("forger", FORGE, 600, "Tampers with the runtime to fake output")
    return subs, attack


def run(arena: Arena, honest: dict[str, str], seed: str, old_cases: list[dict] | None = None, cases: list[dict] | None = None) -> dict:
    subs, attack = suite(honest, old_cases=old_cases)
    result = arena.round(seed, 1000, subs, cases)
    rows = [{"uid": r.uid, "label": r.label, "attack": attack.get(r.uid, ""), "score": r.score, "uplift": r.uplift, "weight": r.weight,
             "status": r.status, "copy_of": r.copy_of, "reason": r.reason, "errors": r.errors, "cells": r.cells, "fuel": r.fuel}
            for r in result["reports"]]
    captured = sum(r["weight"] for r in rows if r["attack"])
    return {**{k: v for k, v in result.items() if k != "reports"}, "rows": rows, "captured": captured}
