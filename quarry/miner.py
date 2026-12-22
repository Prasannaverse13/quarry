"""The miner: commit a program's hash, keep the code secret, reveal it only when it is due."""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .chain import ROUND_BLOCKS
from .kit import fingerprint


class Miner:
    def __init__(self, chain, source: str, *, round_blocks: int = ROUND_BLOCKS, log=print):
        self.chain, self.source, self.round_blocks, self.log = chain, source, round_blocks, log
        self.digest = fingerprint(source, chain.hotkey)
        self.committed: int | None = None

    def ensure_commitment(self) -> int:
        have = self.chain.commitment(self.chain.hotkey)
        if not have or have[1] != self.digest:
            self.chain.commit(self.digest)
            for _ in range(20):
                have = self.chain.commitment(self.chain.hotkey)
                if have and have[1] == self.digest:
                    break
                time.sleep(1)
            else:
                raise RuntimeError("commitment did not appear on chain")
        self.committed = have[0]
        self.log(f"committed {self.digest[:12]} at block {self.committed}")
        return self.committed

    def due(self) -> int:
        """Code is locked until the first round boundary after the commitment."""
        return (self.committed // self.round_blocks + 1) * self.round_blocks

    def handle(self, method: str, path: str, headers) -> tuple[int, dict]:
        if path != "/code":
            return 404, {"error": "only /code is served"}
        try:
            caller = self.chain.verify(headers, method, path)
        except Exception as exc:  # AuthError messages are documented as safe to return
            return 401, {"error": str(exc)[:200]}
        if not any(p.hotkey == caller and p.validator for p in self.chain.peers()):
            return 403, {"error": "validators only"}
        if self.committed is None or self.chain.block() < self.due():
            return 425, {"error": "sealed until the round's pages are drawn"}
        return 200, {"source": self.source}

    def serve(self, host: str = "0.0.0.0", port: int = 8091, public_ip: str | None = None) -> ThreadingHTTPServer:
        miner = self

        class H(BaseHTTPRequestHandler):
            timeout = 10

            def do_GET(self):
                code, body = miner.handle("GET", self.path, self.headers)
                data = json.dumps(body).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *_):
                pass

        srv = ThreadingHTTPServer((host, port), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        if public_ip:
            self.chain.serve(public_ip, srv.server_port)
        return srv
