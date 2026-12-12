"""Linux mount namespace with a single immutable public split. No parent filesystem."""

import os
import subprocess
import sys
from pathlib import Path


def isolated(source, target, *args, index=None):
    root = Path.cwd()
    command = [
        "bwrap",
        "--die-with-parent",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--new-session",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--tmpfs",
        "/tmp",
        "--dir",
        "/work",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--symlink",
        "usr/bin",
        "/bin",
        "--ro-bind",
        "/etc/hosts",
        "/etc/hosts",
    ]
    base = Path(sys.base_prefix)
    if not base.is_relative_to("/usr"):
        command += ["--ro-bind", str(base), str(base)]
    py = Path(".venv/bin/python").readlink()
    if py.is_absolute() and py.parent.parent != base:
        command += ["--symlink", str(base), str(py.parent.parent)]
    for name in (
        ".venv",
        "trialproof",
        "configs/dev.json",
        "configs/local.json",
        "data/models/9b5ad71b2ce5302211f9c61530b329a4922fc6a4",
        "data/models/tokenizer.json",
        "data/models/model.onnx",
    ):
        command += ["--ro-bind", str(root / name), "/work/" + name]
    command += [
        "--ro-bind",
        str(source.resolve()),
        "/work/public.sqlite",
        "--bind",
        str(target.resolve()),
        "/work/out",
        "--chdir",
        "/work",
    ]
    if index:
        command += ["--ro-bind", str((index / "flat.json").resolve()), "/work/index/flat.json"]
    env = {
        "PATH": os.environ["PATH"],
        "LANG": "C.UTF-8",
        "HOME": "/tmp",
        "MAX_USD": "0",
        "TIKTOKEN_CACHE_DIR": "/work/data/models",
        "RAYON_NUM_THREADS": "2",
        "OPENBLAS_NUM_THREADS": "1",
        "LITELLM_LOCAL_MODEL_COST_MAP": "True",
    }
    for key in ("SELFGRAPH_STORE", "SELFGRAPH_URI", "SELFGRAPH_AUTH"):
        env[key] = os.environ[key]
    subprocess.run(
        [*command, "/work/.venv/bin/python", "-Bu", "-m", "trialproof.eval.worker", *args],
        env=env,
        check=True,
    )
