import itertools
import math
import re
from hashlib import blake2b

from atlashub_intelligence.modules.knowledge.domain.ports import EmbeddingPort


class DeterministicHashEmbedding(EmbeddingPort):
    """Lightweight deterministic L2-normalized hash embedder for tests and offline fallback."""

    _TOKEN_RE = re.compile(r"[a-z0-9]{2,}", re.IGNORECASE)

    def __init__(self, *, dims: int = 256) -> None:
        if dims < 32:
            raise ValueError("Embedding dimensions must be >= 32.")
        self._dims = dims

    @property
    def dimensions(self) -> int:
        return self._dims

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed_one(text)

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dims
        tokens = [tok.lower() for tok in self._TOKEN_RE.findall(text)]
        if not tokens:
            return vec

        bigrams = [f"{a}_{b}" for a, b in itertools.pairwise(tokens)]
        for feature in [*tokens, *bigrams]:
            digest = blake2b(feature.encode("utf-8"), digest_size=8).digest()
            bucket = int.from_bytes(digest[:4], "big") % self._dims
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[bucket] += sign

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0.0:
            vec = [round(v / norm, 6) for v in vec]
        return vec
