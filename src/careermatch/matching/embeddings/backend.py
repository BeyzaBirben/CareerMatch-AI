from typing import Any, Protocol

import numpy as np


class Tokenizer(Protocol):
    def __call__(self, text: str, **kwargs: Any) -> dict[str, Any]: ...


class EmbeddingBackend(Protocol):
    tokenizer: Tokenizer
    model_revision: str
    embedding_dimension: int
    max_sequence_length: int
    real_model: bool

    def encode(self, texts: list[str], *, batch_size: int) -> np.ndarray: ...
