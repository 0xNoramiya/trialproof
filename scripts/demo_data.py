"""Restore the public demo on a fresh checkout without running models or the scorer."""

import hashlib
import json
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Pinned default development export. The index's generation time changes on every make site.
INDEX = '6b8162fff5db61747da0215791f5f11d6b7e1f3d48cb7108d844645e79867b33'
BUNDLE = '8c691656ae483567eb0fd1e0e2b4ed139dbc4530c8e912be414b52167bc6cdac'
BASE = "https://trialproof.vercel.app/data/"


def index_hash(raw):
    index = json.loads(raw)
    index.pop("generated")
    return hashlib.sha256(json.dumps(index, sort_keys=True).encode()).hexdigest()


def bundle_hash(files):
    digest = hashlib.sha256()
    for name, data in sorted(files.items()):
        digest.update(name.encode())
        digest.update(hashlib.sha256(data).digest())
    return digest.hexdigest()


def fetch(name):
    with urllib.request.urlopen(BASE + name, timeout=30) as response:
        data = response.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError("Oversized recording")
    return data


def restore(target):
    if (target / "index.json").is_file():
        print("Using existing site/data export.")
        return
    if target.exists():
        raise SystemExit("Incomplete site/data folder. Restore your local export first.")
    print("Downloading recorded development checks from trialproof.vercel.app…", flush=True)
    raw = fetch("index.json")
    if index_hash(raw) != INDEX:
        raise SystemExit("The public index differs from the pinned demo. Use a local export.")
    index = json.loads(raw)
    names = [f"checks/{c['uid']}.json" for c in index["checks"]]
    names.extend(f"runs/{r['slug']}.json" for r in index["runs"])
    with ThreadPoolExecutor(max_workers=4) as pool:
        files = dict(zip(names, pool.map(fetch, names)))
    if bundle_hash(files) != BUNDLE:
        raise SystemExit("Recording checksum mismatch. No files installed.")

    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staging = Path(tmp) / "data"
        for name, content in {**files, "index.json": raw}.items():
            path = staging / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        staging.rename(target)
    print("Verified and installed", len(names), "recordings and reports.")


if __name__ == "__main__":
    restore(Path("site/data"))
