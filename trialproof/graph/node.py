"""Lifecycle of a unique, loopback-only persistent development node."""

import os
import re
import secrets
import subprocess
import time
import urllib.request
from pathlib import Path

from .store import NODE


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=300).strip()


def ready(port=19090):
    for _ in range(90):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/readyz", timeout=2) as resp:
                if resp.status == 200:
                    return
        except OSError:
            pass
        time.sleep(1)
    raise RuntimeError("HydraDB readiness timeout")


def launch(name, bolt=17687, health=19090):
    if not re.fullmatch(r"tp-[a-z0-9-]+", name):
        raise ValueError("invalid namespace")
    root = Path(".hydradb", name).resolve()
    root.mkdir(mode=0o700, parents=True)
    store = root / "store"
    store.mkdir()
    # The node runs as UID 10001. Only the owner can traverse the outer 0700 directory.
    store.chmod(0o777)
    token = root / "token"
    token.write_text(secrets.token_hex(32))
    token.chmod(0o444)
    os.environ.update(
        SELFGRAPH_STORE="hydradb",
        SELFGRAPH_URI=f"bolt://127.0.0.1:{bolt}",
        SELFGRAPH_AUTH=token.read_text(),
    )
    settings = [
        "CLOUD_PROVIDER=local",
        "LOCAL_PATH=/data",
        "GRAPH_NAMESPACE=default",
        "GRAPH_ID=default",
        "GRAPH_CELL_ID=cell-0",
        "GRAPH_CELLS=cell-0",
        "GRAPH_NODE_ID=node-0",
        "GRAPH_ALLOW_PLAINTEXT=true",
        "GRAPH_AUTH_TOKEN_FILE=/run/secrets/token",
        f"GRAPH_ADVERTISED_BOLT_ADDR=127.0.0.1:{bolt}",
        f"GRAPH_BOLT_NODE_ADDRESSES=node-0=127.0.0.1:{bolt}",
    ]
    cid = docker(
        "run",
        "-d",
        "--name",
        name,
        "-p",
        f"127.0.0.1:{bolt}:7687",
        "-p",
        f"127.0.0.1:{health}:9090",
        "-v",
        f"{store}:/data",
        "-v",
        f"{token}:/run/secrets/token:ro",
        *[arg for s in settings for arg in ("-e", s)],
        f"ghcr.io/hydra-db/hydradb:{NODE}",
    )

    return cid
