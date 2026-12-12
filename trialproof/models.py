"""Download and verify model artifacts outside the isolated inference process."""

import json
import sys
import tarfile
from hashlib import file_digest
from pathlib import Path
from subprocess import run

ROOT = Path("data/models")
MODEL = "Qwen3-1.7B-Q4_K_M.gguf"
MODEL_SHA = "b139949c5bd74937ad8ed8c8cf3d9ffb1e99c866c823204dc42c0d91fa181897"
SERVER = "llama-b13171"
ALIAS = "Qwen3-1.7B-" + MODEL_SHA[:12]
PORT = 18789
CONTEXT = 16384


def artifacts():
    cfg = json.loads(Path("configs/dev.json").read_text())
    base = f"https://huggingface.co/{cfg['embedding']}/resolve/{cfg['revision']}"
    return {
        "9b5ad71b2ce5302211f9c61530b329a4922fc6a4": (
            "https://openaipublic.blob.core.windows.net/encodings/cl100k_base.tiktoken",
            "223921b76ee99bde995b7ff738513eef100fb51d18c93597a113bcffe865b2a7",
        ),
        "model.onnx": (
            base + "/onnx/model.onnx",
            "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452",
        ),
        "tokenizer.json": (
            base + "/tokenizer.json",
            "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
        ),
        MODEL: (
            "https://huggingface.co/unsloth/Qwen3-1.7B-GGUF/resolve/d7f544eead698dbd1f15126ef60b45a1e1933222/"
            + MODEL,
            MODEL_SHA,
        ),
        SERVER + "-bin-ubuntu-x64.tar.gz": (
            "https://github.com/ggml-org/llama.cpp/releases/download/b13171/llama-b13171-bin-ubuntu-x64.tar.gz",
            "9dfd06783e12d2d03db426fa77497f380acea847b8b3ce1c24b9d6b11b401e9b",
        ),
    }


def setup():
    ROOT.mkdir(parents=True, exist_ok=True)
    for name, (url, expected) in artifacts().items():
        path = ROOT / name
        temp = path if path.exists() else path.with_suffix(".partial")
        if not path.exists():
            run(["curl", "-fLsS", "--retry", "3", url, "-o", str(temp)], check=True)
        with temp.open("rb") as src:
            if file_digest(src, "sha256").hexdigest() != expected:
                raise ValueError("checksum mismatch for " + name)
        if temp != path:
            temp.rename(path)
        if name.endswith(".tar.gz") and not (ROOT / SERVER / "llama-server").is_file():
            with tarfile.open(path) as archive:
                archive.extractall(ROOT, filter="data")
        print("Verified", name)


def server():
    return [
        str(ROOT / SERVER / "llama-server"),
        "-m",
        str(ROOT / MODEL),
        "--host",
        "127.0.0.1",
        "--port",
        str(PORT),
        "-a",
        ALIAS,
        "-t",
        "4",
        "-tb",
        "4",
        "-np",
        "1",
        "-c",
        str(CONTEXT),
        "--reasoning",
        "off",
        "--chat-template-kwargs",
        '{"enable_thinking":false}',
        "--cache-ram",
        "0",
        "--no-webui",
        "--no-context-shift",
    ]


if __name__ == "__main__":
    if "serve" in sys.argv:
        run(server(), check=True)
    else:
        setup()
