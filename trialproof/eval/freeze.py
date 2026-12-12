"""Dev-derived immutable evaluation contract. Never choose a test run by score."""

import json
import os
import re
import subprocess
import sys
from hashlib import sha256
from pathlib import Path

from trialproof.contracts import canonical
from trialproof.graph.extract import SCHEMA, VERSION
from trialproof.graph.store import NODE, SDK
from trialproof.models import artifacts
from trialproof.snapshot import load
from trialproof.verify import PROMPT
from trialproof_audit import DIGEST

from .forecast import forecast
from .integrity import audit_records
from .pipeline import batch, fresh_index, now, read, revision, source, spec, strongest
from .report import digest, replay
from .run import stratified

FROZEN = Path("configs/frozen.json")


def inference_files():
    return sorted(
        [
            Path("pyproject.toml"),
            Path("uv.lock"),
            Path("configs/local.json"),
            Path("configs/dev.json"),
            Path("trialproof_audit.py"),
            Path("trialproof/eval/run.py"),
            Path("trialproof/eval/worker.py"),
            Path("trialproof/eval/isolation.py"),
            *(
                p
                for p in Path("trialproof").glob("*.py")
                if p.name not in {"review.py", "doctor.py"}
            ),
            *Path("trialproof/graph").glob("*.py"),
        ]
    )


def hashes():
    return {str(p): digest(p) for p in inference_files()}


def fingerprint():
    return {
        "files": hashes(),
        "archive": DIGEST,
        "prompt": PROMPT,
        "prompt_sha256": sha256(PROMPT.encode()).hexdigest(),
        "schema": SCHEMA,
        "parser": VERSION,
        "sdk": SDK,
        "node": NODE,
        "artifacts": {name: sha for name, (_, sha) in artifacts().items()},
        "settings": read("configs/dev.json"),
        "pricing": read("configs/local.json"),
    }


def validate_dev(selection):
    full = selection["full"]
    matrix = selection["matrix"]
    config = read("configs/dev.json")
    questions, _ = load(source("dev")[0])
    if len(questions) != 200 or set(matrix) != {
        f"w{w}k{k}" for w in config["windows"] for k in config["top_k"]
    }:
        raise ValueError("incomplete dev selection")
    for candidates, expected in ((matrix, stratified(questions)), (full, list(questions))):
        for variant, name in candidates.items():
            if not re.fullmatch(r"tp-[0-9a-f]{32}-w\d+k\d+", name):
                raise ValueError("invalid dev run name")
            run = Path("runs") / name
            m = read(run / "manifest.json")
            if (
                m["status"] != "complete"
                or m["split"] != "dev"
                or sorted(m["ids"]) != sorted(expected)
                or m["revision"] != selection["revision"]
                or m["setting"]
                != spec(m["setting"]["width"], m["setting"]["k"], config["evidence_tokens"][0])
                or m["archive"] != DIGEST
                or m["model"] != read("configs/local.json")
                or m["sdk"] != SDK
                or m["node"] != NODE
                or m["input_sha256"] != digest(source("dev")[0])
                or m["key_sha256"] != digest(source("dev")[1])
                or variant != f"w{m['setting']['width']}k{m['setting']['k']}"
                or (candidates is full and set(m["arms"]) != {"V", "G", "F", "A"})
            ):
                raise ValueError("inconsistent dev run")
            audit_records(run, m)
            # Reproduce every candidate score, including non-finalists that
            # could otherwise have changed which settings were selected.
            replay(run.name)
    if set(full) != {strongest(matrix, a) for a in ("V", "G")}:
        raise ValueError("missing finalist")
    best = strongest(full, "V")
    if (
        best != selection["selection"]
        or full[best] != selection["run"]
        or read(Path("runs") / full[best] / "manifest.json")["setting"] != selection["setting"]
    ):
        raise ValueError("strongest vector setting required")
    # A later change to report rendering must not silently change tuned inference.
    for path, sha in hashes().items():
        blob = subprocess.check_output(["git", "show", selection["revision"] + ":" + path])
        if sha256(blob).hexdigest() != sha:
            raise ValueError("inference differs from dev: " + path)


def freeze():
    if FROZEN.exists():
        check()
        print("Existing immutable freeze verified")
        return
    selections = sorted(Path("runs").glob("tp-*/selection.json"), key=lambda p: p.stat().st_mtime)
    if not selections:
        raise SystemExit("Full dev selection required before freeze")
    selection = read(selections[-1])
    validate_dev(selection)
    run = Path("runs") / selection["run"]
    contract = {
        **fingerprint(),
        "selection": selection,
        "revision": revision(),
        "created": now(),
        "arms": ["V", "G", "F", "A"],
        "forecast": forecast(run),
        "paired_forecast": forecast(run, ("V", "G")),
        "dev_metrics": read(run / "report/metrics.json"),
    }
    with FROZEN.open("x") as out:
        out.write(json.dumps(contract, indent=2, sort_keys=True) + "\n")
    FROZEN.chmod(0o444)
    print("Frozen", digest(FROZEN), canonical(contract["forecast"]))


def check():
    if not FROZEN.is_file():
        raise SystemExit("No evaluation freeze. Run full dev and freeze first.")
    frozen = read(FROZEN)
    for key, value in fingerprint().items():
        if frozen.get(key) != value:
            raise ValueError("changed frozen inputs: " + key)
    choice = frozen["selection"]
    setting = choice["setting"]
    width, k = setting["width"], setting["k"]
    config = frozen["settings"]
    if (
        width not in config["windows"]
        or k not in config["top_k"]
        or setting != spec(width, k, config["evidence_tokens"][0])
        or choice["selection"] != f"w{width}k{k}"
        or choice["run"] != choice["full"][choice["selection"]]
    ):
        raise ValueError("invalid frozen selection")
    if frozen["arms"] != ["V", "G", "F", "A"]:
        raise ValueError("arm set changed")
    return frozen


def evaluate(resume=None):
    frozen = check()
    committed = subprocess.check_output(["git", "show", "HEAD:" + str(FROZEN)])
    if committed != FROZEN.read_bytes():
        raise ValueError("frozen configuration differs from the committed evaluation")
    questions, _ = load(source("test")[0])
    if len(questions) != 500:
        raise ValueError("unexpected test size")
    previous = [
        p
        for p in Path("runs").glob("tp-*/manifest.json")
        if read(p).get("purpose") == "frozen-test" and "batch" not in read(p)
    ]
    if resume:
        from .resume import restart, stopped

        original, old = stopped(resume)
        index = Path("runs") / old["index"]
        with restart(index):
            results = batch(
                index,
                "test",
                sorted(questions),
                {"test": frozen["selection"]["setting"]},
                frozen["arms"],
                "frozen-test",
                resume=(original, old),
            )
        replay(results["test"])
        return
    if previous and not os.environ.get("RERUN_REASON", "").strip():
        raise SystemExit(
            "Existing test attempt. Preserve it and set RERUN_REASON to disclose an independent rerun."
        )
    with fresh_index("test") as index:
        results = batch(
            index,
            "test",
            sorted(questions),
            {"test": frozen["selection"]["setting"]},
            frozen["arms"],
            "frozen-test",
        )
    replay(results["test"])


if __name__ == "__main__":
    {"freeze": freeze, "check": check, "eval": evaluate, "resume": lambda: evaluate(sys.argv[2])}[
        sys.argv[1]
    ]()
