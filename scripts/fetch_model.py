"""Download the small static embedding model once into models/ (gitignored).

    python scripts/fetch_model.py

Pinned to one revision and checked against SHA-256 sums, so every machine gets
the same vectors. After this the copilot never touches the network for
embeddings. Without these files it falls back to the hashing embedder.
"""
from __future__ import annotations

import hashlib
import sys
import urllib.request
from pathlib import Path

REPO = "minishlab/potion-base-8M"
REVISION = "bf8b056651a2c21b8d2565580b8569da283cab23"
FILES = {
    "config.json": "2a6ac0e9aaa356a68a5688070db78fc3a464fefe85d2f06a1905ce3718687553",
    "tokenizer.json": "e67e803f624fb4d67dea1c730d06e1067e1b14d830e2c2202569e3ef0f70bb50",
    "model.safetensors": "f65d0f325faadc1e121c319e2faa41170d3fa07d8c89abd48ca5358d9a223de2",
}
TARGET = Path(__file__).resolve().parents[1] / "models" / "potion-base-8M"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    TARGET.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        path = TARGET / name
        if path.exists() and sha256(path) == digest:
            print(f"ok    {name} (cached)")
            continue
        url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
        tmp = path.with_suffix(path.suffix + ".part")
        urllib.request.urlretrieve(url, tmp)  # noqa: S310
        if sha256(tmp) != digest:
            tmp.unlink()
            print(f"FAIL  {name}: checksum does not match, not installed", file=sys.stderr)
            return 1
        tmp.replace(path)
        print(f"ok    {name} (downloaded)")
    print(f"model ready in {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
