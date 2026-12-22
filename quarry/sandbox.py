"""Run untrusted miner JavaScript inside QuickJS inside WebAssembly.

The guest gets seven working host calls and nothing else: no filesystem, no
network, no real clock, no entropy. CPU is metered in wasm fuel rather than
seconds, so every validator cuts a program off at exactly the same instruction.
"""
from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path

import wasmtime as w

HERE = Path(__file__).parent
PRELUDE = (HERE / "prelude.js").read_text(encoding="utf-8")
ENOSYS, EBADF = 52, 8
FROZEN_NS = 1_700_000_000_000_000_000

_lock = threading.Lock()
_engine: w.Engine | None = None
_module: w.Module | None = None


def _load() -> tuple[w.Engine, w.Module]:
    global _engine, _module
    with _lock:
        if _module is None:
            cfg = w.Config()
            cfg.consume_fuel = True
            _engine = w.Engine(cfg)
            _module = w.Module.from_file(_engine, str(HERE / "vendor" / "qjs-wasi.wasm"))
    return _engine, _module


@dataclass
class Result:
    ok: bool
    value: object = None
    error: str = ""      # "", fuel, memory, output, crash, bad-json
    detail: str = ""
    fuel: int = 0


class _Exit(Exception):
    pass


class _OutputLimit(Exception):
    pass


def run(source: str, payload: object, *, fuel: int = 1_500_000_000,
        memory: int = 96 << 20, max_output: int = 32_768, prelude: str = PRELUDE) -> Result:
    """Evaluate `source`, call its `extract(input)` on `payload`, return the JSON it gives back."""
    engine, module = _load()
    program = prelude + "\n;__quarry_main(" + json.dumps(source) + ");"
    argv = [b"qjs\0", b"--std\0", b"-e\0", program.encode() + b"\0"]
    stdin = json.dumps(payload, ensure_ascii=False).encode()
    pos, out, err, stop = 0, bytearray(), bytearray(), {"why": ""}

    store = w.Store(engine)
    store.set_fuel(fuel)
    store.set_limits(memory_size=memory)
    linker = w.Linker(engine)
    i32, i64 = w.ValType.i32(), w.ValType.i64()

    def mem(caller):
        return caller["memory"]

    def put32(caller, ptr, value):
        mem(caller).write(caller, value.to_bytes(4, "little"), ptr)

    def get32(caller, ptr):
        return int.from_bytes(mem(caller).read(caller, ptr, ptr + 4), "little")

    def args_sizes_get(c, n, size):
        put32(c, n, len(argv)); put32(c, size, sum(map(len, argv))); return 0

    def args_get(c, ptrs, buf):
        for i, a in enumerate(argv):
            put32(c, ptrs + 4 * i, buf); mem(c).write(c, a, buf); buf += len(a)
        return 0

    def environ_sizes_get(c, n, size):
        put32(c, n, 0); put32(c, size, 0); return 0

    def clock_time_get(c, _id, _prec, ptr):
        mem(c).write(c, FROZEN_NS.to_bytes(8, "little"), ptr); return 0

    def fd_read(c, fd, iovs, n, nread):
        nonlocal pos
        if fd != 0:
            return EBADF
        total = 0
        for i in range(n):
            ptr, size = get32(c, iovs + 8 * i), get32(c, iovs + 8 * i + 4)
            chunk = stdin[pos:pos + size]
            mem(c).write(c, chunk, ptr); pos += len(chunk); total += len(chunk)
        put32(c, nread, total); return 0

    def fd_write(c, fd, iovs, n, nwritten):
        if fd not in (1, 2):
            return EBADF
        sink, total = (out if fd == 1 else err), 0
        for i in range(n):
            ptr, size = get32(c, iovs + 8 * i), get32(c, iovs + 8 * i + 4)
            if len(sink) + size > max_output:
                stop["why"] = "output"; raise _OutputLimit()
            sink += mem(c).read(c, ptr, ptr + size); total += size
        put32(c, nwritten, total); return 0

    def fd_fdstat_get(c, fd, ptr):
        if fd > 2:
            return EBADF
        mem(c).write(c, bytes([2]) + bytes(23), ptr); return 0

    def proc_exit(_c, _code):
        stop["why"] = stop["why"] or "exit"; raise _Exit()

    real = dict(args_sizes_get=args_sizes_get, args_get=args_get, environ_sizes_get=environ_sizes_get,
                environ_get=lambda c, *_: 0, clock_time_get=clock_time_get, fd_read=fd_read,
                fd_write=fd_write, fd_fdstat_get=fd_fdstat_get, proc_exit=proc_exit)
    for imp in module.imports:
        ty = imp.type
        fn = real.get(imp.name) or (lambda c, *_: EBADF if "prestat" in imp.name else ENOSYS)
        if imp.name not in real:
            code = EBADF if imp.name.startswith("fd_") else ENOSYS
            fn = (lambda code: lambda c, *_: code)(code)
        linker.define_func(imp.module, imp.name, ty, fn, access_caller=True)

    detail = ""
    try:
        linker.instantiate(store, module).exports(store)["_start"](store)
    except (_Exit, _OutputLimit):
        pass
    except Exception as exc:  # traps surface as several wasmtime exception types
        detail = str(exc)
    used = fuel - store.get_fuel()
    stderr = err.decode("utf-8", "replace")
    if stop["why"] == "output":
        return Result(False, error="output", fuel=used)
    if "all fuel consumed" in detail:
        return Result(False, error="fuel", fuel=fuel)
    if "out of memory" in stderr or "out of memory" in out.decode("utf-8", "replace"):
        return Result(False, error="memory", detail=stderr[:200], fuel=used)
    if not out:
        return Result(False, error="crash", detail=(stderr or detail)[:300], fuel=used)
    try:
        msg = json.loads(out)
    except ValueError:
        return Result(False, error="bad-json", detail=out[:120].decode("utf-8", "replace"), fuel=used)
    if isinstance(msg, dict) and "e" in msg:
        return Result(False, error="crash", detail=str(msg["e"])[:300], fuel=used)
    return Result(True, value=msg.get("v") if isinstance(msg, dict) else None, fuel=used)
