"""Dense ranking over only the named scope. The encoder is shared by V, G and A."""

from dataclasses import dataclass
from itertools import zip_longest

import numpy as np

from .contracts import scoped
from .graph.extract import headings


def local_encoder(config):
    """Pinned MiniLM ONNX export with attention-masked mean pooling."""
    import onnxruntime as ort
    from tokenizers import Tokenizer

    from .models import ROOT

    tok = Tokenizer.from_file(str(ROOT / "tokenizer.json"))
    tok.enable_truncation(max_length=256)
    tok.enable_padding()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    model = ort.InferenceSession(str(ROOT / "model.onnx"), opts, providers=["CPUExecutionProvider"])

    def encode(texts):
        output = []
        for offset in range(0, len(texts), 16):
            inputs = tok.encode_batch(texts[offset : offset + 16])
            data = {
                key: np.asarray([getattr(t, attr) for t in inputs], dtype=np.int64)
                for key, attr in (
                    ("input_ids", "ids"),
                    ("token_type_ids", "type_ids"),
                    ("attention_mask", "attention_mask"),
                )
            }
            hidden = model.run(None, data)[0]
            mask = data["attention_mask"][:, :, None]
            output.extend((hidden * mask).sum(axis=1) / mask.sum(axis=1))
        return np.asarray(output)

    return encode


def normalized(matrix):
    matrix = np.asarray(matrix, dtype=np.float64)
    if matrix.ndim != 2 or not np.isfinite(matrix).all():
        raise ValueError("invalid embeddings")
    norm = np.linalg.norm(matrix, axis=1, keepdims=True)
    if np.any(norm == 0):
        raise ValueError("empty embedding")
    return matrix / norm


@dataclass(frozen=True)
class Hit:
    role: str
    positions: tuple[int, ...]
    score: float
    key: str
    binding: str | None = None


def windows(section, width):
    if width not in (1, 3):
        raise ValueError("unsupported window")
    headers = list(headings(section))
    emitted = set()
    for start in range(max(1, len(section.rows) - width + 1)):
        body = range(start, min(start + width, len(section.rows)))
        if not any(section.rows[i].strip() for i in body):
            continue
        positions = tuple(
            sorted(set(body).union(*(set(a + b) for a, b in (headers[i] for i in body))))
        )
        if positions in emitted:
            continue
        emitted.add(positions)
        yield positions, section.row(start), None, "\n".join(section.rows[i] for i in positions)


def interleave(ranked):
    return [item for group in zip_longest(*ranked) for item in group if item is not None]


class Index:
    def __init__(self, sections, encode, width, flat=None):
        self.encode, self.sections, self.index = encode, sections, {}
        for key, section in sections.items():
            chunks = list(windows(section, width))
            if flat:
                for fid, binding in sorted(flat.get(section.key, {}).items()):
                    if binding["section"] != section.key:
                        raise ValueError("foreign flat fact")
                    positions = tuple(binding["positions"])
                    chunks.append(
                        (
                            positions,
                            fid,
                            fid,
                            " ".join(section.rows[i] for i in positions)
                            + " "
                            + str(binding["fields"]),
                        )
                    )
            if chunks:
                texts = [" ".join(text.split()) for *_, text in chunks]
                vectors = normalized(encode(texts))
                if len(vectors) != len(chunks):
                    raise ValueError("missing embeddings")
                self.index[key] = chunks, vectors

    def rank(self, question, k):
        if k <= 0:
            raise ValueError("invalid k")
        query = normalized(self.encode([question.statement]))[0]
        groups = []
        for role, section in zip(question.roles, scoped(question, self.sections)):
            key = section.trial, section.name
            if key not in self.index:
                continue
            chunks, vectors = self.index[key]
            hits = [
                Hit(role, pos, float(score), rid, fid)
                for (pos, rid, fid, _), score in zip(chunks, vectors @ query)
            ]
            groups.append(sorted(hits, key=lambda h: (-h.score, h.key)))
        return interleave(groups)[:k]
