"""Encode text with a SentenceTransformers model and print JSON.

This helper is used by backend_quality_gate.py so PDF/Chroma validation can run
in one interpreter while BGE embeddings run in an environment with compatible
torch/transformers packages.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    SentenceTransformer = None  # type: ignore


def main() -> int:
    request = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    model = SentenceTransformer(request["model"])
    vectors = model.encode(request["texts"], normalize_embeddings=True)
    embeddings = [list(map(float, vector)) for vector in vectors]
    print(json.dumps({"embeddings": embeddings}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
