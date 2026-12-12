"""Invoke both unmodified, digest-checked 2023 evaluation scripts in the scorer process."""

import sys
from hashlib import sha256
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from zipfile import ZipFile

from trialproof.contracts import canonical

REVISION = "8e8e5fc506b916984011873403b9ea5ed6dd96c2"
HASHES = [
    "88a9ad75747c910f10147578202dba7eab1b9828ac2c0c686d0ce44bccbae62c",
    "64f622486dfdc6b9653407c4443d59697950fe6cf20ce65c4ab167c124628db8",
]


def source(n):
    path = Path(f"data/raw/eval{n}.zip")
    name = f"Task_{n}_Evaluation"
    if not path.exists():
        url = f"https://raw.githubusercontent.com/ai-systems/nli4ct/{REVISION}/{name}.zip"
        with urlopen(url, timeout=60) as resp:
            data = resp.read()
        if sha256(data).hexdigest() != HASHES[n - 1]:
            raise ValueError("unexpected evaluation release")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if sha256(path.read_bytes()).hexdigest() != HASHES[n - 1]:
        raise ValueError("invalid evaluator digest")
    with ZipFile(path) as archive:
        return archive.read(name + "/evaluate.py")


def evaluate(questions, gold, records):
    predictions = {}
    invalid = 0
    for uid, q in questions.items():
        result = records[uid]["result"]
        invalid += int(result is None)
        rows = list(result["citations"].values()) if result else []
        predictions[uid] = {
            "Prediction": result["answer"]["label"] if result else "Invalid",
            **{
                role + "_evidence_index": sorted({r["index"] for r in rows if r["role"] == role})
                for role in q.roles
            },
        }
    out = {"revision": REVISION, "invalid": invalid}
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "ref").mkdir()
        (root / "res").mkdir()
        (root / "ref/Gold_test.json").write_text(
            canonical({uid: {**gold[uid], "Type": q.kind} for uid, q in questions.items()})
        )
        (root / "res/results.json").write_text(canonical(predictions))
        for n, key in [(1, "nli"), (2, "evidence")]:
            script = root / "evaluate.py"
            script.write_bytes(source(n))
            dest = root / key
            proc = run(
                [sys.executable, "-I", str(script), str(root), str(dest)],
                capture_output=True,
                text=True,
            )
            if proc.returncode:
                if "ZeroDivisionError" in proc.stderr:
                    out[key] = {"undefined": "organizer script divided by zero"}
                    continue
                raise RuntimeError(proc.stderr)
            out[key] = {
                k: float(v)
                for k, v in (
                    line.split(":") for line in (dest / "scores.txt").read_text().splitlines()
                )
            }
    return out
