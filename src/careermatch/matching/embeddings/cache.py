from collections import OrderedDict
from dataclasses import dataclass, field
from threading import RLock
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from careermatch.matching.embeddings.encoder import SemanticEncoder
    from careermatch.schemas import CanonicalJob

import numpy as np

from careermatch.matching.embeddings.exceptions import EmbeddingError, EmbeddingErrorCode


@dataclass(frozen=True)
class EncodedDocument:
    vector: np.ndarray = field(repr=False)
    chunk_count: int


class BatchJobCache(Protocol):
    def prepare(
        self, encoder: "SemanticEncoder", jobs: tuple["CanonicalJob", ...]
    ) -> tuple[EncodedDocument, ...]: ...


class JobEmbeddingCache:
    def __init__(self, capacity: int = 2_000) -> None:
        if type(capacity) is not int or not 1 <= capacity <= 10_000:
            raise EmbeddingError(EmbeddingErrorCode.INVALID_CONFIG)
        self.capacity = capacity
        self._entries: OrderedDict[str, tuple[str, EncodedDocument]] = OrderedDict()
        self._lock = RLock()
        self.hits = self.misses = 0

    def get(self, key: str, *, model_id: str, dimension: int) -> EncodedDocument | None:
        with self._lock:
            entry = self._entries.get(key)
            if entry is not None:
                identifier, document = entry
                vector = document.vector
                if (
                    identifier == model_id
                    and isinstance(vector, np.ndarray)
                    and vector.shape == (dimension,)
                    and vector.dtype.kind == "f"
                    and np.isfinite(vector).all()
                    and np.isclose(np.linalg.norm(vector), 1.0, atol=1e-5)
                    and type(document.chunk_count) is int
                    and document.chunk_count >= 1
                ):
                    self._entries.move_to_end(key)
                    self.hits += 1
                    return EncodedDocument(vector.copy(), document.chunk_count)
                del self._entries[key]
            self.misses += 1
            return None

    def put(self, key: str, document: EncodedDocument, *, model_id: str) -> None:
        vector = np.array(document.vector, dtype=np.float32, copy=True)
        vector.flags.writeable = False
        with self._lock:
            self._entries[key] = (model_id, EncodedDocument(vector, document.chunk_count))
            self._entries.move_to_end(key)
            while len(self._entries) > self.capacity:
                self._entries.popitem(last=False)

    def __len__(self) -> int:
        with self._lock:
            return len(self._entries)

    def statistics(self) -> dict[str, int]:
        with self._lock:
            return {
                "entries": len(self._entries),
                "hits": self.hits,
                "misses": self.misses,
                "capacity": self.capacity,
            }
