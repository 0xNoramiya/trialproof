"""Expose a remote llama.cpp server on the loopback port the verifier expects.

The evaluation pipeline reuses any server already answering on 127.0.0.1:18789
(see trialproof.eval.pipeline._serving), so pointing that port at a GPU host running
the same llama.cpp build and the same GGUF changes no inference code or hash.

    TP_REMOTE=https://<pod>-18789.proxy.runpod.net TP_REMOTE_KEY_FILE=/path/key \
        python benchmark/gpu/forward.py

The key file holds the llama-server --api-key value; it is read, never printed.
"""

import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from trialproof.models import PORT  # noqa: E402

REMOTE = os.environ["TP_REMOTE"].rstrip("/")
KEY = Path(os.environ["TP_REMOTE_KEY_FILE"]).read_text().strip()
GATEWAY = {None, 502, 503, 504, *range(520, 528)}


class Forward(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _relay(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        req = Request(
            REMOTE + self.path,
            data=body,
            method=self.command,
            headers={
                "Content-Type": self.headers.get("Content-Type", "application/json"),
                "Authorization": f"Bearer {KEY}",
                # Some HTTPS proxies reject the default Python-urllib agent.
                "User-Agent": "trialproof-forward/1",
            },
        )
        # The HTTPS proxy in front of a rented GPU occasionally answers with a gateway
        # error (502-504, 520-527) while the server itself is healthy. llama.cpp runs at
        # temperature 0 with a fixed seed, so resending the same request is safe.
        for attempt in range(5):
            try:
                with urlopen(req, timeout=900) as resp:
                    status, payload, ctype = resp.status, resp.read(), resp.headers.get("Content-Type")
            except HTTPError as err:
                status, payload, ctype = err.code, err.read(), err.headers.get("Content-Type")
            except OSError:
                if attempt == 4:
                    raise
                status = None
            if status not in GATEWAY:
                break
            self.log_message("gateway %s, retry %d", status, attempt + 1)
            time.sleep(2 * (attempt + 1))
        self.send_response(status)
        self.send_header("Content-Type", ctype or "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_GET = do_POST = _relay

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s\n" % (self.log_date_time_string(), fmt % args))


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), Forward).serve_forever()
